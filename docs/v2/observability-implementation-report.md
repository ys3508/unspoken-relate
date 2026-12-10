# V2 Phase 2 — Observability Engine: implementation report

Date: 2026-12-09. Branch `v2/observability`, based on Devin's reviewed foundation `6e27f7c` (owner approval given in the session that produced this branch). Specification: `observability-engine-spec.md` 0.1-draft (ChatGPT, 2026-12-09), held by the owner in `docs/v2_update/` and not committed with this branch. Synthetic data only; no model, no real participant data, no CASAS file, no notification, no hidden evaluation material.

The engine answers three questions separately, for one household, property, space, window and knowledge cut-off:

| Question | Answer | Vocabulary |
|---|---|---|
| What was recorded? | Observation result | `detected`, `not_detected`, `no_record`, `invalid` |
| What could the system observe there and then? | Capability, per segment and summarised | `verified_available`, `partial`, `unavailable`, `unknown`, `not_applicable` |
| What does that evidence support? | Proposition status | `supported`, `contradicted`, `unresolved`, `independently_verified`, `superseded` |

Communication (heartbeat, link) and data completeness are reported beside them as auxiliary fields; they never raise capability on their own.

## 1. What was built

| Module | File | What it does |
|---|---|---|
| Coverage resolver, reducer, propositions (pure) | `src/unspoken/observability/logic.py` | Splits the window at every placement, coverage and device-status boundary; capability per channel and segment from measurement coverage, placement and completeness; channel combination (`union` or `all`, declared by the caller); window summary; observation reducer; predicate rules |
| Engine | `src/unspoken/observability/engine.py` | `WindowRequest`; reads through `View` with the caller's grant; `evaluate` (as-known-at, no write), `assess` (persist a new version only when the answer changed), `stored`, `history`, `explain`, `coverage`, `monitoring_summary` |
| Revision worker | `src/unspoken/observability/revision.py` | Claims changes from the durable queue; finds affected assessments by dependency (`DEPENDS_ON`, including the version a correction replaces) and by scoped watch (household, property, window overlap, space when the channel's placement is known); recomputes only those; writes new versions and completes the change in one transaction; on failure gives the change back and marks the affected assessments stale |
| Walkthrough | `src/unspoken/observability/demo.py`, `fixtures/synthetic/observability-day/` | `python -m unspoken.observability.demo`: real engine, real stores, temporary files |
| Tests | `tests/v2/test_observability.py`, `tests/v2/_obs.py` | Section 4 |
| Mutants | `tests/v2/mutation_check.py` (13 added, prefixed `OBS`) | Section 5 |

Logical-spec names map to code as follows: `assess_window` → `Engine.assess` / `Engine.evaluate`; `get_coverage` → `Engine.coverage`; `get_observations` → the `ids` and `counts` of an evaluation; `explain_observation` → `Engine.explain`; `affected_windows` → `Reviser.affected`; `monitoring_summary` → `Engine.monitoring_summary`.

## 2. Contract and schema changes

All additive. No V1 file, manifest, specification or answer key was changed.

| Change | Where | Why | Compatibility |
|---|---|---|---|
| Ingest entity `placement` (`channel_key`, `spatial_scope`, `extent` full/partial/unknown, `valid_from`, optional `valid_to`, `available_at`, `availability_basis`, `verification_state`, `source_role`) | `contracts/records.py`, `enums.py`, `schemas/ingest-1.schema.json` | Spatial scope did not exist; spec §5.1 | Existing records and journals validate unchanged; contract id stays `unspoken.ingest/1` |
| Ingest entity `device_status` (`dimension` communication/completeness, `state` ok/failed/unknown, `basis`, interval, `available_at`) | same | A heartbeat could not be told apart from measurement validity; spec §7.1 | Same |
| Ingest rule: `device_status` with `state=ok`, and a verified placement, cannot be known before its interval ends / starts | `store/ingest.py` | Same reasoning as AUD-15 for coverage | New records only |
| Graph schema `unspoken-graph/1` → `/2`: `Room`, `Placement`, `DeviceStatus` and `ObservationAssessment` active; edges `PLACED` (Channel→Placement), `IN_ROOM`, `CONTAINS` (Household→Room), `HAS_STATUS` (Channel→DeviceStatus), `ASSESSES` (ObservationAssessment→Scope) | `store/schema.py`, `__init__.SCHEMA_VERSION = 2` | Relate must carry placement, capability evidence, dependencies and versions as graph structure; spec §5.7 | A `/1` store is refused at open (no in-place migration). Migration path: rebuild from the journal, which is unchanged |
| `View`: an instant event exactly at a window's start now belongs to that window | `store/view.py` (`_overlaps`) | The query `event_end > from` dropped it, contrary to half-open `[start, end)` (spec §6) | Interval results unchanged; only instants at the boundary are now returned |
| `View.placements`, `View.device_status` | `store/view.py` | New reads, same as-of rules and read log | Additive |
| `Store.edges_from` (lineage read under the same checks as `get`), `Store.mark_stale_ids` (mark named derived nodes stale) | `store/base.py` | `explain` must not reach the backend directly (readiness condition 1); a failed revision must mark the assessments it could not recompute, which have no dependency on the new fact | Additive |
| Erasure also removes a subject's rooms, placements, device statuses and observation assessments | `governance/privacy.py` (`_subject_nodes`) | New labels hold subject data | Covered by a test |

`AssessmentVersion` is left as it was (declared, used by the foundation tests). `ObservationAssessment` is a separate label with required fields, so the store enforces the assessment contract.

## 3. Decisions taken in code that need owner review

1. **Measurement validity is a coverage record; communication and completeness are device-status records.** `verified_available` for a channel segment needs all three: a `verified_available` coverage record, a placement in the requested space with `extent=full` and a verification state other than `unverified`, and a completeness record `ok`. Anything missing makes the segment `unknown` and is listed in `missing_requirements`. Heartbeats never count.
2. **`partial`** is given only for documented partial coverage: a `partial` coverage record or a `partial` placement extent, with complete receipt.
3. **Window summary** follows spec §7.2's proposed rule; segments with no applicable channel are `not_applicable` only if no channel in the household detects the property; if channels exist but none is known to be in the space, the segment is `unknown` (`channel_in_scope` missing).
4. **Combination of channels** is declared per request (`union` default, or `all`); two channels are never assumed to cover the same space.
5. **`no_record` in an ingested observation** is treated as the source declaring missing data: it adds `source_not_collected` and never supports a negative.
6. **Observations with quality other than `ok`** (imputed, suspect) support nothing; they are counted as `unusable`.
7. **Resident predicates** (`resident_inactive`, `resident_location_now`, `resident_safe`, `fall_occurred`, `health_concern`) always return `unresolved` with `attribution_unknown` in this phase; household detections are kept as context, never as support.
8. **`independently_verified`** for `detected_in_scope` needs a context fact with that predicate, the space as its value, `verification_state=independently_verified`, valid inside the window. A verified report that contradicts a `not_detected` leaves the proposition `unresolved`.
9. **Revision cut-off**: a revised version takes the later of its previous cut-off and the time the triggering fact became known. A recomputation with the same answer writes nothing.
10. **Derived `recorded_at`** is the knowledge cut-off, not wall time, so the Relate and SQLite runs and any rebuild produce the same nodes. *Replaced by the closure (section 9, A4): `recorded_at`/`computed_at` are now the actual processing time and are excluded from equivalence.*
11. **Only `utc` releases** are assessed; others are refused with `unsupported_time_basis`.

## 4. Tests and traceability

Spec §13 requirement → test (all in `tests/v2/test_observability.py`; "both" means run on Relate and on a SQLite control built from the same journal).

| Requirement | Tests |
|---|---|
| OBS-A01 empty windows with verified / unavailable / unknown coverage | `test_three_empty_windows_are_distinguishable`, `test_no_record_with_unknown_coverage`, `test_known_outage` (both) |
| OBS-A02 heartbeat or reconnect is not coverage; a positive event is not full-window coverage | `test_heartbeat_is_communication_only`, `test_reconnect_does_not_restore_history`, `test_incomplete_day_keeps_segments_and_never_fills_zero` (both) |
| OBS-A03 household detection is not a resident; no cross-namespace join | `test_household_signal_is_not_a_resident_action`, `test_silence_is_not_resident_inactivity` (both); `test_other_namespace_and_time_basis_are_refused` |
| OBS-A04 invalid vs missing; no zero fill | `test_invalid_and_missing_are_distinct`, `test_incomplete_day_keeps_segments_and_never_fills_zero` (both) |
| OBS-A05 no future evidence in history | `test_no_future_information_in_a_historical_answer` (read and write layer) |
| OBS-A06 late correction is a new version; history kept | `test_history_is_what_was_known`, `test_correction_revises_through_dependency` |
| OBS-A07 new coverage fact reaches the assessment by watch; unrelated unchanged | `test_new_coverage_fact_reaches_assessment_by_scoped_watch`, `test_late_event_revises_only_what_it_concerns` |
| OBS-A08 duplicates, retries, crash recovery | `test_duplicate_event_changes_nothing`, `test_crash_after_claim_is_recovered_without_duplicates`, `test_rebuild_from_journal_recomputes_the_same_assessments` |
| OBS-A09 stale is visible, never served as current | `test_failed_revision_is_visible_as_stale`, `test_failures_are_parked_after_max_attempts_and_stay_stale` |
| OBS-A10 exact source ids, reasons, rule version | `test_valid_detection`, `test_dependencies_are_graph_edges`, `test_explain_lists_exactly_the_evidence_used` |
| OBS-A11 conflicting evidence retained | `test_conflicting_coverage_is_kept_not_resolved_by_order` (both), `test_not_detected_needs_verified_complete_coverage` (explicit negative kept) |
| OBS-A12 revocation blocks current and historical reads; denial is not absence | `test_revocation_is_a_denial_not_an_empty_window`, `test_caregiver_reads_own_household_only`, `test_withdrawn_consent_stops_the_engine_too` |
| OBS-A13 shared-gap inference | **Not implemented** (needs an authorised multi-household aggregate; section 6) |
| OBS-A14 no scripted CASAS; mode and label isolation | Unchanged foundation tests (holdout guard, label partition); the engine reads no labels |
| OBS-A15 UTC instants and boundaries | `test_an_instant_at_the_window_start_belongs_to_that_window`; refusal of other time bases |
| OBS-A16 Relate/SQLite parity | Every `Scenarios` test on both stores; `Parity.test_relate_and_sqlite_agree` (answers, revision log, histories and full content hash equal) |
| OBS-A17 no messages or safety clearance | No sender exists; no predicate can reach `supported` for safety; `test_silence_is_not_resident_inactivity` |

The owner's 17 test directions map to: 1 `test_valid_detection`; 2 `test_not_detected_needs_verified_complete_coverage`; 3 `test_no_record_with_unknown_coverage`; 4 `test_known_outage`; 5 `test_heartbeat_is_communication_only`; 6 `test_partial_spatial_coverage`; 7 `test_one_failed_device_leaves_an_independent_one_alone`; 8 `test_reconnect_does_not_restore_history`; 9 `test_household_signal_is_not_a_resident_action`; 10 `test_incomplete_day_keeps_segments_and_never_fills_zero`; 11 `test_duplicate_event_changes_nothing`; 12 `test_late_event_revises_only_what_it_concerns`; 13 `test_history_is_what_was_known`; 14 `test_no_future_information_in_a_historical_answer`; 15 `test_late_event_revises_only_what_it_concerns`, `test_new_coverage_fact_reaches_assessment_by_scoped_watch`, `test_correction_revises_through_dependency`; 16 `Authorization` class; 17 `Parity` and the SQLite run of `Scenarios`.

## 4a. How the key mechanisms work, where, and which tests pin them

Line numbers refer to the commit that adds this report.

| Mechanism | Code | How it works | Tests (and mutants) |
|---|---|---|---|
| Graph dependency traversal | `Store.dependents` (`src/unspoken/store/base.py:200`, foundation); edges written by `Engine.batch_for` (`observability/engine.py:173`); lineage read by `Store.edges_from` (`base.py:261`) and `Engine.explain` (`engine.py:246`) | Every assessment version gets one `DEPENDS_ON` edge per evidence item it used (supporting, contradicting, coverage basis, context) and an `ASSESSES` edge to its household. `dependents` walks incoming `DEPENDS_ON`/`DERIVED_FROM` edges breadth-first, one indexed query per hop on Relate (Cypher) or SQLite (SQL), until no new node appears; cycles cannot exist because the write layer refuses them | `test_dependencies_are_graph_edges` (both stores), `test_correction_revises_through_dependency`, `test_explain_lists_exactly_the_evidence_used`; mutant "dependency edges lose supporting evidence" |
| Scoped watch | `Reviser.affected` and `Reviser._spaces` (`observability/revision.py:43`, `:83`) | A fact with no edge yet still reaches assessments: for the fact's household, the latest version of each `ObservationAssessment` (indexed by `scope_id`) is matched on window overlap with the fact's interval, on the channel's property, and on space when the channel's placement covers the whole interval (otherwise all spaces). A placement fact is matched in every space, because it can move a channel | `test_new_coverage_fact_reaches_assessment_by_scoped_watch`, `test_late_event_revises_only_what_it_concerns`; mutants "watch ignores the time window", "new evidence does not trigger the watch" |
| Selective revision | `Reviser.handle` (`revision.py:115`), `Engine.batch_for` (`engine.py:173`) | Only the assessments `affected` returns are recomputed, at the later of their own cut-off and the time the fact became known. A new version is written only if a semantic field differs (`SEMANTIC`, `engine.py:33`) or the stored one is stale; all new versions and the completion of the queue entry are one `Store.apply`. A change delivered again after completion is skipped | `test_late_event_revises_only_what_it_concerns` (exactly one new node; every earlier node unchanged), `test_duplicate_event_changes_nothing`, `test_crash_after_claim_is_recovered_without_duplicates` |
| Stale assessment read protection | Marking: `Store.apply` marks dependents of a superseded fact (foundation), `Store.mark_stale_ids` (`base.py:268`) after a failed revision (`revision.py:146`). Reading: `Engine._present` (`engine.py:232`) | A stale version is returned with `freshness: "stale"`, its stored values moved under `stale_values`, and `result`, `capability` and `status` set to `None`, so no caller can read a stale answer as current. A stale latest version always gets a new version on recomputation | `test_failed_revision_is_visible_as_stale`, `test_failures_are_parked_after_max_attempts_and_stay_stale`, `test_correction_revises_through_dependency`; mutant "stale assessment served as current" |
| Deterministic recomputation after journal rebuild | `Engine.evaluate` (`engine.py:127`) reads only through `View` at the request's cut-off; derived `recorded_at_utc` is the cut-off (`engine.py:196`); ids come from the request (`WindowRequest.key`, `logical_id`) | Assessments are not journalled (section 7). A store rebuilt from the journal and asked the same questions at the same cut-offs reproduces every version node for node, ids included; only `trigger` (what caused the computation) can differ | `test_rebuild_from_journal_recomputes_the_same_assessments`, `Parity.test_relate_and_sqlite_agree`; mutant "derived nodes stamped with wall time" |
| Conflicting coverage evidence | `_measurement`, `_status`, `_placement_in` in `observability/logic.py:104` and above; `channel_segment` (`logic.py:131`) | An explicit `unavailable` and a `verified_available`/`partial` record for the same segment, a completeness `ok` and `failed`, or two placements in different spaces, are a conflict: the segment is `unknown` with `conflicting_evidence`, both records stay in `coverage_basis_ids`, and nothing is decided by arrival order. Detection and explicit negative at the same moment make the proposition `unresolved` | `test_conflicting_coverage_is_kept_not_resolved_by_order` (both stores); mutant "conflicting measurement resolved by order" |
| Historical as-known-at preservation | `View._as_of` (known-at filter, foundation), `Engine.evaluate`; `Engine.stored(as_of=…)` and `history` (`engine.py:212`, `:226`); write-layer cut-off rule (foundation `writer._check_dependency_time`); `batch_for` refuses a version with an earlier cut-off (`engine.py:178`) | Versions are immutable nodes linked by `SUPERSEDES`. `stored(as_of=T)` returns the newest version whose cut-off is at or before T; `evaluate` at cut-off T recomputes from evidence known by T only; the store refuses any dependency known after the cut-off | `test_history_is_what_was_known`, `test_no_future_information_in_a_historical_answer`; mutant "historical read uses later versions" and foundation mutant "as-of filters on event time" |
| Relate/SQLite semantic parity | One logic module (`logic.py`) and one engine over the common `Store`/`View` interface; SQLite store built only by journal replay | The same requests and the same revision run on both stores give identical returned answers, identical revision logs, identical histories and an identical content hash over facts and derived nodes | Every `Scenarios` test runs on both stores; `Parity.test_relate_and_sqlite_agree`; demo section 4 |

## 5. Mutation testing

Fourteen mutants were added (prefix `OBS`), covering every error the owner listed plus rules this phase introduced. Results of the final run on the committed code, all 49 mutants:

| Mutant | Outcome | Test run |
|---|---|---|
| no_record reported as not_detected | CAUGHT | FAILED (failures=16) |
| heartbeat taken as verified coverage | CAUGHT | FAILED (failures=6) |
| household activity attributed to a resident | CAUGHT | FAILED (failures=2) |
| outage window filled as zero activity | CAUGHT | FAILED (failures=4) |
| historical read uses later versions | CAUGHT | FAILED (failures=1) |
| one device's status applied to every device | CAUGHT | FAILED (failures=10) |
| watch ignores the time window (unrelated assessments revised) | CAUGHT | FAILED (failures=2) |
| new evidence does not trigger the watch | CAUGHT | FAILED (failures=6) |
| dependency edges lose supporting evidence | CAUGHT | FAILED (failures=2) |
| stored assessment loses its supporting ids | CAUGHT | FAILED (failures=5) |
| instant at the window start dropped | CAUGHT | FAILED (failures=6) |
| stale assessment served as current | CAUGHT | FAILED (failures=2) |
| derived nodes stamped with wall time (rebuild not reproducible) | CAUGHT | FAILED (failures=2) |
| conflicting measurement resolved by order | CAUGHT | FAILED (failures=2) |

The 35 foundation mutants were all caught in the same run: **49/49 caught**, baseline (unmutated copy) passing. An earlier run, before the rebuild test and its mutant were added, caught 48/48; in an intermediate run the conflict mutant was missed, which led to `test_conflicting_coverage_is_kept_not_resolved_by_order`.

## 6. Results of the final run

Environment: macOS arm64, Python 3.14, relate-db 1.6.0, `.venv`. Commands and outcomes on the committed code:

| Command | Exit | Result |
|---|---|---|
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -W error::ResourceWarning -m unittest discover -s tests/v2` | 0 | 178 tests OK (126 foundation, 52 observability), no failures, no errors |
| `.venv/bin/python tests/v2/mutation_check.py . --jobs 6` | 0 | 49/49 mutants caught (35 foundation, 14 observability); baseline copy passes |
| `.venv/bin/python -m unspoken.observability.demo` | 0 | Output saved verbatim in [observability-demo-output.txt](observability-demo-output.txt) |
| `python3 -B public_verify/screen_release.py <copy of exactly the committed files>` | 0 | 0 findings |
| `public_verify/verify_public.py` (V1 environment) | 0 | PASS 21, NOT_RUN_NEEDS_PUBLIC_DATA 3, NOT_RUN_WITHHELD 1, UNAVAILABLE_PRIVATE 8: "PUBLIC LEVEL-1 CHECKS PASSED" |
| SHA-256 of the 236 files in `RELEASE_MANIFEST.json` | — | 236 match, 0 differ; `RELEASE_MANIFEST.json`, `docs/main/`, `docs/research/`, `public_verify/` unchanged |

The release screen run on the working directories themselves reports findings only in git-ignored `__pycache__` bytecode (absolute paths compiled into `.pyc` files); none of those files is committed, which is why the screen is run on a copy of the committed files.

## 7. Known limitations and open items

- **Assessments are not journalled.** A store rebuilt from the journal has no assessments until they are asked again; the questions themselves are not recorded anywhere durable. A request registry (or journalled watch registrations) is needed before a rebuild can restore them. *Closed by section 9, A1: durable monitoring requests. Ad hoc `Engine.assess` answers remain non-durable by design.*
- **Shared-gap inference (OBS-A13) is not implemented.** It needs an authorised aggregate across households, which the gateway has no role for yet.
- **No device-specific validity periods.** A heartbeat or self-test is taken at its stated interval; there is no device model of how long a self-test remains valid (spec §15).
- **Hub-level status** must be recorded per channel; a platform-level outage record is not modelled.
- **Watch matching scans** the latest assessments of one household on every change (indexed by `scope_id`). Fine for fixtures; no measurement at scale.
- **Conflicting explicit positive and negative observations** make the proposition `unresolved`; there is no reviewed source-priority rule, by design.
- **Only `utc` releases.** Local-time and day-level datasets (MAISON daily features, for example) are refused, not approximated.
- **Scientific evidence (C12)** is not read by any rule. The engine encodes only product-level boundaries (no inference from absence, no attribution, no heartbeat-as-coverage); no literature claim, Biomni proposal or threshold is used.
- **The proposed rules in section 3** are engineering defaults from the specification's proposals, not reviewed care policy.
- Python 3.14 on macOS only for this phase; Linux untried.

## 8. Readiness for Phase 3 (temporal memory)

What Phase 3 can rely on: property-specific observations with coverage segments, completeness and communication kept apart; `no_record` and `unknown` never turned into zero; versioned assessments with exact evidence roots; as-known-at reads at any cut-off; selective revision through the durable queue; parity of answers on both stores.

What must be settled before or during Phase 3:
1. **Request registry.** Memory will ask many windows; their questions must be journalled (or registered as watches) so that a rebuild restores assessments rather than losing them.
2. **Owner review of the decisions in section 3**, above all the `verified_available` evidence conditions and the window-summary rule, because baselines will be built only from verified windows.
3. **Time bases other than `utc`** (day-level and local-time datasets) need an explicit design before any routine is computed from them.
4. **Shared-gap inference (OBS-A13)** and platform-level status, if Phase 3 or the real-data adapters need them.
5. Performance at the size of a memory baseline (weeks of windows) has not been measured.

## 9. Phase 2 closure (A1–A4)

Branch `v2/observability-closure`, based on the reviewed Phase 2 commit `a1cbaad`, which stays unchanged as the review baseline. The owner's qualifications to the rules in section 3 (A5) are recorded here and are unchanged in code: OBS-A13 stays deferred; real-data ingestion, notifications and deployment stay blocked.

### A1. Durable monitoring requests

| Item | Where | Behaviour |
|---|---|---|
| Contract | `contracts/records.py` (`request`, `REQUEST_FIELDS`), `enums.REQUEST_KINDS/STATES` | `entity_type = "request"`, kind `observation_assessment`: subject scope, property, space, predicate, combine, window, `first_cutoff`, rule version, `available_at` (activation). Additive to `unspoken.ingest/1`; schema regenerated |
| Graph | `store/schema.py` `MonitorRequest`; edges `REQUESTED_FOR` (→Scope), `ANSWERS` (answer version→request) | A versioned graph node; every answer version links to the request it answers |
| Lifecycle | `store/ingest.py` | Registration queues a change of kind `request`. The only admitted correction is retirement (`state = retired`); anything else is refused with `request_change_not_retirement`. A first cut-off after registration is refused (`cutoff_after_registration`): a request cannot ask about knowledge the system could not yet have |
| Answering and keeping current | `observability/revision.py` `_request`, `affected` | The worker answers a new request at its first cut-off, then revises it through dependency and scoped watch. Answers of a retired request keep their versions and are no longer revised |
| Reproducibility | `store/view.py` (`known_by`), `observability/watch.py` (`Match.known_by`) | Every computation reads only facts recorded by the time its change was recorded (`known_by` = the change subject's `recorded_at`). The evaluation schedule is therefore a function of the journal alone, not of when the worker ran; it is not stored separately |
| Recovery | journal replay re-creates the queue | Rebuild = replay the journal + drain the worker. Answers and active obligations come back with no caller repeating its questions |
| One-off queries | `Engine.evaluate`, `Engine.stored(as_of=...)` | Read-only; leave no request and no obligation |
| Privacy and authorisation | `governance/privacy.py` (erasure covers `MonitorRequest`); `requests.requests()` reads with the caller's grant | Erased requests are not replayed, so they are not restored. A withdrawn subject's request is replayed but cannot be answered (the read is refused), and nothing about it is written |

### A2. Stale reads before revision completes

The gap existed. Before the fix, an assessment reached only by scoped watch (no `DEPENDS_ON` edge to the new fact) was served as current until the worker ran. Now `Engine.stored()` and `history()` check the durable queue (`pending`, `in_flight`, `failed`) with the same matcher the worker uses (`watch.Match`). A matched answer is returned with `freshness = "pending_revision"`, with `result`, `capability` and `status` empty and the old values under `withheld_values`. Nothing is recomputed at ingest; invalidation stays selective. A change the stored version has already read is not pending: its `recorded_at` is at or before the version's `known_by`, and its `available_at` is at or before the version's cut-off. Because the queue is durable, the rule holds after a crash: a change held by a dead worker is requeued on open and still blocks the answer.

### A3. Historical freshness

`stored(as_of=T)` now returns the version that answered at T with what it said then (`historical: true`). How that version stands today is reported separately as `current_freshness` (`current`, `superseded`, `stale` or `pending_revision`); a later invalidation does not rewrite the past answer. When a stale mark was set is not recorded, so a version's freshness in the past is not claimed. Historical reads use the caller's grant today, so current authorisation, withdrawal and erasure apply. Older versions in `history()` are reported with `freshness = "superseded"`.

### A4. Knowledge time and processing time

Derived nodes now carry `cutoff_utc` and `known_by_utc`, which say what the answer could know and are part of it. Separately, they carry `computed_at_utc` and `recorded_at_utc`, the actual time this process computed and wrote the node (engine `clock`). A replay or rebuild today is stamped today. The two runtime fields are listed in `schema.RUNTIME_PROPS` and are excluded from the content hash of derived nodes and from every equivalence check (rebuild, Relate/SQLite).

### Interface assumptions recorded for downstream work (coordination rule 7)

| Assumption | Pinned by |
|---|---|
| `Store.apply` replay re-creates the change queue, so draining the worker after a rebuild restores derived state | `test_rebuild_reconstructs_answers_and_obligations_without_asking_again` |
| Fact nodes carry `recorded_at_utc` from the journal; replay restores the same values | `test_the_answer_does_not_depend_on_when_the_worker_ran` |
| `Store.open` requeues `in_flight` changes (`recovered_changes`) | `test_an_interrupted_worker_leaves_the_answer_pending_after_restart` |
| `privacy.erase_scope` removes every node with the subject's `scope_id`, and the journal stubs the request | `test_erasure_removes_requests_and_a_rebuild_does_not_restore_them` |
| A withdrawal survives replay and refuses `system_engine` reads | `test_withdrawal_is_not_undone_by_a_rebuild` |

If Devin's audit of `a1cbaad` changes any of these, the closure will be rebased onto the approved remediation and these tests rerun.

### Tests and mutants

`tests/v2/test_closure.py`: 20 tests (A1 10, A2 4, A3 3, A4 2, Relate/SQLite parity 1).

Two existing tests were adapted to the new semantics, without weakening them:
- **Revocation test:** drains the queue before reading as current.
- **Rebuild and parity comparisons:** exclude the runtime fields.

The Phase 2 mutant "derived nodes stamped with wall time" tested the rule that A4 replaces. It is replaced by eight closure mutants (results below).

### Limitations of the closure

- **Changes processed out of order:** a change that failed and is retried after later changes is evaluated with the later `known_by`, so after failures a rebuild can differ from the live run.
- **Pending check cost:** the check scans the open queue for every read. Not measured at scale.
- **Request kinds:** only `observation_assessment`. Memory requests come with Phase 3.
- **Ad hoc answers:** `Engine.assess` without a request is still possible and is not durable.

### Verification actually run for the closure commit

| Check | Command | Result |
|---|---|---|
| Full unmutated suite | `.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests/v2` | exit 0, 197 tests OK (126 foundation, 52 observability, 19 closure). Run before the 20th closure test was added. That test was then run with its module (20 OK) and inside the targeted mutation runs below |
| Closure mutants (8) | `mutation_check.py . --jobs 3 --targeted --only CLOSURE` | 8/8 caught by targeted tests (`test_closure`, `test_observability`; 71 tests each), 0 missed, 0 invalid, 562 s |
| Phase 2 mutants retargeted to moved code (4) | `--targeted --only "OBS historical read uses\|OBS watch ignores\|OBS new evidence does not\|OBS stale assessment served"` | 3/4 caught by targeted tests. "Stale assessment served as current" was **missed**, also by the full suite (197 OK): every stale test also left an open change. Fixed with a regression test (`test_a_stale_answer_is_withheld_even_with_no_change_open`); rerun: caught by targeted tests (`failures=1`, 72 tests) |
| Full 56-mutant run | `mutation_check.py . --jobs 6` | **Not completed.** Stopped by the owner's instruction after about 45 min: output was buffered and progress could not be confirmed while another agent's mutation jobs shared the machine. No result from it is claimed. Deferred to the Phase 2+3 integration gate |

The other 44 mutants (35 foundation, 9 observability) do not touch code changed by the closure, so they were not rerun; their last results are the Phase 2 runs (49/49 on `a1cbaad`), which are not claimed for the current code.

### Tiered mutation testing (from this commit on)

`tests/v2/mutation_check.py` keeps the full mode (default; whole suite per mutant) for the integration gates and release freeze. `--targeted` runs the tests mapped to the mutant's area first (`TARGETS`: CLOSURE and OBS → `test_closure`, `test_observability`; MEM → `test_memory`, `test_closure`). A mutant they do not catch is re-run against the full suite before it is reported MISSED. A run that could not inject the mutant, hit an import or syntax error, or ran no tests is reported INVALID, never CAUGHT. Results print as each mutant finishes. `--only "A|B"` selects several mutants.

Measured on this machine while another agent ran its own jobs:
- **Targeted mode:** about 2–2.5 min per mutant batch at 3 workers.
- **Full mode:** about 7 min per mutant (the 197-test suite took 432 s under load), 6 workers.

Residual risk of the targeted mode: a mutant that only a test outside its mapped modules would catch counts as caught by the targeted tests, if those also fail. A mutant they miss still gets the full suite, so the targeted mode never under-reports a miss. Areas without a mapping (foundation) always use the full suite.
