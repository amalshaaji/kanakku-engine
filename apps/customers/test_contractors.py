from django.test import TestCase
from django.urls import reverse

from apps.customers.models import ContractorProject, CustomerQuote
from apps.inventory.test_dispatches import DispatchFixtures


class ContractorTests(DispatchFixtures, TestCase):
    def test_estimate_progress_materials_and_invoice(self):
        response = self.client.post(
            reverse("customers:contractors"),
            {
                "customer": self.customer.pk,
                "name": "Demo renovation",
                "site": "Sample site",
                "scope": "Supply materials and labour",
            },
        )
        self.assertEqual(response.status_code, 302)
        project = ContractorProject.objects.get()
        url = reverse("customers:contractor_detail", args=[project.pk])
        quote = CustomerQuote.objects.create(
            customer=self.customer,
            title="Renovation estimate",
            total=self.invoice.total,
            currency="INR",
            valid_until=self.today,
            created_by=self.owner,
            status="accepted",
            converted_invoice=self.invoice,
        )
        self.client.post(url, {"action": "estimate", "quote": quote.pk})
        self.client.post(
            url, {"action": "material", "item": self.product.pk, "quantity": 10}
        )
        self.client.post(url, {"action": "start"})
        for percent in (40, 100):
            self.client.post(
                url,
                {"action": "progress", "percentage": percent, "note": "Demo progress"},
            )
        self.client.post(url, {"action": "complete"})
        project.refresh_from_db()
        self.assertEqual(project.status, "ready")
        self.assertEqual(project.updates.count(), 2)
        self.dispatch(lines=[{"invoice_line_id": self.goods.pk, "quantity": "10"}])
        self.client.post(url, {"action": "complete"})
        project.refresh_from_db()
        self.assertEqual(project.status, "complete")
        self.assertContains(self.client.get(url), "Completed")
        self.assertEqual(self.stock(), 2)
