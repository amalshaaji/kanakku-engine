# Phase 7 pilot operations checklist

Status: prepared for owner review; no participants admitted. Hosted provisioning
and live Neon authentication checks wait for the planned January 1, 2027 quota
reset. Verify the allowance actually resets before provisioning. The latest
offsite restore is deferred, not passed. This checklist does not close Phase 6.

Use alongside the [execution kit](phase-7-pilot-execution.md),
[release gates](phase-7-pilot.md#phase-6-gate-register) and
[incident runbooks](operations.md#incident-response).

## Assignments before admission

| Decision | Required record | Status |
| --- | --- | --- |
| Pilot scope | Small apparel retailers, one outlet/warehouse; start with 3, review before expanding to 5 | Segment recorded; admissions pending |
| Operations | Amal assigned primary operator; trained backup and handover arrangements | Backup assignment and coverage confirmation pending |
| Support | Proposed dedicated email + private WhatsApp per business; Mon–Sat 10 am–6 pm IST | Contact details and coverage approval pending |
| Response expectations | Proposed acknowledgement within two staffed hours; urgent access/financial issues prioritized; daily week-one reviews, then twice weekly | Proposed; no service promise published |
| Incident handling | Amal assigned incident lead; pause admissions for incident triggers | Backup and notification contacts pending |
| Participant terms | Approved information notice, consent, data use, retention and exit procedure | Pending |
| Release | Exact commit, environment, review date and named admission reviewer | Pending |
| Pilot dates | Start, checkpoints and closeout date | Set after gates pass |

Keep names, contact details, consent documents and customer records in a restricted
operator location. Use participant codes P01–P05 and evidence references in Git.

## Environment and payment gate

- [ ] Confirm the dedicated AWS/Neon pilot target and database; keep production
      and synthetic review records separate.
- [ ] Confirm the deployed release and applied migrations match the approved candidate.
- [ ] Check effective runtime settings, not only example environment files:
      `BILLING_ONBOARDING_ENABLED=false`, `RAZORPAY_ENABLED=false`,
      `RAZORPAY_STANDARD_ENABLED=false`, `RAZORPAY_WEBHOOKS_ENABLED=false`.
- [ ] Use `RAZORPAY_MODE=test` and empty provider keys/secrets in the isolated
      environment. Keep enrollment, checkout and collection disabled.
- [ ] Confirm no live checkout/order/subscription can be initiated and no live
      payment notification can settle a bill in this environment.
- [ ] Make clear to participants that the pilot does not authorize paid Pro usage.
      Do not fabricate payments or settle real balances as a test.
- [ ] After quota reset, verify Neon signup, fresh email verification, recovery,
      session expiry/sign-out and admin permissions on the exact hosted release.
- [ ] Review unresolved Phase 6 recovery, accessibility, performance and operator
      gates before admission. The deferred restore remains an explicit blocker.

## Participant onboarding

Operator records a timestamp, outcome and evidence reference for every step.

- [ ] Confirm business owner identity and authority, participant consent, scope,
      support hours, incident contact and the exit process.
- [ ] Record admission approval separately from the application's onboarding checks.
- [ ] Let the owner enter their own password and verification code. Confirm email
      arrival and inbox/spam placement; never retain codes or passwords in evidence.
- [ ] Confirm signup creates an ordinary account without platform admin privileges.
- [ ] Review business/seller settings, document numbering, customer data and item
      classifications with the owner before issuing documents.
- [ ] Record setup complete in the Pilot guide before the first issued invoice.
      Do not restart or backdate its timestamp.
- [ ] Supervise one intended invoice and its PDF; reconcile lines, rounding,
      numbering, actual receipts and outstanding balance against the owner's records.
- [ ] Review the applicable inventory workflow and stock movements. Use the separate
      synthetic environment for destructive or adversarial edge cases.
- [ ] Invite a colleague only with approved recipient and role. Verify permitted
      access and denied writes; confirm the account cannot access another business.
- [ ] Check keyboard/mobile usability, record feedback and assign follow-up owners.
- [ ] Record onboarding review only after prerequisites pass. Record incomplete
      sessions and withdrawals as well as successful sessions.

## Support and daily operation

- [ ] At each staffed shift, record operator coverage and handover to the backup.
- [ ] Check readiness, alerts, backup freshness, account delivery failures and open
      critical/high defects. A configured schedule is not proof of a completed check.
- [ ] Log support requests with participant code, time/timezone, affected workflow,
      severity, safe request ID, assignee and next update time.
- [ ] Request only the minimum diagnostic details. Exclude passwords, OTPs, keys,
      private links and unnecessary invoice/customer content from tickets.
- [ ] Triage financial discrepancies, tenant-access concerns and recovery failures
      immediately to the incident lead; pause the affected workflow when appropriate.
- [ ] Use reproducible synthetic examples for debugging. Production/support access
      must remain scoped and authorized; never ask to borrow a participant password.
- [ ] Track acknowledgement and resolution against the approved support expectations.
      Tell the participant when the next update will arrive, including delays.
- [ ] Retest fixes, document the resolution and confirm participant understanding
      before closing a support issue.
- [ ] Review onboarding completion, each after-setup invoice time, reconciliation,
      delivery problems and withdrawals at agreed checkpoints.

## Incident handling

| Trigger | Immediate action | Resume evidence |
| --- | --- | --- |
| Suspected cross-business access or compromised credentials | Stop affected access and admissions; escalate to incident lead and preserve restricted evidence | Scope assessed, access corrected, isolation retested and lead approval |
| Unexplained financial or stock totals | Pause affected posting; preserve original records and investigate through audited correction procedures | Owner-approved reconciliation and regression evidence |
| Authentication/email outage or quota denial | Pause signup/recovery-dependent onboarding; communicate impact without bypassing verification | Fresh successful access and delivery checks |
| Backup failure or unavailable recovery coverage | Pause admissions; follow backup/recovery runbook | Fresh recovery evidence and reviewed remaining limitations |
| Availability failure | Confirm independently; follow service recovery runbook and update participants through approved channel | Readiness plus affected workflow checks and incident review |
| Unexpected live payment capability or charge | Stop payment initiation/collection, preserve transaction references and escalate | Billing disabled and reconciled; any refund needs separate authorization |

- [ ] Open a restricted incident record: detection time, severity, lead, scope,
      affected participant codes, timeline and next update time.
- [ ] Contain with the least disruptive reversible action. Do not delete evidence,
      silently edit issued records or restore over production without an approved plan.
- [ ] Notify affected participants through the approved channel using verified
      facts, impact, current action and next update time. Obtain review for sensitive
      communications and any applicable notification obligations.
- [ ] Record recovery actions and validate access, isolation, reconciliation and
      delivery as applicable. A healthy readiness URL alone is insufficient.
- [ ] Obtain the named incident lead's resume decision, then document root cause,
      corrective actions, owners and follow-up dates.

## Participant exit

- [ ] Record the request, participant code, verified requester authority, desired
      exit date and reason if voluntarily offered. Confirm scope before acting.
- [ ] Explain export, access removal and deletion/retention separately. Do not
      promise immediate deletion from retained backups.
- [ ] Offer available business exports and document downloads through authorized
      access. Verify completeness and totals with the owner; do not promise an
      export format the application does not support.
- [ ] Deliver exports through an agreed private channel after checking the recipient
      and business scope. Record acknowledgement without committing exported data.
- [ ] Confirm any outstanding financial records and that pilot exit triggers no
      live Razorpay charge. Do not issue a refund or alter balances automatically.
- [ ] Remove the departing participant's memberships/invitations and terminate
      applicable sessions using supported controls; verify access is denied. Preserve
      other authorized business owners and staff unless their removal is requested.
- [ ] If retention or deletion is requested, record the approved policy and scope,
      responsible reviewer, applicable hold and backup expiry. Check shared ownership
      and record dependencies before any destructive action; obtain explicit approval.
- [ ] Record actual completion, remaining retained records, export acknowledgement,
      access check and any scheduled follow-up. Communicate unresolved limitations.
- [ ] Include withdrawals in pilot reporting; do not count an exit as successful
      onboarding or silently remove it from the completion denominator.

## Evidence and closeout

For each operational action record: participant code, actor/reviewer, exact release,
environment, timestamp with timezone, action, result, safe evidence reference,
open issue and next owner/date. Store sensitive evidence outside Git with limited
access. Screenshots must be redacted before sharing.

- [ ] Review every admitted participant, including incomplete sessions and exits.
- [ ] Confirm reconciliation has no unresolved discrepancy and critical/high
      access or workflow defects are resolved before expansion.
- [ ] Review support effort, delivery reliability, recovery coverage and open risks.
- [ ] Owner records the decision to extend, revise or close the pilot with evidence.
- [ ] Keep live Razorpay billing disabled. Payment activation is a separate release
      decision requiring its own verification and approval.
