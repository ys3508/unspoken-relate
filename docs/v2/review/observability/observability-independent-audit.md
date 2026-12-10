# Unspoken V2 Phase 2 — Observability: independent audit

Date: 2026-12-09. Auditor: Devin, independent of the implementation. Baseline `a1cbaad346fd2ced547eb52324585f53b0d0333e` (branch `v2/observability`, Claude Code), on the reviewed foundation `6e27f7c`. Review branch: `v2/observability-review`. Companion documents in this folder: [remediation report](observability-remediation-report.md), [test results](observability-test-results.md), [downstream interface risk register](downstream-interface-risk-register.md), [readiness gate](observability-readiness-gate.md).

## 1. Scope, sources and method

I read `docs/v2/observability-implementation-report.md`, the demo output, both foundation review documents, Spec v0.2, Ontology v0.1, the implementation plan, all of `src/unspoken/observability/`, the Phase 2 changes to the foundation (`git diff 6e27f7c a1cbaad`), `tests/v2/test_observability.py` and `tests/v2/_obs.py`.

The design file `observability-engine-spec.md`, which the commit cites as the specification (`docs/v2_update/…`), is not committed. Untracked copies exist in the owner's working copy. As instructed, I did not open them, nor `scientific-evidence-integration-spec.md` or `UIB-hidden-evaluation-protocol.md`. Where this audit judges semantics, the basis is Spec v0.2 §7 and §11, the Ontology, the implementation report's own statements (§3 "decisions", §4 traceability) and the principles in the brief. **Some findings may need checking against the uncommitted spec**; they are marked "spec check".

Method: reproduce every claim, then write throwaway reproduction scripts (outside the repository) against real Relate and SQLite stores built from the journal. Each confirmed defect was fixed where it does not overlap Claude Code's parallel work, and pinned by a regression test that fails on the baseline `src/`. A defect in an overlapping area has an `expectedFailure` acceptance test instead (§5).

Line numbers refer to the **baseline** commit `a1cbaad` unless marked "(fixed)".

Working-copy note: the owner's main working copy (`unspoken-relate`, branch `v2/observability`) has uncommitted changes to 8 foundation files, apparently Claude Code's work in progress. I left it untouched and worked in a separate git worktree.

## 2. Baseline reproduction (summary; details in the test-results file)

| Claim | Reproduced? |
|---|---|
| 178/178 tests | Yes: Python 3.14.0 (411 s on a loaded machine) and 3.11.18 (239 s) |
| 52 Phase 2 tests | Yes (`-p test_observability.py`: 52 OK) |
| 14 observability mutants, 49/49 caught | Yes: 49/49 in a clean worktree of `a1cbaad`. (The implementation report says "13 added" in §1 and "Fourteen" in §5; the file holds 14) |
| Release screen 0 findings over 25 changed files | Yes (25 files, 0 findings) |
| V1 Level-1 PASS 21 | Yes, in the separate V1 environment |
| 236 locked hashes unchanged | Yes (236/236; no locked path changed 6e27f7c..a1cbaad) |
| Demo runs on the real engine | Yes; output byte-identical to `docs/v2/observability-demo-output.txt` |
| Relate/SQLite parity | Yes for the paths tested, and also for every defect below: each one reproduced identically on both stores |

How meaningful the tests are: they assert persisted nodes, edges and queue states, not only return values, and run on both stores. They are good tests. The gaps: no test exercises the `independently_verified` path (the `O.context` helper is never called); no test has a channel without a placement; none has an invalid or imputed record inside *verified* coverage; none corrects an observation's *time*; none checks that counts equal the cited evidence; and no revision test kills a real process (the crash test closes the store cleanly).

## 3. Findings summary

