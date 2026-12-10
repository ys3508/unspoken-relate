# Phase 3 Temporal Memory and Gate 1 integration — independent audit

Date: 2026-12-09. Auditor: Devin. Reviewed: `v2/gate1-integration` at `b49062ee4c25ad74807818563ec609c32dc92025` (integration of the Phase 2 audit `a46db94`, the closure `592340f` and Phase 3 `91125f1`). Review branch: `v2/gate1-review`, in a separate worktree. The owner's main working copy and its untracked files were not touched.

Companions: [temporal-memory-remediation-report.md](temporal-memory-remediation-report.md), [gate1-interface-readiness.md](gate1-interface-readiness.md).

## 1. Scope, sources, budget

Read: `docs/v2/review/gate1-integration.md`, the temporal-memory implementation report and scenarios, the Phase 2 readiness gate and risk register, `src/unspoken/memory/`, `src/unspoken/observability/` (closure changes: `watch.py`, `requests.py`, `revision.py`, engine), `tests/v2/test_memory.py`, `_mem.py`, and the parts of `test_closure.py` and `test_observability_review.py` used. Owner design rulings (the brief, §6) applied as given.

**Not read:** the owner's local design specifications (`docs/v2_update/…`). The integration document says one was used for requirements I could not read. I make **no claim of conformance** to them. No conflict arose that needed them.

Testing budget, as instructed: no full suite, no full mutation run, no re-run of the reported totals. Targeted reproductions on real stores (Relate, and a SQLite control replayed from the same journal); targeted test modules where a change touched shared fixtures; targeted mutants for new logic only. Each run and its purpose is in the remediation report §3.

## 2. Previous remediation after integration

| Phase 2 fix | Survived? | Evidence |
|---|---|---|
| OBS-R01 unplaced channel | Yes, made stricter by the closure (only `ok`/`partial` places a channel). Now stricter again by the placement ruling (G1-R03) | `test_observability_review` 31 OK; new `PlacementTrust` |
| OBS-R02 bad records block negatives | Yes in Phase 2. **Not carried into memory**: G1-R01 | — |
| OBS-R03 lineage, R04 explain | Yes. R04 extended with `pending_revision` | review tests OK |
| OBS-R05 independent verification | Yes, fails closed (`logic.verifies`) | unchanged |
| OBS-R06 version-then-window, and every query through `_sel()` | Yes, as required by the Phase 2 integration note | `test_closure.Gate1Integration.test_the_second_version_query_respects_known_by` (in the 106-test targeted run) |
| OBS-R07 schema mismatch named; R08 generic erasure | Yes. Generic erasure covers `MonitorRequest`, `ObservationAssessment`, `Feature`, `RoutineVersion`, `ChangeRecord` (all active, all carry `scope_id`) | Probe: erase, then rebuild from the journal, leaves 0 derived nodes of home-a and 0 `home-a` bytes in any file, with an active **and a retired** memory request |

## 3. Findings

Classes: (1) Gate 1 blocker; (2) interface must stabilise before TRACE; (3) can be deferred; (4) production-only.

| ID | Sev | Class | Finding | Status |
|---|---|---|---|---|
| G1-R01 | P0 | 1 | An invalid, declared-missing, imputed or suspect record inside verified time left a day **eligible**, so its counts entered baselines and monitoring | Fixed |
| G1-R02 | P1 | 1 | `room_share`: one verified day with no detection made every key undefined. The baseline was `established` with **no interval**, and every later day read `within_reference`. A day with every key undefined counted as an eligible within-reference day | Fixed |
| G1-R03 | P0 (owner ruling) | 1 | A `source_reported` placement established verified coverage and placed the channel for its detections | Fixed |
| G1-R04 | P1 (owner ruling) | 1 | A channel registered at runtime without `available_at` became known at every historical cut-off | Fixed |
| G1-R05 | P0 | 1 | Knowledge horizon could be decorative: reads are bounded by `recorded_at <= known_by`, versions cite `knowledge_seq`. With a clock that repeats or steps back, an entry before the cited position can be outside the read | Fixed |
| G1-R06 | P1 | 1 | An approval was accepted for a candidate with an **open** (pending, in-flight or parked) change, giving an `active` approval of a version about to be revised | Fixed |
| G1-R07 | P2 | 1 | An approval filed under another household raised `AccessDenied` in the worker and parked the change, instead of being refused | Fixed |
| G1-R08 | P2 | 4 (partly fixed) | Any `approver_role` was accepted, including `system`: the producer could approve its own candidate. Approver authority is not authenticated | `system` refused; authentication open |
| G1-R09 | — | test quality | Mutant "MEM revised candidate keeps its approval active" was caught only by a `KeyError` | Semantic assertion added |
| G1-R10 | P2 | 2 | Memory objects keep evidence roles only as properties (`source_ids`, `summary_ids`, `baseline_id`, `candidate_id`); typed role edges exist for observation assessments only | Open (TRACE decision) |
| G1-R11 | P2 | 3 | A detection that conflicts with an explicit negative at the same moment (Phase 2 status `unresolved`) is still counted by memory if it lies in verified time. Found by code reading; not reproduced end to end | Open |
| G1-R12 | P3 | 3 | Each change recomputes a request's baseline and change record from stored summaries; cost grows with days per request. `Ingestor._has_evidence` scans the journal for every channel offer | Open (measure) |
| G1-R13 | P3 | 3 | Relocation is inferred only for a channel that served the space in the reference period; composition context is read only from one predicate | Documented by the implementer |

