import json
import time
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import path

from apps.accounts.neon import exchange_session
from apps.tenants.models import Tenant

urlpatterns = [path("accounts/neon/session/", exchange_session)]


@override_settings(NEON_AUTH_ENABLED=True, ROOT_URLCONF=__name__)
class NeonSessionTests(TestCase):
    def setUp(self):
        cache.clear()
        self.claims = {
            "sub": "neon-test-identity",
            "email": "neon@example.test",
            "name": "Neon Owner",
            "emailVerified": True,
            "exp": int(time.time()) + 900,
        }

    def exchange(self, **payload):
        with patch("apps.accounts.neon.verified_identity", return_value=self.claims):
            return self.client.post(
                "/accounts/neon/session/",
                json.dumps({"token": "synthetic", **payload}),
                content_type="application/json",
            )

    def test_new_identity_creates_one_workspace_and_cannot_become_staff(self):
        response = self.exchange(business_name="New business", is_staff=True)
        self.assertEqual(response.status_code, 200)
        user = get_user_model().objects.get(neon_subject=self.claims["sub"])
        self.assertFalse(user.is_staff)
        self.assertFalse(user.has_usable_password())
        self.assertEqual(Tenant.objects.count(), 1)
        self.assertEqual(self.exchange().status_code, 200)
        self.assertEqual(Tenant.objects.count(), 1)

    def test_existing_account_requires_password_before_linking(self):
        user = get_user_model().objects.create_user(
            self.claims["email"], "old-password"
        )
        self.assertEqual(self.exchange().status_code, 409)
        user.refresh_from_db()
        self.assertIsNone(user.neon_subject)
        self.assertEqual(
            self.exchange(existing_password="old-password").status_code, 200
        )
        user.refresh_from_db()
        self.assertEqual(user.neon_subject, self.claims["sub"])
        self.assertFalse(user.has_usable_password())

    def test_disabled_account_cannot_link(self):
        user = get_user_model().objects.create_user(
            self.claims["email"], "old-password", is_active=False
        )
        self.assertEqual(
            self.exchange(existing_password="old-password").status_code, 403
        )
        user.refresh_from_db()
        self.assertIsNone(user.neon_subject)

    def test_invalid_identity_creates_no_user(self):
        with patch("apps.accounts.neon.verified_identity", side_effect=ValueError):
            response = self.client.post(
                "/accounts/neon/session/",
                '{"token":"invalid"}',
                content_type="application/json",
            )
        self.assertEqual(response.status_code, 401)
        self.assertFalse(get_user_model().objects.exists())

    def test_neon_backend_refuses_local_password_authentication(self):
        from apps.accounts.neon_backend import NeonBackend

        user = get_user_model().objects.create_user(
            self.claims["email"], "old-password", neon_subject=self.claims["sub"]
        )
        backend = NeonBackend()
        self.assertIsNone(
            backend.authenticate(None, email=user.email, password="old-password")
        )
        self.assertEqual(backend.get_user(user.pk), user)

    def test_linking_preserves_staff_role_and_existing_workspace(self):
        from apps.audit.models import AuditEvent
        from apps.tenants.models import TenantMembership

        user = get_user_model().objects.create_user(
            self.claims["email"], "old-password", is_staff=True
        )
        tenant = Tenant.objects.create(name="Existing workspace", slug="existing")
        membership = TenantMembership.objects.create(
            tenant=tenant, user=user, role="owner"
        )
        response = self.exchange(existing_password="old-password")
        self.assertEqual(response.status_code, 200)
        user.refresh_from_db()
        membership.refresh_from_db()
        self.assertTrue(user.is_staff)
        self.assertEqual(membership.user_id, user.pk)
        self.assertEqual(membership.role, "owner")
        self.assertEqual(Tenant.objects.count(), 1)
        self.assertTrue(
            AuditEvent.objects.filter(
                actor=user, action="accounts.neon_sign_in"
            ).exists()
        )

    def test_neon_subject_cannot_move_to_another_email_account(self):
        user = get_user_model().objects.create_user(
            "original@example.test", neon_subject=self.claims["sub"]
        )
        self.assertEqual(self.exchange().status_code, 403)
        user.refresh_from_db()
        self.assertEqual(user.email, "original@example.test")

    def test_safe_return_path_and_external_redirect_rejection(self):
        for destination, expected in [
            ("/admin/", "/admin/"),
            ("https://evil.example/", "/dashboard/"),
            ("//evil.example/", "/dashboard/"),
            ("/\\evil.example/", "/dashboard/"),
        ]:
            with self.subTest(destination=destination):
                self.assertEqual(
                    self.exchange(business_name="Demo", next=destination).json()[
                        "redirect"
                    ],
                    expected,
                )

    def test_session_lifetime_is_bounded_and_disabled_user_loses_access(self):
        self.claims["exp"] = int(time.time()) + 3600
        self.exchange(business_name="Demo")
        self.assertLessEqual(self.client.session.get_expiry_age(), 900)
        user = get_user_model().objects.get(neon_subject=self.claims["sub"])
        user.is_active = False
        user.save(update_fields=["is_active"])
        from apps.accounts.neon_backend import NeonBackend

        self.assertIsNone(NeonBackend().get_user(user.pk))

    def test_csrf_and_method_enforced(self):
        from django.test import Client

        self.assertEqual(
            Client(enforce_csrf_checks=True)
            .post("/accounts/neon/session/", "{}", content_type="application/json")
            .status_code,
            403,
        )
        self.assertEqual(self.client.get("/accounts/neon/session/").status_code, 405)

    def test_exchange_throttles_before_identity_validation(self):
        with patch("apps.accounts.neon.verified_identity", side_effect=ValueError):
            for _ in range(10):
                self.client.post(
                    "/accounts/neon/session/",
                    '{"token":"invalid"}',
                    content_type="application/json",
                )
            self.assertEqual(
                self.client.post(
                    "/accounts/neon/session/",
                    '{"token":"invalid"}',
                    content_type="application/json",
                ).status_code,
                429,
            )


