from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from apps.audit.services import record_event
from apps.customers.models import Customer, CustomerQuote, TransportJob
from apps.customers.permissions import tenant_permission_required
from apps.customers.repairs import QuoteChoice
from apps.sales.forms import StyledForm
from apps.sales.services import require_financial_permission, today_for

Status = TransportJob.Status


class BookingForm(StyledForm):
    customer = forms.ModelChoiceField(queryset=Customer.objects.none())
    pickup = forms.CharField(
        label="Pickup address", max_length=1000, widget=forms.Textarea
    )
    destination = forms.CharField(
        label="Delivery address", max_length=1000, widget=forms.Textarea
    )
    cargo = forms.CharField(label="Cargo or service description", max_length=200)
    scheduled_on = forms.DateField(
        label="Scheduled pickup", widget=forms.DateInput(attrs={"type": "date"})
    )

    def __init__(self, *args, tenant, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["customer"].queryset = Customer.objects.filter(
            tenant=tenant, status="active"
        )


class TransportQuoteForm(StyledForm):
    quote = QuoteChoice(queryset=CustomerQuote.objects.none())

    def __init__(self, *args, job, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["quote"].queryset = CustomerQuote.objects.filter(
            customer=job.customer,
            transportjob__isnull=True,
            contractorproject__isnull=True,
            repairjob__isnull=True,
            deal__isnull=True,
        ).order_by("-created_at")


class DepartureForm(StyledForm):
    vehicle = forms.CharField(label="Vehicle registration or reference", max_length=80)
    driver = forms.CharField(label="Driver name or reference", max_length=160)


class DeliveryForm(StyledForm):
    delivery_reference = forms.CharField(
        label="Proof of delivery reference", max_length=100
    )


@login_required
@tenant_permission_required("customers.manage")
@require_http_methods(["GET", "POST"])
def transport(request, job_id=None):
    tenant = request.tenant
    jobs = TransportJob.objects.filter(customer__tenant=tenant).select_related(
        "customer", "quote__converted_invoice"
    )
    if job_id is None:
        form = BookingForm(
            request.POST if request.method == "POST" else None,
            tenant=tenant,
            initial={"scheduled_on": today_for(tenant)},
        )
        if request.method == "POST" and form.is_valid():
            with transaction.atomic():
                require_financial_permission(
                    tenant=tenant, actor=request.user, permission="customers.manage"
                )
                job = TransportJob.objects.create(**form.cleaned_data)
                audit(request, job, "transport.booked")
            return redirect("customers:transport_detail", job_id=job.pk)
        return render(
            request,
            "customers/transport_list.html",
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
                TransportJob.objects.select_for_update(),
                pk=job_id,
                customer__tenant=tenant,
            )
            update_job(request, job)
        return redirect("customers:transport_detail", job_id=job.pk)
    return render(
        request,
        "customers/transport_detail.html",
        {
            "job": job,
            "quote_form": TransportQuoteForm(job=job),
            "departure_form": DepartureForm(),
            "delivery_form": DeliveryForm(),
            "invoice": job.quote.converted_invoice if job.quote_id else None,
        },
    )


def audit(request, job, action):
    record_event(
        tenant=request.tenant,
        actor=request.user,
        action=action,
        entity_type="transport_job",
        entity_id=job.pk,
        metadata={"status": job.status},
    )


def update_job(request, job):
    action = request.POST.get("action")
    if job.status == Status.BOOKED and action == "quote" and not job.quote_id:
        form = TransportQuoteForm(request.POST, job=job)
        if form.is_valid():
            job.quote = form.cleaned_data["quote"]
            job.save(update_fields=["quote"])
            audit(request, job, "transport.quote_linked")
            return
        messages.error(request, "Choose an available quotation for this customer.")
        return
    elif job.status == Status.BOOKED and action == "cancel":
        job.status = Status.CANCELLED
    elif job.status == Status.BOOKED and action == "depart":
        form = DepartureForm(request.POST)
        if not (
            job.quote_id
            and job.quote.status == CustomerQuote.Status.ACCEPTED
            and form.is_valid()
        ):
            messages.error(
                request,
                "Accept the quotation and enter vehicle and driver details first.",
            )
            return
        job.vehicle = form.cleaned_data["vehicle"]
        job.driver = form.cleaned_data["driver"]
        job.status = Status.IN_TRANSIT
    elif job.status == Status.IN_TRANSIT and action == "deliver":
        form = DeliveryForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Enter a delivery reference.")
            return
        job.delivery_reference = form.cleaned_data["delivery_reference"]
        job.status = Status.DELIVERED
    elif job.status == Status.DELIVERED and action == "complete":
        invoice = job.quote.converted_invoice if job.quote_id else None
        if not (
            invoice
            and invoice.state == "issued"
            and invoice.kind == "invoice"
            and invoice.tenant_id == request.tenant.pk
            and invoice.customer_id == job.customer_id
        ):
            messages.error(
                request, "Issue the linked customer invoice before completing the trip."
            )
            return
        job.status = Status.COMPLETE
    else:
        messages.error(request, "Select an available action for this trip.")
        return
    job.save(update_fields=["status", "vehicle", "driver", "delivery_reference"])
    audit(request, job, f"transport.{job.status}")
