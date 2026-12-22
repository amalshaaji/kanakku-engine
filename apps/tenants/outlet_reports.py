from django import forms
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import DecimalField, ExpressionWrapper, F, Q, Sum
from django.shortcuts import get_object_or_404, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from apps.inventory.models import StockBalance, StockMovement
from apps.sales.services import today_for
from apps.tenants.models import Outlet, TenantMembership
from apps.tenants.views import tenant_permission_required


class DispatchPeriod(forms.Form):
    start = forms.DateField(
        label="From", required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
    end = forms.DateField(
        label="Through", required=False, widget=forms.DateInput(attrs={"type": "date"})
    )

    def clean(self):
        values = super().clean()
        start, end = values.get("start"), values.get("end")
        if start and end and start > end:
            raise forms.ValidationError(
                "The start date must be on or before the end date."
            )
        return values


def accessible_outlets(request):
    outlets = Outlet.objects.filter(
        tenant=request.tenant, warehouse__tenant=request.tenant
    ).select_related("warehouse")
    if request.tenant_membership.role != TenantMembership.Role.OWNER:
        outlets = outlets.filter(members=request.tenant_membership)
    return outlets


@login_required
@tenant_permission_required("outlets.view")
@never_cache
@require_GET
def outlet_report(request, outlet_id):
    outlet = get_object_or_404(accessible_outlets(request), pk=outlet_id)
    scope = {"tenant": request.tenant, "warehouse": outlet.warehouse}
    stock = (
        StockBalance.objects.filter(**scope, item__tenant=request.tenant)
        .select_related("item")
        .order_by("item__name", "pk")
    )
    today = today_for(request.tenant)
    period = DispatchPeriod(
        request.GET if "start" in request.GET or "end" in request.GET else None,
        initial={"start": today.replace(day=1), "end": today},
    )
    dispatch = StockMovement.objects.filter(
        **scope,
        item__tenant=request.tenant,
        dispatch_line__dispatch__tenant=request.tenant,
        dispatch_line__dispatch__warehouse=outlet.warehouse,
        kind__in=[StockMovement.Kind.DISPATCH, StockMovement.Kind.DISPATCH_REVERSE],
    )
    if not period.is_bound:
        dates = period.initial
    elif period.is_valid():
        dates = period.cleaned_data
    else:
        dates = {}
        dispatch = dispatch.none()
    if dates.get("start"):
        dispatch = dispatch.filter(
            dispatch_line__dispatch__dispatched_on__gte=dates["start"]
        )
    if dates.get("end"):
        dispatch = dispatch.filter(
            dispatch_line__dispatch__dispatched_on__lte=dates["end"]
        )
    value = ExpressionWrapper(
        -F("quantity") * F("dispatch_line__invoice_line__unit_price"),
        output_field=DecimalField(max_digits=32, decimal_places=8),
    )
    rows = (
        dispatch.values("item_id", "item__name", "unit")
        .annotate(
            shipped=Sum(
                -F("quantity"), filter=Q(kind=StockMovement.Kind.DISPATCH), default=0
            ),
            returned=Sum(
                "quantity",
                filter=Q(kind=StockMovement.Kind.DISPATCH_REVERSE),
                default=0,
            ),
            net_value=Sum(value),
        )
        .order_by("item__name", "item_id", "unit")
    )
    return render(
        request,
        "tenants/outlet_report.html",
        {
            "outlet": outlet,
            "period": period,
            "shared_warehouse": Outlet.objects.filter(**scope)
            .exclude(pk=outlet.pk)
            .exists(),
            "stock_page": Paginator(stock, 25).get_page(request.GET.get("stock_page")),
            "dispatch_page": Paginator(rows, 25).get_page(
                request.GET.get("dispatch_page")
            ),
        },
    )
