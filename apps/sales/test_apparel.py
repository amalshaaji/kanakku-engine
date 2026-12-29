import json
import uuid

from django.test import TestCase
from django.urls import reverse

from apps.catalog.models import CatalogItem
from apps.inventory.dispatches import dispatch_goods, reverse_dispatch
from apps.inventory.models import StockBalance, Warehouse
from apps.sales.models import ExchangeSettlement, Invoice
from apps.sales.test_workflow import FinancialFixtures


class ApparelWorkflowTests(FinancialFixtures, TestCase):
    def test_variant_counter_sale_and_exchange(self):
        parent = CatalogItem.objects.create(
            tenant=self.tenant, created_by=self.owner, name="Shirt", kind="product"
        )
        warehouse = Warehouse.objects.create(
            tenant=self.tenant, created_by=self.owner, name="Shop", code="MAIN"
        )
        variants = []
        for size, price in (("M", "299"), ("L", "349")):
            sku = f"SHIRT-BLUE-{size}"
            response = self.client.post(
                reverse("catalog:variant_create", args=[parent.pk]),
                {
                    "name": "Blue shirt",
                    "sku": sku,
                    "size": size,
                    "colour": "Blue",
                    "unit": "pcs",
                    "price": price,
                    "hsn_sac": "6109",
                    "tax_treatment": "exempt",
                    "opening_quantity": "3",
                },
            )
            self.assertEqual(response.status_code, 302)
            variant = CatalogItem.objects.get(tenant=self.tenant, sku=sku)
            variants.append(variant)
            self.assertContains(
                self.client.get(reverse("catalog:barcode_label", args=[variant.pk])),
                sku,
            )
        medium, large = variants
        apparel = self.client.get(reverse("catalog:apparel"), {"q": medium.sku})
        self.assertContains(apparel, medium.sku)
        self.assertNotContains(apparel, large.sku)
        self.assertContains(apparel, "MAIN · 3 pcs")
        counter = reverse("sales:quick_sale")
        self.assertContains(self.client.get(counter), medium.sku)
        keys = {
            field: str(uuid.uuid4())
            for field in ("draft_key", "issue_key", "payment_key", "dispatch_key")
        }
        response = self.client.post(
            counter,
            {
                "customer": self.customer.pk,
                "buyer_state": "27",
                "place_of_supply": "27",
                "delivery_address": self.customer.billing_address,
                "warehouse": warehouse.pk,
                "payment_method": "cash",
                "supported_supply": "on",
                "cart": json.dumps([{"item_id": str(medium.pk), "quantity": "1"}]),
                **keys,
            },
        )
        original = Invoice.objects.get(tenant=self.tenant, state="issued")
        self.assertRedirects(response, reverse("sales:detail", args=[original.pk]))
        dispatch = original.dispatches.get()
        self.assertEqual(original.payments.get().amount, 299)
        self.assertEqual(StockBalance.objects.get(item=medium).quantity, 2)
        self.assertEqual(StockBalance.objects.get(item=large).quantity, 3)

        reverse_dispatch(
            tenant=self.tenant,
            actor=self.owner,
            dispatch_id=dispatch.pk,
            goods_returned=True,
            reason="Customer exchanged size",
            key=uuid.uuid4(),
        )
        replacement = self.issue(
            self.draft(lines=[self.line(item_id=large.pk, unit_price="349")])
        )
        dispatch_goods(
            tenant=self.tenant,
            actor=self.owner,
            invoice_id=replacement.pk,
            warehouse_id=warehouse.pk,
            dispatched_on=self.today,
            goods_dispatched=True,
            reference="APPAREL-EXCHANGE",
            key=uuid.uuid4(),
            lines=[{"invoice_line_id": replacement.lines.get().pk, "quantity": "1"}],
        )
        exchange = reverse("sales:exchange_review", args=[original.pk])
        selection = {"dispatch": dispatch.pk, "replacement": replacement.pk}
        estimate = self.client.get(exchange, selection).context["estimate"]
        self.assertEqual((estimate["direction"], estimate["amount"]), ("collect", 50))
        self.assertRedirects(
            self.client.post(
                exchange,
                {
                    **selection,
                    "expected_difference": "50.00",
                    "method": "cash",
                    "reference": "APPAREL-RECEIPT",
                    "confirmed": "on",
                },
            ),
            exchange,
        )
        settlement = ExchangeSettlement.objects.get(dispatch=dispatch)
        self.assertEqual(settlement.replacement, replacement)
        self.assertEqual(settlement.difference, 50)
        self.assertEqual(StockBalance.objects.get(item=medium).quantity, 3)
        self.assertEqual(StockBalance.objects.get(item=large).quantity, 2)

        from decimal import Decimal

        from apps.sales.shifts import summarize_shift

        summary = summarize_shift(
            tenant=self.tenant,
            cashier=self.owner,
            data={
                "day": self.today,
                "start": None,
                "end": None,
                "opening_cash": Decimal("0"),
                "counted_cash": Decimal("349"),
            },
        )
        self.assertEqual(summary["exchange_cash"], Decimal("50"))
        self.assertEqual(summary["expected"], Decimal("349"))
        self.assertEqual(summary["difference"], 0)
        settlement.method = ""
        settlement.save(update_fields=["method"])
        self.assertEqual(
            summarize_shift(
                tenant=self.tenant,
                cashier=self.owner,
                data={
                    "day": self.today,
                    "start": None,
                    "end": None,
                    "opening_cash": Decimal("0"),
                    "counted_cash": None,
                },
            )["expected"],
            Decimal("299"),
        )
