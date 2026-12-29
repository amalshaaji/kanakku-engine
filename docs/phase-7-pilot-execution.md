# Phase 7 pilot execution kit

Authentication update, 2026-12-08: authenticator-app support was removed locally
at the owner's request. Historical MFA checks below describe earlier releases;
see [current security behavior](production-security.md) for the replacement
verified-email and password access controls. Hosted rollout is separate.

Prepared on December 2, 2026. Status: preparation started; no businesses admitted.
The [Phase 6 gate register](phase-7-pilot.md#phase-6-gate-register) remains open.

## Current owner direction: cloud backups deferred

Cloud backup setup and verification are deferred for now at the owner's request.
Existing backup archives, retention rules and automated jobs must remain untouched.
This direction does not authorize deleting backups or disabling existing uploads.
GitHub pushes and independent Phase 7 preparation may continue. Live Razorpay
billing stays disabled. PR #6 remains open pending the Pillow patch and passing CI.

The deferred recovery checks remain unverified; this is not Phase 6 closure or
pilot admission approval. Continue local rehearsal preparation and operator,
support, incident and participant-exit planning while hosted auth is quota-blocked.

## Workflow preparation follow-up — December 24, 2026

The dirty local working tree passed 124 isolated workflow tests across invoice
workflows, inventory receipts/adjustments/dispatches, financial reports, exports
and tenant boundaries. Test settings disabled live payment paths and cleared
provider credentials. The runner exited with a cleanup error because six sessions
blocked database removal; the disposable local test database was subsequently
dropped successfully with FORCE. All 124 test assertions passed. These results
do not describe the exact PR #6 source tree, hosted browser behavior or real
participant outcomes. [Evidence](evidence/phase7-workflows-2026-12-24.json).

PR #6 remains open. Both CI runs for `dc97c27` passed application tests and
restore/deployment checks but failed the Python dependency audit. No merge,
production deployment or billing activation was performed.

Remaining preparation decisions: initial business segment, named operator and
backup, staffed support hours/channel, incident escalation contact, and reviewed
privacy/exit arrangements. No participant invitations should be sent until those
and the existing release gates are satisfied. Hosted rehearsal remains blocked
by Neon quota; dependency remediation awaits an available Pillow patch.

## Preparation dashboard — December 24, 2026

| Work | Status | Next action |
| --- | --- | --- |
| Isolated authentication regression | Passed: 28 tests | Resume real Neon flows after quota reset |
| Live Neon authentication | Blocked: HTTP 402, `GENERIC_QUOTA_EXCEEDED` | Retry after the planned January 1 reset; verify actual allowance then |
| Pilot onboarding and acceptance | Passed: 15 tests, including synthetic payment records and invoice PDF | Rehearse hosted browser workflow before admission |
| Live Razorpay collection | Disabled in isolated test settings; credentials cleared | Keep disabled throughout pilot preparation |
| Latest offsite restore | Deferred by owner; unverified | Review before admitting businesses |
| Hosted pilot | Separate AWS/Neon deployment selected; provisioning deferred | Recheck allowance before provisioning |
| Operations and participant admission | Pending | Confirm segment, operator/backup, support hours, incident contact and privacy/exit process |

The first pilot test invocation could not load PDF libraries. Re-running with the
existing local native libraries passed all 15 tests. The disposable test database
was destroyed by the test runner. No production deployment, customer invitation,
real payment or pilot admission occurred. See
[preparation evidence](evidence/phase7-preparation-2026-12-24.json).

## Next work: Phase 7 preparation

The owner chose to skip the pending latest offsite archive restore and move to
pilot preparation. This defers that check; it does not mark recovery verified
or close Phase 6. Continue isolated rehearsal and onboarding preparation with
Razorpay live billing disabled. Hosted provisioning remains deferred under the
existing quota decision. Do not admit real businesses until the open release
gates are reviewed and satisfied.

Next preparation sequence:

1. Verify the Neon authentication candidate in the isolated environment,
   including email verification, account linking, recovery and administrator access.
2. Rehearse onboarding, sales, inventory, reports and permission boundaries with
   synthetic businesses; record failures and evidence.
3. Complete operator, support, incident and privacy arrangements before admission.
4. Review the remaining Phase 6 gates, including the deferred offsite restore,
   before provisioning and admitting the approved pilot cohort.

Authentication details: [verification evidence](evidence/phase7-auth-recheck-2026-12-24.json).

## Current execution handoff - December 11, 2026

The owner confirmed the sequence: close Phase 6 verification, execute the pilot,
then complete Phase 8 payment activation. Optional expansion is separate.
The [current Phase 6 evidence](evidence/phase6-reverification-2026-12-11.json)
records successful isolated engineering/browser/restore checks, anonymous AWS
checks and backup freshness. It does not establish authenticated production
acceptance, email delivery, alert receipt, full service recovery or manual review.
The AWS session has expired and needs operator reauthentication. No pilot business
has been admitted. Segment, operator/support arrangements and pilot-environment
decisions below remain unfilled; do not invent participants or consent.

For step 1 below, use the December 8 password/verified-email admin policy instead
of the historical MFA criteria. The December 7 handoff remains historical.

## Execution handoff — December 7, 2026

Pilot guide, setup timing, feedback tracking, onboarding review and the read-only
`pilot_status` report are implemented. The AWS release evidence records commit
`8e6c40327e006e3818549b52cd30d2f39a554712`; it does not constitute pilot admission.
The latest public checks returned 200 for liveness, readiness and login, and
302 login redirects for the admin and pilot guide. Authenticated production
workflows have not yet been verified.

Execute the following in order. Record evidence before marking any item done.

| Step | Deliverable | Current blocker |
| --- | --- | --- |
| 1. Finish launch verification | Reviewed Phase 6 evidence for email/invitation delivery, MFA/recovery, service recovery, alerts, performance and accessibility | Host SSH identity unavailable; further live and manual checks outstanding |
| 2. Confirm pilot operation | Named operator and backup, target segment, support hours, incident contact, privacy/terms and exit procedure | Product-owner decisions outstanding |
| 3. Select pilot environment | Explicit environment/database decision with recovery coverage and synthetic data separation | Not yet selected; production hosting alone is not approval |
| 4. Admit the initial cohort | Consent references and operator admission for P01–P03 | Steps 1–3 must pass; no participants recorded |
| 5. Run supervised sessions | Per-business onboarding, invoice timing, delivery checks and reconciliation | Requires admitted participants |
| 6. Review outcomes | Completion rate, individual invoice times, defect resolutions and owner closeout decision | Requires actual pilot evidence |

An email recipient has been approved in the operator conversation for launch
delivery tests. Keep that address outside Git. Approval alone does not prove a
message was sent or delivered. No live test messages or pilot invitations were
sent during this preparation.

For each session, keep a restricted record with participant code, operator,
release commit, start/end time in Asia/Kolkata, consent reference, setup timestamp,
first issued-invoice timestamp, reconciliation reference, delivery result,
defect references and next review date. Never include passwords, recovery codes,
invitation tokens or customer financial payloads in repository evidence.

Use the existing read-only report after the business and reviewer exist:

```bash
python manage.py pilot_status --tenant TENANT_UUID --reviewer OWNER_OR_ADMIN_USER_UUID
```

Save its result with the session evidence in the restricted operator location.
`operator_admission_verified: false` is intentional: the command reports business
preparation and cannot approve a cohort or close the external release gates.

Use the [pilot operations checklist](phase-7-pilot-operations-checklist.md) for onboarding, support, incidents and exit.

Hosted rehearsal scenarios and evidence requirements are in the
[rehearsal plan](phase-7-pilot-rehearsal.md). PR #6 stays open pending the
Pillow 13.1.0 release and passing CI. Live billing remains disabled.

Blank [session, support, incident and exit record templates](phase-7-pilot-record-templates.md)
are ready for use in the restricted operator location; no participant results
or operator assignments have been filled in.

## Proposed pilot segment and support setup

Owner-recorded direction: start with small apparel retailers operating from one
outlet and one warehouse. Begin with three consenting businesses; consider
expanding to five only after review finds no unresolved financial or access issues.
Select owners available for supervised onboarding and reconciliation against their
existing records. Complex multi-outlet operations are outside this initial cohort.
No participants are selected, invited or admitted by this direction.

| Arrangement | Proposed value | Status |
| --- | --- | --- |
| Primary operator | Product owner (Amal), supervising onboarding and daily review | Assigned by owner; coverage confirmation pending |
| Backup operator | Trusted person trained in access, escalation and recovery procedures | Assignment pending |
| Participant support | Dedicated support email and a private WhatsApp conversation per business | Proposed; actual address/number pending |
| Staffed hours | Monday–Saturday, 10 am–6 pm IST | Proposed; primary and backup coverage agreement pending |
| Acknowledgement target | Within two staffed hours; urgent access/financial issues prioritized | Proposed; not a published service commitment |
| Review cadence | Daily in week one, then twice weekly | Proposed |
| Incident response | Amal assigned as incident lead; pause affected work and new admissions for suspected exposure, unexplained balances or access failures | Lead assigned; escalation contact/channel pending |

Approve coverage before publishing hours or targets. Keep customer records,
passwords and verification codes out of WhatsApp. Participant terms, privacy and
exit arrangements still require review. Admissions remain pending, PR #6 remains
open, and live Razorpay billing remains disabled. Existing cloud backups and jobs
remain untouched while setup and verification are deferred.

Use the [operator approval record](phase-7-operator-approval.md) to finish
backup/support assignments, coverage and participant-information review.
Unanswered items remain pending and admissions remain on hold.

## Launch record

Complete this record before inviting pilot participants. Keep personal contact
details and consent evidence in a restricted operator location, outside Git.

| Decision | Current value |
| --- | --- |
| Initial business segment | Small apparel retailers: one outlet and one warehouse |
| Cohort size | 3–5 consenting businesses |
| Pilot environment and database | Separate AWS/Neon deployment selected; provisioning deferred until quota reset; synthetic review data stays separate |
| Release commit / live deploy | Pending pilot release |
| Phase 6 evidence review / reviewer / date | Pending |
| Pilot operator and backup operator | Amal assigned as primary; backup assignment pending |
| Support channel and staffed hours | Proposed dedicated email + private WhatsApp; Mon–Sat 10 am–6 pm IST; coverage and contact details pending |
| Incident escalation channel | Amal assigned incident lead; contact/channel pending |
| Pilot start and review dates | Set after release gates pass |
| Participant privacy/terms and exit process | Pending approval |

## Cohort tracker

Use participant codes in this repository. A candidate slot does not represent a
recruited or consenting business. Add dates with timezone when evidence exists.

| Slot | Consent reference | Admission reviewer/date | Onboarding | Setup completed at | First invoice at | Reconciliation | Open critical/high defects |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P01 | Pending | Not admitted | Not started | — | — | Pending | Not assessed |
| P02 | Pending | Not admitted | Not started | — | — | Pending | Not assessed |
| P03 | Pending | Not admitted | Not started | — | — | Pending | Not assessed |
| P04 (optional) | Pending | Not admitted | Not started | — | — | Pending | Not assessed |
| P05 (optional) | Pending | Not admitted | Not started | — | — | Pending | Not assessed |

## Onboarding session

Run one supervised session per admitted business. Record the participant code,
reviewer, release, timestamp and outcome for each step. Use the business's
**Settings → Pilot guide** to record its own checks and feedback.

1. Confirm consent, the support contact, supported India V1 scope and exit process.
2. Have the owner sign up, receive verification email and sign in. Record inbox
   placement and elapsed delivery time without copying passwords or email tokens.
3. Create the business and review seller settings, billing details, customer and
   catalog classifications with the owner. In **Settings → Pilot guide**, choose
   **Record setup complete** before issuing the first invoice. Its server timestamp
   starts the after-setup timing measure and cannot be restarted or backdated.
4. Have the owner create and issue an intended invoice, download its PDF, and
   confirm stored details, line totals, rounding and document numbering.
5. Record actual payments only when they occurred. Verify partial/final balances
   against the owner's records. Exercise correction/reversal edge cases with
   synthetic data in a separate review environment rather than inventing entries
   in the business's financial ledger.
6. With explicit recipient and role authorization, invite a colleague and verify
   acceptance. Check permitted views and denied writes for that role; perform
   cross-tenant adversarial checks only with synthetic review accounts.
7. Reconcile issued documents, receipts, reversals and outstanding balances with
   the owner. Record unresolved discrepancies and an evidence reference.
8. Confirm keyboard/device usability, collect feedback, assign follow-up owners
   and record whether onboarding completed or where it stopped. Once all business
   checks pass and high-priority issues are resolved, choose **Record onboarding
   review**. Operator admission and cohort closeout remain separate decisions.

## Measurement record

| Measure | Calculation / evidence | Review criterion |
| --- | --- | --- |
| Onboarding completion | Completed businesses / all admitted businesses; report counts and withdrawals separately | At least 80%; do not silently exclude unsuccessful sessions |
| Time to first invoice after setup | First issued invoice timestamp minus separately recorded setup-complete timestamp | Within five minutes after setup; report each participant and misses |
| Total onboarding time | Business creation to first issued invoice, as shown by the app | Context only; includes setup and is a different measure |
| Financial correctness | Owner-approved reconciliation reference per business | No unresolved financial discrepancy |
| Email reliability | Flow, provider, inbox/spam result, elapsed time and review timestamp | Investigate every failed or spam delivery |
| Defects and support | Severity, reproducible steps, safe request ID, assignee, resolution and retest | Resolve critical/high workflow, isolation and financial defects before expansion |

Do not label draft invoices as issued, simulations as real payments, or a
successful local test as a pilot participant's result. Avoid customer payloads,
private invitation links and credentials in feedback or evidence files.

## Daily review and pause conditions

During the agreed pilot window, the assigned operator checks readiness, verified
backup age, incident notifications, unresolved feedback and affected participants.
Record actual review times; a schedule alone is not evidence of coverage.

Pause new admissions for suspected tenant exposure, unexplained financial totals,
unavailable recovery coverage, failed account access or an unresolved critical
incident. Follow the [incident runbooks](operations.md#incident-response), record
containment and recovery evidence, and obtain an operator review before resuming.

## Pilot closeout and Phase 8 decision

Record the cohort size, completion fraction, each after-setup invoice time,
reconciliation outcomes, delivery problems, support effort, unresolved defects
and participant feedback. Link evidence and name the reviewer and review date.

The product owner decides to extend, revise or complete the pilot after reviewing
these results and the release gates. Phase 8 subscription billing starts only
after that decision is recorded. This kit does not create invitations, charge
participants, approve legal terms or certify readiness.