Verified correct (no finding): verified zero stays distinct from missing (`completeness none`, `values None`); partial coverage is never eligible; household-only memory (resident attribution abstains); device failure and relocation are classified, never departures; a correction that moves a detection from D14 to D13 revises both days (v2 each, 7→6 and 7→8) and leaves D12 unchanged; the reference baseline is never rewritten; a revised candidate deactivates the approval (`inactive`, `candidate_revised`, naming the approved version); pending memory is withheld; `room_transitions`, `time_of_day` and `room_share` compute as documented and classify per key (now pinned).

## 4. Findings in detail

### G1-R01 (P0) Unusable records entered baselines

- **Where:** `memory/engine.py` `MemoryEngine.day()` (baseline: per-space `unusable` held only `unavailable` segments) and `memory/logic.py` `summarise_day` (`eligible = completeness == "complete"`).
- **Reproduction:** full 16-day world. An `invalid` record on D03 and an imputed negative on D04, both inside verified coverage, gave `eligible=True, completeness=complete, values={'count': 6.0}` and `{'count': 8.0}`, with `reasons=[]`.
- **Root cause:** Phase 2 reports such records in `counts` (`invalid`, `declared_missing`, `unusable`) and refuses a negative (OBS-R02), but the capability stays `verified_available`. Memory derived eligibility from verified time only.
- **Downstream:** baselines, sustained-change detection, and so any Phase 5 decision or Phase 6 hypothesis built on them, would rest on record sets the system itself marked as unclean.
- **Fix:** such a day lists `records_<kind>` as unusable for that space. A day with any unusable entry is never eligible; it is classified `incomplete_sensing`. Values are still reported descriptively.
- **Test:** `UnusableRecordsAreNotBaselineValues` (4 kinds; Relate and SQLite). **Mutants:** G1-R01 ×2.

### G1-R02 (P1) An empty baseline was "established"

- **Where:** `memory/logic.py` `baseline`, `classify_day`.
- **Reproduction (pure rules):** 9 days of `{kitchen: 0.6, hall: 0.4}` plus one verified day with no detections gave `established`, `intervals {}`. Five monitoring days entirely in the kitchen gave `no_sustained_change`. A monitoring day with `{}` was classified `within_reference`.
- **Fix:** each key needs `need` defined days of its own. If no key qualifies, the status is `insufficient_history` with `undefined_keys`. A day whose every key is undefined is classified `value_undefined` and is not counted as an eligible day.
- **Test:** `UndefinedValuesDoNotDisableComparison` (3 tests, including the first tests of `time_of_day` and `room_share` classification). **Mutants:** G1-R02 ×2.

### G1-R03 (P0, owner ruling) Placement trust

- **Where:** `observability/logic.py` `_placement_in` (`verified = verification_state != "unverified"`).
- **Ruling:** `source_reported` is not independently verified placement. It may be context, but must not establish verified coverage or an unconditional spatial fact.
- **Fix:** only `independently_verified` placements are verified. A reported placement in the space leaves the segment `unknown` (`verified_placement` missing). The channel is not placed for detections, and the placement stays in `coverage_basis_ids` as context. The synthetic fixtures (`_obs.place`, `_mem.place`, both demo JSONL files) now declare `independently_verified` placements. That keeps their intended meaning: they described installed, checked sensors.
- **Test:** `PlacementTrust` (Relate and SQLite). **Mutant:** G1-R03.
- **Open:** who may record `independently_verified` for a placement, and with what provenance, is not modelled. The state is taken as recorded. This is consistent with keeping context-fact verification fail-closed, but placement provenance needs the same contract before real data.

