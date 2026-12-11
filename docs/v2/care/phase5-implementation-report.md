# Phase 5: Care Decision & Belief Revision — implementation report (provisional)

Branch `v2/care-decision`, based on Phase 4 TRACE `4e610d9` (which includes the Gate 1 closure `b21503d`).
Synthetic development only:
- Every policy is `synthetic_development` and every actor is `synthetic_unauthenticated`.
- Notifications stay in a sandbox; nothing is sent.
- No threshold here is clinical, and nothing here supports a claim of clinical efficacy.

Status: implemented and provisionally verified. Devin's Phase 4 delta review, the Gate 2 integration run and the owner rulings listed in section 9 are still pending.

## 1. What is implemented

| Capability | Code | Tests (`tests/v2/test_care.py`) |
|---|---|---|
| Care request (`MonitorRequest`, `care_decision`) naming a policy and its source requests | `contracts/records.py`, `store/schema.py` | all |
| Decision versions: action classes RECORD, REVIEW, URGENT_VERIFY, COVERAGE_LOST, ABSTAIN, each with rules, exact basis versions and the spaces a verification must cover | `care/policy.py` `decide()`, `care/engine.py` `decide()` | `Decisions.*` |
| ABSTAIN as a decision with reasons (never a default) | `policy.decide` | `test_abstain_is_a_decision_with_reasons_not_a_default` |
| Unknown or non-admitted policy fails closed: no decision is written | `policy.resolve`, `engine.decide` | `test_unknown_policy_fails_closed_with_no_decision` |
| Care cases per (episode, class); versioned history including refused acts | `care/engine.py` `_reconcile`, `apply_event`, `case_history` | `Lifecycle.*` |
| Lifecycle L2–L9, L11 and invariants I1–I5 | `care/lifecycle.py` | `Lifecycle.*`, `Revision.*` |
| Notification lifecycle, separate from cases: QUEUED → SENT → DELIVERED → ACKNOWLEDGED, or FAILED | `lifecycle.apply_notification_event` | `test_notification_delivery_and_acknowledgement_never_move_the_case` |
| Synthetic authority model | `care/authority.py` `authorise()` | `Lifecycle.test_unauthorised_*`, `ApproverAuthority.*` |
| Placement verification provenance | `care/authority.py` `placement_status()`, `PlacementVerification` label | `test_source_reported_placement_*`, `test_a_fixture_assumption_*` |
| Baseline approval needs `approve_baseline` authority; an approval never carries forward | `memory/engine.py` `approve()` | `ApproverAuthority.*`, `test_memory` M06/M16, `test_gate1_review` R06–R08 |
| Belief revision through the existing worker | `observability/revision.py` `_after`, `care/revision.py` | `Revision.*` |
| Pending-revision read protection | `care/engine.py` `_pending`, `read()` | `test_late_evidence_*`, `Trace.test_a_pending_*` |
| Historical as-known-at reads | `care/engine.py` `read(as_of=…)` | `test_late_evidence_*`, `test_historical_decisions_know_nothing_later` |
| TRACE lineage and receipts for decisions, cases and notifications | `trace/lineage.py` ROLE, `trace/receipt.py` | `Trace.*` |
| Read contract 0.2, care examples, command interface | `trace/api.py`, `schemas/read-0.2-provisional.schema.json`, `docs/v2/care/command-interface.md` | `test_trace.ReadContractExamples` |

## 2. Separation of the four dimensions

- **Epistemic state** stays in the inputs: assessment `status`, ChangeRecord `status`, `uncertainty_reasons`. A decision cites these by exact version and never rewrites them.
- **Care action** is the `DecisionVersion`: `action_classes`, `actions`, `abstain_reasons`, `limitations` and `placement_basis`.
- **Care lifecycle** is the `CareCase` versions. A case follows a decision version (`DECIDED_BY`), but a newer decision never makes a case's history stale.
- **Notification lifecycle** is the `Notification` versions, in the sandbox only. No notification event touches a case (I1).

## 3. Contracts

### 3.1 Authority (owner ruling, synthetic)

A `ConsentGrant` (ingest `authority_grant`) holds:
- `actor_id` and `actor_role`;
- the household (`scope_id`);
- `operations`, one or more of: approve_baseline, acknowledge, verify, record_outcome, cancel_by_policy, verify_placement, record_notification;
- `effective_from` and `effective_to`;
- `state`: active or revoked;
- `authentication: synthetic_unauthenticated`, always.

An act is authorised only by a grant that meets all of these:
- known when the act was reported;
- for the same household;
- active as known at that time;
- names the operation;
- effective when the act happened.

