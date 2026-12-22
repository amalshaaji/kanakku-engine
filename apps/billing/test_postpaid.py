from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest.mock import patch

from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connections
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.audit.models import AuditEvent
from apps.billing.models import PostpaidBill
from apps.billing.postpaid import (
    issue_postpaid_bills,
    post_grace_reminders,
    verify_simulated_settlement,
)
from apps.billing.test_trials import TrialFixtures


class PostpaidFixtures(TrialFixtures):
    def consent(self):
        trial = self.expired()
        with patch("apps.billing.services.timezone.now", return_value=trial.ends_at):
            return self.change("confirm", consent=True)


class PostpaidTests(PostpaidFixtures, TestCase):
    def test_bill_at_day_45_and_retries_preserve_original_bill(self):
        trial = self.consent()
        end = trial.started_at + timedelta(days=44)
        with patch("apps.billing.postpaid.timezone") as clock:
            clock.now.return_value = end - timedelta(microseconds=1)
            self.assertEqual(issue_postpaid_bills(), 0)
            clock.now.return_value = end
            self.assertEqual(issue_postpaid_bills(), 1)
            clock.now.return_value += timedelta(days=90)
            self.assertEqual(issue_postpaid_bills(), 0)

        bill = PostpaidBill.objects.get(trial=trial)
        self.assertEqual(bill.period_start, trial.decided_at)
        self.assertEqual(bill.period_end, end)
        self.assertEqual(bill.issued_at, end)
        self.assertEqual(bill.due_at, end)
        self.assertEqual(bill.amount_paise, 29900)
        self.assertContains(
            self.client.get(reverse("billing:overview")), "Simulated Pro bill"
        )

    def test_basic_and_unconfirmed_trial_never_bill(self):
        self.assertEqual(issue_postpaid_bills(), 0)
        trial = self.expired()
        with patch("apps.billing.postpaid.timezone") as clock:
            clock.now.return_value = trial.ends_at + timedelta(days=60)
            self.assertEqual(issue_postpaid_bills(), 0)
            self.change("decline")
            self.assertEqual(issue_postpaid_bills(), 0)

    def test_late_issuance_keeps_usage_dates_and_bills_on_issuance(self):
        self.expired()
        trial = self.change("confirm", consent=True)
        end = trial.decided_at + timedelta(days=30)
        issued = end + timedelta(days=2)
        with patch("apps.billing.postpaid.timezone") as clock:
            clock.now.return_value = issued
            self.assertEqual(issue_postpaid_bills(), 1)
        bill = PostpaidBill.objects.get()
        self.assertEqual(bill.period_end, end)
        self.assertEqual(bill.due_at, issued)

    @override_settings(PLAN_ACCESS_ENFORCED=True)
    def test_grace_reminder_downgrade_and_verified_recovery(self):
        trial = self.consent()
        due = trial.decided_at + timedelta(days=30)
        grace_end = due + timedelta(days=7)
        pro_report = reverse("reports:operations")
        standard_report = reverse("reports:financial")
        admin = get_user_model().objects.create_superuser("postpaid-admin@example.test")
        EmailAddress.objects.create(user=admin, email=admin.email, verified=True)
        platform_client = Client()
        platform_client.force_login(admin)
        platform_page = reverse("admin:index")
        with (
            patch("apps.billing.postpaid.timezone") as worker_clock,
            patch("apps.billing.services.timezone") as access_clock,
            patch("apps.dashboard.platform.timezone") as platform_clock,
        ):
            worker_clock.now.return_value = due
            self.assertEqual(issue_postpaid_bills(), 1)
            bill = PostpaidBill.objects.get(trial=trial)
            worker_clock.now.return_value = due + timedelta(days=3)
            access_clock.now.return_value = worker_clock.now.return_value
            self.assertEqual(post_grace_reminders(), 1)
            self.assertEqual(post_grace_reminders(), 0)
            self.assertContains(
                self.client.get(reverse("billing:overview")), "Payment reminder."
            )

            access_clock.now.return_value = grace_end - timedelta(microseconds=1)
            self.assertEqual(self.client.get(pro_report).status_code, 200)
            access_clock.now.return_value = grace_end
            self.assertEqual(self.client.get(pro_report).status_code, 403)
            self.assertEqual(self.client.get(standard_report).status_code, 200)
            platform_clock.now.return_value = grace_end
            totals = platform_client.get(platform_page).context["platform_postpaid"]
            self.assertEqual(totals["outstanding"], 299)
            self.assertEqual(dict(totals["states"])["Overdue · restricted to Basic"], 1)
            worker_clock.now.return_value = grace_end
            with self.assertRaises(ValidationError):
                verify_simulated_settlement(bill_id=bill.pk, amount_paise=100)
            self.assertTrue(
                verify_simulated_settlement(bill_id=bill.pk, amount_paise=29900)
            )
            self.assertEqual(self.client.get(pro_report).status_code, 200)
            totals = platform_client.get(platform_page).context["platform_postpaid"]
            self.assertEqual(totals["receipts"], 299)
            self.assertEqual(totals["outstanding"], 0)
            self.assertEqual(dict(totals["states"])["Pro restored after settlement"], 1)
            worker_clock.now.return_value += timedelta(days=1)
            self.assertFalse(
                verify_simulated_settlement(bill_id=bill.pk, amount_paise=29900)
            )
            access_clock.now.return_value = grace_end + timedelta(days=30)
            self.assertEqual(self.client.get(pro_report).status_code, 403)

        bill.refresh_from_db()
        self.assertEqual(bill.paid_at, grace_end)
        self.assertEqual(
            AuditEvent.objects.filter(
                action="billing.postpaid_settlement_simulated"
            ).count(),
            1,
        )

    @override_settings(DEPLOYMENT_ENVIRONMENT="production")
    def test_command_rejects_production(self):
        with self.assertRaises(CommandError):
            call_command("issue_postpaid_bills")


class PostpaidRaceTests(PostpaidFixtures, TransactionTestCase):
    def test_concurrent_jobs_issue_one_bill_and_one_audit_event(self):
        trial = self.consent()
        barrier = Barrier(2)

        def issue():
            try:
                barrier.wait(timeout=10)
                return issue_postpaid_bills()
            finally:
                connections.close_all()

        now = timezone.now() + timedelta(days=31)
        with patch("apps.billing.postpaid.timezone") as clock:
            clock.now.return_value = now
            with ThreadPoolExecutor(2) as executor:
                self.assertEqual(
                    sorted(executor.map(lambda _: issue(), range(2))), [0, 1]
                )

        self.assertEqual(PostpaidBill.objects.filter(trial=trial).count(), 1)
        self.assertEqual(
            AuditEvent.objects.filter(action="billing.postpaid_bill_simulated").count(),
            1,
        )
