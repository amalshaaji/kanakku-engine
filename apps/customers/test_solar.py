from django.test import TestCase
from django.urls import reverse

from apps.customers.models import CustomerQuote, SolarInstallation
from apps.inventory.test_dispatches import DispatchFixtures


class SolarTests(DispatchFixtures, TestCase):
    def test_survey_installation_handover_and_material_dispatch(self):
        response = self.client.post(
            reverse("customers:solar"),
            {
                "customer": self.customer.pk,
                "name": "Demo solar system",
                "site": "Demo site",
                "scope": "Install solar equipment",
                "surveyed_on": self.today,
                "required_kw": "3.5",
                "survey_notes": "Survey recorded by installer",
            },
        )
        self.assertEqual(response.status_code, 302)
        solar = SolarInstallation.objects.get()
        project = solar.project
        url = reverse("customers:contractor_detail", args=[project.pk])
        quote = CustomerQuote.objects.create(
            customer=self.customer,
            title="Solar quotation",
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
        self.client.post(url, {"action": "handover", "reference": "EARLY"})
        solar.refresh_from_db()
        self.assertIsNone(solar.handed_over_at)
        self.client.post(
            url,
            {"action": "progress", "percentage": 100, "note": "Installation complete"},
        )
        self.client.post(url, {"action": "commission", "reference": "COMMISSION-DEMO"})
        self.client.post(url, {"action": "handover", "reference": "HANDOVER-DEMO"})
        self.client.post(url, {"action": "complete"})
        project.refresh_from_db()
        self.assertEqual(project.status, "ready")
        self.dispatch(lines=[{"invoice_line_id": self.goods.pk, "quantity": "10"}])
        self.client.post(url, {"action": "complete"})
        project.refresh_from_db()
        self.assertEqual(project.status, "complete")
        self.assertContains(self.client.get(url), "HANDOVER-DEMO")
        self.assertEqual(self.stock(), 2)