Refusal codes:
- `system_cannot_authorise_itself`: reserved ids `system`, `unspoken`, `engine`;
- `no_grant_for_actor`, `grant_revoked`, `operation_not_granted`, `grant_not_effective`;
- `grant_scope_mismatch`: kept in the pure function. In practice grants are read per household, so another household's grant yields `no_grant_for_actor`.

How refusals and revocations behave:
- A refused care act is stored as a case version with `applied: false` and the code. The case state does not change.
- A revocation is a correction (`supersedes_version`) that may only change `active` → `revoked`. It is effective from its own `available_at`; earlier acts keep the authorisation they had.

Grants are linked by `AUTHORISED_BY`, not `DEPENDS_ON`, so a revocation never makes earlier acts stale.

Baseline approval:
- needs `approver_id` and an `approve_baseline` grant;
- names an exact candidate version (Gate 1 rule);
- is not carried forward to a revised candidate (M16).

### 3.2 Placement verification provenance (owner ruling)

A `PlacementVerification` (ingest `placement_verification`) records:
- the household;
- the placement it names, by logical id, linked by a `VERIFIES` edge to the current placement version;
- channel, room, method and verifier;
- `source_evidence`, optional;
- `valid_from` and `valid_to`;
- `available_at` (knowledge availability);
- `state`: active or revoked.

A placement counts as `independently_verified` for a decision only through a verification that:
- matches the placement's channel and room;
- is valid at the time asked about;
- was available by the decision's cut-off and recorded by its knowledge horizon (nothing later leaks in);
- uses a real method;
- comes from a verifier who held `verify_placement`.

How other evidence is treated:
- A placement's own `verification_state` or `source_role` alone establishes nothing. The base fixtures say `independently_verified` and are still treated as `unverified`.
- `synthetic_fixture_assumption` is reported as `fixture_assumption`, with the limitation `placement_is_synthetic_fixture_assumption`. It is never called verified, and it is admitted only in SYNTHETIC_LAB stores.

### 3.3 Policy `synthetic-care@0.1` (`care/policy.py`, `care_policy()` endpoint)

| Class | Rule | Basis |
|---|---|---|
| URGENT_VERIFY | The synthetic help-signal property is `supported` | The assessment and its supporting observations; the spaces form the case scope |
| COVERAGE_LOST | Capability is unknown, unavailable or partial; or memory days were lost to sensing (device failure, relocation, incomplete sensing) | That input |
| RECORD | `not_detected` under verified coverage, with every placement independently verified (or a labelled fixture assumption); or an ordinary detection, with the limitation `detection_is_not_a_safety_conclusion` | That assessment |
| REVIEW | A ChangeRecord shows `observed_pattern_change`; an approved comparison counts only while active | That record |
| ABSTAIN | No substantive class | `abstain_reasons`: unverified placement, unresolved reasons, memory not assessable, unanswered or unavailable sources |

Rules that apply across classes:
- Cases are opened only for URGENT_VERIFY, REVIEW and COVERAGE_LOST.
- Only `direct_observation` or `clinical_confirmation` can resolve URGENT_VERIFY. A resident report cannot.
- Any cancellation of URGENT_VERIFY is refused (Q8).
- `synthetic-care@0.1-lapse` adds a verification deadline for REVIEW only. No time limit is invented: a lapse is an explicit, authorised event.

## 4. Revision behaviour (reuses the Phase 2/3 machinery)

Phase 5 does not add a second revision engine. It plugs into the existing worker:

- **Inputs change.** When the worker writes a new version of a source answer (an observation assessment or ChangeRecord), the new `after` hook recomputes only the care decisions whose sources include that request, in the same transaction.
  - If the recomputed decision is unchanged, nothing is written.
  - Care requests recorded later in the journal than the triggering fact are not visible to that pass.
- **Placement verification or revocation.** Only the decisions whose input assessments cite that placement are recomputed.
- **Care events.** Each moves, or is refused by, exactly one case. Notification events move exactly one notification.
- **Reconciling cases with a new decision:**
  - The class is still recommended: the case gets a `decision_revised` version and keeps its state.
  - The class is dropped: REVIEW and COVERAGE_LOST become `SUPERSEDED`, with a `successor` naming the decision that dropped them. URGENT_VERIFY stays open (I2), recording `decision_no_longer_recommends`.
  - A RESOLVED or UNRESOLVED case is `REOPENED` (L7) only when the new decision cites input versions the case had not seen and that were known after it closed. Each reopen queues a new sandbox notification.
