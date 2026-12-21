from django import forms
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from apps.customers.models import EVService, RepairJob
from apps.customers.permissions import tenant_permission_required
from apps.customers.repairs import IntakeForm, audit
from apps.sales.forms import StyledForm
from apps.sales.services import require_financial_permission


class EVIntakeForm(IntakeForm):
    device = forms.CharField(label="Vehicle make and model", max_length=200)
    serial_number = forms.CharField(
        label="VIN or chassis reference", max_length=100, required=False
    )
    registration = forms.CharField(
        label="Registration or fleet reference", max_length=80
    )
    odometer_km = forms.IntegerField(
        label="Odometer (km)", min_value=0, max_value=2147483647
    )
    battery_reference = forms.CharField(max_length=100, required=False)


class InspectionForm(StyledForm):
    battery_observation = forms.CharField(
        label="Recorded battery inspection", max_length=1000, widget=forms.Textarea
    )
    charger_observation = forms.CharField(
        label="Recorded charger inspection", max_length=1000, widget=forms.Textarea
    )


class EVHandoverForm(StyledForm):
    handover_reference = forms.CharField(
        label="Handover record reference", max_length=200
    )


@login_required
@tenant_permission_required("customers.manage")
@require_http_methods(["GET", "POST"])
def ev_services(request):
    tenant = request.tenant
    form = EVIntakeForm(
        request.POST if request.method == "POST" else None, tenant=tenant
    )
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            require_financial_permission(
                tenant=tenant, actor=request.user, permission="customers.manage"
            )
            values = form.cleaned_data
            job = RepairJob.objects.create(
                **{
                    key: values[key]
                    for key in ("customer", "device", "serial_number", "fault")
                }
            )
            EVService.objects.create(
                job=job,
                **{
                    key: values[key]
                    for key in ("registration", "odometer_km", "battery_reference")
                },
            )
            audit(request, job, "ev.intake")
        return redirect("customers:repair_detail", job_id=job.pk)
    jobs = RepairJob.objects.filter(
        customer__tenant=tenant, ev_service__isnull=False
    ).select_related("customer", "ev_service")
    return render(
        request,
        "customers/ev_list.html",
        {
            "form": form,
            "page_obj": Paginator(jobs, 25).get_page(request.GET.get("page")),
        },
    )
