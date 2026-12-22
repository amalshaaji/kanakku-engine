from collections import Counter
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.utils import timezone

from apps.billing.catalogue import postpaid_access_state
from apps.billing.models import BillingMaintenance, PostpaidBill, ProTrial, Subscription
from apps.tenants.models import Tenant

POSTPAID_LABELS = {
    "basic": "Basic",
    "trial": "Pro trial",
    "confirmed": "Postpaid usage",
    "awaiting_bill": "Awaiting bill",
    "grace": "Payment due · grace period",
    "overdue": "Overdue · restricted to Basic",
    "recovered": "Pro restored after settlement",
}


def with_platform_overview(admin_index):
    def index(request, extra_context=None):
        if not (
            request.user.is_superuser
            and getattr(request, "privileged_admin_access", False)
        ):
            return admin_index(request, extra_context)

        return admin_index(request, {**(extra_context or {}), **platform_overview()})

    return index


def postpaid_overview(workspace_total, legacy_total, now):
    counts = Counter()
    trials = (
        ProTrial.objects.filter(tenant__subscription__isnull=True)
        .select_related("postpaid_bill")
        .iterator(chunk_size=500)
    )
    for trial in trials:
        state = postpaid_access_state(
            trial, getattr(trial, "postpaid_bill", None), now, simulation=True
        )
        if state in POSTPAID_LABELS:
            counts[state] += 1

    counts["basic"] = max(0, workspace_total - legacy_total - sum(counts.values()))
    amounts = PostpaidBill.objects.filter(issued_at__lte=now).aggregate(
        billed=Sum("amount_paise", default=0),
        receipts=Sum("amount_paise", filter=Q(paid_at__lte=now), default=0),
    )
    return {
        "states": [(label, counts[state]) for state, label in POSTPAID_LABELS.items()],
        "billed": Decimal(amounts["billed"]) / 100,
        "receipts": Decimal(amounts["receipts"]) / 100,
        "outstanding": Decimal(amounts["billed"] - amounts["receipts"]) / 100,
    }


def platform_overview():
    now = timezone.now()
    workspaces = Tenant.objects.aggregate(
        total=Count("pk"),
        active=Count("pk", filter=Q(status=Tenant.Status.ACTIVE)),
        suspended=Count("pk", filter=Q(status=Tenant.Status.SUSPENDED)),
    )
    subscriptions = list(
        Subscription.objects.values("plan__mode", "status")
        .annotate(count=Count("pk"))
        .order_by("plan__mode", "status")
    )
    return {
        "platform_workspaces": workspaces,
        "platform_subscriptions": subscriptions,
        "platform_postpaid": postpaid_overview(
            workspaces["total"], sum(row["count"] for row in subscriptions), now
        ),
        "platform_maintenance": list(BillingMaintenance.objects.order_by("mode")),
    }