- **Ordinary motion never resolves anything.** It can only change the decision (for example, RECORD `detection_recorded`). Cases close only through authorised care events.

Concrete results from the tests:
- A late help signal revises `care-a` from v1 to v2. A second care request in the same household (`care-k`, kitchen only) keeps its version.
- 25 late kitchen detections revise the REVIEW decision until REVIEW drops. The case then names the first decision version without REVIEW as its successor.

### Freshness

| Read | Pending when | Result |
|---|---|---|
| Decision | One of its observation inputs is pending (Phase 2 rule), a memory input is pending (Phase 3 rule), or a placement verification waits in the queue | `pending_revision`, `withheld_values: true` |
| Case | A care event naming it waits, or its decision is pending | Same |
| Notification | A notification event naming it waits | Same |

A historical read (`as_of`) returns the versions with cut-offs up to that time, labelled `historical: true`, with today's standing in `current_freshness`.

## 5. TRACE integration

New roles in `trace/lineage.py`:
- `ACTION_BASIS`, `DECIDED_BY` and `FOR_DECISION` count as `derived_input` and are followed;
- `APPLIED_EVENT` counts as `reported_event`, contributing but labelled as reported, not observed;
- `AUTHORISED_BY` counts as `authority`: cited, never followed.

`DecisionVersion`, `CareCase` and `Notification` are derived labels. Every one carries:
- `policy_id`, `policy_version`, `policy_status`, `policy_hash`;
- `cutoff_utc`, `known_by_utc`, `knowledge_seq`;
- `request_id`, `trigger`;
- `computed_at_utc`, the real time, separate from the knowledge time.

Receipts remain computed on demand; no receipt JSON is persisted (owner ruling). A decision receipt names:
- the exact input versions, and the observation behind the urgent class as `direct_support`;
- the policy version and hash;
- its current standing.

Erasure and authorisation behave as in Phase 4: another household's inputs are withheld and only counted; erased inputs are never shown.

## 6. Interface changes (to tell Codex and Devin)

- Graph schema `unspoken-graph/2` → `/3`. Synthetic stores are rebuilt from the journal; there is still no in-place migration.
- Ingest `unspoken.ingest/1` gains the entity types `authority_grant`, `placement_verification` and `care_event`, and new request fields. `schemas/ingest-1.schema.json` is regenerated.
- **Breaking change:** `baseline_approval` now requires `approver_id` and a matching `approve_baseline` grant. Approvals without one are refused with `approver_not_authorised:<code>`.
- Read contract `unspoken.read/0.1-provisional` → `0.2-provisional`:
  - new endpoints `care`, `care_case_history`, `care_policy`;
  - `care_decision` is no longer listed as not implemented;
  - schema `schemas/read-0.2-provisional.schema.json`;
  - examples 19–26, generated by the real engines. Examples 01–18 changed only in the contract id and the real `computed_at`.
- Commands are ingest records only: `docs/v2/care/command-interface.md`.
- Revision worker extensions may now define `after(change, scope, nodes)`. Existing extensions are unaffected.
- A request change that no extension handles and that is not an observation question is now completed with log `no_handler`. Before, it failed with KeyError.

## 7. Verification

### 7.1 Testing on in-memory Relate (measured)

Feasibility check, run before the broad work on the same 37 tests (`test_memory` and `test_trace`):

| Mode | Wall time | User CPU | Max RSS | Result |
|---|---|---|---|---|
| File store | 109.1 s | 87.9 s | 67.7 MB | All OK |
| In-memory Relate | 104.4 s | 97.3 s | 63.3 MB | All OK |

In-memory mode is only about 4% faster:
- A single run is CPU-bound in Relate query execution. In one world build, 4712 `execute` calls took 2.54 s of 2.85 s.
- The earlier claim that disk I/O was the bottleneck holds at most under 4 parallel jobs (fsync contention), not for single runs.
- The real lever is fewer queries per pass (batching). That is a store optimisation and was not done here.
- Journal I/O remains: the journal is a file in both modes.
- Production defaults are unchanged.

In-memory Relate is now the test default (`UNSPOKEN_TEST_STORE=memory`). Classes that need real files are pinned to the file store with `@S.file_store`:
- `test_store` (all classes);
- erasure byte checks, restart, kill and compaction;
- store/journal pairing and the on-disk schema check.

Phase 5's erasure and rebuild tests use the file store explicitly.

### 7.2 Results

All runs: Python 3.14, macOS, one process.

