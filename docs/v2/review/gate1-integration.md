# Gate 1 preliminary integration: Phase 2 audit, closure and Phase 3

Branch `v2/gate1-integration`. It merges three lines of work:
- Devin's final Phase 2 audit, `a46db94` (`v2/observability-review`; it supersedes `1e24bc4`);
- the Phase 2 closure, `592340f`;
- Phase 3 temporal memory, `91125f1`.

This is **preliminary** integration. Full regression and the full mutation run happen once, on the frozen tree, after Devin's Phase 3 review and its remediation. Synthetic data only.

Reports read: [observability-readiness-gate.md](observability/observability-readiness-gate.md), [downstream-interface-risk-register.md](observability/downstream-interface-risk-register.md), [observability-independent-audit.md](observability/observability-independent-audit.md), the remediation report and the test results. The owner's `docs/v2_update/observability-engine-spec.md` was used for the requirements Devin could not read.

## 1. Merge decisions

| File | How it merged | Decision |
|---|---|---|
| `governance/privacy.py` | Conflict | Kept Devin's generic loop (OBS-R08). Every active label with `scope_id` or `channel_id` is erased by subject. This was checked to reach `MonitorRequest`, `Feature`, `RoutineVersion`, `ChangeRecord` and `ObservationAssessment`, which are all active and carry `scope_id`. Request journal entries are still redacted by subject scope; the closure erasure tests pass |
| `store/view.py` | Conflict | Kept OBS-R06: newest version first, then the window, in both `_as_of` and `placements`. Every query goes through `_sel()`, including the second `logical_id IN …` query and the placement query, so `known_by` bounds each one. `channels()` also goes through `_sel()` and, separately, now filters by the cut-off (R09 below). Pinned by `test_closure.Gate1Integration.test_the_second_version_query_respects_known_by` and the mutant "CLOSURE OBS-R06 second query bypasses known_by" |
| `observability/engine.py` | Clean, but semantically incomplete | `explain()` (OBS-R04) reported `freshness=current` without looking at open durable changes. It now reports `pending_revision`, with the change id and the status withheld, through the same pending rule as `stored()` |
| `tests/v2/mutation_check.py` | Clean | All mutants from both branches kept, 82 in all, each still injecting exactly once. Devin's `OBS-R01…R08` are mapped to `test_observability_review` in targeted mode, where they previously fell through to the full suite |
| `observability/logic.py`, `store/relate_store.py`, `tests/v2/_obs_child.py`, `tests/v2/test_observability_review.py` | Clean | Taken as reviewed. The review tests were changed only as listed in section 2 |

## 2. OBS-R09 to R14

| Finding | Already solved by the closure? | Still failing after the merge? | Test adapted to the new API? | What the test now checks | Downstream impact left |
|---|---|---|---|---|---|
| **R09** registry known-at, and revision on registry changes | No. `_sel()` covered only the system-time axis | Yes, both tests | Yes. The late channel now declares `available_at` (10:00), which the old contract could not express. Assertions kept, plus: the channel *is* used from 10:30 on, and is listed in `registry_ids` | Fixed. A channel may declare `available_at`/`availability_basis` (release basis). `View.channels(as_of=)` drops channels not yet known. Registering a channel queues a durable change of kind `registry`, which matches every window of its household for its property, so a stored answer is `pending_revision` and is then revised under a new knowledge horizon. New test: `test_registering_a_channel_queues_a_revision_of_what_it_can_change` | **Owner rule:** a channel without `available_at` belongs to the release's initial registry and counts as known at every cut-off. No decommissioning (`valid_to`) yet. Placements already had `available_at` |
| **R10** pending change blocks current answers | Yes (closure A2) | No: "unexpected success" on both stores | No | The read-time pending rule finds the open durable change. Values are withheld | None |
| **R11** failed discovery or parked change | Yes. The same rule covers `failed` (parked) changes | No | No; one assertion added | Asserts that the change is parked `failed` **and** the answer is `pending_revision` with values withheld | A parked change keeps answers withheld until someone acts. There is no operator surface yet |
| **R12** later invalidation keeps the earlier answer | Yes (closure A3) | No | Assertions added, not weakened | The historical values (v1, `not_detected`, `contradicted`) and the current fitness (`current_freshness` superseded or stale; the current read is a newer version) are asserted separately | The stale mark's own time is not stored, so past freshness is not claimed |
| **R13** requests and memory survive a rebuild | Yes for journalled requests (A1). An ad hoc `assess` is not durable, by design | Yes, as written | Yes. "What was asked" is now a journalled request; the assertion `[1, 2]` is unchanged. Devin's ad hoc scenario is kept as `test_an_ad_hoc_answer_is_not_claimed_after_a_rebuild`: nothing stale stands in for it | Rebuild plus the worker reproduces v1, and a later fact revises it to v2. Memory rebuild is in `test_memory.test_m14` | Ad hoc stored answers vanish on rebuild. Consumers that need durability must register a request |
| **R14** two evidence sets with one cut-off | No | Yes | No | New: every derived version records `knowledge_seq`, the journal position it read up to. A revision uses the change's own sequence; an ad hoc question uses the store's applied head, read before gathering | `knowledge_head` (hash) is **not** stored. A journal hash changes under erasure redaction, and a stored copy would outlive it. Receipts should cite (version id, `knowledge_seq`) |

