from collections import defaultdict

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from apps.audit.services import record_event
from apps.catalog.models import CatalogItem
from apps.customers.models import Customer, CustomerQuote, RepairJob, RepairPart
from apps.customers.permissions import tenant_permission_required
from apps.inventory.dispatches import invoice_dispatch_lines
from apps.sales.forms import StyledForm
from apps.sales.services import require_financial_permission

Status = RepairJob.Status


class IntakeForm(StyledForm):
    customer = forms.ModelChoiceField(queryset=Customer.objects.none())
    device = forms.CharField(max_length=200)
    serial_number = forms.CharField(max_length=100, required=False)
    fault = forms.CharField(max_length=2000, widget=forms.Textarea)

    def __init__(self, *args, tenant, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["customer"].queryset = Customer.objects.filter(
            tenant=tenant, status="active"
        )


class QuoteChoice(forms.ModelChoiceField):
    def label_from_instance(self, quote):
        return f"{quote.title} ({quote.get_status_display()})"


class QuoteLinkForm(StyledForm):
    quote = QuoteChoice(queryset=CustomerQuote.objects.none())

    def __init__(self, *args, job, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["quote"].queryset = CustomerQuote.objects.filter(
            customer=job.customer,
            repairjob__isnull=True,
            transportjob__isnull=True,
            contractorproject__isnull=True,
        ).order_by("-created_at")


class PartForm(StyledForm):
    item = forms.ModelChoiceField(queryset=CatalogItem.objects.none())
    quantity = forms.DecimalField(max_digits=14, decimal_places=4, min_value=0)

    def __init__(self, *args, tenant, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["item"].queryset = CatalogItem.objects.filter(
            tenant=tenant, kind="product", active=True
        )


@login_required
@tenant_permission_required("customers.manage")
@require_http_methods(["GET", "POST"])
def repairs(request, job_id=None):
    tenant = request.tenant
    jobs = RepairJob.objects.filter(customer__tenant=tenant).select_related(
        "customer", "quote__converted_invoice"
    )
    if job_id is None:
        jobs = jobs.filter(ev_service__isnull=True)
        form = IntakeForm(
            request.POST if request.method == "POST" else None, tenant=tenant
        )
        if request.method == "POST" and form.is_valid():
            with transaction.atomic():
                require_financial_permission(
                    tenant=tenant, actor=request.user, permission="customers.manage"
                )
                job = RepairJob.objects.create(**form.cleaned_data)
                audit(request, job, "repair.created")
            return redirect("customers:repair_detail", job_id=job.pk)
        return render(
            request,
            "customers/repair_list.html",
            {
                "form": form,
                "page_obj": Paginator(jobs, 25).get_page(request.GET.get("page")),
            },
        )
    job = get_object_or_404(jobs, pk=job_id)
    if request.method == "POST":
        with transaction.atomic():
            require_financial_permission(
                tenant=tenant, actor=request.user, permission="customers.manage"
            )
            job = get_object_or_404(
                RepairJob.objects.select_for_update(),
                pk=job_id,
                customer__tenant=tenant,
            )
            update_job(request, job)
        return redirect("customers:repair_detail", job_id=job.pk)
    from apps.customers.ev import EVHandoverForm, InspectionForm

    ev = getattr(job, "ev_service", None)
    invoice = job.quote.converted_invoice if job.quote_id else None
    return render(
        request,
        "customers/repair_detail.html",
        {
            "job": job,
            "ev": ev,
            "inspection_form": InspectionForm(),
            "handover_form": EVHandoverForm(),
            "invoice": invoice,
            "parts": job.parts.select_related("item"),
            "quote_form": QuoteLinkForm(job=job),
            "part_form": PartForm(tenant=tenant),
            "dispatch_lines": invoice_dispatch_lines(invoice)
            if invoice and invoice.state == "issued"
            else [],
        },
    )


def audit(request, job, action):
    record_event(
        tenant=request.tenant,
        actor=request.user,
        action=action,
        entity_type="repair_job",
        entity_id=job.pk,
        metadata={"status": job.status},
    )


def update_job(request, job):
    action = request.POST.get("action")
    if job.status == Status.COMPLETE:
        messages.error(request, "This repair is completed.")
        return
    ev = getattr(job, "ev_service", None)
    if (
        ev
        and action == "inspection"
        and job.status in (Status.INTAKE, Status.REPAIRING)
    ):
        from apps.customers.ev import InspectionForm

        form = InspectionForm(request.POST)
        if form.is_valid():
            ev.battery_observation = form.cleaned_data["battery_observation"]
            ev.charger_observation = form.cleaned_data["charger_observation"]
            ev.inspected_at = timezone.now()
            ev.save(
                update_fields=[
                    "battery_observation",
                    "charger_observation",
                    "inspected_at",
                ]
            )
            audit(request, job, "ev.inspected")
            return
    if ev and action == "ready" and not ev.inspected_at:
        messages.error(request, "Record the battery and charger inspections first.")
        return
    if (
        ev
        and action == "handover"
        and job.status == Status.READY
        and not ev.handed_over_at
    ):
        from apps.customers.ev import EVHandoverForm

        form = EVHandoverForm(request.POST)
        if form.is_valid():
            ev.handover_reference = form.cleaned_data["handover_reference"]
            ev.handed_over_at = timezone.now()
            ev.save(update_fields=["handover_reference", "handed_over_at"])
            audit(request, job, "ev.handed_over")
            return
    if ev and action == "complete" and not ev.handed_over_at:
        messages.error(
            request, "Record the vehicle handover before completing service."
        )
        return
    if action == "quote" and not job.quote_id and job.status == Status.INTAKE:
        form = QuoteLinkForm(request.POST, job=job)
        if form.is_valid():
            job.quote = form.cleaned_data["quote"]
            job.save(update_fields=["quote"])
            audit(request, job, "repair.quote_linked")
            return
    elif action == "part" and job.status in (Status.INTAKE, Status.REPAIRING):
        form = PartForm(request.POST, tenant=request.tenant)
        if form.is_valid():
            item = form.cleaned_data["item"]
            quantity = form.cleaned_data["quantity"]
            if quantity:
                RepairPart.objects.update_or_create(
                    job=job, item=item, defaults={"quantity": quantity}
                )
            else:
                job.parts.filter(item=item).delete()
            audit(request, job, "repair.parts_updated")
            return
    elif action == "start" and job.status == Status.INTAKE and job.quote_id:
        if job.quote.status == CustomerQuote.Status.ACCEPTED:
            job.status = Status.REPAIRING
            job.save(update_fields=["status"])
            audit(request, job, "repair.started")
            return
    elif action == "ready" and job.status == Status.REPAIRING:
        job.status = Status.READY
        job.save(update_fields=["status"])
        audit(request, job, "repair.ready")
        return
    elif action == "complete" and job.status == Status.READY:
        invoice = job.quote.converted_invoice if job.quote_id else None
        if (
            invoice
            and invoice.state == "issued"
            and invoice.customer_id == job.customer_id
            and invoice.tenant_id == request.tenant.pk
        ):
            expected = {part.item_id: part.quantity for part in job.parts.all()}
            actual = defaultdict(int)
            rows = invoice_dispatch_lines(invoice)
            for row in rows:
                actual[row.item_id] += row.dispatched_quantity
            if expected == dict(actual) and all(
                row.dispatched_quantity == row.quantity for row in rows
            ):
                job.status = Status.COMPLETE
                job.save(update_fields=["status"])
                audit(request, job, "repair.completed")
                return
        messages.error(
            request,
            "Issue the linked invoice and dispatch all recorded parts "
            "before completing the repair.",
        )
        return
    messages.error(request, "Check the selected quote, parts or repair status.")
