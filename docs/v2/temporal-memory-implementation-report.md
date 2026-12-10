# Temporal memory (Phase 3): implementation report

Branch `v2/temporal-memory`, based on the Phase 2 closure commit `592340f` (`v2/observability-closure`), which is itself based on the reviewed Phase 2 commit `a1cbaad`. Synthetic data only. No model is trained, no participant data is read, no notification is sent, and no cause, diagnosis or risk is computed.

Expected behaviour was written down before the code, in [temporal-memory-scenarios.md](temporal-memory-scenarios.md) (scenarios M01–M15).

## 1. What was built

| Part | Where | What it does |
|---|---|---|
| Rules (pure) | `src/unspoken/memory/logic.py` | Day summaries from observability answers: values count only inside verified time, partial or uncovered time is listed, never filled. Baselines are an interval per value key from eligible days; fewer eligible days than the minimum means `insufficient_history`. Each monitoring day is classified, and the change record is descriptive. `PARAMS` is versioned `mem/0.1-unvalidated`, with `validated: False` |
| Engine | `src/unspoken/memory/engine.py` | `MemoryRequest` (from a journalled request). `MemoryEngine.day()` asks the Phase 2 engine per space and day. `compute()` writes summaries, baselines, the change record and the candidate as versioned graph nodes. `approve()` and `objects()` (reads with freshness) |
| Revision | `src/unspoken/memory/revision.py` | `MemoryHandler`, plugged into the Phase 2 worker (`Reviser(extensions=[...])`): one durable change is completed once, in one transaction, for both observability and memory |
| Demo | `src/unspoken/memory/demo.py`, `fixtures/synthetic/memory-days/` | Runs on the real engines; output saved in [temporal-memory-demo-output.txt](temporal-memory-demo-output.txt) |

### Constructs

| Construct | Values |
|---|---|
| `detection_count` | Detections inside verified time |
| `room_transitions` | Consecutive detections in different spaces, all spaces verified |
| `time_of_day` | Detections per 6-hour block |
| `room_share` | Share per space; empty, not equal, when nothing was detected |

A door contact is the same count construct with property `door_open`. `time_of_day` and `room_share` are implemented in the pure rules but have no scenario test yet (section 6).

## 2. Contract and graph changes (additive)

| Change | Where |
|---|---|
| Request kinds `memory` and `baseline_approval`; fields `spaces` (list), `construct`, `attribution`, `monitor_start`/`monitor_end`, `target_key`/`target_version`, `approver_role`. The ingest checks that reference days precede monitoring days, and that a retirement keeps the whole question | `contracts/enums.py`, `contracts/records.py`, `store/ingest.py`, `store/mapping.py`; `schemas/ingest-1.schema.json` regenerated |
| `Feature` (period summary) and `RoutineVersion` (baseline: `stage` is reference, candidate or approved) moved from declared to active, following ontology v0.1. New active label `ChangeRecord` | `store/schema.py` |
| New relationship `MEMORY_OF` (Derived → Scope). Memory nodes also use `DEPENDS_ON`, `SUPERSEDES` and `ANSWERS` | `store/schema.py` |
| Erasure covers `Feature`, `RoutineVersion` and `ChangeRecord` | `governance/privacy.py` |
| Revision worker: optional `extensions`. Without them, Phase 2 behaviour is unchanged (its 72 tests pass) | `observability/revision.py` |

Phase 2 public interfaces this phase relies on, each pinned by a test:
- `Engine.evaluate`
- `Engine.batch_for(request_id=...)`
- `watch.Match` (`hits(..., spaces_of=...)`, `known_by`)
- `View(known_by=...)`
- `Store.dependents`
- `Store.edges_from`
- the durable queue

If Devin's audit changes any of them, the approved fix will be integrated before Phase 3 is declared complete (coordination rules 8 and 10).

## 3. The dependency chain in the graph