Before any decorator was removed, each test was checked for passing for the right reason. Two examples:
- The two `explain` failures that appeared after the merge were not regressions. The ad hoc version had no horizon, so the pending rule could not tell that it had already read the changes still queued. `knowledge_seq` fixed that; the pending rule now compares journal positions, not clocks.
- R11 now asserts the parked queue state, not only the freshness.

## 3. Interfaces for Phases 3–7

| Item | What is now fixed | Where |
|---|---|---|
| **I-03 / I-14** knowledge vs computation time | Three separate things on every derived version: `cutoff` (release basis); `knowledge_seq`, plus `known_by` (journal clock), for what it had read; `computed_at`/`recorded_at` for when it actually ran (runtime, outside the content hash). A replay or rebuild is stamped with today's computation time | `engine._props`, `memory/engine._node`, `schema` (`knowledge_seq` required) |
| **Historical replay vs executed assessment** | A stored version is an answer that was actually computed: `trigger`, `computed_at`, `knowledge_seq`. `Engine.evaluate(req)` at an old cut-off is a replay and writes nothing. `stored(as_of=)` returns what was stored, labelled `historical`, with today's `current_freshness` | `engine.stored/evaluate` |
| **I-05** independent verification | Unchanged and **fail-closed**. `logic.verifies` needs the property, the space, the state and an independent role. Context facts have no `property` field, so `independently_verified` is unreachable through the store. Neither the role nor `verification_state` alone is accepted | Devin's `logic.verifies` |
| **I-06** evidence roles and registry inputs | Roles are typed edges next to `DEPENDS_ON`: `SUPPORTED_BY`, `CONTRADICTED_BY`, `COVERAGE_BASIS`, `CONTEXT_FOR`. Registry inputs are `READ_REGISTRY` edges to the channels read, also listed in `registry_ids` (part of the answer). Revision and dependency traversal still follow `DEPENDS_ON` only. Memory objects keep roles as properties (`source_ids`, `summary_ids`, `baseline_id`, `candidate_id`); typed memory edges are left to Phase 4 | `engine.batch_for`, `schema` |
| **I-07** derived-to-derived revision | No derived write emits change events. One change is completed once, in one transaction, for every derived layer: `Reviser(extensions=[...])`, each with `owns/revise/request`. While a change is open, everything resting on a matched object in the graph (`Store.dependents`) reads as `pending_revision`. Phases 4–6 add a handler, not their own trigger | `revision.py`, `memory/revision.py` |
| **I-08** historical freshness | `stored(as_of)` gives the historical values plus `current_freshness`; `explain` gives `freshness`, `superseded_by` and `pending_change` | `engine.py` |
| **I-09** version identity | Unchanged: one version chain per question, and the cut-off may not go backwards. Answers at an earlier cut-off are replays (`evaluate`), not stored versions. Storing past-cut-off answers would need versions keyed by (question, cut-off): an owner decision before Phase 7's what-if | — |
| **I-17** placement trust | See section 5 | `logic.channel_segment` |

## 4. Phase 3 baseline policy (implemented)

- **Reference baseline:** never rewritten. The reference `ChangeRecord` (`comparison = reference`) is always recomputed, which keeps long-term tracking.
- **Activation:** a journalled `baseline_approval` naming the exact candidate version creates the approved `RoutineVersion`, which is the activation record: versioned, with `approved_from`, `approval_id` and `activation = active`. While it is active, a second `ChangeRecord` (`comparison = approved`) compares against it.
- **Candidate revised:** if the candidate later gets a new version (its evidence changed), the approval gets a new version with `activation = inactive` and `inactive_reason = candidate_revised`. It still names the version that was approved, and the approved comparison becomes `not_assessable`. The new candidate is never approved automatically.
- **Tests and parameters:** `test_m16_…` and the mutant "MEM revised candidate keeps its approval active". All thresholds remain `mem/0.1-unvalidated`, which is synthetic development policy, not clinical policy.

