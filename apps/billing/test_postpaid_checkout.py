import hashlib
import hmac
import json
from datetime import timedelta
from unittest.mock import patch

from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.audit.models import AuditEvent
from apps.billing.models import PostpaidBill
from apps.billing.test_postpaid import PostpaidFixtures
from apps.tenants.models import Tenant


@override_settings(
    RAZORPAY_MODE="test",
    RAZORPAY_STANDARD_ENABLED=True,
    RAZORPAY_WEBHOOKS_ENABLED=True,
    RAZORPAY_KEY_ID="rzp_test_fixture",
    RAZORPAY_KEY_SECRET="checkout-fixture",
    RAZORPAY_WEBHOOK_SECRETS=["webhook-fixture"],
)
class PostpaidCheckoutTests(PostpaidFixtures, TestCase):
    def setUp(self):
        super().setUp()
        now = timezone.now()
        start = now - timedelta(days=38)
        with patch(
            "apps.billing.services.timezone.now",
            return_value=start - timedelta(days=14),
        ):
            self.change()
        with patch("apps.billing.services.timezone.now", return_value=start):
            trial = self.change("confirm", consent=True)
        due = start + timedelta(days=30)
        self.bill = PostpaidBill.objects.create(
            trial=trial,
            period_start=start,
            period_end=due,
            issued_at=due,
            due_at=due,
            amount_paise=29900,
        )
        self.order_url = reverse("billing:postpaid_create", args=[self.bill.pk])
        self.verify_url = reverse("billing:postpaid_verify", args=[self.bill.pk])
        self.webhook_url = reverse("billing:postpaid_webhook")
        self.payment = {
            "id": "pay_Fixture",
            "order_id": "order_Fixture",
            "amount": 29900,
            "currency": "INR",
            "amount_refunded": 0,
            "status": "captured",
            "captured": True,
        }

    def signature(self, secret, body):
        return hmac.new(secret, body, hashlib.sha256).hexdigest()

    def post_verify(self, signature=None):
        signature = signature or self.signature(
            b"checkout-fixture", b"order_Fixture|pay_Fixture"
        )
        return self.client.post(
            self.verify_url,
            {
                "razorpay_order_id": "order_Fixture",
                "razorpay_payment_id": "pay_Fixture",
                "razorpay_signature": signature,
            },
            content_type="application/json",
        )

    def post_webhook(self, signed=True):
        body = json.dumps(
            {
                "event": "payment.captured",
                "payload": {"payment": {"entity": self.payment}},
            }
        ).encode()
        return self.client.post(
            self.webhook_url,
            body,
            content_type="application/json",
            HTTP_X_RAZORPAY_SIGNATURE=(
                self.signature(b"webhook-fixture", body) if signed else "0" * 64
            ),
        )

    @override_settings(PLAN_ACCESS_ENFORCED=True)
    @patch("apps.billing.postpaid_checkout.standard.client")
    def test_checkout_and_webhook_restore_access_once(self, sdk):
        sdk.return_value.order.create.return_value = {
            "id": "order_Fixture",
            "receipt": self.bill.id.hex,
            "amount": 29900,
            "currency": "INR",
        }
        sdk.return_value.payment.fetch.return_value = self.payment
        self.assertContains(
            self.client.get(reverse("billing:overview")), "Pay ₹299 in Test Mode"
        )
        self.assertContains(
            self.client.get(reverse("billing:postpaid_pay", args=[self.bill.pk])),
            "csrfmiddlewaretoken",
        )
        report = reverse("reports:operations")
        self.assertEqual(self.client.get(report).status_code, 403)
        self.assertEqual(
            self.client.post(self.order_url).json()["order_id"], "order_Fixture"
        )
        self.assertEqual(
            self.client.post(self.order_url).json()["order_id"], "order_Fixture"
        )
        sdk.return_value.order.create.assert_called_once()
        self.assertEqual(self.post_verify("0" * 64).status_code, 400)
        self.assertEqual(self.post_webhook(signed=False).status_code, 400)
        self.assertTrue(self.post_verify().json()["paid"])
        self.bill.refresh_from_db()
        paid_at = self.bill.paid_at
        self.assertIsNotNone(paid_at)
        self.assertEqual(self.client.get(report).status_code, 200)
        self.assertEqual(self.post_webhook().status_code, 200)
        self.assertEqual(self.post_webhook().status_code, 200)
        self.bill.refresh_from_db()
        self.assertEqual(self.bill.paid_at, paid_at)
        self.assertEqual(
            AuditEvent.objects.filter(
                action="billing.postpaid_test_payment_verified"
            ).count(),
            1,
        )
        sdk.return_value.payment.fetch.assert_called_once()

    @patch("apps.billing.postpaid_checkout.standard.client")
    def test_failed_capture_foreign_bill_and_csrf(self, sdk):
        self.bill.razorpay_order_id = "order_Fixture"
        self.bill.save(update_fields=["razorpay_order_id"])
        sdk.return_value.payment.fetch.return_value = {
            **self.payment,
            "status": "failed",
            "captured": False,
        }
        self.assertFalse(self.post_verify().json()["paid"])
        sdk.return_value.payment.fetch.return_value = {**self.payment, "amount": 100}
        self.assertEqual(self.post_verify().status_code, 400)
        self.bill.refresh_from_db()
        self.assertIsNone(self.bill.paid_at)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.owner)
        self.assertEqual(client.post(self.order_url).status_code, 403)
        self.membership.tenant = Tenant.objects.create(name="Other", slug="other")
        self.membership.save(update_fields=["tenant"])
        self.assertEqual(self.client.post(self.order_url).status_code, 404)

    @patch("apps.billing.postpaid_checkout.standard.client")
    def test_webhook_can_finish_abandoned_checkout(self, sdk):
        self.bill.razorpay_order_id = "order_Fixture"
        self.bill.save(update_fields=["razorpay_order_id"])
        sdk.return_value.payment.fetch.return_value = self.payment
        self.assertEqual(self.post_webhook().status_code, 200)
        self.assertTrue(self.post_verify().json()["paid"])
        sdk.return_value.payment.fetch.assert_called_once()
        self.bill.refresh_from_db()
        self.assertEqual(self.bill.razorpay_payment_id, "pay_Fixture")

    @patch("apps.billing.postpaid_checkout.standard.client")
    def test_uncertain_creation_cannot_create_a_second_order(self, sdk):
        sdk.return_value.order.create.side_effect = RuntimeError("timeout")
        self.assertEqual(self.client.post(self.order_url).status_code, 502)
        self.assertEqual(self.client.post(self.order_url).status_code, 409)
        sdk.return_value.order.create.assert_called_once()

    @override_settings(RAZORPAY_MODE="live")
    def test_live_checkout_is_disabled(self):
        self.assertEqual(self.client.post(self.order_url).status_code, 503)
        self.assertEqual(self.post_webhook().status_code, 503)
