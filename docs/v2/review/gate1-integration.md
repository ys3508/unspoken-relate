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

---

# Gate 1 closure (after Devin's review `4589c55`)

`v2/gate1-review` (`4589c55`, based on `b49062e`) was fast-forwarded into this branch with no conflicts. The source changes were then checked semantically against the owner's rulings and `docs/v2_update/observability-engine-spec.md`. Every Devin fix, test and mutant is kept.

## 9. G1-R01 to R13 reconciliation

| ID | Devin's status | Closure |
|---|---|---|
| R01 unusable records left a day eligible | Fixed | Kept. Same mechanism extended by R11 |
| R02 empty baseline "established" | Fixed | Kept |
| R03 `source_reported` placement verified | Fixed (owner ruling) | Kept. Supersedes the narrower I-17 change in section 5: only `independently_verified` places a channel or verifies coverage |
| R04 runtime channel without known-at | Fixed (owner ruling) | Kept |
| R05 decorative knowledge horizon | Fixed in `Journal.now()` | **Extended** (section 11): `append()` still accepted a caller-supplied time, and the erasure marker reused its intent's time |
| R06 approval of a pending candidate | Fixed | Kept |
| R07 cross-household approval parked | Fixed | Kept |
| R08 producer approves itself | `system` refused; authentication open | Kept. Owner decision in section 12 |
| R09 mutant caught by an error | Semantic assertion added | Kept |
| R10 memory role edges | Open (class 2) | Owner decision recorded (section 12); for Phase 4 |
| R11 disputed detection counted by memory | Open, not reproduced | **Reproduced and fixed** (section 10) |
| R12 recomputation cost | Open (class 3) | Deferred with the limitation stated |
| R13 relocation and composition heuristics | Documented | Unchanged |

## 10. G1-R11: disputed detection in memory

**Reproduction.** The world: the 16-day synthetic world, plus one `not_detected` kitchen record at D03 06:00, the same moment as the first D03 detection. Before the fix, on Relate and on the SQLite control replayed from the same journal:
- The day was `complete` and `eligible`, with `values {count: 6}` and no reasons.
- The reference baseline counted 10 support days, so the disputed day was in it.
- Phase 2 itself answered `unresolved` (`conflicting_evidence`), with the detection in `supporting_ids` and the negative in `contradicting_ids`. Memory took every supporting id as a detection and read nothing about the conflict.

**Fix** (`memory/engine.py` `day()`, `memory/logic.py`):
- Detections named in the assessment's `counts.conflicts` are *disputed*.
- A disputed detection is not counted as activity. It is listed in the summary's new `disputed_ids`, and the day gets the unusable reason `conflicting_evidence`, so it is not eligible.
- Values are still reported descriptively from the undisputed detections (`count 5`). The day is neither zero nor dropped.
- Both records keep their provenance through the assessment the summary depends on (`DEPENDS_ON`; supporting and contradicting ids, typed role edges).
- Change detection classifies such a day as `conflicting_evidence`, not as a sensing gap and never as a departure.
- Other days and spaces are unaffected, because the conflict is read per space and per day.
- Schema: `Feature.disputed_ids` (optional strlist), and `disputed_ids` is a semantic field.

**Correction.** A correction that moves the negative to 23:00, where it no longer meets a detection, revises exactly the D03 summary, the reference baseline and the change record. D03 becomes eligible again with `count 6` and 10 support days.

**Tests:** `test_gate1_review.ConflictingDetectionInMemory` (2 tests, Relate and SQLite). On the pre-fix source, the first fails on `('complete', True) != ('complete', False)`. The second errors there, because `disputed_ids` did not exist yet. **Mutant:** "G1-R11 disputed detection kept as an eligible activity value".

## 11. Knowledge horizon (G1-R05 check)

What was inspected, and what it showed:
- **Ordering time vs physical receipt time.** The journal's `recorded_at` is the **ordering time**. It equals the clock reading unless the clock repeats or steps back; then it is the previous entry's time plus 1 µs. The physical receipt time is not stored separately, so after a clock step back `recorded_at` is not wall-clock time. This is a stated limitation: a journal format change is out of scope. Derived versions keep their actual runtime computation time apart, in `computed_at`.
- **Gap closed.** `Journal.append(recorded_at=…)` bypassed `now()`. The erasure marker passes its intent's time, which gave two entries one time. The invariant now holds in `append()` itself: a supplied time not after the last entry is moved to 1 µs after it. A replayed erasure tombstone takes its time from the intent's stub, which keeps `recorded_at`. A rebuild therefore still matches the live store (`test_governance…rebuilt_from_the_journal_after_erasure_matches`). Test: `KnowledgeHorizon` (an explicit earlier time added). Mutant: "G1-R05 explicit journal time may repeat or go back".
- **Same-timestamp records** (two entries in one clock tick) get distinct, increasing times. `recorded_at <= known_by` therefore selects exactly the journal prefix up to `knowledge_seq`.
- **Worker revisions** cite the change's own position, and read up to that change's recorded time. Both are taken as the maximum with the previous version's horizon, so they move together.
- **Ad hoc answers** read `applied_seq` *before* gathering. An entry applied during the gather is read but not cited. The citation then understates the horizon, and the pending rule withholds the answer (fail-closed), never the reverse.
- **Rebuild.** Positions and recorded times are replayed unchanged, so a rebuilt version cites the same positions.
- **Erasure.** Redaction keeps every position (an `erased` stub with its time), so `knowledge_seq` values stay comparable. Derived objects of the erased subject are deleted, and dependents elsewhere are marked stale (`evidence_erased`).
- **Receipts.** A receipt may cite `(version id, knowledge_seq)` within one journal, identified by its store and release. It must not claim reproducibility once any entry up to that position is redacted. No hash or copy of erased evidence is kept (no `knowledge_head`).

