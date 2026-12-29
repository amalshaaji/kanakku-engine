# Neon authentication release candidate

The candidate is based on GitHub main `226d302`. Its earlier review directory
`/private/tmp/kanakku-neon-auth-release` is no longer present. Local real-account checks passed signup,
email verification, sign-in, session retrieval, password reset, old-password denial,
workspace reuse and both upstream and Django logout. OTP resend and rate-limit
feedback were checked with simulated provider responses.

## Account transition

Apply `accounts.0003_user_neon_subject` before enabling `NEON_AUTH_ENABLED`.
The additive nullable unique identity field preserves the existing user IDs,
workspace ownership and financial references. An existing account can link only
after Neon verifies its email and the user proves their previous Kanakku password.
Account linking disables the old local password. Confirm administrator linking
with the operator during cutover. New Neon users receive ordinary user access.
The platform's staff flags and workspace memberships remain the authority for
permissions. Authentication activity is recorded in the audit history.

When enabled, Neon handles customer signup/sign-in, email OTP, password recovery,
and sign-out. The admin portal directs staff to Neon login. The Django session
expires no later than the verified token. Existing local-only sessions lose access
when the configured authentication backend changes.

## Runtime settings

Set `NEON_AUTH_ENABLED=true`, `NEON_AUTH_BASE_URL` and `NEON_AUTH_JWKS_URL`
privately in the application environment. The two URL values must identify the
same approved Neon Auth branch. Keep payment enrollment, checkout and collection
disabled throughout verification. Build both authentication JavaScript bundles
with the existing production asset build.

## Production approval gates

- Both production origins are registered with Neon.
- Shared Neon delivery reached the operator Inbox. Custom Brevo SMTP remains a
  release gate. One IP (`3.151.193.140`) is confirmed in the allowlist; a subsequent
  blocked attempt used `3.135.177.98`. Verify the provider's egress behavior before
  treating a single allowlisted IP as reliable delivery coverage.
- Review privileged account linking and recovery with the administrator.
- Verify production browser login and cookie behavior on the actual HTTPS origin.
- Confirm a fresh backup and tested restore before account migration.
- Require the release candidate's hosted CI and container checks to pass.
- Production activation commands require the owner's per-command confirmation.

## Rollback limits

The added identity column is compatible with the previous application schema.
Switching `NEON_AUTH_ENABLED` off restores the prior authentication routes, but
linked accounts have unusable local passwords. Restoring their access requires
an explicitly reviewed account recovery process. A code rollback alone does not
restore those credentials. Review this limitation before linking administrators.

## Current release status

The application is a locally tested candidate. Production activation, the latest
offsite archive restore and the remaining Phase 6 operator review are pending.
The hosted pilot remains deferred at the owner's request until the January 1
compute allowance reset. No pilot participants have been admitted.

## Local authentication gap follow-up

Implemented safe local return destinations through the auth page, SDK session
exchange and server response. Admin-portal login now passes its dashboard as the
return destination. Absolute/external and protocol-relative destinations fall
back to the workspace dashboard. Django sessions are capped at 900 seconds or
the token's remaining lifetime, whichever is shorter.

Local verification: 35 tests passed across `apps.accounts.test_neon`,
`apps.accounts.test_security` and `apps.accounts.test_auth_flows`. Ruff and
`git diff --check` passed. Auth bundles were rebuilt using the already-installed
esbuild executable. No dependencies were installed and no provider was contacted.
Tests used disposable synthetic records and mocked identity/signature boundaries;
no real credentials or access grants were created. The disposable test database
was removed by the runner.

Added checks cover return-path rejection, session lifetime cap, inactive local
account denial, POST/CSRF enforcement, exchange throttling, JWT decoder options
and rejection propagation, admin return URL, and local logout before the provider
logout page. These do not prove cryptographic verification with a real signed
provider token, full upstream logout success, or Neon-enabled hosted admin access.

Remaining release blockers: live signup/verification/recovery/admin browser checks;
provider delivery and quota; fresh exact-candidate CI/security clearance; reviewed
administrator linking and rollback recovery; hosted cookies, session expiry and
revocation behavior. Provider bans/session revocation are not rechecked on each
Django request: access can persist until the bounded session/token lifetime ends,
unless the local account is disabled. Immediate upstream revocation requires a
separately reviewed integration and provider behavior tests; it is not claimed
by this change. Deferred backup/recovery verification remains unverified.

Production settings, existing user credentials, permissions, billing settings,
PR state and deployment were not changed by the authentication gap work.

## Isolated commit preparation

The authentication source was assembled on a branch based on fetched
`origin/main` at `226d302`. Dependency-lock additions keep that base's
Django 5.2.20 pin; the older dirty checkout's lock files would have lowered it
to 5.2.19. Existing esbuild software compiled both browser bundles locally;
the generated bundles are excluded from the source commit and must be produced
by the configured build command. The isolated branch passed 71 synthetic
authentication, admin, pilot and tenant-boundary tests with no system-check
issues. These tests use mocked Neon identity boundaries and in-memory mail;
they do not establish hosted authentication or pilot readiness.