```
Observation / CoverageWindow / DeviceStatus / Placement
  <-DEPENDS_ON- ObservationAssessment   (per space and day; ANSWERS the memory request)
  <-DEPENDS_ON- Feature                 (day summary)
  <-DEPENDS_ON- RoutineVersion reference
  <-DEPENDS_ON- ChangeRecord            (also DEPENDS_ON the monitoring summaries and composition context)
RoutineVersion candidate -DEPENDS_ON-> the summaries of the sustained days
RoutineVersion approved  -DEPENDS_ON-> the exact candidate version; ANSWERS the approval request
```

Every version carries:
- `cutoff` and `known_by`, which say what it could know;
- `computed_at` and `recorded_at`, runtime only and outside the content hash;
- its rule version and parameters, and its trigger.

Its content names its inputs by version id. So when an input gets a new version, everything resting on it gets one too, and an object whose inputs and values did not change keeps its version.

## 4. How the required mechanisms work

| Requirement | Implementation | Tests |
|---|---|---|
| B1 Missing data never becomes zero | `logic.summarise_day`: no verified time gives `completeness = none` and `values = None`. Partial coverage gives `partial`, not eligible, with uncovered intervals listed. Values count only inside verified stretches, intersected across spaces | `test_m01_outage_is_partial_never_a_zero_day`, `test_m02_heartbeat_only_is_no_value_not_zero`, `test_m03_verified_zero_is_distinguishable_from_missing` |
| B1 No inference of sleep, intake, adherence or identity | No such construct or predicate exists. Values are counts and shares of detections | Scope, not a test |
| B2 Separate reference, candidate, approved and change objects | Different logical ids per stage; a candidate never writes the reference's id | `test_m05_…`, `test_m06_…` |
| B2 Household-level when attribution is unavailable | `attribution = resident` abstains with `attribution_unavailable`. All memory is labelled `household` | `test_m04_household_motion_cannot_make_a_personal_baseline` |
| B2 Candidate cannot silently become approved | Only a journalled `baseline_approval` naming the current, non-stale candidate version creates `stage = approved`. Anything else is refused | `test_m06_only_a_journalled_approval_of_the_exact_candidate_approves` |
| B2 Versioned, unvalidated parameters | `PARAMS` (`mem/0.1-unvalidated`, `validated: False`) is stored on every baseline | `test_parameters_are_versioned_and_marked_unvalidated` |
| B2 V1 interval parity (spec V2-12) | `logic.personal` restates `longitudinal/analysis.py:personal`, which the test imports read-only | `test_interval_matches_the_v1_personal_function` |
| B3 Sustained change vs one day | At least 4 of the last 5 eligible monitoring days outside the interval in the same direction is a sustained change; a single day is a `departure` | `test_m05_…`, `test_m07_one_unusual_day_does_not_erase_the_pattern` |
| B3 Device failure, relocation, incomplete sensing, composition, insufficient evidence | `logic.classify_day` uses the reasons that made a day ineligible: `unavailable` is device failure; a channel placed elsewhere is relocation; anything else is incomplete sensing or insufficient evidence. A known `household_composition` context fact is listed as an alternative explanation, and `cause` is always `not_assessed` | `test_m08_…`, `test_m09_…`, `test_m10_…` |
| B4 Late observation revises only what rests on it | `MemoryHandler.revise`: `watch.Match` finds the day summaries a fact concerns. Only those days are recomputed; then the baseline and change record are rebuilt from stored summaries, and only changed content gets a version | `test_m11_late_observation_revises_only_what_rests_on_it` |
| B4 Correction revises only dependents | The same path. A monitoring-day correction does not touch the reference baseline | `test_m12_correction_revises_only_its_dependents` |
| B4 No future information in a historical baseline | Every evaluation reads with `cutoff` and `known_by`; the write layer refuses a dependency known after the cut-off. A historical read returns the version current at that cut-off | `test_m13_historical_baseline_has_no_future_information` |
| B4 Consent operations | Reads use the caller's grant. Erasure removes memory nodes, and the journal no longer holds the requests | `test_unrelated_household_is_isolated_and_reads_need_a_grant`, `test_erasure_removes_memory_and_rebuild_does_not_restore_it` |
| A2 carried into memory | `MemoryEngine.objects`: a summary matched by an open change is `pending_revision`, and so is everything resting on it in the graph (`Store.dependents`). Values are withheld | `test_pending_change_holds_memory_until_revised` |
| B4 Rebuild | The memory request is journalled. Rebuild plus the worker reproduces every memory node, runtime fields aside | `test_m14_rebuild_restores_memory_without_asking_again` |
| B5 Relate/SQLite | Same journal and same engines give the same derived nodes, the same content hash and the same `objects()` answers | `Parity.test_relate_and_sqlite_build_the_same_memory` |