## 12. Owner decisions recorded (for Phase 4 and later)

- **Memory evidence-role edges (Phase 4).**
  - Typed role edges are extended to memory objects. `DEPENDS_ON` stays the dependency and revision backbone; role edges never drive revision.
  - Proposed roles: `SUMMARISES` (Feature → ObservationAssessment); `BASELINE_FROM` (RoutineVersion → Feature, eligible days); `EXCLUDED` (RoutineVersion → Feature, ineligible days); `COMPARED_AGAINST` (ChangeRecord → RoutineVersion); `APPROVED_FROM` (approved RoutineVersion → candidate RoutineVersion).
  - Direction, valid source and target types, and semantics are to be fixed in the Phase 4 receipt contract before receipts rely on them.
  - Every receipt cites exact evidence versions and knowledge horizons.
- **Replay.** Actual historical assessments (stored versions) and replay outputs (`evaluate` at an old cut-off, never stored) stay distinct.
- **Placement verification.** Independent placement verification needs scoped provenance, authority, verification method and time. Until that contract exists, the synthetic fixtures' `independently_verified` placements are **fixture assumptions**, not verified facts.
- **Approver authority.** Before activation drives Phase 5 care decisions, approver authority needs identity, subject scope, authorisation and revocation semantics. Synthetic approvals are unauthenticated and do not establish human authority. No production authentication is built now.
- **Deferred, with limitations stated:** performance (R12, the journal scan in `_has_evidence`), registry decommissioning (`valid_to`), and production deployment.

## 13. Gate 1 verification campaign (frozen commit `8609493`) and closure

### 13.1 Campaign on the frozen commit

Command: `mutation_check.py --jobs 4 --targeted --timeout 1500`, with the full suite run only when the targeted tests did not catch a mutant. 95 mutants; wall-clock about 3 h 10 min (I/O-bound on file-backed Relate).

**Result: 88 caught, 2 missed, 5 error-only, 0 invalid.**

| Mutant | Outcome on `8609493` | Cause | Closure |
|---|---|---|---|
| AUD-09 store ahead of its journal accepted | error only (`IndexError`) | The test used `assertRaises(StoreError)`: under the mutant, the crash escaped as a test error | The test asserts the intended `StoreError` and its message ("do not belong together") through `code()` |
| AUD-16 derived node without a cut-off accepted | error only (`KeyError '_utc'`) | `code()` caught only intended refusals, so a crash in the next check escaped | `code()` now returns `unexpected:<type>` for any other exception, so a crash fails the `assertEqual` against the expected refusal |
| AUD-21 control characters accepted in text | error only (`UnicodeEncodeError`) | Ingest crashed on a surrogate instead of rejecting it, and the crash escaped | An ingest crash is now `self.fail(...)` naming the record |
| AUD-24 directory-store erasure not refused | error only (`OSError`) | As AUD-16 | `code()` as above |
| OBS-R07 schema version mismatch reported as missing constraints | error only (`RuntimeError`) | `assertRaises(StoreError)`: the constraint self-check fired first with another exception | The test requires a `StoreError` naming the schema version; any other exception is a named failure |
| MEM partially covered day used as a normal day | **missed** (full suite OK) | After G1-R01 made eligibility also require no `unusable` intervals, every test with a partial day also had a declared outage, so the completeness check was never needed on its own | New `test_m01b`: a day with 4 h of no coverage record at all (unknown, not declared unavailable) stays `partial`, ineligible, class `incomplete_sensing` |
| G1-R05 explicit journal time may repeat or step back | **missed** (full suite OK) | The existing test supplied an earlier time explicitly; no test checked that the store and the journal agree when the clock itself repeats or steps back | New `IngestTimesUnderAClockStepBack`: with clock ticks 10, 10, 5, 12, 12, 3 s, journal times strictly increase and every stored node's `recorded_at_utc` equals its journal entry's time |

No product code was changed in the closure. Only tests were strengthened, and no accepted exception was broadened: each test now distinguishes an intended refusal, a wrong acceptance and a crash.

### 13.2 Verification boundary

- **On `8609493`:** the 88 caught mutants, the full unmutated suite (267 OK), both demos, the release screen, V1 PASS 21 and the 236 locked hashes.
- **On the closure commit** (tests only): the four affected modules unmutated (`test_foundation_review`, `test_memory`, `test_observability_review`, `test_gate1_review`: 105 tests OK, 167 s) and the 7 affected mutants rerun targeted (result below).
- Product code is identical between the two commits, so the other results carry over.

### 13.3 Closure rerun result

Command: `mutation_check.py --jobs 4 --targeted --timeout 1500 --only <the 7>`. Wall-clock 649 s. The baseline (the union of the targeted modules, 246 tests) passed unmutated.

**Result: 7 caught, 0 missed, 0 invalid, 0 error-only.** Each was caught by a failed assertion in the test named in 13.1.

**Gate 1 mutation total: all 95 mutants are accounted for and caught.** 88 were caught on `8609493`, and 7 on the closure commit, where only tests changed.
