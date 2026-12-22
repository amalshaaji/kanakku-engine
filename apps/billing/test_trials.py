from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.db import close_old_connections
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.audit.models import AuditEvent
from apps.billing.catalogue import BASIC, PRO
from apps.billing.models import CheckoutOrder, ProTrial, Subscription
from apps.billing.services import enforce_team_capacity, trial_context, update_trial
from apps.billing.tests import BillingFixtures
from apps.tenants.models import Tenant


class TrialFixtures(BillingFixtures):
    def change(self, action="start", **extra):
        return update_trial(
            tenant=self.tenant,
            actor=self.owner,
            action=action,
            offer_code=PRO.code,
            **extra,
        )

    def post(self, action, **data):
        return self.client.post(
            reverse("billing:trial_action"),
            {
                "tenant": str(self.tenant.pk),
                "offer": PRO.code,
                "action": action,
                **data,
            },
        )

    def expired(self):
        with patch(
            "apps.billing.services.timezone.now",
            return_value=timezone.now() - timedelta(days=15),
        ):
            return self.change()


class TrialTests(TrialFixtures, TestCase):
    def test_explicit_start_idempotent_and_workspace_scoped(self):
        self.client.get(reverse("billing:pro_preview"), {"action": "start"})
        self.assertFalse(ProTrial.objects.exists())
        self.assertRedirects(self.post("start"), reverse("billing:pro_preview"))
        trial = ProTrial.objects.get()
        self.assertEqual(trial.started_by, self.owner)
        self.assertEqual(trial.ends_at - trial.started_at, timedelta(days=14))
        self.assertEqual(trial_context(self.tenant)["current_plan"], PRO)
        other = Tenant.objects.create(name="Other", slug="other-trial")
        self.assertEqual(trial_context(other)["current_plan"], BASIC)
        self.post("start")
        self.assertEqual(ProTrial.objects.get().ends_at, trial.ends_at)
        self.assertEqual(
            AuditEvent.objects.filter(action="billing.trial_started").count(), 1
        )
        self.assertContains(
            self.client.get(reverse("billing:overview")), "Pro trial active"
        )
        self.assertFalse(Subscription.objects.exists())
        self.assertFalse(CheckoutOrder.objects.exists())

    @override_settings(SUBSCRIPTIONS_ENFORCED=True)
    def test_unanswered_trial_expires_at_exact_boundary_without_worker(self):
        trial = self.change()
        with patch(
            "apps.billing.services.timezone.now",
            return_value=trial.ends_at - timedelta(microseconds=1),
        ):
            enforce_team_capacity(self.tenant, "viewer")
            self.assertEqual(trial_context(self.tenant)["current_plan"], PRO)
            with self.assertRaises(ValidationError):
                self.change("confirm", consent=True)
        with patch("apps.billing.services.timezone.now", return_value=trial.ends_at):
            self.assertEqual(trial_context(self.tenant)["current_plan"], BASIC)
            with self.assertRaises(ValidationError):
                enforce_team_capacity(self.tenant, "viewer")
            self.assertEqual(self.change().ends_at, trial.ends_at)
            self.assertEqual(trial_context(self.tenant)["trial_state"], "expired")
        self.assertEqual(ProTrial.objects.get().decision, "")
        self.assertFalse(CheckoutOrder.objects.exists())

    def test_confirmation_requires_checkbox_and_records_terms_once(self):
        self.expired()
        self.post("confirm")
        self.post("confirm", consent="no")
        self.post("confirm", consent="yes", offer="stale")
        self.assertEqual(ProTrial.objects.get().decision, "")
        self.post("confirm", consent="yes", amount_paise="1", period_days="100")
        trial = ProTrial.objects.get()
        self.assertEqual(trial.decision, "confirm")
        self.assertEqual(trial.decided_by, self.owner)
        self.assertEqual((trial.amount_paise, trial.period_days), (29900, 30))
        self.assertGreaterEqual(trial.decided_at, trial.ends_at)
        self.assertEqual(trial_context(self.tenant)["current_plan"], PRO)
        self.post("confirm", consent="yes")
        self.assertEqual(ProTrial.objects.get().decided_at, trial.decided_at)
        self.assertEqual(
            AuditEvent.objects.get(action="billing.trial_consent_simulated").actor,
            self.owner,
        )
        with patch(
            "apps.billing.services.timezone.now",
            return_value=trial.decided_at + timedelta(days=30),
        ):
            self.assertEqual(trial_context(self.tenant)["trial_state"], "awaiting_bill")
            self.assertEqual(trial_context(self.tenant)["current_plan"], PRO)
            self.assertEqual(
                self.change("confirm", consent=True).decided_at, trial.decided_at
            )
        self.assertFalse(Subscription.objects.exists())
        self.assertFalse(CheckoutOrder.objects.exists())

    def test_decline_is_final_and_does_not_restart_trial(self):
        trial = self.expired()
        self.post("decline")
        self.post("decline")
        self.post("confirm", consent="yes")
        self.post("start")
        self.assertEqual(trial_context(self.tenant)["current_plan"], BASIC)
        trial.refresh_from_db()
        self.assertEqual(trial.decision, "decline")
        self.assertEqual(trial.decided_by, self.owner)
        self.assertEqual(
            AuditEvent.objects.filter(action="billing.trial_declined").count(), 1
        )
        self.assertFalse(CheckoutOrder.objects.exists())

    def test_production_cannot_confirm_or_inherit_simulated_access(self):
        self.expired()
        with override_settings(DEPLOYMENT_ENVIRONMENT="production"):
            self.assertNotContains(
                self.client.get(reverse("billing:pro_preview")), 'name="consent"'
            )
            self.post("confirm", consent="yes")
            self.assertEqual(ProTrial.objects.get().decision, "")
        self.change("confirm", consent=True)
        with override_settings(DEPLOYMENT_ENVIRONMENT="production"):
            self.assertEqual(trial_context(self.tenant)["current_plan"], BASIC)

    def test_owner_csrf_and_current_workspace_required(self):
        url = reverse("billing:trial_action")
        self.assertEqual(self.client.get(url).status_code, 405)
        c = Client(enforce_csrf_checks=True)
        c.force_login(self.owner)
        self.assertEqual(c.post(url, {"action": "start"}).status_code, 403)
        self.assertEqual(self.post("start", tenant="other").status_code, 400)
        self.membership.role = "admin"
        self.membership.save()
        self.assertEqual(self.post("start").status_code, 403)
        self.assertFalse(ProTrial.objects.exists())

    def test_existing_subscription_and_audit_failure_prevent_trial(self):
        with patch("apps.billing.services.record_event", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.change()
        self.subscription()
        with self.assertRaises(ValidationError):
            self.change()
        self.assertFalse(ProTrial.objects.exists())


class TrialRaceTests(TrialFixtures, TransactionTestCase):
    def test_simultaneous_start_and_confirmation_only_record_once(self):
        def race(action):
            barrier = Barrier(2)

            def submit(_):
                close_old_connections()
                try:
                    barrier.wait(timeout=10)
                    return self.change(action, consent=True).decided_at
                finally:
                    close_old_connections()

            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(submit, range(2)))
            self.assertEqual(results[0], results[1])

        race("start")
        now = timezone.now()
        ProTrial.objects.update(started_at=now - timedelta(days=14), ends_at=now)
        race("confirm")
        self.assertEqual(ProTrial.objects.count(), 1)
        self.assertEqual(AuditEvent.objects.filter(entity_type="pro_trial").count(), 2)
