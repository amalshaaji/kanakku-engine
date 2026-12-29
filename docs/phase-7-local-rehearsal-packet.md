# Phase 7 local rehearsal packet

Status: preparation only. No hosted rehearsal or participant admission has occurred.
Use this with the [hosted rehearsal](phase-7-pilot-rehearsal.md),
[operations checklist](phase-7-pilot-operations-checklist.md), and
[record templates](phase-7-pilot-record-templates.md). Keep credentials, codes,
private links, participant data, and unredacted logs outside this document.

## Local release-candidate assessment — December 29, 2026

| Check | Local finding |
| --- | --- |
| Checkout | `main` at `a80dcdf`; working tree contains many existing uncommitted changes |
| Documented auth candidate | `docs/neon-auth-release.md` describes a candidate based on `226d302`; its `/private/tmp/kanakku-neon-auth-release` directory is absent |
| Candidate comparison | The `226d302` tree has no Neon auth implementation files. Current auth code, migration, SDK source and bundles are local and mostly untracked against this checkout. An exact source or built-artifact match to the documented candidate cannot be established from this checkout |
| Local behavior | Neon-enabled routes, verified JWT exchange, explicit existing-account linking, ordinary new-user creation, short Django sessions, safe return paths and admin-portal return path are present. Admin/staff access still depends on local active/staff flags and verified email |
| Local billing state for tests | Test settings use Razorpay test mode with provider, checkout and webhooks disabled; credentials are cleared; email is in memory |
| Release status | Local candidate only. No CI result, hosted Neon session, production cutover or pilot admission is asserted by this packet |

The existing pilot acceptance test uses the legacy allauth signup and password
flow. It proves the synthetic invoice, PDF, membership and permission journey
under test settings, but does not prove hosted Neon signup or admin login.
The Neon exchange tests mock identity claims; the token-validation tests mock
the signing-key and decoder boundary. See [auth release review](neon-auth-release.md)
for rollback and upstream revocation limits.

## Local test evidence — December 29, 2026

Command used the existing `.venv/bin/python`, `.venv/run-local-demo.py`, local
PostgreSQL and `config.settings.test`; no software was installed. The first
sandboxed attempt could not access `/private/tmp/.s.PGSQL.55432` and ran no tests.
The subsequent local-socket run succeeded.

| Suite selection | Result | Limits |
| --- | --- | --- |
| `apps.accounts.test_neon`, `apps.accounts.test_security`, `apps.accounts.test_auth_flows`, `apps.dashboard.test_admin_portal`, `apps.tenants.test_pilot`, `apps.dashboard.test_pilot_acceptance` | 62 tests passed; system check 0 issues; disposable test database destroyed | Mix of Neon mocked tests and legacy allauth journeys; no provider delivery or hosted browser test |
| `apps.tenants.test_multitenancy`, `apps.dashboard.test_pilot_acceptance`, `apps.tenants.test_pilot` | 24 tests passed; system check 0 issues; disposable test database destroyed | Pilot suites repeat from the first run; tenant boundary checks use synthetic users and records |

Run logs remain in local ignored `.venv/phase7-local-test-latest.log` and
`.venv/phase7-permission-test-latest.log`. These logs are not release evidence
for a deployed commit. No credentials, production data, external messages or
real businesses were used.

## Rehearsal checklist — fill during a future authorized isolated session

- [ ] Record exact committed release, environment, database target, browser,
      device, operator and local time with timezone. Confirm target is separate
      from production and recovery coverage has been reviewed.
- [ ] Confirm effective payment flags, test mode and absence of live checkout,
      orders, subscription collection and webhook settlement.
- [ ] Recheck Neon allowance and delivery; a calendar quota reset is not proof.
- [ ] Run A01–A06 from the hosted rehearsal: signup or record why a fresh signup
      cannot use the approved mailbox, verification/resend, sign-in/refresh,
      recovery, sign-out, and authorized admin linking/access.
- [ ] Run B01–B08 using synthetic businesses: seller settings, item and customer,
      setup timestamp, invoice/PDF, synthetic receipt/reversal, stock movement,
      reports/export, Viewer and cross-business denial, feedback and review.
- [ ] Run O01–O04 as tabletop or synthetic exercises: support, incident, exit,
      mobile/keyboard review. Record actual results separately from local tests.
- [ ] Reconcile invoice, payment and stock totals; assign and retest defects.
- [ ] Review Phase 6 recovery, performance, accessibility and readiness evidence.
- [ ] Obtain named release and admission reviews before any real invitation.

## Scenario evidence template — copy one row per scenario

| Scenario ID | Exact release / isolated target | Actor role / device | Started and ended, timezone | Expected / actual | Pass, fail or blocked | Safe evidence reference | Defect owner / retest |
| --- | --- | --- | --- | --- | --- | --- | --- |
|  |  |  |  |  | Not run |  |  |

Record an actual request reference only after the exercise. Never place session
tokens, verification codes, passwords, private links or financial payloads here.

## Operator and admission record — unfilled decisions remain blank

| Field | Record |
| --- | --- |
| Pilot scope | Small apparel retailers, one outlet and warehouse; initial three businesses, expansion only after review |
| Primary operator / incident lead | Amal |
| Backup operator / coverage acceptance |  |
| Support email / mailbox coverage |  |
| WhatsApp support contact / coverage |  |
| Staffed hours / acknowledgement target approval |  |
| Incident escalation channel / backup contact |  |
| Participant notice, consent, privacy and exit approval / version |  |
| Exact release, isolated target and recovery reviewer |  |
| Phase 6 gate reviewer / review time |  |
| Admission reviewer / decision / time |  |

No blank field implies consent or approval. Support hours and response targets
remain proposals. Keep personal contact and consent evidence in a restricted
operator record, with only safe references in Git.

## Open gates

- Exact auth release candidate still needs a clean, identifiable source tree,
  built assets, migration review and CI/security result. PR #6 remains open.
- Hosted Neon signup, verification, recovery, session expiry/sign-out and admin
  access remain unverified; the last recorded provider response was quota 402.
- The latest offsite restore is deferred and unverified. The most recent public
  evidence records production readiness 503; this packet does not investigate it.
- Dedicated hosted pilot, manual accessibility/performance review, backup/support
  assignments and participant information approval remain outstanding.
- Live Razorpay billing remains disabled. No participant is admitted.