### B6 public engineering tests, one by one

| # | Required test | Test (`tests/v2/test_memory.py`) | Mutant that it catches |
|---|---|---|---|
| 1 | Incomplete coverage cannot become a normal zero-activity day | `test_m01_outage_is_partial_never_a_zero_day`, `test_m02_heartbeat_only_is_no_value_not_zero` | MEM uncovered day counted as zero activity; MEM partially covered day used as a normal day |
| 2 | Verified zero stays distinct from missing | `test_m03_verified_zero_is_distinguishable_from_missing` | MEM uncovered day counted as zero activity |
| 3 | Household motion cannot make a personal baseline | `test_m04_household_motion_cannot_make_a_personal_baseline` | MEM household activity used as a personal baseline |
| 4 | Sustained change creates a traceable change record | `test_m05_sustained_change_is_recorded_reference_kept_candidate_not_approved` | MEM change record loses its supporting summaries |
| 5 | Reference baseline stays unchanged | `test_m05_…` | MEM candidate overwrites the reference baseline |
| 6 | Candidate cannot silently become approved | `test_m05_…`, `test_m06_only_a_journalled_approval_of_the_exact_candidate_approves` | MEM approval accepted for a non-candidate |
| 7 | One unusual day does not erase the pattern | `test_m07_one_unusual_day_does_not_erase_the_pattern` | MEM one unusual day treated as a sustained change |
| 8 | Device outage is not behavioural decline | `test_m08_device_failure_is_not_behavioural_decline` (and `test_m09_…` relocation) | MEM device failure not told apart |
| 9 | Late observation revises the relevant summary | `test_m11_late_observation_revises_only_what_rests_on_it` | MEM late evidence does not reach the summary |
| 10 | Correction revises only dependent memory | `test_m12_correction_revises_only_its_dependents` | MEM unchanged memory object gets a new version |
| 11 | Historical baselines hold no future information | `test_m13_historical_baseline_has_no_future_information` | MEM historical baseline reads later evidence |
| 12 | Unrelated households and memories unaffected | `test_unrelated_household_is_isolated_and_reads_need_a_grant`, `test_m11_…` (home-b and door memory keep their versions) | MEM late evidence does not reach the summary (inverse check) |
| 13 | Rebuild restores memory computations | `test_m14_rebuild_restores_memory_without_asking_again` | (covered by the Phase 2 closure rebuild mutants) |
| 14 | Relate and SQLite equivalent | `Parity.test_relate_and_sqlite_build_the_same_memory` | none dedicated |

Also: `test_pending_change_holds_memory_until_revised` catches "MEM pending memory served as current".

Matching outputs show that the two stores carry the same information. They say nothing about graph superiority, and no such claim is made.

## 5. Verification