class NeonTokenValidationTests(SimpleTestCase):
    @override_settings(
        NEON_AUTH_BASE_URL="https://auth.example.test/auth",
        NEON_AUTH_JWKS_URL="https://auth.example.test/auth/jwks",
    )
    def test_decode_contract_and_rejections(self):
        from types import SimpleNamespace

        import jwt

        from apps.accounts.neon import verified_identity

        with (
            patch("apps.accounts.neon.signing_keys") as keys,
            patch("apps.accounts.neon.jwt.decode") as decode,
        ):
            keys.return_value.get_signing_key_from_jwt.return_value = SimpleNamespace(
                key="synthetic-public-key"
            )
            decode.return_value = {
                "sub": "test",
                "email": "owner@example.test",
                "emailVerified": True,
            }
            verified_identity("synthetic")
            options = decode.call_args.kwargs
            self.assertEqual(options["algorithms"], ["EdDSA"])
            self.assertEqual(options["issuer"], "https://auth.example.test")
            self.assertEqual(options["audience"], "https://auth.example.test")
            self.assertIn("exp", options["options"]["require"])
            for error in [
                jwt.ExpiredSignatureError,
                jwt.InvalidSignatureError,
                jwt.InvalidIssuerError,
                jwt.InvalidAudienceError,
                jwt.MissingRequiredClaimError,
            ]:
                decode.side_effect = error("invalid")
                with self.subTest(error=error), self.assertRaises(jwt.PyJWTError):
                    verified_identity("synthetic")
            decode.side_effect = None
            for claims in [
                {"sub": "test", "email": "owner@example.test", "emailVerified": False},
                {
                    "sub": "test",
                    "email": "owner@example.test",
                    "emailVerified": True,
                    "banned": True,
                },
            ]:
                decode.return_value = claims
                with self.assertRaises(ValueError):
                    verified_identity("synthetic")


class NeonNavigationTests(SimpleTestCase):
    @override_settings(NEON_AUTH_ENABLED=True)
    def test_admin_login_preserves_portal_destination(self):
        from urllib.parse import parse_qs, urlsplit

        from django.contrib.auth.models import AnonymousUser
        from django.test import RequestFactory
        from django.urls import reverse

        from apps.dashboard.admin_portal import login

        request = RequestFactory().get("/admin-portal/login/")
        request.user = AnonymousUser()
        response = login(request)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(urlsplit(response.url).path, reverse("account_login"))
        self.assertEqual(
            parse_qs(urlsplit(response.url).query)["next"],
            [reverse("admin_portal:dashboard")],
        )

    def test_logout_closes_local_session_before_provider_page(self):
        from django.contrib.auth.models import AnonymousUser
        from django.test import RequestFactory

        from apps.accounts.neon import sign_out

        request = RequestFactory().post("/accounts/logout/")
        request.user = AnonymousUser()
        with (
            patch("apps.accounts.neon.logout") as logout,
            patch("apps.accounts.neon.render") as render,
        ):
            from django.http import HttpResponse

            render.return_value = HttpResponse()
            sign_out(request)
            logout.assert_called_once_with(request)
            self.assertTrue(render.call_args.args[2]["signing_out"])
