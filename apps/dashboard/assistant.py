import re
import uuid

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core import signing
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import F
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from apps.audit.services import record_event
from apps.customers.models import Customer, CustomerNote
from apps.inventory.models import StockBalance
from apps.sales.forms import StyledForm
from apps.sales.selectors import financial_summary
from apps.sales.services import require_financial_permission, today_for
from apps.tenants.permissions import membership_has_permission

ACTION_SALT = "dashboard.assistant.followup"


class QuestionForm(StyledForm):
    question = forms.CharField(max_length=200, label="Ask about your business")


class ReminderForm(StyledForm):
    customer = forms.ModelChoiceField(queryset=Customer.objects.none())
    body = forms.CharField(
        label="Follow-up note", max_length=1000, widget=forms.Textarea
    )
    due_on = forms.DateField(
        label="Due date", widget=forms.DateInput(attrs={"type": "date"})
    )

    def __init__(self, *args, tenant, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["customer"].queryset = Customer.objects.filter(
            tenant=tenant, status="active"
        )


def answer_question(request, question):
    words = set(re.findall(r"[a-z]+", question.lower()))
    tenant = request.tenant
    member = request.tenant_membership
    currency = tenant.currency
    if words & {"today", "yesterday", "week", "month", "year"} and words & {
        "sales",
        "revenue",
        "receipts",
        "payments",
        "invoiced",
    }:
        return (
            "Date-filtered totals are available in Financial reports.",
            "reports:financial",
        )
    if words & {
        "overdue",
        "outstanding",
        "receivables",
        "unpaid",
        "sales",
        "revenue",
        "receipts",
        "payments",
        "invoiced",
    }:
        if not membership_has_permission(member, "reports.view"):
            raise PermissionDenied
        summary = financial_summary(tenant)
        if "overdue" in words:
            return (
                f"{summary['overdue_count']} overdue invoices · "
                f"{currency} {summary['overdue']:.2f}",
                "reports:financial",
            )
        if words & {"outstanding", "receivables", "unpaid"}:
            return (
                f"Outstanding invoice balance: {currency} {summary['receivables']:.2f}",
                "reports:financial",
            )
        if words & {"receipts", "payments"}:
            return (
                f"Total net receipts: {currency} {summary['receipts']:.2f}",
                "reports:financial",
            )
        return (
            f"Total adjusted issued invoice value: "
            f"{currency} {summary['invoiced']:.2f}",
            "reports:financial",
        )
    if words & {"stock", "inventory", "products"}:
        if not membership_has_permission(member, "inventory.view"):
            raise PermissionDenied
        stock = StockBalance.objects.filter(
            tenant=tenant, warehouse__active=True, item__active=True
        )
        if "low" in words or "reorder" in words:
            if not request.has_pro_access:
                return "Low-stock reporting requires Pro.", None
            count = stock.filter(
                reorder_point__gt=0, quantity__lte=F("reorder_point")
            ).count()
            return (
                f"{count} warehouse stock positions at or below their reorder point.",
                "inventory:stock",
            )
        count = stock.filter(quantity__gt=0).values("item_id").distinct().count()
        return (
            f"{count} products have positive stock in active warehouses.",
            "inventory:stock",
        )
    if words & {"followups", "followup", "follow"}:
        if not membership_has_permission(member, "customers.view"):
            raise PermissionDenied
        count = CustomerNote.objects.filter(
            customer__tenant=tenant,
            completed_at__isnull=True,
            due_on__lte=today_for(tenant),
        ).count()
        return (
            f"{count} customer follow-ups due today or earlier.",
            "customers:follow_ups",
        )
    return (
        "Try asking about overdue invoices, total sales, outstanding balances, "
        "receipts, stock or due follow-ups.",
        None,
    )


@login_required
@never_cache
@require_http_methods(["GET", "POST"])
def business_assistant(request):
    tenant = request.tenant
    if tenant is None:
        return redirect("tenants:create")
    can_manage = membership_has_permission(
        request.tenant_membership, "customers.manage"
    )
    can_sell = all(
        membership_has_permission(request.tenant_membership, p)
        for p in ("invoices.manage", "invoices.issue", "payments.record")
    )
    action = request.POST.get("action")
    question_form = QuestionForm(request.POST if action == "ask" else None)
    reminder_form = ReminderForm(
        request.POST if action == "review" else None,
        tenant=tenant,
        initial={"due_on": today_for(tenant)},
    )
    answer = source = preview = token = None
    if request.method == "POST":
        if action == "ask" and question_form.is_valid():
            answer, source = answer_question(
                request, question_form.cleaned_data["question"]
            )
        elif action in ("review", "confirm"):
            if not can_manage:
                raise PermissionDenied
            if action == "review" and reminder_form.is_valid():
                data = reminder_form.cleaned_data
                preview = {
                    "customer": str(data["customer"]),
                    "body": data["body"],
                    "due_on": data["due_on"].isoformat(),
                }
                token = signing.dumps(
                    {
                        **preview,
                        "customer_id": str(data["customer"].pk),
                        "tenant": str(tenant.pk),
                        "actor": str(request.user.pk),
                        "id": str(uuid.uuid4()),
                    },
                    salt=ACTION_SALT,
                )
            elif action == "confirm":
                try:
                    data = signing.loads(
                        request.POST.get("token", ""), salt=ACTION_SALT, max_age=900
                    )
                except signing.BadSignature:
                    messages.error(
                        request, "Review the follow-up again before confirming."
                    )
                    return redirect("dashboard:assistant")
                if data["tenant"] != str(tenant.pk) or data["actor"] != str(
                    request.user.pk
                ):
                    raise PermissionDenied
                with transaction.atomic():
                    require_financial_permission(
                        tenant=tenant, actor=request.user, permission="customers.manage"
                    )
                    customer = get_object_or_404(
                        Customer, pk=data["customer_id"], tenant=tenant, status="active"
                    )
                    note, created = CustomerNote.objects.get_or_create(
                        pk=data["id"],
                        customer=customer,
                        defaults={
                            "body": data["body"],
                            "due_on": data["due_on"],
                            "created_by": request.user,
                        },
                    )
                    if created:
                        record_event(
                            tenant=tenant,
                            actor=request.user,
                            action="assistant.follow_up_recorded",
                            entity_type="customer_note",
                            entity_id=note.pk,
                        )
                messages.success(request, "Follow-up saved.")
                return redirect("customers:timeline", customer_id=customer.pk)
    return render(
        request,
        "dashboard/assistant.html",
        {
            "question_form": question_form,
            "reminder_form": reminder_form,
            "can_manage": can_manage,
            "can_sell": can_sell,
            "answer": answer,
            "source": source,
            "preview": preview,
            "token": token,
        },
    )
