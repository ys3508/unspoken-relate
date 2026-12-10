# Phase 6 (provisional): competing hypotheses, evidence independence, next best evidence

Branch `v2/hypothesis-intelligence-provisional`, based on the frozen Gate 2 delivery `7c6bbd3` (product code `eb296ac`). Provisional until Gate 2 findings are reconciled and integrated. Synthetic development only. Rule versions `hyp/0.1-unvalidated` and `nbe/0.1-unvalidated`: every rule, ordinal level and priority class below is a development rule, not a validated or clinical one. Nothing here produces a probability, a risk score or a diagnosis.

## 1. What the engine answers, and where

| Question | Where it lives | Graph |
|---|---|---|
| What changed? | the latest `ChangeRecord` version (Phase 3) | `Hypothesis -ABOUT_CHANGE-> ChangeRecord` |
| Which explanations apply? | `rules.applicability` → `applicability` (applicable / not_applicable / undetermined) | field on each `Hypothesis` |
| Which concrete propositions? | one `Hypothesis` per family H1-H6, two parts: `presence_*` (factor was present) and `relationship_*` (it explains the change) | versioned node |
| What supports / contradicts each part? | `contributions` | `FACTOR_SUPPORTED_BY`, `FACTOR_CONTRADICTED_BY`, `LINK_SUPPORTED_BY`, `LINK_CONTRADICTED_BY`, `SENSING_BASIS` |
| What is missing? | `gaps` (kind, addressable, requirement, reason) | in the node; the evidence each gap cites is a graph edge |
| Which evidence shares sources? | `independence` (pairs, categories, groups) | reporter of each context fact; Phase 4 lineage for derived inputs |
| What is unresolved? | parts with `unresolved` and their reason (`no_evidence`, `conflicting_evidence`, ...) | |
| What evidence next, and why? | `EvidenceRecommendation`: candidates, eligibility, discrimination contract, priority class, deferred and excluded with reasons, or abstention | `TESTS -> Hypothesis`, `CONSTRAINED_BY -> CareCase`, `DEPENDS_ON -> Hypothesis` |
| How does new evidence revise it? | the existing revision worker (`after` hook); a version only when content changes | `SUPERSEDES`, `DEPENDS_ON` |
| Does the care action change? | No automatically: no owner-approved rule lets a hypothesis change a care action (open requirement, §6) | care decisions never `DEPENDS_ON` a hypothesis |

## 2. Hypothesis contract (`src/unspoken/hypothesis/rules.py`)

- **Families:** H1 health/functional, H2 routine, H3 household composition/visitors, H4 environmental, H5 sensing/technical, H6 other/unknown. Not exclusive, never normalised, no winner.
- **Applicability:** H1 is `undetermined` unless the household is single-occupant (household activity is not a resident's); H3 is `applicable` with multiple/unknown occupants or a reported visitor, else `undetermined`; H4 is `undetermined` without environmental information (unless the construct is time-of-day); H5 and H6 are always applicable. H1/H2 become `not_applicable` only with an independently verified `household_unoccupied` covering the whole interval. Not applicable is not contradicted.
- **Evidence (context facts):** a fact counts only if its `reported_by` held the operation when it was reported (`report_context`; `record_functional_observation` for H1), checked with the Phase 5 `authorise`. Otherwise it is cited as `unverified` (edge `CONTEXT_FOR`) and leaves an `unverified_context` gap. H1 presence needs an `independently_verified` clinician record; even then the relationship part stays unresolved (an observation within its scope is not an explanation of the household change).
- **Relationship part:** needs an independently verified `explains_observed_change` / `does_not_explain_observed_change` fact for that family, and an established factor; it is never stronger than the factor it links (verified only if the factor is verified). An absent factor contradicts both parts.
- **H5:** sensing-class days of the change (device failure, relocation, incomplete sensing) support presence via `SENSING_BASIS` (a sensing limitation, not behaviour); independently verified placement of every channel in the change's spaces contradicts it (Phase 5 placement provenance contract; a placement's own `verification_state` counts for nothing).
- **H6:** both parts stay unresolved (`outside_model_cannot_be_observed` / `..._cannot_be_excluded`); its gap is not addressable.
- **Conflict:** supporting and contradicting evidence on one part → `unresolved`, reason `conflicting_evidence`, `conflict: true`, both lists kept.
- **States:** `supported`, `contradicted`, `unresolved`, `independently_verified`. `superseded` is only a version status; `pending_revision` / `stale` are freshness (fail-closed reads).

