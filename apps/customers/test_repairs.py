from django.test import TestCase
from django.urls import reverse

from apps.customers.models import CustomerQuote, RepairJob
from apps.inventory.test_dispatches import DispatchFixtures


class RepairTests(DispatchFixtures, TestCase):
    def test_job_quote_parts_and_final_invoice(self):
        self.client.post(
            reverse("customers:repairs"),
            {
                "customer": self.customer.pk,
                "device": "Example device",
                "fault": "Broken screen",
            },
        )
        job = RepairJob.objects.get()
        url = reverse("customers:repair_detail", args=[job.pk])
        quote = CustomerQuote.objects.create(
            customer=self.customer,
            title="Repair",
            total=59,
            currency="INR",
            valid_until=self.today,
            status="accepted",
            created_by=self.owner,
            converted_invoice=self.invoice,
        )
        self.client.post(url, {"action": "quote", "quote": quote.pk})
        self.client.post(
            url, {"action": "part", "item": self.product.pk, "quantity": 10}
        )
        self.client.post(url, {"action": "start"})
        self.client.post(url, {"action": "ready"})
        self.client.post(url, {"action": "complete"})
        job.refresh_from_db()
        self.assertEqual(job.status, "ready")
        self.dispatch(lines=[{"invoice_line_id": self.goods.pk, "quantity": "10"}])
        self.client.post(url, {"action": "complete"})
        job.refresh_from_db()
        self.assertEqual(job.status, "complete")
        self.assertContains(self.client.get(url), "Completed")
        self.assertEqual(self.stock(), 2)
