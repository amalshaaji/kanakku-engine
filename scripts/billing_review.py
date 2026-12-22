"""Serve synthetic billing journeys on localhost with provider calls replaced."""

import os
from datetime import timedelta
from unittest.mock import patch

from scripts.pilot_review import guard_database


def seed_billing_review(password):
    from allauth.account.models import EmailAddress
    from apps.billing.catalogue import PRO, TRIAL_DAYS
    from apps.billing.models import BillingPlan, PostpaidBill, ProTrial, Subscription
    from apps.tenants.models import Tenant, TenantMembership
    from django.contrib.auth import get_user_model
    from django.db import transaction
    from django.utils import timezone

    if len(password) < 16:
        raise ValueError("Configure the ephemeral review password.")
    with transaction.atomic():
        platform_admin = get_user_model().objects.create_superuser(
            "billing-platform-admin@pilot.example.test", password=password
        )
        EmailAddress.objects.create(
            user=platform_admin, email=platform_admin.email, verified=True, primary=True
        )
        plan = BillingPlan.objects.create(
            code="billing-lifecycle-review",
            name="Lifecycle review",
            amount_paise=29900,
            billing_cycles=12,
            razorpay_plan_id="plan_LifecycleReview",
            published=True,
        )
        for viewport in ("desktop", "mobile"):
            for state in (
                "active",
                "uncertain",
                "eligible",
                "expired",
                "decline",
                "grace",
                "overdue",
                "recovered",
            ):
                label = f"billing-{state}-{viewport}"
                owner = get_user_model().objects.create_user(
                    f"{label}@pilot.example.test", password=password
                )
                EmailAddress.objects.create(
                    user=owner, email=owner.email, verified=True, primary=True
                )
                tenant = Tenant.objects.create(name=label, slug=label)
                TenantMembership.objects.create(tenant=tenant, user=owner, role="owner")
                now = timezone.now().replace(microsecond=0)
                if state == "eligible":
                    continue
                if state in {"expired", "decline"}:
                    ProTrial.objects.create(
                        tenant=tenant,
                        started_by=owner,
                        started_at=now - timedelta(days=TRIAL_DAYS),
                        ends_at=now,
                        offer_code=PRO.code,
                        amount_paise=PRO.amount_paise,
                        period_days=PRO.period_days,
                    )
                    continue
                if state in {"grace", "overdue", "recovered"}:
                    due = now - timedelta(days=4 if state == "grace" else 8)
                    start = due - timedelta(days=PRO.period_days)
                    trial = ProTrial.objects.create(
                        tenant=tenant,
                        started_by=owner,
                        started_at=start - timedelta(days=TRIAL_DAYS),
                        ends_at=start,
                        decision=ProTrial.Decision.CONFIRM,
                        decided_at=start,
                        decided_by=owner,
                        offer_code=PRO.code,
                        amount_paise=PRO.amount_paise,
                        period_days=PRO.period_days,
                    )
                    PostpaidBill.objects.create(
                        trial=trial,
                        period_start=start,
                        period_end=due,
                        issued_at=due,
                        due_at=due,
                        amount_paise=PRO.amount_paise,
                        paid_at=now if state == "recovered" else None,
                        reminder_at=due + timedelta(days=3)
                        if state == "grace"
                        else None,
                    )
                    continue
                Subscription.objects.create(
                    tenant=tenant,
                    plan=plan,
                    status="active",
                    paid_cycles=1,
                    provider_id=f"sub_Review{state}{viewport}",
                    current_start=now - timedelta(days=1),
                    current_end=now + timedelta(days=29),
                    last_synced_at=now,
                    cancellation_requested_at=now if state == "uncertain" else None,
                    cancellation_effective_at=(
                        now + timedelta(days=29) if state == "uncertain" else None
                    ),
                )


def synthetic_api(method, path, data=None):
    from apps.billing.models import Subscription
    from apps.billing.provider import BillingUnavailable

    parts = path.split("/")
    if (
        len(parts) not in {2, 3}
        or parts[0] != "subscriptions"
        or not parts[1].startswith("sub_Review")
        or (
            method == "POST"
            and (
                parts[-1] != "cancel"
                or data
                != {
                    "cancel_at_cycle_end": True,
                }
            )
        )
        or method not in {"GET", "POST"}
    ):
        raise BillingUnavailable
    sub = Subscription.objects.select_related("plan").get(provider_id=parts[1])
    return {
        "id": sub.provider_id,
        "entity": "subscription",
        "plan_id": sub.plan.razorpay_plan_id,
        "quantity": 1,
        "total_count": sub.plan.billing_cycles,
        "status": "active",
        "paid_count": 1,
        "current_start": int(sub.current_start.timestamp()),
        "current_end": int(sub.current_end.timestamp()),
        "notes": {"app_subscription": str(sub.pk)},
    }


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.review")
    if os.environ["DJANGO_SETTINGS_MODULE"] != "config.settings.review":
        raise ValueError("Billing review requires isolated review settings.")
    import django

    django.setup()
    from django.conf import settings
    from django.core.management import call_command
    from django.test import override_settings

    guard_database(settings.DATABASES["default"])
    seed_billing_review(os.environ.get("PILOT_REVIEW_PASSWORD", ""))
    with (
        override_settings(
            PLAN_ACCESS_ENFORCED=os.environ.get("REVIEW_PLAN_LIMITS") == "1",
            RAZORPAY_ENABLED=True,
            RAZORPAY_STANDARD_ENABLED=False,
            RAZORPAY_MODE="test",
            RAZORPAY_KEY_ID="rzp_test_review",
            RAZORPAY_KEY_SECRET="synthetic-review-secret",
            RAZORPAY_WEBHOOK_SECRETS=["synthetic-review-webhook"],
        ),
        patch("apps.billing.services.api", synthetic_api),
    ):
        call_command("runserver", "127.0.0.1:8765", use_reloader=False)


if __name__ == "__main__":
    main()