## 5. Placement trust (I-17)

Your boundary says an unknown or unverified placement must not establish a definite spatial fact. Devin's code still let a placement with `extent = unknown`, or `verification_state = unverified`, place a channel (`placed = … or (place == "unknown" and bool(place_ids))`), so a detection could support `detected_in_scope`.

Now only a placement that resolves to `ok` or `partial` places a channel. Detections under any other placement are counted as `outside_scope_or_unplaced` and cited as context. `source_reported` still counts as verified, which remains the owner's I-17 decision. New test: `test_an_unverified_or_unknown_extent_placement_does_not_establish_a_spatial_fact`. It uses a channel whose only placement is the doubtful one, and was checked to fail on the old rule. Mutant: "CLOSURE unverified placement places a channel".

## 6. Verification on this branch (preliminary)

This is not the gate verification. Commands were run from `tests/v2` with `PYTHONPATH=../../src`, or from the repository root.

| Run | Code state | Result |
|---|---|---|
| `unittest test_observability_review` (after the merge, before the integration fixes) | Merge plus the `explain` fix | 29 tests: 2 failures (`explain` vs pending), 4 expected failures (R09 ×2, R13, R14), 4 unexpected successes (R10 ×2, R11, R12) |
| `unittest test_observability_review` (after R09, R14 and I-06) | Integrated | 31 tests OK, no expected failures |
| `unittest discover -s tests/v2` (one run on the integrated tree, before the I-17 change) | Integrated | 252 tests: **3 failures and 1 error, all in `test_store`**. Exact queue counts did not include the 3 new channel `registry` changes, and the transaction test claimed a registry change first. Adapted as described in the test comments; every original property is still asserted |
| `unittest test_observability test_observability_review test_closure test_memory test_store` (after the queue adaptation and the I-17 change) | Final | **157 tests OK**, exit 0 |
| Modules not rerun after the last two changes: `test_contracts`, `test_governance`, `test_journal`, `test_foundation_review`, `test_repository` | — | These passed in the 252-test run above. Neither of the last two changes touches their code |
| Targeted mutants, new gate fixes (6) | Before the I-17 change | **6/6 caught**. Five by a failed assertion; "MEM revised candidate keeps its approval active" by an **error** (`errors=1`): counted as caught by the harness, noted here |
| Targeted mutant "CLOSURE unverified placement places a channel" | Final | Caught (`failures=3`) |
| Mutant injection check | Final | 83 mutants, each injects exactly once |
| Demos | Final | `unspoken.memory.demo` and `unspoken.observability.demo`: exit 0, output byte-identical to the saved files |
| Full mutation run | — | **Not run** (deferred to the gate, as instructed) |

## 7. Remaining blockers

- **Owner decisions:**
  - Does `source_reported` count as a verified placement (I-17)?
  - Is a channel without `available_at` part of the initial registry (R09)?
  - Version keying for past cut-offs (I-09).
  - The context-fact `property`/`verified_by` contract (I-05).
- **`knowledge_head`:** not stored. Keeping a hash consistent with erasure redaction needs a design.
- **Typed memory edges:** typed role edges for memory objects (Phase 4 TRACE).
- **Full verification:** the full regression and full mutation run on the frozen tree (gate), after Devin's Phase 3 review.
- **Real data and deployment:** still blocked (AUD-28, erasure governance).

## 8. Phase 3 audit entry point for Devin

Start here:
- **Code:** `src/unspoken/memory/` (`logic.py` pure rules, `engine.py`, `revision.py`), and the integration hooks in `observability/revision.py` (`extensions`) and `observability/watch.py`.
- **Expected behaviour:** [../temporal-memory-scenarios.md](../temporal-memory-scenarios.md) (M01–M15) plus M16 (section 4); report and traceability: [../temporal-memory-implementation-report.md](../temporal-memory-implementation-report.md).
- **Tests:** `tests/v2/test_memory.py`, `tests/v2/_mem.py`; mutants are the `MEM …` entries in `mutation_check.py`; demo: `python -m unspoken.memory.demo`.

Suggested focus:
1. The day summary never fills gaps.
2. Change classification versus device failure and relocation.
3. Selective revision and the pending propagation through `dependents`.
4. Activation and deactivation.
5. `knowledge_seq` on memory versions.
6. Erasure of memory objects and their requests.