| ID | Sev | Area | Finding | Status | Stop downstream? |
|---|---|---|---|---|---|
| OBS-R01 | P0 | Reducer / spatial attribution | A detection from a channel with **no known placement** supports "detected in *any* space", including a room that does not exist | Fixed | Was yes; fixed |
| OBS-R02 | P0 | Reducer | An **invalid**, **declared-missing**, **imputed** or **suspect** record inside verified coverage still produced `not_detected` / `contradicted`: absence asserted from bad data | Fixed | Was yes; fixed |
| OBS-R03 | P1 | Lineage | Counts include observations that are in no role and have no `DEPENDS_ON` edge (non-contradicting negatives, out-of-space records) | Fixed | Was yes for TRACE; fixed |
| OBS-R04 | P1 | `Engine.explain` | Explaining a stale or replaced version shows its old status as if current | Fixed | Was yes for TRACE; fixed |
| OBS-R05 | P1 | Proposition | `independently_verified` granted on any `verification_state` value: resident self-report, the system itself, a fixture author, or a report about **another property** | Fixed (fails closed); contract field needed | No (path now closed) |
| OBS-R06 | P0 | Foundation `View._as_of`, `View.placements` | A correction that moves an event (or placement) out of a window leaves the **superseded version** in the old window. Present since `499a22e`; my foundation audit missed it | Fixed | Was yes; fixed |
| OBS-R07 | P3 | `RelateBackend.setup` | Opening a schema-1 store reports "97 constraints missing" (`RuntimeError`), not the version mismatch | Fixed | No |
| OBS-R08 | P2 | Erasure | `_subject_nodes` lists labels by hand; a Phase 3 derived label would be missed | Fixed (generic) | No |
| OBS-R09 | P1 | Temporal metadata | Channel registry has **no known-at time**: a channel registered after a cut-off changes historical answers (`all` mode, `not_applicable` → `unknown`), and no revision is queued | Acceptance test; owner: temporal-metadata work | **Yes for Phase 3 baselines** |
| OBS-R10 | P1 | Pending revision | Between a fact's commit and the worker, the matching assessment is served as `current` (both stores) | Acceptance test; owner: pending-revision work | **Yes for Phase 5** |
| OBS-R11 | P1 | Revision worker | If affected-assessment discovery fails, nothing is marked stale; the change is parked and the old answer stays `current` | Acceptance test; owner: pending-revision work | Yes, with R10 |
| OBS-R12 | P2 | Historical freshness | A later stale mark hides an earlier as-of answer (`stored(as_of=…)` returns `result=None`) | Acceptance test; owner: historical-freshness work | No |
| OBS-R13 | P1 | Durable requests | A store rebuilt from the journal has no assessments and no watches: late evidence revises nothing | Acceptance test; owner: durable-requests work | **Yes for Phase 3** |
| OBS-R14 | P1 | Knowledge time | Two versions can share a cut-off but rest on different evidence (late arrival of an early-declared fact); `stored(as_of)` then differs from a recomputation. No record of how far into the journal a version read | Acceptance test; owner: temporal-metadata work | **Yes for TRACE receipts** |
| OBS-R15 | P2 | Persistence | `assess` refuses a version with an earlier cut-off than the latest (`older_cutoff`), so historical recomputations cannot be stored | Interface item | Phase 3 design input |
| OBS-R16 | P2 | Lineage | `DEPENDS_ON` edges carry no role; roles exist only as node properties; the channel registry, which decides `not_applicable` and `channel_in_scope`, is not in the lineage | Interface item | Before TRACE |
| OBS-R17 | P2 | Revision | Derived writes raise no change event, so nothing downstream of an assessment version can be revised | Interface item | Before Phase 3 |
| OBS-R18 | P3 | Proposition | A detection during declared `unavailable` coverage is `supported` with no conflict flag; a negative from one channel and a detection from another, at the same time, count as a conflict even under `union` | Recorded | No |
| OBS-R19 | P3 | Context | Context is matched only if `valid_from` lies in the window; a fact valid from before the window into it is ignored | Recorded (spec check) | No |
| OBS-R20 | P3 | `monitoring_summary` | Uses the literal space name `unplaced`, which could collide with a real room of that name | Recorded | No |

