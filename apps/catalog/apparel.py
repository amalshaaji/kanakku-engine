from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Prefetch, Q
from django.shortcuts import render
from django.views.decorators.http import require_GET

from apps.catalog.models import CatalogItem
from apps.catalog.permissions import tenant_permission_required
from apps.inventory.models import StockBalance
from apps.tenants.permissions import membership_has_permission


@login_required
@tenant_permission_required("catalog.view")
@require_GET
def apparel(request):
    tenant = request.tenant
    search = request.GET.get("q", "").strip()[:100]
    balances = (
        StockBalance.objects.filter(
            tenant=tenant, warehouse__tenant=tenant, warehouse__active=True
        )
        .select_related("warehouse")
        .order_by("warehouse__code")
    )
    variants = CatalogItem.objects.filter(
        tenant=tenant,
        active=True,
        kind=CatalogItem.Kind.PRODUCT,
        variant_of__tenant=tenant,
    ).prefetch_related(
        Prefetch("stockbalance_set", queryset=balances, to_attr="warehouse_stock")
    )
    if search:
        variants = variants.filter(
            Q(name__icontains=search)
            | Q(variant_of__name__icontains=search)
            | Q(sku__icontains=search)
            | Q(size__iexact=search)
            | Q(colour__icontains=search)
        )
    return render(
        request,
        "catalog/apparel.html",
        {
            "search": search,
            "page_obj": Paginator(variants.select_related("variant_of"), 25).get_page(
                request.GET.get("page")
            ),
            "can_sell": all(
                membership_has_permission(request.tenant_membership, permission)
                for permission in (
                    "invoices.manage",
                    "invoices.issue",
                    "payments.record",
                    "inventory.manage",
                )
            ),
        },
    )
