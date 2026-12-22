"""Razorpay Test Mode checkout for individual postpaid bills."""

import hashlib
import hmac
import json
import re

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from apps.audit.services import record_event
from apps.billing import standard
from apps.billing.models import PostpaidBill
from apps.billing.provider import valid_signature
from apps.billing.services import require_billing_access, trial_simulation_enabled

ORDER_ID = re.compile(r"order_[A-Za-z0-9]{1,74}")
PAYMENT_ID = re.compile(r"pay_[A-Za-z0-9]{1,76}")


def configured():
    return trial_simulation_enabled() and standard.configured()


def owner_bill(request, bill_id, *, lock=False):
    require_billing_access(request.tenant, request.user, owner_only=True, lock=lock)
    bills = PostpaidBill.objects.select_related("trial")
    if lock:
        bills = bills.select_for_update(of=("self",))
    return get_object_or_404(bills, pk=bill_id, trial__tenant=request.tenant)


@require_GET
@login_required
def checkout_page(request, bill_id):
    bill = owner_bill(request, bill_id)
    if not configured() or bill.paid_at:
        return standard.error("Checkout is unavailable for this bill.", 409)
    return render(
        request,
        "billing/standard.html",
        {
            "postpaid": bill,
            "test_mode": True,
            "create_url": reverse("billing:postpaid_create", args=[bill.pk]),
            "verify_url": reverse("billing:postpaid_verify", args=[bill.pk]),
            "checkout_config": {
                "key": settings.RAZORPAY_KEY_ID,
                "name": "KanakkuPro",
                "storage_key": f"postpaid:{bill.pk}",
                "paid_message": "Test payment captured. Pro access restored.",
            },
        },
    )


@require_POST
@login_required
def create_order(request, bill_id):
    if not configured():
        return standard.error("Test checkout is disabled.", 503)
    with transaction.atomic():
        bill = owner_bill(request, bill_id, lock=True)
        if bill.paid_at:
            return standard.error("This bill is already settled.", 409)
        if bill.razorpay_order_id:
            return order_response(bill)
        if bill.order_requested_at:
            return standard.error("Order creation needs operator review.", 409)
        bill.order_requested_at = timezone.now()
        bill.save(update_fields=["order_requested_at"])
    try:
        remote = standard.provider_call(
            standard.client().order.create,
            data={
                "amount": bill.amount_paise,
                "currency": "INR",
                "receipt": bill.id.hex,
                "partial_payment": False,
            },
        )
        order_id = remote.get("id")
        if (
            not isinstance(order_id, str)
            or not ORDER_ID.fullmatch(order_id)
            or remote.get("receipt") != bill.id.hex
            or type(remote.get("amount")) is not int
            or remote["amount"] != bill.amount_paise
            or remote.get("currency") != "INR"
        ):
            raise ValueError
        bill.razorpay_order_id = order_id
        bill.save(update_fields=["razorpay_order_id"])
    except (RuntimeError, standard.ProviderAuthError, ValueError, AttributeError):
        return standard.error("Order creation needs operator review.", 502)
    return order_response(bill)


def order_response(bill):
    return JsonResponse(
        {
            "order_id": bill.razorpay_order_id,
            "amount": bill.amount_paise,
            "currency": "INR",
        }
    )


@transaction.atomic
def settle(bill_id, order_id, payment_id, *, actor=None):
    bill = (
        PostpaidBill.objects.select_related("trial")
        .select_for_update(of=("self",))
        .get(pk=bill_id, razorpay_order_id=order_id)
    )
    if bill.paid_at:
        if bill.razorpay_payment_id != payment_id:
            raise ValueError
        return True
    payment = standard.provider_call(standard.client().payment.fetch, payment_id)
    if (
        payment.get("id") != payment_id
        or payment.get("order_id") != order_id
        or type(payment.get("amount")) is not int
        or payment["amount"] != bill.amount_paise
        or payment.get("currency") != "INR"
        or payment.get("amount_refunded") != 0
    ):
        raise ValueError
    if payment.get("status") != "captured" or payment.get("captured") is not True:
        return False
    bill.paid_at = timezone.now()
    bill.razorpay_payment_id = payment_id
    bill.save(update_fields=["paid_at", "razorpay_payment_id"])
    record_event(
        tenant=bill.trial.tenant,
        actor=actor,
        action="billing.postpaid_test_payment_verified",
        entity_type="postpaid_bill",
        entity_id=bill.pk,
        metadata={"amount_paise": bill.amount_paise, "mode": "test"},
    )
    return True


@require_POST
@login_required
def verify_payment(request, bill_id):
    if not configured():
        return standard.error("Test checkout is disabled.", 503)
    bill = owner_bill(request, bill_id)
    try:
        data = standard.payload(request)
        order_id = data["razorpay_order_id"]
        payment_id = data["razorpay_payment_id"]
        signature = data["razorpay_signature"]
        if (
            not bill.razorpay_order_id
            or order_id != bill.razorpay_order_id
            or not isinstance(payment_id, str)
            or not PAYMENT_ID.fullmatch(payment_id)
            or not isinstance(signature, str)
            or not re.fullmatch(r"[a-f0-9]{64}", signature)
        ):
            raise ValueError
        expected = hmac.new(
            settings.RAZORPAY_KEY_SECRET.encode(),
            f"{bill.razorpay_order_id}|{payment_id}".encode(),
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(expected, signature):
            raise ValueError
        with transaction.atomic():
            owner_bill(request, bill_id, lock=True)
            paid = settle(bill.pk, order_id, payment_id, actor=request.user)
        return JsonResponse({"success": True, "paid": paid})
    except (KeyError, TypeError, ValueError, PostpaidBill.DoesNotExist):
        return standard.error("Payment details do not match this bill.")
    except (RuntimeError, standard.ProviderAuthError, AttributeError):
        return standard.error("Verification is unavailable. Retry verification.", 503)


@csrf_exempt
@require_POST
def webhook(request):
    if not configured():
        return standard.error("Test checkout is disabled.", 503)
    body = request.body
    if len(body) > 65536 or not valid_signature(
        body, request.headers.get("X-Razorpay-Signature", "")
    ):
        return standard.error("Invalid notification.", 400)
    try:
        event = json.loads(body)
        if event["event"] != "payment.captured":
            return JsonResponse({"accepted": True})
        payment = event["payload"]["payment"]["entity"]
        order_id, payment_id = payment["order_id"], payment["id"]
        if not ORDER_ID.fullmatch(order_id) or not PAYMENT_ID.fullmatch(payment_id):
            raise ValueError
        bill_id = PostpaidBill.objects.values_list("pk", flat=True).get(
            razorpay_order_id=order_id
        )
        if not settle(bill_id, order_id, payment_id):
            return standard.error("Capture is pending verification.", 503)
    except PostpaidBill.DoesNotExist:
        return JsonResponse({"accepted": True})
    except (KeyError, TypeError, ValueError):
        return standard.error("Invalid payment notification.", 400)
    except (RuntimeError, standard.ProviderAuthError, AttributeError):
        return standard.error("Verification is temporarily unavailable.", 503)
    return JsonResponse({"accepted": True})
