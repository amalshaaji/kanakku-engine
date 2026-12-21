from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from apps.audit.services import record_event
from apps.catalog.models import CatalogItem
from apps.catalog.permissions import tenant_permission_required
from apps.catalog.services import _require_catalog_permission
from apps.inventory.models import BatchMovement
from apps.sales.services import today_for


@login_required
@tenant_permission_required("inventory.view")
@require_GET
def pharmacy(request):
    tenant = request.tenant
    today = today_for(tenant)
    end = today + timedelta(days=30)
    search = request.GET.get("q", "").strip()[:100]
    expiry = request.GET.get("expiry", "all")
    rows = (
        BatchMovement.objects.filter(
            movement__tenant=tenant,
            movement__warehouse__tenant=tenant,
            movement__item__tenant=tenant,
            movement__item__pharmacy_medicine=True,
        )
        .values(
            "movement__item__name",
            "movement__item__sku",
            "movement__warehouse__name",
            "receipt_line__batch_code",
            "receipt_line__expires_on",
            "movement__unit",
        )
        .annotate(quantity=Sum("quantity"))
        .filter(quantity__gt=0)
    )
    if search:
        rows = rows.filter(
            Q(movement__item__name__icontains=search)
            | Q(movement__item__sku__icontains=search)
            | Q(receipt_line__batch_code__icontains=search)
        )
    counts = {
        "expired": rows.filter(receipt_line__expires_on__lt=today).count(),
        "soon": rows.filter(receipt_line__expires_on__range=(today, end)).count(),
        "undated": rows.filter(receipt_line__expires_on__isnull=True).count(),
    }
    if expiry == "expired":
        rows = rows.filter(receipt_line__expires_on__lt=today)
    elif expiry == "soon":
        rows = rows.filter(receipt_line__expires_on__range=(today, end))
    elif expiry == "undated":
        rows = rows.filter(receipt_line__expires_on__isnull=True)
    return render(
        request,
        "inventory/pharmacy.html",
        {
            "counts": counts,
            "today": today,
            "end": end,
            "search": search,
            "expiry": expiry,
            "page_obj": Paginator(
                rows.order_by(
                    "receipt_line__expires_on",
                    "movement__item__name",
                    "movement__warehouse__name",
                    "receipt_line__batch_code",
                ),
                25,
            ).get_page(request.GET.get("page")),
        },
    )


@login_required
@tenant_permission_required("catalog.manage")
@require_POST
@transaction.atomic
def mark_medicine(request, item_id):
    _require_catalog_permission(tenant=request.tenant, actor=request.user)
    item = get_object_or_404(
        CatalogItem.objects.select_for_update(),
        tenant=request.tenant,
        pk=item_id,
        kind="product",
    )
    if not item.pharmacy_medicine:
        item.pharmacy_medicine = True
        item.save(update_fields=["pharmacy_medicine", "updated_at"])
        record_event(
            tenant=request.tenant,
            actor=request.user,
            action="catalog.medicine_marked",
            entity_type="catalog_item",
            entity_id=item.pk,
        )
    messages.success(request, "Medicine batch controls enabled.")
    return redirect("catalog:detail", item_id=item.pk)