Verified correct (no finding): missing data never becomes zero activity; heartbeat and reconnection never raise capability; a positive detection never raises capability; one channel's failure does not affect another channel or property; partial spatial coverage cannot become verified through `union` or `all`; half-open boundaries and instants (Claude's View fix is right); contradictory coverage stays visible; detection and negative at the same moment give `unresolved`; future verified coverage, `ok` device status and verified placement are refused before their time; resident predicates always stay `unresolved` with `attribution_unknown`; no safety or diagnosis status can be reached; placement correction revises old and new rooms; duplicate delivery and a crash after claim are safe; erasure removes rooms, placements, statuses, assessments and their queue rows with no residue; and the schema-1 → schema-2 migration by journal rebuild yields identical facts.

## 4. Findings in detail

### OBS-R01 (P0) Unplaced channels spoke for every space

- **Where:** `observability/logic.py:290` (`reduce_observations`), with `_placement_in` (`:82`) and `resolve_coverage` (`:229`).
- **Reproduction:** add channel `mystery-pir` (presence) to home-a with **no placement**, and a detection at 08:10. Assessing `kitchen` 08–09 gave `detected / verified_available / supported`, supported by `m-0810`. Assessing `garage`, a space that does not exist, gave `detected / unknown / supported`, supported by `m-0810`.
- **Root cause:** a channel with no placement has capability `unknown` (correct), so it is in `applicable_channels`. The reducer then accepts its records for that space. "May be here" became "is here".
- **Impact:** every downstream module reads `supported` as positive evidence for a place. Phase 3 routines, Phase 5 decisions ("activity in the kitchen") and Phase 6 hypotheses would all inherit invented spatial facts.
- **Fix:** `channel_segment` records `placed`: a placement names this space, even if unverified or of unknown extent, and there is no conflict. The reducer takes records only from `placed_channels`. Unplaced records are counted and cited as context, never as support. Capability is unchanged.
- **Test:** `test_a_channel_with_no_known_placement_is_not_evidence_about_a_space`, `test_a_conflicting_placement_does_not_place_the_channel` (both stores). **Mutant:** OBS-R01.
- **Residual:** a channel placed by an *unverified* placement in the space still supports `detected_in_scope`. This is a policy choice for the owner (spec check).

### OBS-R02 (P0) Bad records under verified coverage produced a negative

- **Where:** `logic.py:307`.
- **Reproduction:** with verified coverage and complete receipt for kitchen 08–09, a single record at 08:10 that is `invalid`, `no_record` (the source says it did not collect), or `quality=imputed` gave `not_detected / verified_available / contradicted`, with empty `uncertainty_reasons` and no contradicting id.
- **Root cause:** once no detection is present, the result depends only on the window's capability. The records that undermine it are classified (`invalid`, `declared_missing`, `unusable`) and then ignored.
- **Impact:** violates "invalid, suspect and imputed observations cannot establish direct observed facts" and Spec §7 (missing is not absence). This is the most dangerous output for Phase 5: a confident "nothing happened" built on records that say the data is bad.
- **Fix:** `not_detected` additionally requires that no placed record in the window is invalid, declared-missing or unusable. Otherwise the result is `invalid` or `no_record`, the status is `unresolved`, and the reasons are `insufficient_evidence` or `source_not_collected`, with the records cited.
- **Test:** `test_invalid_missing_or_imputed_records_block_a_negative_under_verified_coverage` (4 subcases × 2 stores), plus the positive control `test_a_clean_negative_still_contradicts`. **Mutant:** OBS-R02. Claude's mutant "outage window filled as zero activity" was re-targeted to the changed line; its meaning is unchanged.

### OBS-R03 (P1) Counted evidence missing from the lineage

