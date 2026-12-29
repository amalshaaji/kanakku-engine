"""Validate Neon identity before establishing a workspace session."""

import json
import time
from functools import lru_cache
from urllib.parse import urlsplit

import jwt
from allauth.account.models import EmailAddress
from django.conf import settings
from django.contrib.auth import get_user_model, login, logout
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.shortcuts import render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from apps.audit.services import record_event
from apps.tenants.services import create_tenant_for_owner


@lru_cache(maxsize=4)
def signing_keys(url):
    return jwt.PyJWKClient(url, timeout=10, lifespan=300)


def verified_identity(token):
    base = urlsplit(settings.NEON_AUTH_BASE_URL)
    if base.scheme != "https" or not base.hostname or base.username or base.password:
        raise ValueError("Neon Auth configuration is unavailable.")
    origin = f"{base.scheme}://{base.netloc}"
    key = signing_keys(settings.NEON_AUTH_JWKS_URL).get_signing_key_from_jwt(token)
    claims = jwt.decode(
        token,
        key.key,
        algorithms=["EdDSA"],
        issuer=origin,
        audience=origin,
        options={"require": ["exp", "iat", "sub", "email", "emailVerified"]},
    )
    if claims["emailVerified"] is not True or claims.get("banned"):
        raise ValueError("Verify your email before signing in.")
    validate_email(claims["email"])
    if not isinstance(claims["sub"], str) or not 1 <= len(claims["sub"]) <= 255:
        raise ValueError("Invalid identity.")
    return claims


def safe_destination(request, value):
    if (
        isinstance(value, str)
        and value.startswith("/")
        and not value.startswith("//")
        and url_has_allowed_host_and_scheme(
            value, allowed_hosts={request.get_host()}, require_https=request.is_secure()
        )
    ):
        return value
    return "/dashboard/"


@require_GET
@never_cache
@ensure_csrf_cookie
def auth_page(request, mode):
    return render(
        request,
        "account/neon.html",
        {
            "mode": mode,
            "next_url": safe_destination(request, request.GET.get("next")),
            "neon_auth_url": settings.NEON_AUTH_BASE_URL,
        },
    )


@require_POST
@never_cache
def exchange_session(request):
    if not settings.NEON_AUTH_ENABLED:
        return JsonResponse({"error": "Neon sign-in is unavailable."}, status=404)
    rate_key = (
        "neon_exchange:"
        + str(int(time.time()) // 60)
        + ":"
        + request.META.get("REMOTE_ADDR", "unknown")
    )
    cache.add(rate_key, 0, timeout=120)
    if cache.incr(rate_key) > 10:
        return JsonResponse({"error": "Wait a minute before trying again."}, status=429)
    if len(request.body) > 16384:
        return JsonResponse({"error": "Request is too large."}, status=400)
    try:
        payload = json.loads(request.body)
        if not isinstance(payload, dict):
            raise ValueError()
        token = payload.get("token")
        if not isinstance(token, str) or not 1 <= len(token) <= 12000:
            raise ValueError()
        existing_password = payload.get("existing_password", "")
        if not isinstance(existing_password, str):
            raise ValueError()
        claims = verified_identity(token)
    except (ValueError, TypeError, jwt.PyJWTError, ValidationError):
        return JsonResponse(
            {"error": "Verify your email, then try signing in again."},
            status=401,
        )
    User = get_user_model()
    email = User.objects.normalize_email(claims["email"])
    try:
        with transaction.atomic():
            user = (
                User.objects.select_for_update()
                .filter(neon_subject=claims["sub"])
                .first()
            )
            if user is None:
                # Existing records require proof of their previous account password.
                # Matching an email alone never grants the account's permissions.
                user = (
                    User.objects.select_for_update().filter(email__iexact=email).first()
                )
                if user is not None:
                    if not user.is_active:
                        return JsonResponse(
                            {"error": "Account is disabled."}, status=403
                        )
                    if user.neon_subject or not user.check_password(existing_password):
                        return JsonResponse(
                            {
                                "error": "Confirm your existing Kanakku password.",
                                "link_required": True,
                            },
                            status=409,
                        )
                    user.neon_subject = claims["sub"]
                    user.set_unusable_password()
                    user.save(update_fields=["neon_subject", "password"])
                else:
                    business = str(payload.get("business_name", "")).strip()
                    name = str(claims.get("name", "")).strip()[:160]
                    if not business or len(business) > 200:
                        return JsonResponse(
                            {"error": "Enter your business name."}, status=400
                        )
                    user = User.objects.create_user(
                        email=email, full_name=name, neon_subject=claims["sub"]
                    )
                    create_tenant_for_owner(
                        owner=user,
                        form_data={
                            "name": business,
                            "country": "IN",
                            "currency": "INR",
                            "timezone": "Asia/Kolkata",
                        },
                        correlation_id=getattr(request, "request_id", ""),
                    )
                EmailAddress.objects.update_or_create(
                    user=user, email=email, defaults={"verified": True, "primary": True}
                )
            if not user.is_active or user.email.casefold() != email.casefold():
                return JsonResponse(
                    {"error": "Account access requires operator review."}, status=403
                )
            record_event(
                tenant=None,
                actor=user,
                action="accounts.neon_sign_in",
                entity_type="user",
                entity_id=user.pk,
                correlation_id=getattr(request, "request_id", ""),
            )
            login(request, user, backend="apps.accounts.neon_backend.NeonBackend")
            # Limit the Django session to the verified upstream identity's lifetime.
            request.session.set_expiry(
                max(1, min(900, int(claims["exp"] - time.time())))
            )
    except IntegrityError:
        return JsonResponse(
            {"error": "Account changed during sign-in. Please retry."}, status=409
        )
    return JsonResponse(
        {
            "redirect": safe_destination(request, payload.get("next")),
            "user": {"id": str(user.pk), "email": user.email},
        }
    )


@require_GET
@never_cache
def recovery_page(request):
    return render(
        request,
        "account/neon_recovery.html",
        {
            "neon_auth_url": settings.NEON_AUTH_BASE_URL,
        },
    )


@require_POST
@never_cache
def sign_out(request):
    if request.user.is_authenticated:
        record_event(
            tenant=None,
            actor=request.user,
            action="accounts.neon_sign_out",
            entity_type="user",
            entity_id=request.user.pk,
            correlation_id=getattr(request, "request_id", ""),
        )
    logout(request)
    return render(
        request,
        "account/neon_recovery.html",
        {
            "neon_auth_url": settings.NEON_AUTH_BASE_URL,
            "signing_out": True,
        },
    )