## 3. Evidence independence (`independence.py`)

Categories: `known_shared_evidence`, `known_shared_source` (same channel or same human reporter), `shared_coverage_basis`, `no_known_overlap`, `independence_unknown`, `verified_independent` (only with an explicit verification; none exists in this rule version). Phase 4's `independent_direct_sources` is read as `no_known_overlap` only. Groups merge every pair not known to be separate, and every pair not examined (conservative); `known_distinct_groups` is reported, `independence_claimed` is always false. A missing reporter is `independence_unknown`, never a new source. Pairs across evidence kinds (a ChangeRecord and a placement verification) are recorded as `independence_unknown` with basis `different_evidence_kinds_lineage_not_compared`. Circularity: anything whose label is a hypothesis or downstream of one (`Hypothesis`, `EvidenceRecommendation`, `DecisionVersion`, `CareCase`, `Notification`) is reported as `circular_corroboration`; the rules never read such objects, and the dependency graph keeps care decisions and hypotheses separate (test `test_care_decision_and_hypotheses_do_not_feed_each_other`).

## 4. Knowledge gaps

Each unresolved part yields a gap: `missing_information`, `missing_sensing_verification`, `unverified_context`, `conflicting_evidence`, `not_establishable_by_modality` (H1 when household activity cannot be attributed; not addressable), `outside_model` (H6; not addressable). Each lists the supporting/contradicting evidence, the unverified reports, the requirement, scope and interval.

## 5. Next best evidence (`nbe.py`)

- **Candidates** (rule table `DISCRIMINATION`): verify device placement (`verify_placement`), verify device coverage (`verify_coverage`), clarify routine / household composition / environment (`report_context`), authorised functional observation (`record_functional_observation`), clarify report provenance (for unverified reports), urgent verification (from an open URGENT_VERIFY case), and additional ambient observation (always excluded: same sensors, cannot establish any explanation). One candidate per actor who holds the operation.
- **Hard constraints first:** modality (`unsupported_by_modality`), already verified, authorisation (`requires_authorization`), declared unavailability (a context fact `evidence_unavailable` naming the kind → `requires_external_availability`).
- **Discrimination contract per candidate:** the (family, part) it can test, families it distinguishes, what counts as support / contradiction / no answer, `establishes` (context only vs tests the relationship), what it cannot establish, and `new_source` (an actor who already reported on that family is a known shared source).
- **Priority classes:** 0 urgent care obligation (always first, even when no verifier is authorised); 1 executable and discriminating; 2 informational (needs authorisation or availability); 3 excluded.
- **Proportionality (declared rule):** while a low/medium-burden, low/medium-privacy executable candidate exists, high-burden or high-privacy ones (the functional observation) are deferred with that reason, never dropped.
- **Selection:** Pareto dominance on (tests ⊇, reliability, source novelty, burden, privacy, cost); every non-dominated candidate is recommended (ties kept); `operational_order` is labelled `operational_tiebreak_not_scientific`. Nothing in classes 0-1 → `abstain` with `no_useful_authorized_evidence_available` and the reasons.
- **Lifecycle implemented:** generation (versioned, exact input versions), supersession (`SUPERSEDES`), withdrawal of a candidate when its gap closes or its actor loses authority (next version). A recommendation is never evidence (it is not read by the rules).

## 6. Care integration and execution order