- **Where:** `logic.py:334` (`considered`) and the branches below it.
- **Reproduction:** a window with a detection at 08:05, a negative 08:30–08:40 and a hall record at 08:15. `counts` reported `explicit_negatives=1` and `outside_scope_or_unplaced=1`, but neither id appeared in any role or `DEPENDS_ON` edge.
- **Impact:** a TRACE receipt built from roles would cite less than the numbers it presents. A correction or erasure of the omitted negative reaches the assessment only through the time-overlap watch, never through the dependency graph. Spec §11.2 expects dependencies to find what used a fact.
- **Fix:** `_cite_all` puts every classified observation that is not supporting or contradicting into `context_ids`, and so into `DEPENDS_ON`. A verified-context report that was considered but does not qualify is cited as context too.
- **Test:** `test_every_counted_observation_is_in_the_lineage` (both predicates, both stores; checks that the edges equal the roles and that the counts sum to the cited records). **Mutant:** OBS-R03.
- **Residual:** OBS-R16 (no roles on edges; registry not in the lineage).

### OBS-R04 (P1) Explanations could present a stale answer as current

- **Where:** `engine.py:255` (`explain`).
- **Reproduction:** an assessment was made stale by a coverage correction. `explain()` returned `status: "supported"` (the stored value), with no freshness and no successor.
- **Fix:** `explain` reports `freshness`. A stale version has `status=None` with `stale_status` and `stale_reason`; a replaced version has `superseded_by`, `original_status`, and `status` `superseded` (or `None` if also stale). The evidence and roles of that exact version are unchanged.
- **Test:** `test_explain_never_presents_a_stale_or_replaced_version_as_current` (both stores). **Mutant:** OBS-R04.
- **Coordination:** this is the explain path only. `stored()` and `history()` presentation belongs to the historical-freshness work (OBS-R12).

### OBS-R05 (P1) "Independently verified" without independence

- **Where:** `logic.py:349`.
- **Reproduction:** a detection plus a context fact `detected_in_scope = kitchen` with `verification_state=independently_verified` gave `independently_verified` when the fact's `source_role` was `resident`, `system` or `caregiver`. It also gave `independently_verified` for a **door_open** request, from a report that says nothing about door state.
- **Root cause:** only the predicate, the space and the state field were checked. The context contract has no property, and there was no rule on who may verify.
- **Fix:** `logic.verifies()` requires the predicate, the space, the state, an independent role (`caregiver`, `clinician`, `operator`; not `resident`, `system` or `fixture`) **and** that the fact names the request's property. `unspoken.ingest/1` has no property field for context facts, so no stored fact can satisfy that, and the path **fails closed**: such facts are cited as context and the status stays `supported`.
- **Test:** `IndependentVerification` (the pure rule across every condition; through the store, it fails closed). **Mutant:** OBS-R05.
- **Owner/interface:** add `property` (and preferably `verified_by` and a verification time) to the context contract, and confirm the role list. See the risk register, item I-05.

### OBS-R06 (P0) A superseded version stayed in its old window (foundation)

- **Where:** `store/view.py:46–62` (`_as_of`, baseline lines 57 ff.) and `View.placements` (`:113`). The same logic exists at `499a22e` and `6e27f7c`.
- **Reproduction (Relate and SQLite):** `k-mv` was at 08:10; a correction moved it to 10:10, known at 11:00. As of 12:00, window 08–09 returned `k-mv@1` and window 10–11 returned `k-mv@2`: **both versions current at once**. An assessment of 08–09 revised after the correction stayed `detected`. The same happened for a placement whose validity was corrected.
- **Root cause:** the event-window condition was in the query, so "newest version known by then" was chosen only among the versions inside the window.
- **Impact:** every as-of read with a window (all observability inputs, and every Phase 3 baseline window) can resurrect superseded facts. This breaks the core as-of guarantee the foundation claims.
- **Fix:** the window query selects candidate logical ids only. All versions of those ids known by `as_of` are then read, the newest is taken, and only then is the window applied. Placements are filtered the same way. The index still narrows candidates.
- **Test:** `test_a_correction_that_moves_an_event_takes_the_old_version_out_of_its_window` (also checks the answer as of 10:30, before the correction was known), `test_a_corrected_placement_interval_takes_the_old_version_out_of_its_window`, both stores. **Mutant:** OBS-R06.
- **Note for the foundation audit:** add as a missed finding against `499a22e`. My foundation tests corrected values, never times.

