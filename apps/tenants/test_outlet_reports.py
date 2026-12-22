from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.inventory.test_dispatches import DispatchFixtures
from apps.tenants.models import Outlet, TenantMembership


class OutletReportTests(DispatchFixtures, TestCase):
    def test_warehouse_report_counts_dispatches_and_returns(self):
        outlet = Outlet.objects.create(
            tenant=self.tenant, name="Shop", warehouse=self.wh
        )
        Outlet.objects.create(tenant=self.tenant, name="Shared shop", warehouse=self.wh)
        dispatch = self.dispatch()
        self.reverse(dispatch)
        url = reverse("tenants:outlet_report", args=[outlet.pk])
        response = self.client.get(url)
        self.assertContains(response, "shared warehouse totals")
        self.assertEqual(response.context["stock_page"][0].quantity, 12)
        row = response.context["dispatch_page"][0]
        self.assertEqual((row["shipped"], row["returned"], row["net_value"]), (4, 4, 0))
        response = self.client.get(url, {"start": "2000-01-01", "end": "2000-01-02"})
        self.assertEqual(response.context["dispatch_page"].paginator.count, 0)

    def test_staff_only_access_assigned_outlet_reports(self):
        outlet = Outlet.objects.create(
            tenant=self.tenant, name="Shop", warehouse=self.wh
        )
        staff = get_user_model().objects.create_user("reporter@example.test")
        membership = TenantMembership.objects.create(
            tenant=self.tenant, user=staff, role="staff"
        )
        self.client.force_login(staff)
        url = reverse("tenants:outlet_report", args=[outlet.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        outlet.members.add(membership)
        self.assertContains(self.client.get(url), "Current stock")
        outlet.members.remove(membership)
        self.assertEqual(self.client.get(url).status_code, 404)
