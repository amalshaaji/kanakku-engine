"""Workspace feature access is additive to membership permissions."""

from functools import wraps

from django.conf import settings
from django.core.exceptions import PermissionDenied

from apps.billing.catalogue import PRO
from apps.billing.models import Subscription
from apps.billing.services import access_is_current, trial_context


def has_pro_access(tenant):
    if tenant is None:
        return False
    if not (settings.PLAN_ACCESS_ENFORCED or settings.SUBSCRIPTIONS_ENFORCED):
        return True
    contract = Subscription.objects.filter(tenant=tenant).select_related("plan").first()
    if contract is not None:
        return access_is_current(contract) and contract.plan.code in {
            "pro-499-inr-v1-test",
            "pro-499-inr-v1-live",
        }
    return trial_context(tenant)["current_plan"] == PRO


def require_pro(tenant):
    if not has_pro_access(tenant):
        raise PermissionDenied("This feature requires Pro.")


def pro_required(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not request.has_pro_access:
            raise PermissionDenied("This feature requires Pro.")
        return view(request, *args, **kwargs)

    return wrapped