Order inside one revision pass (worker `after` hooks, extensions `[Memory, Care, Hypothesis]`): observation assessments → memory → ChangeRecord → care decision → hypotheses → next best evidence. Care obligations constrain the recommendation (`CONSTRAINED_BY`, cited, never followed, never support). Hypotheses never change a care action: there is no owner-approved transition for it. **Open policy requirement:** which Phase 6 states, if any, may change a care recommendation (e.g. whether a verified sensing limitation may move REVIEW to COVERAGE_LOST). Until approved, care behaviour is unchanged; tests show a supported benign explanation leaves an urgent case OPEN and the decision unversioned. The pending Phase 5 policy clarifications (Q2, Q7, Q8, placement verifier roles) were **not** implemented here: they wait for Gate 2 reconciliation.

## 7. Selective revision (no new mechanism)

`HypothesisHandler.after` reacts to: a ChangeRecord version in the pass (that change); a context fact (only changes whose interval overlaps it, and only the families that fact bears on: each `Hypothesis` depends only on its own family's facts); a grant or placement verification (the household's changes; unchanged content writes nothing); a CareCase version (the household's recommendations). Other households are never read. Reads are fail-closed: a hypothesis or recommendation is `pending_revision` while its memory inputs are pending (memory's pending set follows `DEPENDS_ON` to dependants, so it reaches hypotheses through the graph), or while a relevant context fact, grant, placement verification or care event of the household waits in the queue (failed changes stay pending). Historical reads keep earlier versions with `current_freshness`.

## 8. Graph schema and contract changes

