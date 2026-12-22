from datetime import timedelta
from decimal import Decimal

from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.audit.models import AuditEvent
from apps.billing.catalogue import PRO
from apps.billing.models import BillingPlan, PostpaidBill, ProTrial, Subscription
from apps.tenants.models import Tenant, TenantMembership


class PlatformBillingTests(TestCase):
    def setUp(self):
        self.now = timezone.now()
        self.admin = self.make_user("superuser", is_staff=True, is_superuser=True)
        self.staff = self.make_user("staff", is_staff=True)
        self.owner = self.make_user("owner")
        basic = self.workspace("basic")
        TenantMembership.objects.create(tenant=basic, user=self.owner, role="owner")
        self.create_trial("trial", self.now + timedelta(days=2), confirmed=False)
        self.create_trial("usage", self.now - timedelta(days=10))
        self.create_bill("grace", days_overdue=2)
        self.overdue = self.create_bill("overdue", days_overdue=8)
        self.create_bill("settled", days_overdue=8, paid=True)
        plan = BillingPlan.objects.create(
            code="legacy-review",
            name="Legacy plan",
            amount_paise=49900,
            billing_cycles=12,
        )
        legacy = self.workspace("legacy")
        Subscription.objects.create(tenant=legacy, plan=plan)
        self.url = reverse("admin:billing_postpaidbill_changelist")

    def make_user(self, name, **permissions):
        user = get_user_model().objects.create_user(
            f"{name}@example.test", **permissions
        )
        EmailAddress.objects.create(user=user, email=user.email, verified=True)
        return user

    def workspace(self, name):
        return Tenant.objects.create(name=name.title(), slug=name)

    def create_trial(self, name, ends_at, *, confirmed=True):
        return ProTrial.objects.create(
            tenant=self.workspace(name),
            started_by=self.owner,
            started_at=ends_at - timedelta(days=14),
            ends_at=ends_at,
            decision="confirm" if confirmed else "",
            decided_at=ends_at if confirmed else None,
            decided_by=self.owner if confirmed else None,
            offer_code=PRO.code,
            amount_paise=PRO.amount_paise,
            period_days=PRO.period_days,
        )

    def create_bill(self, name, *, days_overdue, paid=False):
        due = self.now - timedelta(days=days_overdue)
        start = due - timedelta(days=30)
        trial = self.create_trial(name, start)
        return PostpaidBill.objects.create(
            trial=trial,
            period_start=start,
            period_end=due,
            issued_at=due,
            due_at=due,
            amount_paise=29900,
            paid_at=due + timedelta(days=1) if paid else None,
        )

    def test_platform_dashboards_reconcile_simulated_totals_and_states(self):
        self.client.force_login(self.admin)
        for view in ("admin_portal:dashboard", "admin:index"):
            with self.subTest(view=view):
                response = self.client.get(reverse(view))
                self.assertContains(response, "Simulated postpaid billing")
                billing = response.context["platform_postpaid"]
                states = dict(billing["states"])
                for label in (
                    "Basic",
                    "Pro trial",
                    "Postpaid usage",
                    "Payment due · grace period",
                    "Overdue · restricted to Basic",
                    "Pro restored after settlement",
                ):
                    self.assertEqual(states[label], 1)
                self.assertEqual(billing["billed"], Decimal("897"))
                self.assertEqual(billing["receipts"], Decimal("299"))
                self.assertEqual(billing["outstanding"], Decimal("598"))
                self.assertEqual(sum(states.values()), 6)

    def test_bill_admin_is_privileged_and_read_only(self):
        self.client.force_login(self.staff)
        self.assertNotContains(
            self.client.get(reverse("admin_portal:dashboard")), "Outstanding"
        )
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(self.url, {"q": "overdue"}), "Overdue")
        detail = reverse("admin:billing_postpaidbill_change", args=[self.overdue.pk])
        self.assertEqual(self.client.get(detail).status_code, 200)
        self.assertEqual(self.client.post(detail, {"amount_paise": 1}).status_code, 403)
        self.overdue.refresh_from_db()
        self.assertEqual(self.overdue.amount_paise, 29900)
        self.assertTrue(
            AuditEvent.objects.filter(
                action="platform_admin.access",
                actor=self.admin,
                metadata__view="admin:billing_postpaidbill_change",
            ).exists()
        )
