from decimal import Decimal

from django import forms
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from apps.customers.contractors import ProjectForm, audit
from apps.customers.models import ContractorProject, SolarInstallation
from apps.customers.permissions import tenant_permission_required
from apps.sales.forms import StyledForm
from apps.sales.services import require_financial_permission, today_for


class SurveyForm(ProjectForm):
    surveyed_on = forms.DateField(
        label="Survey date", widget=forms.DateInput(attrs={"type": "date"})
    )
    required_kw = forms.DecimalField(
        label="Required system capacity (kW)",
        max_digits=10,
        decimal_places=3,
        min_value=Decimal("0.001"),
    )
    survey_notes = forms.CharField(max_length=2000, widget=forms.Textarea)


class MilestoneForm(StyledForm):
    reference = forms.CharField(label="Record or document reference", max_length=200)


@login_required
@tenant_permission_required("customers.manage")
@require_http_methods(["GET", "POST"])
def solar(request):
    tenant = request.tenant
    form = SurveyForm(
        request.POST if request.method == "POST" else None,
        tenant=tenant,
        initial={"surveyed_on": today_for(tenant)},
    )
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            require_financial_permission(
                tenant=tenant, actor=request.user, permission="customers.manage"
            )
            values = form.cleaned_data
            project = ContractorProject.objects.create(
                **{key: values[key] for key in ("customer", "name", "site", "scope")}
            )
            SolarInstallation.objects.create(
                project=project,
                **{
                    key: values[key]
                    for key in ("surveyed_on", "required_kw", "survey_notes")
                },
            )
            audit(request, project, "solar.survey_recorded")
        return redirect("customers:contractor_detail", project_id=project.pk)
    projects = ContractorProject.objects.filter(
        customer__tenant=tenant, solar_installation__isnull=False
    ).select_related("customer", "solar_installation")
    return render(
        request,
        "customers/solar_list.html",
        {
            "form": form,
            "page_obj": Paginator(projects, 25).get_page(request.GET.get("page")),
        },
    )