### OBS-R07 (P3) Schema-version mismatch misreported

Opening a real schema-1 store (built with the foundation code from the same journal) failed with `RuntimeError: store schema is incomplete: 97 constraints missing`. The migration path itself works: rebuilding from the journal under schema 2 gives facts identical to the schema-1 store, apart from the schema id (`observability-test-results.md` §5). **Fix:** `setup` returns the stored meta before the constraint check when the schema or its version differs, so `Store.open` raises `StoreError: store was created with schema='unspoken-graph/1'`. **Test:** `test_a_store_of_another_schema_version_is_refused_by_name`. **Mutant:** OBS-R07.

### OBS-R08 (P2) Erasure label list

`privacy.py:70` named labels one by one. A later derived label with `scope_id` (any Phase 3 record) would survive erasure. The residue check would then raise `ErasureIncomplete` after the store had already been modified. **Fix:** iterate over every active label that has `scope_id` or `channel_id`. **Test:** registers a hypothetical `FutureDerived` label and checks that it is reached. **Mutant:** OBS-R08.

### OBS-R09 (P1, temporal metadata) Registry known after the cut-off

- **Where:** `engine.py:115` (`view.channels(scope)` has no `as_of`; `store/view.py:136`); channel records have no `available_at` (`contracts/records.py:50`).
- **Reproduction:** an assessment at cut-off 09:30, then `new-pir` was registered. Re-evaluating at the same cut-off: in `all` mode `not_detected / verified / contradicted` became `no_record / partial / unresolved`. For a property with no channel, `not_applicable` became `unknown`. No change event was queued, so the stored version stays "current" while a rebuild's recomputation differs.
- **Root cause:** registry entities (release, household, channel) carry only the journal's `recorded_at` (system time), never a known-at time in the release's basis. The two clocks cannot be compared: in the fixtures the journal clock is a month *earlier* than the event times.
- **Impact on Phase 3:** baselines and historical windows silently depend on today's registry. "A historical assessment must not use a channel that was unknown at that checkpoint" cannot be guaranteed. **Downstream blocker** for any baseline that spans a registry change.
- **Requirement:** registry records carry a known-at time in the release basis (`available_at` and `availability_basis`), and probably validity (`valid_from`/`valid_to`) for decommissioned channels. `View.channels(scope, as_of=…)` filters by it. Registering a channel raises a change event. **Acceptance tests:** `RegistryKnownAt` (2, expected failures).

### OBS-R10 (P1, pending revision) Stale-in-waiting served as current

Reproduced on Relate and on SQLite. The assessment was taken at 09:30, then a detection known at 10:00 was committed. With the change still `pending`, `stored()` returned `freshness=current / not_detected / contradicted`. The window lasts until a worker runs, and across a process restart (my kill test leaves the change requeued, and the assessment shows as current until then). **Requirement:** a read of a stored assessment checks for pending or in-flight changes that match its watch or dependencies, and reports `freshness=pending_revision` (or stale) with the change ids. Alternatively, ingest marks watch matches in the same transaction as the fact. **Acceptance test:** `PendingRevision{Relate,Sqlite}`.

### OBS-R11 (P1) Discovery failure leaves answers current

