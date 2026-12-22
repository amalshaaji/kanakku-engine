"""Workspace offers are independent of historical Razorpay contracts."""

from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal


@dataclass(frozen=True)
class Offer:
    code: str
    name: str
    amount_paise: int
    period_days: int | None
    internal_user_limit: int
    owner_admin_only: bool

    @property
    def price(self):
        return Decimal(self.amount_paise) / 100


BASIC = Offer("basic-free-v1", "Basic", 0, None, 3, True)
PRO = Offer("pro-postpaid-v1", "Pro", 29900, 30, 10, False)
OFFERS = (BASIC, PRO)
TRIAL_DAYS = 14

# Keep former plan rows, selections and provider IDs intact for reconciliation.
# Neither a retired contract nor a new offer is a valid new checkout target.
RESERVED_CODES = frozenset(
    {
        BASIC.code,
        PRO.code,
        "monthly-299-inr-v1-test",
        "pro-499-inr-v1-test",
        "basic-299-inr-v1-live",
        "pro-499-inr-v1-live",
    }
)


def trial_state(trial, now, *, simulation):
    """Time-based access expires even if the scheduled worker is down."""
    if trial is None:
        return "eligible"
    if now < trial.started_at:
        return "unavailable"
    if now < trial.ends_at:
        return "trial"
    if not trial.decision:
        return "expired"
    if trial.decision == "decline":
        return "declined"
    if simulation and trial.decided_at <= now < trial.decided_at + timedelta(
        days=trial.period_days
    ):
        return "confirmed"
    return "ended"


def postpaid_access_state(trial, bill, now, *, simulation):
    state = trial_state(trial, now, simulation=simulation)
    if simulation and state == "ended" and trial.decision == "confirm":
        return bill.access_state(now) if bill else "awaiting_bill"
    return state


def workspace_plan(subscription, state):
    """Legacy contracts retain their own access checks."""
    if subscription is not None:
        return subscription.plan
    return (
        PRO
        if state in {"trial", "confirmed", "awaiting_bill", "grace", "recovered"}
        else BASIC
    )