### G1-R04 (P1, owner ruling) Runtime registry known-at

- **Where:** `store/ingest.py` (the closure accepted a channel without `available_at` at any time and treated it as known at every cut-off).
- **Fix:** a channel without `available_at` is accepted only in the release's **initial registry**, which ends with the first accepted evidence record of that release (observation, coverage, device status, placement, context fact or label). Later it is rejected with `registry_known_at_required`. Re-offering an already registered channel is unaffected (duplicate or conflict). Test worlds now load registry records first (`S.registry_first`), and the memory demo fixture was reordered the same way.
- **Test:** `RegistryKnownAt` (rule, duplicate, `View.channels(as_of)` and a positive control). **Mutant:** G1-R04.

### G1-R05 (P0) Knowledge horizon could be decorative

- **Where:** `journal/journal.py` `Journal.now()`; consumers `watch.Match.known_by` (`recorded_at` of the change's fact), `View(known_by)`, and the stored `knowledge_seq`.
- **Root cause:** what is read is bounded by recorded time; what is cited is the journal position. They agree only if recorded times strictly increase with position. The journal took the clock as given. A wall clock stepped back by NTP, or two entries in one tick, breaks this. A version could then cite position N while its read missed entry N−1. The pending-revision rule (closure A2) then treats change N−1 as "already read" (`seq <= knowledge_seq`) and serves the answer as current.
- **Reproduction:** a clock yielding 10, 10, 5, 12, 12, 3 s. The baseline journal recorded those times as given, so the time bound and the position bound disagree.
- **Fix:** `Journal.now()` returns a time strictly after the last entry's. Then `recorded_at <= T` selects exactly the prefix of the journal up to the matching position, and `knowledge_seq` is a faithful citation.
- **Test:** `KnowledgeHorizon`. **Mutant:** G1-R05.
- **Limitation:** journals already written with repeated or backward times are not rewritten. None exist outside temporary test stores.

### G1-R06 to R08 Approval and activation

- **R06:** after a change on the candidate's days was parked (the candidate reads `pending_revision`), an approval of the candidate version produced an active approval (`('pending_revision', 'active')`). **Fix:** `approve()` refuses `approval_target_pending` while any open change can revise the target. This uses the same rule (`_pending`) as reads.
- **R07:** an approval with subject home-b naming home-a's candidate failed in the worker (`AccessDenied`) and parked the change. **Fix:** refused as `approval_scope_mismatch`; nothing is parked.
- **R08:** `approver_role="system"` or `"resident"` activated an approval. **Fix (partial):** `system` is refused (`approval_by_producer`): the process that produced the candidate cannot approve it. Other roles are *recorded, not authenticated*. Per the owner's ruling, no authority is inferred from a role name. Approver authentication is a production blocker.
- **Tests:** `ApprovalAndActivation` (3, plus a positive control). **Mutants:** G1-R06, R07, R08.

### G1-R09 Mutant caught by error

With the mutant applied, `test_m16` failed with `KeyError: 'activation'`: the approval was presented as withheld. The test now first asserts `freshness == "current"` and `activation != "active"` for the approval after the candidate's revision, so the mutant fails on a semantic assertion. Result: see the remediation report §3.

## 5. R09–R14 reconciliation (after integration and this audit)

| Item | State at `b49062e` | After this audit |
|---|---|---|
| R09 registry known-at | Fixed for channels with `available_at`; channels without it treated as always known | Owner ruling enforced: only the initial registry may omit it (G1-R04). Decommissioning (`valid_to`) still absent |
| R10 pending blocks current | Fixed (closure A2), also in memory reads | Unchanged; now also blocks approvals (G1-R06) |
| R11 failed discovery and parked change | Fixed (parked changes keep answers withheld) | Unchanged; there is no operator surface for parked changes (class 3) |
| R12 historical values vs current fitness | Fixed (`historical` plus `current_freshness`) | Unchanged |
| R13 durable requests | Fixed for journalled requests; ad hoc answers not durable by design | Erasure plus rebuild verified to restore neither active nor retired requests |
| R14 knowledge horizon | `knowledge_seq` on every version | Made faithful by monotonic journal time (G1-R05) |