`revision.py:124/145`: if `affected()` raises, `targets` is empty, so nothing is marked stale. After `MAX_ATTEMPTS` the change is parked `failed` and the assessment is still `current`. **Requirement:** if discovery fails, mark every candidate by a conservative rule as not current (for example, every latest assessment of the fact's household whose window overlaps the fact), or rely on the OBS-R10 read-time check, which covers this case too. **Acceptance test:** `RevisionFailures`.

### OBS-R12 (P2) Historical presentation altered by a later stale mark

After a correction and revision, `stored(q, as_of=09:30)` returns v1 with `freshness=stale` and `result=capability=status=None`. Yet at 09:30, v1 *was* what the system knew. "What was known then" and "fit for current use" are two fields and are currently collapsed into one. **Requirement:** as-of reads return the stored values and status as known at the cut-off, plus a separate current-fitness field (stale, superseded_by). Current authorisation, withdrawal and erasure still apply: they are enforced by `Store.select` on every read (verified by Claude's `test_revocation_is_a_denial_not_an_empty_window`). **Acceptance test:** `HistoricalFreshness`.

### OBS-R13 (P1, durable requests) Assessments vanish on rebuild

A rebuilt store has 0 assessments. A late detection is then processed with `affected=[]`, so nothing is revised and no watch exists. Phase 3 memory built on stored versions would be lost or silently stop updating after any rebuild, including the rebuild that erasure recovery or a migration performs. Requirements and acceptance tests are in the risk register (I-01). **Acceptance test:** `DurableRequests`.

### OBS-R14 (P1, temporal metadata) One cut-off, two answers

The sequence was: v1 at 09:30; a negative known at 12:00 gives v2 (cut-off 12:00, `contradicted`); then a detection *declared* known at 10:00 arrives, giving v3 (cut-off 12:00, `supported`). Two versions now share cut-off 12:00 with different evidence. `stored(as_of=10:00)` says v1 `contradicted`, but recomputing at 10:00 now says `supported`. The cut-off is a source-declared knowledge time; the order in which the system actually received evidence is recorded nowhere on the version (`recorded_at_utc` is set to the cut-off, `engine.py:196`). **Requirement:** every derived version records the journal position (sequence number and head hash) it read up to, alongside the cut-off. Receipts cite (version id, journal position). **Acceptance test:** `KnowledgeHorizon` (asserts a `knowledge_seq` field; the field name is a proposal).

### OBS-R15 to OBS-R20

- **R15:** `engine.py:178`. One chain per question means a recomputation at an earlier cut-off cannot be persisted after a later version exists. Phase 3 will want to store historical evaluations, for example a baseline built at an old cut-off. Decide whether versions are keyed by (question, cut-off) or form one knowledge-progression chain.
- **R16:** `engine.py:185`. Every evidence item gets the same `DEPENDS_ON` edge type, and roles live only in node list properties. A graph traversal (TRACE lineage export, reverse impact by role) cannot tell supporting from contradicting evidence without parsing node properties. The channel registry decides `not_applicable` and `channel_in_scope` yet is absent from the lineage, because `DEPENDS_ON` targets must be `Evidence` and `Channel` is a registry node.
- **R17:** `store/base.py:182`. Derived batches carry no change specs, so writing a new assessment version queues nothing. A generic worker for Phase 3+ cannot find what depends on an assessment version.
- **R18:** policy edge cases in `logic.py`. Detection during declared outage: is the coverage record wrong, or the detection? Cross-channel "conflicts" under `union`.
- **R19:** `engine.py:136`. A context fact's `valid_to` is ignored (spec check).
- **R20:** `engine.py` `monitoring_summary`. The sentinel `unplaced` is used as a space name.

## 5. Coordination with Claude Code's parallel work

| Claude's assigned area | Findings here | What I did | Interface changes Claude must know |
|---|---|---|---|
| Durable assessment requests | OBS-R13, R15 | Reproduced; acceptance test; requirements in risk register I-01 | — |
| Pending-revision stale protection | OBS-R10, R11 | Reproduced on both stores; acceptance tests | `explain()` now returns `freshness`, `superseded_by`, `stale_status` (R04) |
| Historical freshness | OBS-R12 | Reproduced; acceptance test | Same `explain` fields; keep them consistent with `stored`/`history` |
| Temporal metadata | OBS-R09, R14 | Reproduced; acceptance tests; field proposal (`available_at` on registry, `knowledge_seq` on derived versions) | — |
| Phase 3 Temporal Memory | R01, R02, R06 change results Phase 3 would consume; R08 makes erasure generic | Fixed | `logic.evaluate` takes an optional `prop`; segments gain `placed_channels`; `context_ids` now cites every counted observation; `View` window reads now return only current versions |

Files touched that Claude may also be editing: `store/view.py` (`_as_of`, `placements`), `store/relate_store.py` (`setup`), `governance/privacy.py` (`_subject_nodes`), `observability/logic.py`, `observability/engine.py` (`explain`, one call), `tests/v2/mutation_check.py`. Each edit is localised (see the remediation report).

## 6. Mandatory integration requirements (review branch ↔ Claude's `v2/observability-closure` `592340f` and `v2/temporal-memory` `91125f1`)

Found with `git merge-tree`, which writes nothing. Both branches conflict with `v2/observability-review` in exactly two files. I read only the two diffs; Phase 3 itself was not reviewed.

**`src/unspoken/governance/privacy.py` (`_subject_nodes`).** Claude extends the hand-written label list with `MonitorRequest`, `Feature`, `RoutineVersion` and `ChangeRecord`; this branch replaces the list with a loop over every active label that has `scope_id` or `channel_id` (OBS-R08). Resolution: **keep the generic loop**. I checked that all four labels are active and carry `scope_id` in `temporal-memory`'s schema, so the loop covers them. Keep `test_erasure_reaches_every_active_label_that_names_a_subject_or_channel`, which then also checks Claude's labels.

**`src/unspoken/store/view.py` (`_as_of`, `placements`, `channels`).** Claude routes every read through `View._sel()`, which adds `recorded_at_utc <= known_by` (a second knowledge axis); this branch rewrites `_as_of` and `placements` to take the newest version *before* applying the window (OBS-R06). Requirements for the merge:
1. Keep OBS-R06's order (newest known version first, window second) in **both** `_as_of` and `placements`.
2. **Every** select, including this branch's second query (`logical_id IN …`) in `_as_of` and the unwindowed placements query, must go through `_sel()`. Otherwise `known_by` is bypassed and a version recorded after `known_by` leaks in. This is the one place where a naive conflict resolution introduces a new defect.
3. Keep `channels()` through `_sel()` (Claude's change, a partial answer to OBS-R09 on the system-time axis). It does not cover source-time cut-offs without `known_by`, so `RegistryKnownAt` stays a requirement.
4. After resolving: run `test_observability_review.py` on both stores. Expect any acceptance test that the parallel work now satisfies to report "unexpected success"; remove its decorator only after checking that it passes for the right reason (see the `HistoricalFreshness` note in the test-results file). Then run one full mutation run on the integrated tree. That run is deferred and has not been done.

Other files both branches touch (`observability/engine.py`, `tests/v2/mutation_check.py`) merged cleanly in the trial. I did not check the merged result semantically, and it must be tested after integration.

## 7. Verification status (honest summary)

| Verification | Status |
|---|---|
| Baseline claims (178 tests, 49/49 mutants, demo, screen, V1, hashes) | Reproduced |
| Every defect reproduction on both stores | Done |
| New tests fail on baseline `src/` | Done (fixed-defect tests; three documented as positive controls or pins) |
| Full suite after fixes, Python 3.14 and 3.11 | Passed (207, 8 expected failures) |
| Full mutation run after fixes | **Incomplete**: 49/57 in one run plus 8/8 in a separate run on the same code; a single complete run is deferred to the integrated tree |
| Merge with Claude's branches | **Not done** (conflicts identified, not resolved) |
| Conformance to the uncommitted observability spec | **Not verified** (file not read) |
| Linux | **Not verified** |

