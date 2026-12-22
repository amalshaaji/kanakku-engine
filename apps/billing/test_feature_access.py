import uuid
from datetime import timedelta
from unittest.mock import patch

from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.billing.access import has_pro_access
from apps.billing.models import BillingPlan
from apps.billing.services import enforce_team_capacity
from apps.billing.test_trials import TrialFixtures
from apps.inventory.services import (
    posting_warehouses,
    reverse_receipt,
    save_warehouse,
    set_reorder_point,
)
from apps.inventory.tests import InventoryFixtures
from apps.reports.models import OperatingExpense
from apps.reports.operations import operations_report
from apps.reports.profitability import profitability_report
from apps.reports.stock_aging import stock_aging_report
from apps.tenants.models import Tenant


@override_settings(PLAN_ACCESS_ENFORCED=True)
class FeatureTests(TrialFixtures, TestCase):
    def test_basic_core_and_exports(self):
        for name in (
            "dashboard:index",
            "reports:home",
            "reports:financial",
            "reports:export_financial",
            "reports:export_customers",
            "reports:export_catalog",
            "purchasing:list",
            "purchase_orders:list",
            "purchase_orders:create",
            "inventory:stock",
            "inventory:warehouse_create",
            "inventory:movements",
        ):
            with self.subTest(name=name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 200)
                self.assertNotContains(response, "My dashboard")
                self.assertNotContains(response, "Low-stock positions")
                self.assertNotContains(response, "Net profit · month to date")

    def test_direct_access(self):
        for name in (
            "reports:operations",
            "reports:profitability",
            "reports:net_profit",
            "reports:export_profitability",
            "dashboard:custom",
            "inventory:transfer",
            "inventory:reorder",
        ):
            with self.subTest(name=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 403)
        for name in (
            "reports:net_profit",
            "dashboard:custom",
            "inventory:transfer",
            "inventory:reorder",
        ):
            self.assertEqual(self.client.post(reverse(name)).status_code, 403)
        for url in (
            reverse("reports:export_operations", args=["stock"]),
            reverse("inventory:stock") + "?low=1",
            reverse("purchase_orders:create") + f"?item={self.item.pk}",
        ):
            self.assertEqual(self.client.get(url).status_code, 403)
        for selector in (operations_report, profitability_report, stock_aging_report):
            with self.assertRaises(PermissionDenied):
                selector(self.tenant, {})

    def test_trial_unlocks_only_this_workspace_until_expiry(self):
        other = Tenant.objects.create(name="Other", slug="other")
        with self.assertRaises(ValidationError):
            enforce_team_capacity(self.tenant, "manager")
        trial = self.change()
        self.assertFalse(has_pro_access(other))
        enforce_team_capacity(self.tenant, "manager")
        for name in (
            "reports:operations",
            "reports:net_profit",
            "reports:profitability",
            "dashboard:custom",
            "inventory:transfer",
            "inventory:reorder",
        ):
            with self.subTest(name=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)
        with patch("apps.billing.services.timezone") as clock:
            clock.now.return_value = trial.ends_at
            self.assertFalse(has_pro_access(self.tenant))
            self.assertEqual(
                self.client.get(reverse("reports:operations")).status_code, 403
            )
            self.assertEqual(
                self.client.get(reverse("reports:financial")).status_code, 200
            )

    def test_expense_history_is_read_only_and_scoped(self):
        self.expired()
        other = Tenant.objects.create(name="Other", slug="other")
        for tenant in (self.tenant, other):
            OperatingExpense.objects.create(
                tenant=tenant,
                date=self.today,
                category="rent",
                description=f"Rent for {tenant.name}",
                amount="12.00",
                created_by=self.owner,
            )
        url = reverse("reports:expense_history")
        response = self.client.get(url)
        self.assertContains(response, "Rent for Northwind")
        self.assertNotContains(response, "Rent for Other")
        self.assertEqual(self.client.post(url).status_code, 405)

    def test_verified_legacy_pro_expires(self):
        BillingPlan.objects.filter(code="pro-499-inr-v1-test").delete()
        self.plan.code = "pro-499-inr-v1-test"
        self.plan.save(update_fields=["code"])
        contract = self.subscription()
        self.assertTrue(has_pro_access(self.tenant))
        contract.last_synced_at = timezone.now() - timedelta(days=10)
        contract.save()
        self.assertFalse(has_pro_access(self.tenant))

    def test_second_warehouse_requires_pro(self):
        def create(code):
            return save_warehouse(
                tenant=self.tenant,
                actor=self.owner,
                values={"name": code, "code": code},
                key=uuid.uuid4(),
            )

        first = create("MAIN")
        with self.assertRaises(PermissionDenied):
            create("SHOP")
        self.assertEqual(
            self.client.get(reverse("inventory:warehouse_create")).status_code, 403
        )
        self.change()
        second = create("SHOP")
        self.assertCountEqual(posting_warehouses(self.tenant), [first, second])


class DowngradeTests(InventoryFixtures, TestCase):
    def test_existing_stock_visible_and_reversible(self):
        receipt = self.receipt(warehouse_id=self.shop.pk)
        with override_settings(PLAN_ACCESS_ENFORCED=True):
            self.assertEqual(list(posting_warehouses(self.tenant)), [self.main])
            self.assertContains(
                self.client.get(reverse("inventory:warehouses")), "Shop"
            )
            response = self.client.get(reverse("live:events"), {"stock": 1, "after": 0})
            self.assertContains(response, str(self.shop.pk))
            self.assertNotContains(response, "reorder_point")
            with self.assertRaises(PermissionDenied):
                self.transfer()
            with self.assertRaises(PermissionDenied):
                set_reorder_point(
                    tenant=self.tenant,
                    actor=self.owner,
                    warehouse_id=self.main.pk,
                    item_id=self.item.pk,
                    reorder_point="1",
                    key=uuid.uuid4(),
                )
            with self.assertRaises(Http404):
                self.receipt(
                    warehouse_id=self.shop.pk,
                    lines=[{"order_line_id": self.line.pk, "quantity": "1"}],
                )
            reverse_receipt(
                tenant=self.tenant,
                actor=self.owner,
                receipt_id=receipt.pk,
                reason="Correction",
                key=uuid.uuid4(),
            )
            receipt.refresh_from_db()
            self.assertIsNotNone(receipt.reversed_at)
            self.receipt()
