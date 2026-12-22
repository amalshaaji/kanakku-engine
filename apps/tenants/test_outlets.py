from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.inventory.models import Warehouse
from apps.sales.test_workflow import FinancialFixtures
from apps.tenants.models import Outlet, Tenant, TenantMembership


class OutletTests(FinancialFixtures, TestCase):
    def test_owner_assigns_staff_and_staff_see_only_their_outlets(self):
        staff = get_user_model().objects.create_user("staff@example.test")
        membership = TenantMembership.objects.create(
            tenant=self.tenant, user=staff, role="staff"
        )
        warehouse = Warehouse.objects.create(
            tenant=self.tenant, code="MAIN", name="Main", created_by=self.owner
        )
        create = reverse("tenants:outlet_create")
        listing = reverse("tenants:outlets")
        payload = {
            "name": "Assigned shop",
            "warehouse": warehouse.pk,
            "members": [membership.pk],
        }
        self.assertRedirects(self.client.post(create, payload), listing)
        outlet = Outlet.objects.get()
        self.assertEqual(outlet.members.get(), membership)
        Outlet.objects.create(
            tenant=self.tenant, name="Other shop", warehouse=warehouse
        )
        self.client.force_login(staff)
        response = self.client.get(listing)
        self.assertContains(response, "Assigned shop")
        self.assertNotContains(response, "Other shop")
        self.assertEqual(self.client.post(create, payload).status_code, 403)
        self.assertEqual(
            self.client.get(
                reverse("tenants:outlet_edit", args=[outlet.pk])
            ).status_code,
            403,
        )

    def test_owner_cannot_assign_another_workspaces_warehouse_or_staff(self):
        other = Tenant.objects.create(name="Other workspace", slug="other")
        warehouse = Warehouse.objects.create(
            tenant=other, code="MAIN", name="Main", created_by=self.owner
        )
        own_warehouse = Warehouse.objects.create(
            tenant=self.tenant, code="MAIN", name="Main", created_by=self.owner
        )
        member = TenantMembership.objects.create(
            tenant=other, user=self.owner, role="staff"
        )
        create = reverse("tenants:outlet_create")
        for payload in (
            {"name": "Branch", "warehouse": warehouse.pk},
            {"name": "Branch", "warehouse": own_warehouse.pk, "members": [member.pk]},
        ):
            self.assertContains(self.client.post(create, payload), "valid choice")
        self.assertFalse(Outlet.objects.exists())
