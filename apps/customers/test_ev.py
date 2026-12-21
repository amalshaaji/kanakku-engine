from django.test import TestCase
from django.urls import reverse

from apps.customers.models import CustomerQuote, EVService
from apps.inventory.test_dispatches import DispatchFixtures


class EVServiceTests(DispatchFixtures, TestCase):
    def test_vehicle_inspection_parts_and_handover(self):
        response = self.client.post(
            reverse("customers:ev_services"),
            {
                "customer": self.customer.pk,
                "device": "Demo EV",
                "registration": "DEMO-EV",
                "odometer_km": 1200,
                "fault": "Recorded service request",
                "serial_number": "DEMO-VIN",
            },
        )
        self.assertEqual(response.status_code, 302)
        service = EVService.objects.get()
        job = service.job
        url = reverse("customers:repair_detail", args=[job.pk])
        quote = CustomerQuote.objects.create(
            customer=self.customer,
            title="EV service quotation",
            total=self.invoice.total,
            currency="INR",
            valid_until=self.today,
            created_by=self.owner,
            status="accepted",
            converted_invoice=self.invoice,
        )
        self.client.post(url, {"action": "quote", "quote": quote.pk})
        self.client.post(
            url, {"action": "part", "item": self.product.pk, "quantity": 10}
        )
        self.client.post(url, {"action": "start"})
        self.client.post(url, {"action": "ready"})
        job.refresh_from_db()
        self.assertEqual(job.status, "repairing")
        self.client.post(
            url,
            {
                "action": "inspection",
                "battery_observation": "Synthetic inspection record",
                "charger_observation": "Synthetic charger record",
            },
        )
        self.client.post(url, {"action": "ready"})
        self.client.post(url, {"action": "complete"})
        job.refresh_from_db()
        self.assertEqual(job.status, "ready")
        self.client.post(
            url, {"action": "handover", "handover_reference": "EV-DEMO-HANDOVER"}
        )
        self.dispatch(lines=[{"invoice_line_id": self.goods.pk, "quantity": "10"}])
        self.client.post(url, {"action": "complete"})
        job.refresh_from_db()
        self.assertEqual(job.status, "complete")
        self.assertContains(self.client.get(url), "EV-DEMO-HANDOVER")
        self.assertEqual(self.stock(), 2)