| Run | Code | Result | Wall time |
|---|---|---|---|
| V2 suite except `test_store`, in memory, on the Phase 5 code before pinning | working tree | 282 run; 268 OK. 13 failures need files (all pass on the file store, below); 1 failed because the read schema was renamed during the run | 436 s |
| `test_store` on the file store | same | 30 OK | 42 s |
| The 13 file-dependent tests on the file store (24 tests including their classes) | same | 24 OK | 47 s |
| After pinning, examples regenerated: test_care, test_trace, test_memory, test_gate1_review, the pinned classes and test_store, in memory mode | final code before mutants | 156 OK | 382 s |
| Phase 5 mutants (13, targeted at `test_care`) | see 7.3 | see 7.3 | see 7.3 |

### 7.3 Mutants (13, area `CARE`, targeted at `test_care`, in-memory Relate, 2 workers)

| Run | Code | Result | Wall time |
|---|---|---|---|
| All 13 | `4e610d9` + the uncommitted Phase 5 tree. Its product code is identical to `eb296ac`; only test assertions and docs differ | 11 caught by a failing assertion; 1 error-only; 1 missed | about 42 min. The 2 non-caught mutants also ran the full suite (314 tests, about 10 min each), as the runner requires |
| The 2 affected, rerun | `eb296ac` (clean) | 2/2 caught by a failing assertion; unmutated baseline `test_care` 31 OK | 77 s baseline + 92 s |

The error-only and missed results, and how each was closed:
- **Error-only: "any outcome source resolves urgent verify".** The resolved case had no `refusal` field, so the test raised `KeyError` instead of failing. The test now reads the field with `.get` and asserts the whole tuple (state, applied, refusal), so the wrong resolution fails as an assertion. The check itself is unchanged.
- **Missed: "unverified placement counted as verified".** This was a real test gap: no test had an assessment whose coverage basis cites no placement at all. Added `PolicyRules.test_not_detected_with_no_placement_in_the_basis_is_not_recorded`.

Each mutant breaks one Phase 5 rule:
- acknowledgement resolves the case;
- any outcome source resolves URGENT_VERIFY;
- partial verification resolves the whole case;
- URGENT_VERIFY can be cancelled by policy;
- the system authorises itself;
- a revoked grant still authorises;
- an unverified placement counts as verified;
- an unknown policy falls back to a default;
- a pending input is served as a current decision;
- new evidence does not revise decisions;
- a closed case never reopens;
- baseline approval ignores authority;
- an applied care event is not traced.

## 8. Known limitations

- **Single resident level:** decisions are household-level. Resident attribution is still unavailable (Phase 2/3 limit).
- **URGENT_VERIFY drop path:** the case staying open when its class is dropped is implemented but has no scenario test. No synthetic input currently withdraws a supported help signal (observation corrections are not modelled for this).
- **Future-verification guard:** there is no dedicated test that a verification recorded after a decision's horizon is ignored. The code filters by `recorded_at_utc ≤ known_by`.
- **Revision cost:** `after_inputs` recomputes every care request of the household whose sources were touched, reading all of the household's requests. That is fine at synthetic scale and not measured at scale.
- **Notification acknowledgement:** this is never a care acknowledgement (Q7 open).
- **UNRESOLVED urgent cases:** these carry an obligation but have no escalation rule (Q2 open).
- **Authority is in-process only:** as in Phase 0–1, code in the same process can bypass the gateway. Synthetic grants are not authentication.
- **Coverage scope:** COVERAGE_LOST from memory uses the memory request's spaces. A coverage case's scope is that of the input that raised it.
- **Environment:** Python 3.14 and macOS only.

## 9. Open owner questions (from the lifecycle review, still open)

- **Q2:** escalation of an UNRESOLVED URGENT_VERIFY.
- **Q7:** whether a notification acknowledgement may count as a care acknowledgement.
- **Q8:** a reviewed cancellation rule for URGENT_VERIFY.
- Who, beyond the synthetic roles, may hold `verify_placement`, and with what methods.
- Whether `effective_to` should end open cases' authorisations or only new acts (now: only new acts).

## 10. Gate 2 readiness

Ready for Devin's Phase 4 delta review and Phase 5 review, with these entry points:
- **Code:** `src/unspoken/care/`, and the `_after` hook in `observability/revision.py`;
- **Tests:** `tests/v2/test_care.py`, area `CARE` in `mutation_check.py`;
- **Interface:** `docs/v2/care/command-interface.md`.

Not yet done for Gate 2:
- the full V2 suite plus the full mutation campaign on one frozen tree;
- Phase 6 integration;
- the owner rulings in section 9.
