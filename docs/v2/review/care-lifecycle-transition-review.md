# Care Lifecycle — proposed engineering transition table

Status: **proposal for owner and professional care review. Nothing here is implemented.** No lifecycle, decision or notification code exists at `499a22e` or on `v2/foundation-review`; the ontology only declares `DecisionVersion`, `Notification`, `CareAction` and `Outcome` labels (`src/unspoken/store/schema.py`). This document replaces nothing in `docs/main/`; it reviews Spec v0.2 §10 and the draft table in `docs/v2/implementation-plan.md` §3.9 and proposes a version for step 5 of the plan. It sets no clinical threshold, time limit or escalation rule: every such value below is a named policy parameter whose value must come from an approved protocol.

## 1. Four separate state spaces

| Space | Values | Belongs to | Changed by |
|---|---|---|---|
| Proposition status | `supported`, `contradicted`, `unresolved`, `independently_verified`, `superseded` | an `AssessmentVersion` (what the evidence says about a proposition) | the reasoning/revision engine, by creating a new assessment version |
| Action class | `RECORD`, `REVIEW`, `URGENT_VERIFY`, `COVERAGE_LOST`, `ABSTAIN` | a `DecisionVersion` (what the policy recommends) | the decision engine, by creating a new decision version |
| Care Lifecycle | `OPEN`, `ACKNOWLEDGED`, `VERIFYING`, `RESOLVED`, `REOPENED`, `SUPERSEDED`, `UNRESOLVED`, `CANCELLED_BY_POLICY` | one *care case*: a logical episode × action class × scope | care events from authorised humans, and policy events |
| Notification Lifecycle | `QUEUED`, `SENT`, `DELIVERED`, `FAILED`, `ACKNOWLEDGED` | one message: (decision version, channel, recipient role), with an idempotency key | the sender (a recording sandbox in both enabled modes) |

Rules that keep them apart:

- No transition in one space is triggered *only* by a state in another space without an explicit, versioned rule. In particular a notification state never moves a care case except `Notification ACKNOWLEDGED` → may be recorded as the care event `acknowledge` (and even that is a separate event row, so the two can disagree).
- Notification `ACKNOWLEDGED` means "a recipient confirmed receipt". Care `ACKNOWLEDGED` means "an authorised actor took responsibility for the case". Neither is verification.
- A proposition becoming `contradicted` or `superseded` does not resolve a care case; it may *propose* `CANCELLED_BY_POLICY` or `SUPERSEDED` through a rule, subject to the guards below.
- Every transition is an immutable event row (`from`, `to`, `event`, `actor_role`, `basis_ids`, `policy_version`, `at`, `recorded_at`), never an update in place. The current state is the last event. Erasure is the only operation that removes rows, under the privacy rules (tombstone, dependents marked).

## 2. Care events

| Event | Source | Carries |
|---|---|---|
| `open` | decision engine | decision version, action class, scope |
| `acknowledge` | authorised human (or recorded from a notification acknowledgement by an explicit rule) | actor role |
| `start_verification` | authorised human | actor role, intended verification scope |
| `verified_outcome` | authorised human: direct observation, resident report, clinical confirmation | `verification_scope`, `source_kind`, outcome, time |
| `verification_lapsed` | policy timer (`verification_deadline` parameter) or a `verified_outcome` whose scope is narrower than the case | reason |
| `new_material_evidence` | revision engine: a new assessment version that changes the proposition status or raises the action class | assessment version, rule |
| `superseding_decision` | decision engine: a newer decision version for the same logical episode | new decision version, inherited obligations |
| `policy_cancel` | policy rule | rule id and version |
| `sensor_activity` | ingest | **never a care event**; listed only to say it moves nothing (§4 C3) |
| `coverage_lost` | observability | **opens or updates a separate `COVERAGE_LOST` case**; never edits a safety case (§4 C4) |

## 3. Proposed transition table

"Open states" = `OPEN`, `ACKNOWLEDGED`, `VERIFYING`, `REOPENED`. "Closed states" = `RESOLVED`, `UNRESOLVED`, `SUPERSEDED`, `CANCELLED_BY_POLICY`.