- `unspoken-graph/4`: `Hypothesis` (activated from the ontology's declared label) and new `EvidenceRecommendation`; `ContextFact.reported_by`; roles `ABOUT_CHANGE`, `FACTOR_SUPPORTED_BY`, `FACTOR_CONTRADICTED_BY`, `LINK_SUPPORTED_BY`, `LINK_CONTRADICTED_BY`, `SENSING_BASIS`, `EXCLUDED_CONTEXT`, `TESTS`, `CONSTRAINED_BY`. Existing role names were not overloaded; `DEPENDS_ON` remains the only revision edge. Synthetic stores rebuild from the journal.
- Ingest `unspoken.ingest/1` (additive): optional `context_fact.reported_by`; operations `report_context`, `record_functional_observation`, `verify_coverage`. `schemas/ingest-1.schema.json` regenerated.
- TRACE (additive): new labels in `DERIVED`, new roles in `ROLE`, receipt conclusions and fitness for the two labels (via `mem.hypothesis`; `ReadAPI(hypothesis=...)` sets it).
- Read contract `unspoken.read/0.3-provisional`: `hypotheses`, `hypothesis_history`; schema `schemas/read-0.3-provisional.schema.json`; examples 27-38 generated by the real engine (`tests/v2/make_trace_examples.py`); 01-26 regenerated (contract string and `computed_at` only).
- **Add Evidence command (for Codex):** an ingest record `context_fact` with `subject_scope`, `predicate` (`routine_change`, `visitor_present`, `household_composition_change`, `environment_change`, `device_issue`, `functional_observation`, `explains_observed_change`, `does_not_explain_observed_change`, `household_unoccupied`, `evidence_unavailable`), `value_text`, `valid_from` / `valid_to`, `available_at`, `verification_state`, `source_role` and `reported_by`. The engine decides whether it counts; the UI never does.

## 9. Not implemented (scope kept, deferred with reasons)

- Recommendation acceptance / evidence-request / acquisition events as separate journalled records: the read model distinguishes generation from evidence, but user acceptance and request commands need the Codex command contract (proposal: a `care_event`-like `evidence_request` record authorised by a new operation). Not built, to avoid touching the Phase 5 care lifecycle under Gate 2 review.
- Verified independence: no contract exists for verifying that two sources are independent, so `verified_independent` is never produced.
- Scientific context (Phase 7): extension point only. Rules accept no scientific input yet; the science specification's `get_candidate_explanations` / `get_evidence_candidates` / `get_boundaries` map onto `applicability`, `DISCRIMINATION` and the modality constraint. `policy_eligible` stays false.
- What-if (Phase 7): the engine is deterministic, reads only the store through its grant and a clock injected via the observability engine, so it can run unchanged on an isolated in-memory Relate replay of the journal.
- Relate/SQLite parity for Phase 6 was not added (SQLite kept only as the existing comparator; owner direction).
- Resident-level propositions: household level only.

## 10. Verification (on the commit that adds this report)

Test cost: pure rules are tested without any store (39 tests, under 0.01 s). Graph behaviour runs on native in-memory Relate (`UNSPOKEN_TEST_STORE=memory`); only erasure and journal rebuild are pinned to file-backed Relate. SQLite is not used.

| Command (from `tests/v2`, `PYTHONPATH=../../src:.`) | Store | Result | Wall clock |
|---|---|---|---|
| `unittest test_hypothesis_rules` | none | 39 OK | < 1 s |
| `unittest test_hypothesis` (Graph, Revision, Urgent, Governance) | memory; 2 tests file | 21 OK | 63 s (mutant baseline) |
| `unittest test_trace test_contracts test_store test_hypothesis_rules` | memory | 102 OK | 117 s |
| `mutation_check.py --targeted --only "HYP "` | none | 11/11 caught by failed assertions | 1 s |
| `mutation_check.py --targeted --only "HYPG "` | memory | 3/4 caught by targeted tests; see below | 813 s (2 jobs) |
| `mutation_check.py --targeted --only "HYPG pending context"` (after adding `test_rev04_pending_grant_withholds_the_recommendation`) | memory | 1/1 caught by that test | 126 s |
| `public_verify/screen_release.py` on `src`, `tests/v2`, `schemas`, `docs/v2/hypothesis`, `docs/v2/trace` | — | 0 findings | seconds |
| `public_verify/verify_public.py` (V1 research venv) | — | PASS 21; 236 locked hashes unchanged | ~1 min |

Mutant "HYPG pending context served as current" was not caught by the targeted module in the first run: memory's pending rule already covers context facts, so the test only exercised that path. The runner escalated to the full suite, where it failed only `test_examples_follow_the_schema` because the example files were being regenerated at that moment. That is not a semantic catch, so it is counted as missed. A test for the case only the hypothesis rule sees (a pending grant) was added, and the mutant is now caught by it. That escalated run also executed 374 tests with this single failure, but it was a mutated run and is not reported as a clean regression.

**Not run on this commit:** the complete unmutated V2 suite (`test_care`, `test_memory`, `test_observability*`, `test_gate1_review`, ...) in one clean run. It is deferred to the coordinated Gate 2 integration run, so as not to load the machine while Devin's Gate 2 review runs. Shared files changed by Phase 6 are additive (enums, ingest field, schema labels and edges, TRACE role and label tables, ReadAPI endpoints); see section 8.

## 11. Gate 2 dependencies and suspected Phase 4/5 issues (recorded, not fixed here)

- `trace.lineage.shared_ancestry` reports `independent_direct_sources: true` when no overlap is found; that wording overstates "no known overlap". Phase 6 reads it only as `no_known_overlap`. For Gate 2 reconciliation.
- `ReadAPI` did not attach the care engine to `mem.care` for receipt fitness; Phase 6 attaches `mem.hypothesis` itself. For Gate 2 reconciliation.
- Phase 6 relies on: the revision worker `after` hooks and their extension order; `memory._pending` following `DEPENDS_ON`; `open_changes` status semantics; `care.authority.authorise`; `placement_status`. Any Gate 2 fix to these must be followed by rerunning `test_hypothesis` and the HYPG mutants.
- Open owner decisions: which Phase 6 states may change a care action; a contract for verified source independence; the evidence-request command for Codex; verifier roles for coverage verification (`verify_coverage` is a synthetic operation).

## 12. After Gate 2 integration (merge of `v2/gate2-integration` at `6ba48a0`)

**Merge.** The merge took Devin's two fixes (G2-C15, G2-T09) and the owner directions: operator requeue, the reopening rule, unresolved urgent obligation, follow-up and synthetic escalation, administrative cancellation and policy `synthetic-care@0.2`. Conflicts were resolved by keeping both sides:
- `OPERATIONS` holds the Phase 6 and Gate 2 operations;
- the mutation list keeps both sets;
- the graph schema is now **`unspoken-graph/5`**, because both branches had used `/4`;
- the read contract stays **0.3**, and carries the Gate 2 case state and fields.

**Section 11 items now settled.**
- `ReadAPI` receipts take the care engine (G2-T09).
- The `independent_direct_sources` wording is still Phase 4's. Phase 6 still reads it only as "no known overlap".

**Cross-layer fix found at the merge.** An `UNRESOLVED` urgent case keeps `urgent_verification_outstanding` (direction 3). `HypothesisEngine._urgent` counted only the open states, so the recommendation would have dropped that obligation. It now includes any urgent case carrying that obligation. Added:
- test `test_hypothesis.Urgent.test_an_unresolved_urgent_case_keeps_its_obligation_first`;
- mutant `HYPG unresolved urgent obligation dropped from the recommendation`, caught by that test (91 s).

**Verification on `4d8e731`.**
- **Full suite:** in-memory Relate, with tests pinned to files run on files: **406 tests, OK** (774 s, 1 process). This is the first complete clean run that includes Phase 6.
- **Mutant anchors:** all 144 occur exactly once.
- **Not rerun:** the other 15 HYP/HYPG mutants. Their anchors and catching tests are unchanged, and the only Phase 6 product line changed is `_urgent`.

**Still open for Phase 6.**
- **Command records:** the evidence-request, acceptance and acquisition commands (section 9).
- **Care movement by hypotheses:** the owner decision on which Phase 6 states may move a care recommendation (section 6).

## 13. Phase 6 completion (`89c8307`, test fix `4d33e85`)

The scope and contracts are in `docs/v2/hypothesis/phase6-completion.md`. Both items under "Still open for Phase 6" in §12 are now closed. The evidence-request lifecycle exists. The owner direction on care is implemented as `synthetic-care@0.3`: care reads verified evidence directly and never reads a hypothesis label or state.

| Check | Code | Backend | Result | Wall clock |
|---|---|---|---|---|
| Targeted regression: rules, contracts, gate2_gaps, phase6_completion, hypothesis, trace, care, gate2_closure, gate2_review | working tree → `89c8307` | in-memory Relate (+ file store where pinned) | 188 run, 2 failed. The schema still pinned `independence_claimed` to `false` (fixed: it is now boolean, and `verified_pairs` was added). One test still expected rule version `hyp/0.1` (updated to `hyp/0.2`). The 16 affected tests were rerun: OK | 8 min 15 s; rerun 40 s |
| Mutants: 13 new + 2 re-anchored + 8 whose code changed nearby | `89c8307` | targeted, 2 workers | Baseline 287 OK. 22/23 caught. 1 missed: "care 0.3 ignores a verified coverage impairment". The full suite (439) also passed under that mutant: a real test gap, because only the change-record path was tested | 20 min |
| Gap closed: pure test of the 0.3 rule on an observation assessment | `4d33e85` | pure | The missed mutant is now caught by a failed assertion (`['RECORD']` vs `['ABSTAIN','COVERAGE_LOST']`) | 1 min 24 s |
| Release screen (63 staged files) | `89c8307` | — | 0 findings | — |
| V1 | `89c8307` | — | PASS 21; manifest `073f9b55`; 236/236 locked hashes unchanged | — |

**Carry-forward.** Two existing mutants had lost their anchors because their code changed. Both were re-anchored and rerun: TRACE "stale input ignored" and HYP "unverified functional report supports health". Every other mutant whose anchor lies within 3 lines of changed code was also rerun (the 23 above). All other mutants were left alone, since their anchors and code are untouched. All 161 anchors match exactly once.

**Not run (reserved for the Phase 6–7 delivery):** the full V2 regression and the demos.
