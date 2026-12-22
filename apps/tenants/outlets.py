from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from apps.audit.services import record_event
from apps.inventory.models import Warehouse
from apps.sales.services import require_financial_permission
from apps.tenants.models import Outlet, TenantMembership
from apps.tenants.outlet_reports import accessible_outlets
from apps.tenants.views import tenant_permission_required


class StaffChoice(forms.ModelMultipleChoiceField):
    def label_from_instance(self, member):
        return f"{member.user.email} ({member.get_role_display()})"


class OutletForm(forms.ModelForm):
    members = StaffChoice(
        queryset=TenantMembership.objects.none(),
        required=False,
        label="Assigned staff",
        widget=forms.CheckboxSelectMultiple,
    )

    class Meta:
        model = Outlet
        fields = ["name", "warehouse", "members"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "input input-bordered w-full"}),
            "warehouse": forms.Select(attrs={"class": "select select-bordered w-full"}),
        }

    def __init__(self, *args, tenant, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["warehouse"].queryset = Warehouse.objects.filter(
            tenant=tenant, active=True
        )
        self.fields["members"].queryset = (
            TenantMembership.objects.filter(
                tenant=tenant,
                status=TenantMembership.Status.ACTIVE,
                user__is_active=True,
                role__in=[TenantMembership.Role.MANAGER, TenantMembership.Role.STAFF],
            )
            .select_related("user")
            .order_by("user__email")
        )

    def clean_name(self):
        name = self.cleaned_data["name"]
        if (
            Outlet.objects.filter(tenant=self.instance.tenant, name__iexact=name)
            .exclude(pk=self.instance.pk)
            .exists()
        ):
            raise forms.ValidationError("An outlet with this name already exists.")
        return name


@login_required
@tenant_permission_required("outlets.view")
@require_GET
def outlet_list(request):
    can_manage = request.tenant_membership.role == TenantMembership.Role.OWNER
    outlets = accessible_outlets(request)
    return render(
        request,
        "tenants/outlet_list.html",
        {
            "can_manage": can_manage,
            "page_obj": Paginator(outlets, 25).get_page(request.GET.get("page")),
        },
    )


@login_required
@tenant_permission_required("outlets.manage")
@require_http_methods(["GET", "POST"])
def outlet_edit(request, outlet_id=None):
    tenant = request.tenant
    outlets = Outlet.objects.filter(tenant=tenant)
    if request.method == "POST":
        with transaction.atomic():
            require_financial_permission(
                tenant=tenant, actor=request.user, permission="outlets.manage"
            )
            outlet = (
                get_object_or_404(outlets.select_for_update(), pk=outlet_id)
                if outlet_id
                else Outlet(tenant=tenant)
            )
            form = OutletForm(request.POST, instance=outlet, tenant=tenant)
            if form.is_valid():
                outlet = form.save()
                record_event(
                    tenant=tenant,
                    actor=request.user,
                    action="outlet.updated" if outlet_id else "outlet.created",
                    entity_type="outlet",
                    entity_id=outlet.pk,
                    correlation_id=request.request_id,
                    metadata={
                        "warehouse_id": str(outlet.warehouse_id),
                        "membership_ids": sorted(
                            str(member.pk) for member in form.cleaned_data["members"]
                        ),
                    },
                )
                messages.success(request, "Outlet saved.")
                return redirect("tenants:outlets")
    else:
        outlet = (
            get_object_or_404(outlets, pk=outlet_id)
            if outlet_id
            else Outlet(tenant=tenant)
        )
        form = OutletForm(instance=outlet, tenant=tenant)
    return render(
        request, "tenants/outlet_form.html", {"form": form, "editing": bool(outlet_id)}
    )
