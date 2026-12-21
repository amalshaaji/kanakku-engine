from django.test import TestCase
from django.urls import reverse

from apps.customers.models import CustomerQuote, TransportJob
from apps.sales.test_workflow import FinancialFixtures


class TransportTests(FinancialFixtures, TestCase):
    def test_trip_quote_delivery_and_invoice(self):
        self.client.post(
            reverse("customers:transport"),
            {
                "customer": self.customer.pk,
                "pickup": "Warehouse A",
                "destination": "Store B",
                "cargo": "Demo delivery",
                "scheduled_on": self.today,
            },
        )
        job = TransportJob.objects.get()
        url = reverse("customers:transport_detail", args=[job.pk])
        quote = CustomerQuote.objects.create(
            customer=self.customer,
            title="Transport service",
            total=118,
            currency="INR",
            valid_until=self.today,
            created_by=self.owner,
        )
        self.client.post(url, {"action": "quote", "quote": quote.pk})
        departure = {
            "action": "depart",
            "vehicle": "Demo vehicle",
            "driver": "Demo driver",
        }
        self.client.post(url, departure)
        job.refresh_from_db()
        self.assertEqual(job.status, "booked")
        self.client.post(
            reverse("customers:quote_decision", args=[quote.pk]), {"status": "accepted"}
        )
        self.client.post(url, departure)
        self.client.post(url, {"action": "deliver", "delivery_reference": "DEMO-POD"})
        self.client.post(url, {"action": "complete"})
        job.refresh_from_db()
        self.assertEqual(job.status, "delivered")
        quote.converted_invoice = self.issue()
        quote.save(update_fields=["converted_invoice"])
        self.client.post(url, {"action": "complete"})
        job.refresh_from_db()
        self.assertEqual(job.status, "complete")
        self.assertContains(self.client.get(url), "DEMO-POD")
