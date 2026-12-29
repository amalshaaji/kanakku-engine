# Phase 7 hosted pilot rehearsal

Status: prepared, not executed. PR #6 remains open while Pillow 13.1.0 is
unavailable. Do not suppress the dependency audit or merge with a failing gate.
Neon quota denial blocks live authentication verification. The offsite restore
was deferred, not verified. No business is admitted by this document.

Use the [operations checklist](phase-7-pilot-operations-checklist.md) and
[execution dashboard](phase-7-pilot-execution.md). Run synthetic exercises only
in the dedicated pilot rehearsal target. Real participants need separate consent
and admission after release gates pass.

## Before the session

- [ ] Record exact release commit, environment, browser/device, operator and time
      with timezone. Verify the database is separate from production.
- [ ] Recheck Neon allowance; a calendar reset is not proof of usable capacity.
- [ ] Confirm effective billing flags: onboarding, provider, Standard Checkout and
      webhooks disabled; test mode selected and provider credentials empty.
- [ ] Check no live payment order, subscription or collection can be initiated.
- [ ] Use two synthetic businesses, separate owners and a Viewer. Keep personal
      credentials and temporary codes outside Git; do not reuse production data.
- [ ] Have a named incident lead and a reviewed rollback/recovery procedure.
- [ ] Stop if the target is ambiguous, live billing is enabled, provider quota
      remains exhausted, isolation fails or recovery coverage is unavailable.

## Rehearsal scenarios

All rows start **Not run**. Record actual results; do not copy automated test
results into hosted-browser evidence.

| ID | Exercise | Expected result | Status |
| --- | --- | --- | --- |
| A01 | Signup using the approved test mailbox | Verification required; account gains no staff/superuser privileges | Not run |
| A02 | Fresh verification and resend | Mail arrives; record inbox/spam and elapsed time; fresh valid code succeeds and invalid/used codes fail | Not run |
| A03 | Sign in and refresh | Intended workspace opens; session survives refresh | Not run |
| A04 | Recover password | Fresh email arrives; reset succeeds; old password fails and new one signs in | Not run |
| A05 | Sign out and revisit protected route | Session is closed and protected access redirects to sign-in | Not run |
| A06 | Administrator linking and access | Only the authorized existing admin retains privileges; ordinary owner and Viewer are denied platform access | Not run |
| B01 | Create business and seller settings | Saved values persist and remain scoped to that business | Not run |
| B02 | Customer, item and setup milestone | Records persist; setup-complete timestamp recorded before first issuance | Not run |
| B03 | Issue invoice and download PDF | Numbering, lines, rounding and stored/PDF totals agree | Not run |
| B04 | Synthetic partial/final receipt and reversal | Balances reconcile; reversal remains auditable; no external payment call occurs | Not run |
| B05 | Stock receipt, sale and return | Quantity changes reconcile with source documents and are not applied twice | Not run |
| B06 | Reports and supported export | Totals match the synthetic ledger; exported records belong only to the selected business | Not run |
| B07 | Viewer and cross-business access | Allowed reads work; denied writes and other-business records stay inaccessible | Not run |
| B08 | Pilot feedback and review | Feedback is scoped and audited; review cannot bypass prerequisites or admit a participant | Not run |
| O01 | Support request rehearsal | Assigned owner, severity, next update and resolution evidence recorded | Not run |
| O02 | Incident tabletop | Lead pauses admissions, records containment and specifies recovery/resume evidence without disrupting production | Not run |
| O03 | Exit rehearsal | Supported exports checked, scoped access removed and denial verified; retention limitations recorded | Not run |
| O04 | Mobile/keyboard review | Core workflows usable; defects and actual device/browser recorded | Not run |

Do not create another live account for A01 if the approved mailbox already exists.
Record that state and agree a separate approved recipient or isolated Auth target
before testing a genuinely new signup. Existing-account sign-in is not signup proof.
Do not promote a newly created test identity to production administrator for A06.
Use an authorized isolated admin fixture; review real administrator linking separately.

## Evidence record

For each scenario record: ID, release, environment, actor role, start/end time,
expected result, actual result, pass/fail/blocked, safe request reference, defect
reference, assignee and retest result. Keep email codes, sessions, passwords,
private links and customer payloads outside Git. Record blocked checks explicitly.

For onboarding record setup completion and first issued-invoice timestamps
separately. The five-minute after-setup target excludes initial configuration;
report total onboarding duration separately. Local timings are not hosted results.

## Readiness decision

- [ ] CI dependency audit and required release checks pass on the exact candidate.
- [ ] Hosted auth, permissions, business workflows and billing-disabled checks pass.
- [ ] Reconcile financial and stock results; no unexplained discrepancy remains.
- [ ] Close critical/high defects and retest fixes.
- [ ] Review outstanding Phase 6 recovery, performance and manual accessibility gates.
- [ ] Confirm named operator/backup, support coverage, incident contacts and approved
      participant privacy/exit arrangements.
- [ ] Named reviewer records go/hold decision and evidence before any invitation.

A rehearsal pass does not authorize live billing, production deployment, data
removal or participant recruitment. Those remain separate actions.
