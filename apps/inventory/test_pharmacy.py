import uuid
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.inventory.models import BatchMovement, StockBalance
from apps.inventory.services import receive_goods
from apps.inventory.test_dispatches import DispatchFixtures
from apps.purchasing.models import Supplier
from apps.purchasing.orders import save_order, transition_order


class PharmacyTests(DispatchFixtures, TestCase):
    def test_medicine_dispatch_requires_unexpired_dated_batches(self):
        self.client.post(reverse("inventory:mark_medicine", args=[self.product.pk]))
        self.product.refresh_from_db()
        self.assertTrue(self.product.pharmacy_medicine)
        with self.assertRaisesMessage(ValidationError, "insufficient unexpired"):
            self.dispatch()
        self.assertEqual(self.stock(), 12)
        supplier = Supplier.objects.create(
            tenant=self.tenant, name="Demo supplier", created_by=self.owner
        )
        order = save_order(
            tenant=self.tenant,
            actor=self.owner,
            key=uuid.uuid4(),
            data={
                "supplier_id": supplier.pk,
                "order_date": self.today,
                "delivery_address": "Warehouse",
            },
            lines=[{"item_id": self.product.pk, "quantity": "12", "unit_price": "3"}],
        )
        order = transition_order(
            tenant=self.tenant,
            actor=self.owner,
            key=uuid.uuid4(),
            action="issue",
            order_id=order.pk,
            revision=order.revision,
        )
        for code, days in (("EXPIRED", -1), ("LATER", 60), ("VALID", 10)):
            receive_goods(
                tenant=self.tenant,
                actor=self.owner,
                order_id=order.pk,
                warehouse_id=self.wh.pk,
                received_on=self.today,
                reference=code,
                key=uuid.uuid4(),
                lines=[
                    {
                        "order_line_id": order.lines.get().pk,
                        "quantity": "4",
                        "batch_code": code,
                        "expires_on": self.today + timedelta(days=days),
                    }
                ],
            )
        response = self.client.get(reverse("inventory:pharmacy"), {"expiry": "expired"})
        self.assertContains(response, "EXPIRED")
        self.assertNotContains(response, "VALID")
        obj = self.dispatch()
        self.assertEqual(
            BatchMovement.objects.get(
                movement__dispatch_line__dispatch=obj
            ).receipt_line.batch_code,
            "VALID",
        )
        self.reverse(obj, quantities={str(obj.lines.get().pk): "1"})
        self.assertEqual(
            BatchMovement.objects.get(
                movement__dispatch_line__dispatch=obj,
                movement__kind="dispatch_reverse",
            ).receipt_line.batch_code,
            "VALID",
        )
        self.dispatch(
            reference="SECOND",
            lines=[{"invoice_line_id": self.goods.pk, "quantity": "5"}],
        )
        with self.assertRaisesMessage(ValidationError, "insufficient unexpired"):
            self.dispatch(
                reference="BLOCKED",
                lines=[{"invoice_line_id": self.goods.pk, "quantity": "1"}],
            )
        self.assertEqual(StockBalance.objects.get(item=self.product).quantity, 16)