| # | From | Event | To | Guard (all must hold) |
|---|---|---|---|---|
| L1 | — | `open` | `OPEN` | A decision version exists with this action class; dedupe key (episode, policy, action class, scope) has no open case (else the event attaches to the existing case) |
| L2 | `OPEN`, `REOPENED` | `acknowledge` | `ACKNOWLEDGED` | Actor is authorised for the scope; acknowledgement recorded as such, not as verification |
| L3 | `OPEN`, `ACKNOWLEDGED`, `REOPENED` | `start_verification` | `VERIFYING` | Actor authorised; intended verification scope recorded |
| L4 | `VERIFYING` | `verified_outcome` with `verification_scope` ⊇ case scope | `RESOLVED` | `source_kind` ∈ {direct observation, resident report, clinical confirmation}; never a delivery, acknowledgement or sensor event; the outcome's time is after the case opened; resolution records exactly the scope verified |
| L5 | `VERIFYING` | `verified_outcome` with narrower scope | `UNRESOLVED` | The verified part is recorded as a scoped outcome; the unverified remainder stays explicit (a new case may be opened for it by rule) |
| L6 | `VERIFYING`, `ACKNOWLEDGED`, `OPEN`, `REOPENED` | `verification_lapsed` | `UNRESOLVED` | Policy parameter `verification_deadline` (per action class) has passed; for `URGENT_VERIFY` the same event must also trigger the approved escalation rule (§5 Q2) — `UNRESOLVED` is not an end of responsibility |
| L7 | `RESOLVED`, `UNRESOLVED` | `new_material_evidence` | `REOPENED` | The evidence became known after the resolution/lapse (known-at time, not event time) **or** it is a correction of evidence the resolution relied on; the rule that judged it material is named |
| L8 | any open state | `superseding_decision` | `SUPERSEDED` | The new decision version is for the same logical episode; **the successor case is opened in the same transaction and inherits every open safety obligation** (an open `URGENT_VERIFY` stays open in the successor unless L9's guard is met for it) |
| L9 | any open state | `policy_cancel` | `CANCELLED_BY_POLICY` | A versioned rule names the cancellation; **not permitted for `URGENT_VERIFY`** on the basis of later sensor activity, coverage loss, contradiction by a weak signal, or absence of further alerts; for `URGENT_VERIFY` it requires a verified outcome or a reviewed protocol rule |
| L10 | `ACKNOWLEDGED` | `new_material_evidence` that raises the action class | stays `ACKNOWLEDGED`; a new case at the higher class is opened (L1) | The lower-class case does not absorb a more urgent obligation |
| L11 | closed state | any event other than L7 | no change | Closed cases are immutable except by reopening; superseded and cancelled cases are never reopened — a successor case is |

Invariants checked by tests when this is implemented:

- I1. `RESOLVED` is reachable only through L4. No path reaches `RESOLVED` from a notification state, from `ACKNOWLEDGED` directly, or from any ingest event.
- I2. A `URGENT_VERIFY` case is never closed except by L4 (or L5/L6 with the escalation rule fired), or by L8 with the obligation carried to the successor.
- I3. Every case's event history is complete and ordered; replaying the event rows reproduces the current state.
- I4. A duplicate event (same idempotency key) changes nothing; a duplicate `open` attaches to the existing case.
- I5. Coverage loss never changes a safety case's state or action class.

## 4. Safety constraints restated as checks

- C1 Notification delivery is not care resolution — I1.
- C2 Acknowledgment is not verification — L2 goes to `ACKNOWLEDGED`, never `RESOLVED`.
- C3 Ordinary sensor activity cannot prove safety — `sensor_activity` is not a care event; it may feed a new assessment, which can only *raise* concern automatically (L7, L10). Lowering requires L4 or a reviewed rule (L9 guard).
- C4 Coverage loss cannot reduce a credible safety concern — `COVERAGE_LOST` is a separate case; I5.
- C5 Scoped verification resolves only its scope — L4 vs L5.
- C6 New material evidence may reopen — L7, keyed on known-at time so late data reopens correctly and historical as-of views of the case are unchanged.
- C7 Supersession/cancellation cannot bypass obligations — L8 inheritance, L9 guard.
- C8 Traceability — immutable event rows with basis ids and policy versions; erasure is the only removal and leaves a tombstone.

## 5. Decisions needed from the owner and from professional care review

| # | Question | Why engineering cannot decide it |
|---|---|---|
| Q1 | Values of `verification_deadline` per action class (and whether one exists for `REVIEW`) | Clinical/care timing; not inferable from demo cases |
| Q2 | What happens when an `URGENT_VERIFY` case lapses (L6): who is escalated to, by which channel, how often | Escalation protocol and contact preferences need a reviewed conflict policy (Spec §10) |
| Q3 | Which `source_kind` values may resolve which action classes (e.g. may a resident's own report resolve `URGENT_VERIFY`?) | Care practice and resident autonomy |
| Q4 | Which evidence counts as *material* for reopening (L7), and whether corrections of relied-on evidence always reopen | Policy; affects alert burden |
| Q5 | Whether a resolved case may be reopened by evidence about the same period that arrives much later, and for how long | Retention and burden trade-off |
| Q6 | Whether `ACKNOWLEDGED` cases without verification should escalate after a time | Care policy |
| Q7 | Whether notification `ACKNOWLEDGED` may be recorded as a care `acknowledge` automatically, or only by explicit user action | User-interface and accountability choice |
| Q8 | Under which reviewed rules (if any) `CANCELLED_BY_POLICY` may close `URGENT_VERIFY` (L9) | Safety policy |
| Q9 | How erasure interacts with care-case history (what minimal audit metadata may lawfully remain) | Governance and law; not decided here and no compliance claim is made |

## 6. Differences from `implementation-plan.md` §3.9

- Adds L2/L3 from `REOPENED` (the plan had no path out of `REOPENED`).
- Adds L6 from `OPEN`/`ACKNOWLEDGED` (the plan's only `UNRESOLVED` route was from `VERIFYING`).
- Makes L8 open the successor case in the same transaction and states inheritance for every open safety obligation, not only "open urgent actions unless a policy rule ends them".
- Makes L9's prohibition explicit for coverage loss and absence of alerts, not only "a later weak sensor signal".
- Adds L10 (escalation inside an acknowledged case opens a new case) and L11 (closed cases immutable).
- Keys reopening on known-at time, matching the store's as-of semantics.