| Check | Command | Result |
|---|---|---|
| Memory tests | `cd tests/v2 && PYTHONPATH=../../src ../../.venv/bin/python -m unittest test_memory` | 20 tests OK, exit 0 (263 s on a machine shared with another agent's jobs) |
| Phase 2 modules with the worker hook | `… -m unittest test_closure test_observability` | 72 tests OK, exit 0 |
| Memory mutants (12) and the retargeted closure mutant | `mutation_check.py . --jobs 3 --targeted --only "MEM \|CLOSURE retired"` | Baseline 92 tests OK; **12/13 caught** on the first valid run (every catch a failed assertion, none invalid). The miss was fixed (below), and its rerun was caught with `failures=1`. Final: **13/13 caught**, 0 invalid. The rerun's baseline ran all 20 memory tests on the final code: OK |
| Full unmutated suite (final code except the strengthened M07 test, which was run separately) | `.venv/bin/python -m unittest discover -s tests/v2` | 218 tests OK, exit 0, 963 s |
| Strengthened M07 test | `… -m unittest test_memory.RelateScenarios.test_m07_one_unusual_day_does_not_erase_the_pattern` | OK |
| Memory demo | `.venv/bin/python -m unspoken.memory.demo` | exit 0; output in [temporal-memory-demo-output.txt](temporal-memory-demo-output.txt) |
| Release screen, the 25 files of this commit | `python3 -B public_verify/screen_release.py <copy>` | exit 0, 0 findings |
| V1 integrity | `public_verify/verify_public.py` | PASS 21, "PUBLIC LEVEL-1 CHECKS PASSED", exit 0; 236/236 pinned hashes unchanged |

The first targeted run failed at its baseline with one error: the checker's private copy lacked the read-only V1 module that `test_interval_matches_the_v1_personal_function` imports, so no result from that run is used. The copy list now includes `longitudinal/analysis.py`, `fetch.py` and `inventory.py`, which are copied, never edited.

In the second run, one mutant, "one unusual day treated as a sustained change", was missed by every test, including the full suite (218 OK). The old M07 placed its unusual day on D11, outside the last five eligible days the rule judges. The test now puts one, and then three, unusual days inside that window.

## 6. Limitations and open items

- **Household-level only.** No resident attribution: any resident-level request abstains. Resident attribution needs evidence this phase does not model (wearables, verified presence, identity context).
- **Development parameters.** The UTC day period, minimum days, the sustained-change rule and candidate intervals by observed range are not validated, and none is a care threshold.
- **Comparison baseline.** Settled at gate 1 (owner baseline policy; see [review/gate1-integration.md](review/gate1-integration.md) section 4). The reference comparison always continues. An approval activates the exact candidate version as a second comparison, and a revised candidate deactivates it and is never approved automatically.
- **Recomputation scope.** Revision recomputes the matched days, then the request's baseline and change record from stored summaries. Version writes are selective, but cost grows with the number of days per request. Not measured beyond 16 days.
- **Untested constructs.** `time_of_day` and `room_share` are implemented without a scenario test, and no change classification has been tested on multi-key constructs.
- **Relocation rule.** Relocation is inferred only when a channel that served the space during the reference period is placed elsewhere.
- **Composition context.** Only the predicate `household_composition` is read as an alternative explanation.
- **No retrieval yet.** Retrieval of comparable episodes (C03, second half) is not implemented.
- **Full mutation suite.** Not run on this branch; deferred to the Phase 2+3 integration gate together with Devin's remediation.

## 7. Readiness for Phase 4 (TRACE)

TRACE can explain a change from the graph without reverse-engineering. The chain it can follow:
- `ChangeRecord` → `DEPENDS_ON` → `RoutineVersion` and day `Feature`s;
- `Feature` → `ObservationAssessment` → facts;
- `SUPERSEDES` chains and `trigger` say which change caused each version;
- `cutoff`, `known_by` and `rule_version` say what it could know and under which rules.

Open before Phase 4:
- **Integration:** Devin's approved Phase 2 remediation, then a full regression and full mutation suite on the combined code (integration gate).
- **Owner review:** the parameter set and the baseline update policy.
