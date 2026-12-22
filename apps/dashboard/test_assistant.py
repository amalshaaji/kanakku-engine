from django.test import TestCase
from django.urls import reverse

from apps.audit.models import AuditEvent
from apps.customers.models import CustomerNote
from apps.sales.test_workflow import FinancialFixtures
from apps.tenants.models import Tenant, TenantMembership


class AssistantTests(FinancialFixtures, TestCase):
    def test_financial_answer_and_reviewed_followup(self):
        invoice = self.issue()
        url = reverse("dashboard:assistant")
        response = self.client.post(
            url, {"action": "ask", "question": "What are my outstanding balances?"}
        )
        self.assertContains(response, f"{invoice.total:.2f}")
        response = self.client.post(
            url,
            {
                "action": "review",
                "customer": self.customer.pk,
                "body": "Check delivery",
                "due_on": self.today,
            },
        )
        token = response.context["token"]
        self.assertTrue(token)
        self.assertFalse(CustomerNote.objects.exists())
        for _ in range(2):
            self.client.post(url, {"action": "confirm", "token": token})
        note = CustomerNote.objects.get()
        self.assertEqual(note.body, "Check delivery")
        self.assertEqual(
            AuditEvent.objects.filter(
                tenant=self.tenant,
                actor=self.owner,
                action="assistant.follow_up_recorded",
                entity_id=note.pk,
            ).count(),
            1,
        )

    def test_confirmation_requires_current_membership_and_workspace(self):
        url = reverse("dashboard:assistant")
        response = self.client.post(
            url,
            {
                "action": "review",
                "customer": self.customer.pk,
                "body": "Check delivery",
                "due_on": self.today,
            },
        )
        token = response.context["token"]
        self.membership.role = "viewer"
        self.membership.save(update_fields=["role"])
        self.assertEqual(
            self.client.post(url, {"action": "confirm", "token": token}).status_code,
            403,
        )
        self.membership.role = "owner"
        self.membership.save(update_fields=["role"])
        other = Tenant.objects.create(name="Other", slug="other-assistant")
        TenantMembership.objects.create(tenant=other, user=self.owner, role="owner")
        session = self.client.session
        session["active_tenant_id"] = str(other.pk)
        session.save()
        self.assertEqual(
            self.client.post(url, {"action": "confirm", "token": token}).status_code,
            403,
        )
        self.assertFalse(CustomerNote.objects.exists())
