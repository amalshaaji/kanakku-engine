# Phase 7 pilot record templates

Blank templates only; no participant, consent, coverage or successful outcome is
implied. Copy completed records into the restricted operator location. Keep only
participant codes and safe evidence references in Git. Never record credentials,
verification codes, private links, exports or customer financial payloads here.

Use the [operations checklist](phase-7-pilot-operations-checklist.md) and
[rehearsal plan](phase-7-pilot-rehearsal.md). PR #6 remains open; dependency and
Neon quota gates remain unresolved. Live Razorpay collection stays disabled.

## Session record

| Field | Value |
| --- | --- |
| Participant code / synthetic or admitted | Pending |
| Consent reference / admission reviewer and timestamp | Pending |
| Operator / backup | Pending |
| Release commit / environment / database target reference | Pending |
| Device / browser / timezone | Pending |
| Session start / end | Pending |
| Effective payment-disabled check / reviewer | Pending |
| Business created timestamp | Pending |
| Setup-complete server timestamp | Pending |
| First issued-invoice server timestamp | Pending |
| After-setup invoice duration / five-minute target result | Pending |
| Total onboarding duration, reported separately | Pending |
| Financial and stock reconciliation reference / owner review | Pending |
| Email flow / inbox or spam / elapsed delivery time | Pending |
| Permissions and accessibility evidence references | Pending |
| Completed / incomplete / withdrawn / blocked | Pending |
| Defects / assigned owner / next review | Pending |

Do not infer missing timestamps. A draft is not an issued invoice. Report
withdrawals and incomplete sessions alongside successful sessions. The cohort
completion fraction is completed businesses divided by all admitted businesses;
report the counts, cohort size and withdrawals explicitly. A rehearsal is not
participant completion. Record whether each time is a server timestamp or an
operator observation.

## Scenario result

| Field | Value |
| --- | --- |
| Scenario ID / expected result | Pending |
| Actor role / release / environment | Pending |
| Start and end time with timezone | Pending |
| Actual result / pass, fail or blocked | Not run |
| Safe request ID / restricted evidence reference | Pending |
| Defect severity / assignee / next update | Pending |
| Retest release / result / reviewer | Pending |

## Support and shift handover

| Field | Value |
| --- | --- |
| Date / timezone / primary operator / backup | Pending |
| Staffed interval / actual handover acknowledgement | Pending |
| Readiness / alert receipt / backup freshness check references | Pending |
| Open support and incident references / severity / affected participant codes | Pending |
| Current action / owner / next participant update | Pending |
| Escalation contact / admission paused or active | Pending |
| Incoming operator acknowledgement and timestamp | Pending |

Support record: participant code; request received; workflow; minimum safe
reproduction; severity; assignee; acknowledgement time; next update promised;
actual update time; resolution; retest; participant confirmation; closure time.
Acknowledgement targets and staffed hours need owner approval before use.

## Incident record

- Incident reference, detection time/timezone, reporter and incident lead: Pending.
- Severity, known scope, affected participant codes and verified impact: Pending.
- Admission pause and affected-workflow containment decisions with timestamps: Pending.
- Timeline of observations/actions, actor and restricted evidence reference: Pending.
- Approved participant updates and next update times: Pending.
- Recovery procedure, authorization and exact target/release: Pending.
- Post-recovery access, isolation, reconciliation and delivery results: Pending.
- Named resume reviewer, decision and timestamp: Pending.
- Cause, unresolved uncertainty, corrective actions, assignees and due dates: Pending.

Tabletop facilitators may use the following hypothetical prompts. Record the
exercise as a tabletop, never as a delivered alert or successful recovery drill.
No production outage, payment, permission change or data deletion is needed.

| Hypothetical prompt | Decision to capture |
| --- | --- |
| Neon signup returns a quota error | Pause onboarding, identify affected sessions and set next update; never bypass verification |
| Unexpected balance or stock difference | Pause posting, preserve source records and assign reconciliation reviewer |
| Another business's record appears | Stop affected access, preserve scoped evidence and escalate isolation investigation |
| Backup freshness alarm cannot be resolved | Pause admissions, follow recovery runbook and state unverified coverage |
| Live checkout unexpectedly becomes available | Stop initiation and escalate; do not perform a live charge as a test |

## Exit record

| Field | Value |
| --- | --- |
| Participant code / authorized requester verification reference | Pending |
| Request received / agreed scope / desired exit date | Pending |
| Supported exports offered / selected / reconciliation reference | Pending |
| Approved private delivery channel / receipt acknowledgement | Pending |
| Memberships and invitations in scope / other owners preserved | Pending |
| Access-removal authorization / completed timestamp / denial test | Pending |
| Financial reconciliation / confirmation no pilot charge triggered | Pending |
| Retention policy / approved deletion scope / holds / backup expiry | Pending |
| Responsible reviewer / actual completion / outstanding limitations | Pending |
| Participant confirmation / follow-up date / support reference | Pending |

Exit is not automatic erasure. Obtain scope and approval before destructive
changes. Record backups' retention limits and shared ownership. Do not revoke
other owners merely because one participant leaves. An export is complete only
after its available contents and totals have been checked, not merely downloaded.

## Readiness review record

Reviewer and timestamp: Pending. Exact release and environment: Pending.

| Gate | Evidence reference | Result |
| --- | --- | --- |
| Dependency audit and release CI | Pending | Blocked; PR #6 open |
| Hosted Neon auth and recovery | Pending | Blocked by quota |
| Hosted workflow, billing-disabled and permission checks | Pending | Not run |
| Recovery coverage and remaining Phase 6 review | Pending | Incomplete; latest offsite restore deferred |
| Operator and backup coverage | Pending | Owner assignment needed |
| Support and incident channels/hours | Pending | Owner approval needed |
| Participant privacy, consent and exit arrangements | Pending | Review needed |
| Final admission decision | Pending | Hold; no businesses admitted |

Record go/hold and reasoning against actual evidence. Preparation documents and
local test passes do not substitute for hosted acceptance or owner approval.
