import uuid
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.billing.catalogue import BASIC, OFFERS, PRO, RESERVED_CODES
from apps.billing.models import BillingPlan, CheckoutOrder, PlanSelection, Subscription
from apps.billing.services import enforce_team_capacity
from apps.billing.tests import CONFIG, BillingFixtures


@override_settings(**CONFIG, RAZORPAY_STANDARD_ENABLED=True)
class WorkspaceCatalogueTests(BillingFixtures, TestCase):
    def test_free_default_and_pro_preview_have_no_billing_side_effects(self):
        with patch("apps.billing.services.api") as api:
            overview = self.client.get(reverse("billing:overview"))
            self.assertEqual(overview.context["current_plan"], BASIC)
            self.assertEqual(overview.context["plans"], OFFERS)
            self.assertEqual((BASIC.amount_paise, BASIC.period_days), (0, None))
            self.assertEqual((PRO.amount_paise, PRO.period_days), (29900, 30))
            response = self.client.get(reverse("billing:pro_preview"), {"paid": "1"})
            self.assertContains(response, "Start 14-day free trial")
            self.assertNotContains(response, reverse("billing:checkout"))
            self.assertNotContains(response, reverse("billing:standard"))
            self.assertEqual(
                self.client.post(reverse("billing:pro_preview")).status_code, 405
            )
            api.assert_not_called()
        for model in (Subscription, PlanSelection, CheckoutOrder):
            self.assertFalse(model.objects.exists())

    def test_reserved_codes_cannot_be_selected_even_if_published(self):
        for code in RESERVED_CODES:
            with self.subTest(code=code):
                BillingPlan.objects.update_or_create(
                    code=code,
                    defaults=dict(
                        name="Superseded",
                        amount_paise=49900,
                        billing_cycles=12,
                        published=True,
                        razorpay_plan_id="plan_" + uuid.uuid4().hex,
                        mode="test",
                    ),
                )
                response = self.client.post(reverse("billing:select"), {"plan": code})
                self.assertEqual(response.status_code, 404)
        self.assertFalse(PlanSelection.objects.exists())

    def test_retired_selection_cannot_start_either_checkout(self):
        plan, _ = BillingPlan.objects.update_or_create(
            code="pro-499-inr-v1-test",
            defaults=dict(
                name="Pro",
                amount_paise=49900,
                billing_cycles=12,
                published=True,
                razorpay_plan_id="plan_Retired",
                visible=True,
            ),
        )
        selection = PlanSelection.objects.create(
            tenant=self.tenant, selected_by=self.owner, plan=plan
        )
        with (
            patch("apps.billing.standard.client") as sdk,
            patch("apps.billing.services.api") as api,
        ):
            self.assertRedirects(
                self.client.get(reverse("billing:review")), reverse("billing:choose")
            )
            self.assertEqual(
                self.client.post(
                    reverse("billing:checkout"), {"plan": plan.code}
                ).status_code,
                404,
            )
            self.assertEqual(
                self.client.get(reverse("billing:standard")).status_code, 400
            )
            self.assertEqual(
                self.client.post(
                    reverse("create-order"),
                    {"attempt_id": str(uuid.uuid4())},
                    content_type="application/json",
                ).status_code,
                400,
            )
            sdk.assert_not_called()
            api.assert_not_called()
        selection.refresh_from_db()
        self.assertEqual(selection.plan_id, plan.pk)
        self.assertFalse(CheckoutOrder.objects.exists())
        self.assertFalse(Subscription.objects.exists())

    def test_historical_subscription_keeps_original_terms(self):
        BillingPlan.objects.filter(code="pro-499-inr-v1-test").delete()
        self.plan.code = "pro-499-inr-v1-test"
        self.plan.save(update_fields=["code"])
        sub = self.subscription()
        response = self.client.get(reverse("billing:overview"))
        self.assertContains(response, "₹499.00 per month")
        self.assertEqual(response.context["current_plan"], self.plan)
        self.assertRedirects(
            self.client.get(reverse("billing:pro_preview")), reverse("billing:overview")
        )
        sub.refresh_from_db()
        self.assertEqual(sub.plan.amount_paise, 49900)
        self.assertEqual(sub.plan.billing_cycles, 12)
        self.assertEqual(sub.provider_id, "sub_Synthetic")

    @override_settings(SUBSCRIPTIONS_ENFORCED=True)
    def test_free_basic_uses_existing_team_rules_without_paid_subscription(self):
        enforce_team_capacity(self.tenant, "admin")
        with self.assertRaises(ValidationError):
            enforce_team_capacity(self.tenant, "staff")
