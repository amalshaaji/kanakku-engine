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
from apps.customers.models import (
    ContractorMaterial,
    ContractorProgress,
    ContractorProject,
    Customer,
    CustomerQuote,
)
from apps.customers.permissions import tenant_permission_required
from apps.customers.repairs import PartForm, QuoteChoice
from apps.inventory.dispatches import invoice_dispatch_lines
from apps.sales.forms import StyledForm
from apps.sales.services import require_financial_permission

Status = ContractorProject.Status


class ProjectForm(StyledForm):
    customer = forms.ModelChoiceField(queryset=Customer.objects.none())
    name = forms.CharField(label="Project name", max_length=200)
    site = forms.CharField(label="Work site", max_length=1000, widget=forms.Textarea)
    scope = forms.CharField(
        label="Scope of work", max_length=2000, widget=forms.Textarea
    )

    def __init__(self, *args, tenant, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["customer"].queryset = Customer.objects.filter(
            tenant=tenant, status="active"
        )


class EstimateForm(StyledForm):
    quote = QuoteChoice(queryset=CustomerQuote.objects.none(), label="Project estimate")

    def __init__(self, *args, project, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["quote"].queryset = CustomerQuote.objects.filter(
            customer=project.customer,
            contractorproject__isnull=True,
            repairjob__isnull=True,
            transportjob__isnull=True,
            deal__isnull=True,
        ).order_by("-created_at")


class ProgressForm(StyledForm):
    percentage = forms.IntegerField(
        label="Work completed (%)", min_value=0, max_value=100
    )
    note = forms.CharField(
        label="Progress note", max_length=1000, widget=forms.Textarea
    )


@login_required
@tenant_permission_required("customers.manage")
@require_http_methods(["GET", "POST"])
def contractors(request, project_id=None):
    tenant = request.tenant
    projects = ContractorProject.objects.filter(customer__tenant=tenant).select_related(
        "customer", "quote__converted_invoice"
    )
    if project_id is None:
        projects = projects.filter(solar_installation__isnull=True)
        form = ProjectForm(
            request.POST if request.method == "POST" else None, tenant=tenant
        )
        if request.method == "POST" and form.is_valid():
            with transaction.atomic():
                require_financial_permission(
                    tenant=tenant, actor=request.user, permission="customers.manage"
                )
                project = ContractorProject.objects.create(**form.cleaned_data)
                audit(request, project, "contractor.created")
            return redirect("customers:contractor_detail", project_id=project.pk)
        return render(
            request,
            "customers/contractor_list.html",
            {
                "form": form,
                "page_obj": Paginator(projects, 25).get_page(request.GET.get("page")),
            },
        )
    project = get_object_or_404(projects, pk=project_id)
    if request.method == "POST":
        with transaction.atomic():
            require_financial_permission(
                tenant=tenant, actor=request.user, permission="customers.manage"
            )
            project = get_object_or_404(
                ContractorProject.objects.select_for_update(),
                pk=project_id,
                customer__tenant=tenant,
            )
            update_project(request, project)
        return redirect("customers:contractor_detail", project_id=project.pk)
    from apps.customers.solar import MilestoneForm

    solar = getattr(project, "solar_installation", None)
    invoice = project.quote.converted_invoice if project.quote_id else None
    return render(
        request,
        "customers/contractor_detail.html",
        {
            "project": project,
            "solar": solar,
            "milestone_form": MilestoneForm(),
            "invoice": invoice,
            "estimate_form": EstimateForm(project=project),
            "material_form": PartForm(tenant=tenant),
            "materials": project.materials.select_related("item"),
            "progress_form": ProgressForm(initial={"percentage": project.progress}),
            "updates": Paginator(
                project.updates.select_related("recorded_by"), 20
            ).get_page(request.GET.get("page")),
            "dispatch_lines": invoice_dispatch_lines(invoice)
            if invoice and invoice.state == "issued"
            else [],
        },
    )


def audit(request, project, action):
    record_event(
        tenant=request.tenant,
        actor=request.user,
        action=action,
        entity_type="contractor_project",
        entity_id=project.pk,
        metadata={"status": project.status, "progress": project.progress},
    )


def update_project(request, project):
    action = request.POST.get("action")
    solar = getattr(project, "solar_installation", None)
    if solar and action in ("commission", "handover"):
        from apps.customers.solar import MilestoneForm

        form = MilestoneForm(request.POST)
        if project.status == Status.READY and form.is_valid():
            reference = form.cleaned_data["reference"]
            if action == "commission" and not solar.commissioned_at:
                solar.commissioned_at = timezone.now()
                solar.commissioning_reference = reference
                solar.save(update_fields=["commissioned_at", "commissioning_reference"])
                audit(request, project, "solar.commissioned")
                return
            if (
                action == "handover"
                and solar.commissioned_at
                and not solar.handed_over_at
            ):
                solar.handed_over_at = timezone.now()
                solar.handover_reference = reference
                solar.save(update_fields=["handed_over_at", "handover_reference"])
                audit(request, project, "solar.handed_over")
                return
        messages.error(request, "Complete installation and commissioning in order.")
        return
    if solar and solar.commissioned_at and action in ("material", "progress"):
        messages.error(
            request, "Commissioning has been recorded. Installation records are locked."
        )
        return
    if solar and action == "complete" and not solar.handed_over_at:
        messages.error(
            request,
            "Record commissioning and handover before completing the installation.",
        )
        return
    if (
        action == "estimate"
        and project.status == Status.ESTIMATING
        and not project.quote_id
    ):
        form = EstimateForm(request.POST, project=project)
        if form.is_valid():
            project.quote = form.cleaned_data["quote"]
            project.save(update_fields=["quote"])
            audit(request, project, "contractor.estimate_linked")
            return
    elif action == "material" and project.status in (
        Status.ESTIMATING,
        Status.ACTIVE,
        Status.READY,
    ):
        form = PartForm(request.POST, tenant=request.tenant)
        if form.is_valid():
            item, quantity = form.cleaned_data["item"], form.cleaned_data["quantity"]
            if quantity:
                ContractorMaterial.objects.update_or_create(
                    project=project, item=item, defaults={"quantity": quantity}
                )
            else:
                project.materials.filter(item=item).delete()
            audit(request, project, "contractor.material_updated")
            return
    elif (
        action == "start"
        and project.status == Status.ESTIMATING
        and project.quote_id
        and project.quote.status == CustomerQuote.Status.ACCEPTED
    ):
        project.status = Status.ACTIVE
        project.save(update_fields=["status"])
        audit(request, project, "contractor.started")
        return
    elif action == "progress" and project.status in (Status.ACTIVE, Status.READY):
        form = ProgressForm(request.POST)
        if form.is_valid():
            project.progress = form.cleaned_data["percentage"]
            project.status = Status.READY if project.progress == 100 else Status.ACTIVE
            project.save(update_fields=["progress", "status"])
            ContractorProgress.objects.create(
                project=project, recorded_by=request.user, **form.cleaned_data
            )
            audit(request, project, "contractor.progress_updated")
            return
    elif action == "complete" and project.status == Status.READY:
        invoice = project.quote.converted_invoice if project.quote_id else None
        if (
            invoice
            and invoice.state == "issued"
            and invoice.kind == "invoice"
            and invoice.tenant_id == request.tenant.pk
            and invoice.customer_id == project.customer_id
        ):
            expected = dict(project.materials.values_list("item_id", "quantity"))
            actual = defaultdict(int)
            rows = invoice_dispatch_lines(invoice)
            for row in rows:
                actual[row.item_id] += row.dispatched_quantity
            if expected == dict(actual) and all(
                row.dispatched_quantity == row.quantity for row in rows
            ):
                project.status = Status.COMPLETE
                project.save(update_fields=["status"])
                audit(request, project, "contractor.completed")
                return
        messages.error(
            request,
            "Issue the linked invoice and dispatch all recorded materials "
            "before completing the project.",
        )
        return
    messages.error(request, "Check the estimate, materials or project status.")
