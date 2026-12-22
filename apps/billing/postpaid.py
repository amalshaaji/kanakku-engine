"""Issue simulated bills for completed, explicitly authorized Pro periods."""

from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.audit.services import record_event
from apps.billing.catalogue import PRO
from apps.billing.models import PostpaidBill, ProTrial
from apps.billing.services import trial_simulation_enabled


@transaction.atomic
def issue_postpaid_bills(*, limit=50):
    if not trial_simulation_enabled():
        raise ValidationError(
            "Simulated billing requires development or test settings."
        )
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValidationError("Use a batch size from 1 to 100.")

    now = timezone.now()
    duration = timedelta(days=PRO.period_days)
    trials = list(
        ProTrial.objects.select_for_update(of=("self",), skip_locked=True)
        .filter(
            decision=ProTrial.Decision.CONFIRM,
            decided_at__lte=now - duration,
            offer_code=PRO.code,
            period_days=PRO.period_days,
            amount_paise=PRO.amount_paise,
            postpaid_bill__isnull=True,
        )
        .order_by("decided_at", "pk")[:limit]
    )

    issued = 0
    for trial in trials:
        # A competing transaction may have issued the bill since candidate selection.
        bill, created = PostpaidBill.objects.get_or_create(
            trial=trial,
            defaults={
                "period_start": trial.decided_at,
                "period_end": trial.decided_at + duration,
                "issued_at": now,
                "due_at": now,
                "amount_paise": trial.amount_paise,
            },
        )
        if created:
            record_event(
                tenant=trial.tenant,
                actor=None,
                action="billing.postpaid_bill_simulated",
                entity_type="postpaid_bill",
                entity_id=bill.pk,
                metadata={"amount_paise": bill.amount_paise},
            )
            issued += 1
    return issued


@transaction.atomic
def post_grace_reminders(*, limit=50):
    if not trial_simulation_enabled():
        raise ValidationError(
            "Simulated billing requires development or test settings."
        )
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValidationError("Use a batch size from 1 to 100.")

    now = timezone.now()
    # Post one in-app reminder three days into the grace period.
    bills = list(
        PostpaidBill.objects.select_for_update(skip_locked=True)
        .filter(
            paid_at__isnull=True,
            reminder_at__isnull=True,
            due_at__gt=now - timedelta(days=7),
            due_at__lte=now - timedelta(days=3),
        )
        .order_by("due_at", "pk")[:limit]
    )
    for bill in bills:
        bill.reminder_at = now
        bill.save(update_fields=["reminder_at"])
    return len(bills)


@transaction.atomic
def verify_simulated_settlement(*, bill_id, amount_paise):
    if not trial_simulation_enabled():
        raise ValidationError(
            "Simulated billing requires development or test settings."
        )

    bill = PostpaidBill.objects.select_for_update().filter(pk=bill_id).first()
    if bill is None or bill.amount_paise != amount_paise:
        raise ValidationError("Supply a valid simulated bill and its exact amount.")
    if bill.paid_at is not None:
        return False

    if bill.order_requested_at is not None:
        raise ValidationError("Settle this bill through Razorpay verification.")

    bill.paid_at = timezone.now()
    if bill.paid_at < bill.issued_at:
        raise ValidationError("Settlement must occur after the bill is issued.")
    bill.save(update_fields=["paid_at"])
    record_event(
        tenant=bill.trial.tenant,
        actor=None,
        action="billing.postpaid_settlement_simulated",
        entity_type="postpaid_bill",
        entity_id=bill.pk,
        metadata={"amount_paise": bill.amount_paise},
    )
    return True
