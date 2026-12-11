# Gate 3 implementation locator and evidence handoff

Responds to Devin's `docs/v2/review/gate3-independent-review.md` at `044189bd`, read from git
(SHA-256 `ead7af6a…`), and to the protocol `gate3-review-protocol.md` at `9340c5e`. This is a guide
to where things are, not a replacement for independent testing. Devin's adversarial tests and the
hidden UIB material were not accessed.

- **Every path and line number below was checked against the frozen target `eb6d95d`**, using a
  detached read-only worktree of that commit.
- **The frozen target is unchanged.** This document and `gate3-evidence/` sit on the correction
  branch `v2/gate3-corrections`, which branches from `eb6d95d`.
- **Commands** run from `tests/v2` with
  `PYTHONPATH=../../src UNSPOKEN_TEST_STORE=memory python -m unittest …`, using
  Python 3.14.0, relate-db 1.6.0 and jsonschema 4.26.0 (the `dev` extra; see G3-06).

## 1. G3-01: scientific effect on NBE eligibility and discrimination

### 1.1 Where it is implemented (`eb6d95d`)

| Mechanism | Source path : line | Function / object |
|---|---|---|
| Specification of the rule | `src/unspoken/hypothesis/nbe.py:31-44` (module doc, §6) | narrow-only scientific suitability |
| Built-in kinds that rely on household sensing, with `answers_construct` per tested part | `src/unspoken/hypothesis/nbe.py:176` `multi_week_trend_review`, `:188` `seasonal_baseline_comparison`, `:212` `cross_sensor_consistency_check`, `:138` `additional_ambient_observation` (tests nothing) | `DISCRIMINATION` table |
| Research-derived (R28) candidate generation, prerequisites and eligibility classes | `src/unspoken/hypothesis/nbe.py:262` `candidates()` (prerequisite branch `:309-320`), `:362` `select()`; `src/unspoken/hypothesis/engine.py:388` `_prerequisites()`; `src/unspoken/hypothesis/investigation.py:82` `prerequisites()`, `:105` `analyse()` | |
| Validation of deployment-added kinds (they cannot replace a built-in kind) | `src/unspoken/hypothesis/nbe.py:152` | `validate_contracts()` |
| Measurement-boundary suitability: narrowing, exclusion, priority class 3 | `src/unspoken/science/reasoning.py:195` | `nbe_suitability()` |
| Recommendation rationale (rationale only) | `src/unspoken/science/reasoning.py:241` | `nbe_context()` |
| Application in the engine, after normal selection, with a re-select and reporting of any selection change | `src/unspoken/hypothesis/engine.py:565-572` | `nbe_suitability` call, `selection_changed_by_science` |
| Adoption: authority (`adopt_science_release`), hash pinning, mode admissibility | `src/unspoken/hypothesis/engine.py:274` `_science_context()` (`:287` authorise, `:295` `SG.adoption_admissible`); `src/unspoken/science/governance.py:101` `adoption_admissible()` | |
| Selective revision on adoption | `src/unspoken/hypothesis/engine.py:898-903` | target `science_adoption_changed` |
| Narrowed question carried into the executed investigation's finding | `src/unspoken/hypothesis/engine.py:705` `_execute()` (`:751-753` `scientific_narrowing`, `science_basis`); `:827` `investigation_findings()` | |

### 1.2 Engine-path tests (all run on `eb6d95d` and passing)

| Test (`tests/v2/…`) | What it asserts |
|---|---|
| `test_nbe_inventory.py:117` `ScienceAndAbstention.test_admitted_boundaries_narrow_the_product_kinds_themselves` | **Built-in kinds:** after adoption, `multi_week_trend_review` tests `[H2]` and `seasonal_baseline_comparison` tests `[H2, H4]` (H1 removed by the motion boundary). Prerequisites are unchanged, `cross_sensor_consistency_check` is `no_admitted_boundary_applies`, and `selection_changed_by_science` is False |
| `test_science_engine.py:391` `ScientificSuitability.test_an_admitted_boundary_narrows_or_excludes_household_sensing_candidates_only` | **Eligibility and selection, on deployment-added kinds:** `synthetic_ambient_trend_review` is narrowed but stays `executable_now`. `synthetic_ambient_decline_screen` goes from `executable_now`, priority class 1, to `unsupported_or_prohibited` / `scientifically_unsuitable_measurement`, class 3, and moves into `selection.excluded`. `selection_changed_by_science` is True. Every other candidate is unchanged |
| `test_science_engine.py:440` `…test_without_an_admitted_release_nothing_is_narrowed` | Negative control: a retired adoption narrows nothing |
| `test_science_engine.py:447` `…test_suitability_keeps_authorisation_and_never_widens` | Unit-level: never widens; urgent obligations and authorisation are untouched |
| `test_science_engine.py:464` `…test_added_contracts_are_validated` | An added kind cannot replace a built-in one |
| `test_science_engine.py:254` `Adoption.test_an_unrelated_scientific_update_changes_no_reasoning` | **Unrelated-update control:** two releases that differ only in an S1 review give S9 the same citations, rationale, requirements, personal states, candidates and selection |
| `test_science_engine.py:296` `Adoption.test_a_relevant_scientific_correction_revises_the_measurement_requirement_it_informed` | **Relevant correction:** a retraction revises H5's requirement rationale, leaves NBE unchanged, and keeps the earlier receipt pinned |
| `test_science_engine.py:171` `Adoption.test_reviewed_templates_expand_candidates_and_inform_nbe_without_changing_selection` | Rationale and propositions; the only candidate change allowed is scientific narrowing |
| `test_science_engine.py:247` `Adoption.test_without_an_adoption_nothing_changes` | No adoption means no change |
| `test_investigation_lifecycle.py:342` `ScientificQualification.test_the_finding_answers_only_the_suitable_question` | **Investigation lifecycle:** the narrowed `multi_week_trend_review` executes. Its finding tests only `[H2]`, records `scientific_narrowing` and `science_basis.registry_hash`, and leaves H1 untouched |

Commands, with their recorded output in `gate3-evidence/science-nbe-tests-eb6d95d.log`
(9 tests, OK, 54 s) and 3 tests, OK, 16 s:

```
python -m unittest -v test_science_engine.ScientificSuitability \
  test_science_engine.Adoption.test_an_unrelated_scientific_update_changes_no_reasoning \
  test_science_engine.Adoption.test_a_relevant_scientific_correction_revises_the_measurement_requirement_it_informed \
  test_science_engine.Adoption.test_reviewed_templates_expand_candidates_and_inform_nbe_without_changing_selection \
  test_science_engine.Adoption.test_without_an_adoption_nothing_changes \
  test_investigation_lifecycle.ScientificQualification
python -m unittest -v test_nbe_inventory.ScienceAndAbstention
```

### 1.3 Actual candidate differences (engine output, `eb6d95d`)

**Built-in household, before and after adoption** (`gate3-evidence/g3_science_nbe_demo.py`; output
in `g3-science-nbe-demo-eb6d95d.json`; run from `tests/v2` with the same environment):

| Candidate | `tests` before → after | `distinguishes` | Eligibility | Priority class |
|---|---|---|---|---|
| `multi_week_trend_review` | `[H1, H2]` → `[H2]` | `H1, H2` → `H2` | `requires_external_availability` (baseline_days 10 < 21), unchanged | 2, unchanged |
| `seasonal_baseline_comparison` | `[H1, H2, H4]` → `[H2, H4]` | `H1, H2, H4` → `H2, H4` | `requires_external_availability` (eligible_days 0 < 14), unchanged | 2, unchanged |
| The other 12 candidates | unchanged | unchanged | unchanged | unchanged |

`recommended` is identical before and after, and `selection_changed_by_science` is false.
Suitability outcomes:
- `multi_week_trend_review`: narrowed;
- `seasonal_baseline_comparison`: narrowed;
- `cross_sensor_consistency_check`: `no_admitted_boundary_applies`;
- `additional_ambient_observation`: `tests_nothing_before_suitability`.

**Judge scenario D** (`tests/v2/make_phase7_judge.py:269`, `:149` `suitability_example()`; output
`scenarios/D_scientific_inference_boundary.json` in the judge archive). It shows the same two
built-in narrowings (`candidates_narrowed_by_science`) and
`candidate_differences_apart_from_scientific_narrowing: []`. `scientific_suitability` shows the
added kinds: `synthetic_ambient_decline_screen` changes from `executable_now`, class 1, to
`unsupported_or_prohibited`, class 3, `scientifically_unsuitable_measurement`.

**Semantic change versus rationale only:**
- *Semantic* (what a candidate tests and distinguishes; eligibility, class and exclusion for an
  excluded kind): `nbe_suitability()`.
- *Rationale only*: `science_context.candidate_rationale`, `unobservable_questions`,
  `registry_evidence_candidates` (`not_mapped_to_an_executable_kind`), `cited` and the H4
  `candidate_propositions`. These come from `nbe_context()` and `context_for_change()`, and no
  candidate's semantics depend on them.

### 1.4 Mutants covering the mechanism

Recorded in `docs/v2/phase7/verification-logs/mut11.log`, all CAUGHT by assertion failures.

| Mutant id (`tests/v2/mutation_check.py`) | `mut11.log` line |
|---|---|
| `P7S suitability never narrows` (`:583`) | `:110` |
| `P7S an unsuitable candidate keeps its priority` (`:586`) | `:108` |
| `P7S selection change never reported` (`:588`) | `:112` |
| `P7S an added kind may replace a built-in one` (`:591`) | `:114` |
| `P7S boundary origin presented as real` (`:593`) | `:118` |
| `P7B adoption authority not checked` (`:508`) | `:42` |
| `P7B registry used without its adopted hash` (`:511`) | `:46` |
| `P7B adoption does not trigger revision` (`:515`) | `:48` |
| `P7B retired adoption still applied` (`:517`) | `:52` |
| `P7I prerequisites never evaluated` (`:610`) | `:128` |
| `P7I a deferred research kind can be recommended` (`:617`) | `:132` |

The ledger is `docs/v2/phase7/phase7-verification-ledger.md` §13.

### 1.5 Assessment: does the frozen implementation fully satisfy the requirement?

**Not fully demonstrated on the built-in inventory.** What the evidence shows:

1. **Discrimination: met, on built-in kinds.** Admitted science changes which hypotheses two
   built-in candidates test and distinguish, through the engine path, as shown in §1.3.
2. **Eligibility: shown only for deployment-added kinds.** With the shipped synthetic registry,
   exclusion and a selection change occur only for kinds added through `nbe_contracts` (a
   supported, validated extension point). **No built-in candidate's eligibility, priority class or
   selection changes**, for these reasons:
   - each built-in household-sensing kind keeps at least one part that no admitted boundary
     prohibits;
   - the narrowed kinds are class 2 because their prerequisites are unmet;
   - no structured boundary prohibits `coverage_certification` (owner item SE-R08,
     `test_nbe_inventory.py:135`).
3. **The design is narrow-only.** Science can remove parts or exclude a candidate. It never makes a
   candidate eligible, never raises its priority and never adds a test (`reasoning.py:195-200`,
   `test_science_engine.py:447`). If the requirement means that science can also *enable* or
   *promote* candidates, the frozen implementation does not do that.

**Owner ruling needed:** is narrow-only suitability, with built-in discrimination and added-kind
eligibility demonstrated, the intended scope? Nothing has been re-implemented. No missing
capability is assumed, because none has been confirmed.

**Documentation discrepancy found while doing this (proposed as P3, G3-07).** Two statements at
`eb6d95d` say that no built-in kind relies on household sensing. That is false at `eb6d95d`: the
R28 kinds do (`nbe.py:176-225`). The statements are:
- `tests/v2/test_science_engine.py:360` (a comment);
- `tests/v2/make_phase7_judge.py:166` (the `validation` string written into judge scenario D).

Behaviour is unaffected, but the text could mislead a reviewer. Correct it on this branch, without
regenerating the frozen archive.

### 1.6 What "narrow-only" means in the frozen implementation (owner question, 2026-12-11)

**Owner ruling:** built-in discrimination changes and added-kind eligibility changes are accepted
as implementation evidence. No fabricated recommendation change is required.

1. **One mechanism for built-in and added kinds.**
   - `nbe_suitability()` (`science/reasoning.py:195`) receives `N.validate_contracts(self.nbe_contracts)`
     (`hypothesis/engine.py:569`).
   - `validate_contracts()` merges the deployment additions into the built-in table
     (`hypothesis/nbe.py:170`, `return {**DISCRIMINATION, **extra}`); an addition may not replace a
     built-in kind.
   - Suitability is decided only by each contract's `relies_on` and `answers_construct`
     (`reasoning.py:204-210`), whatever the kind's origin.
2. **Suitability is recomputed, never persisted.** Every recommendation version is computed by these
   steps, in order:
   - `candidates()` builds the candidates from the unmodified contracts, with authority, prerequisites,
     availability and urgency (`engine.py:559-562`);
   - `select()` runs;
   - only then, `nbe_suitability()` applies the boundaries of the release that is **currently**
     adopted as known at the cut-off (`engine.py:274` `_science_context`, latest active adoption;
     `reasoning.py:106` `context_for_change`).

   No earlier narrowing is read back. Adoption changes trigger revision (`engine.py:898-903`).
   Earlier recommendation versions keep their narrowing as history.
3. **Science cannot grant or override.**
   - Suitability runs after eligibility is decided.
   - It only removes tested parts, or excludes a candidate (class 3).
   - It leaves urgent obligations (class 0), actors, authorisation, availability, prerequisites,
     burden, privacy and cost untouched (`reasoning.py:195-205`; `test_science_engine.py:447`).
   - It never changes care-policy decisions (care is a separate engine; science is
     `contributes: false`).
4. **Restoration after a governed correction: demonstrated, with one exception.** This was run on
   `eb6d95d` with existing synthetic fixtures (`gate3-evidence/g3_science_restoration_check.py`;
   output in `g3-science-restoration-eb6d95d.json`). Three releases:
   - **A**: the fixture;
   - **C**: A plus a governed `record_correction` that changes the motion product constraint's
     `prohibited_promotions` to `[baseline_replacement]`;
   - **R**: A plus a governed **retraction** of the same constraint.

   Adoptions were switched A → C → A → R:

   | Adopted | Boundary version in the release | `multi_week_trend_review` tests | `seasonal_baseline_comparison` tests |
   |---|---|---|---|
   | none | — | H1, H2 | H1, H2, H4 |
   | A | `IMPORTED_UNREVIEWED`, prohibits diagnosis | H2 (narrowed) | H2, H4 (narrowed) |
   | C (corrected) | `NEEDS_RECONCILIATION`, prohibits baseline_replacement only | **H1, H2 (restored)** | **H1, H2, H4 (restored)** |
   | A again | as A | H2 (narrowed again) | H2, H4 (narrowed again) |
   | **R (retracted)** | `RETRACTED_OR_SUPERSEDED`, still lists diagnosis | **H2 (still narrowed)** | **H2, H4 (still narrowed)** |

   **Defect (reproduced on `eb6d95d`, then fixed on this branch; G3-09).**
   - **What happened.** A governed retraction of a product-constraint boundary did not lift its
     restriction.
   - **Cause.** `science/registry.py` `get_boundaries()` enforced product constraints "whatever
     their review status". `science/reasoning.py` `context_for_change()` then added every latest
     product constraint for the household's modality to `boundary_details`, without excluding
     `RETRACTED_OR_SUPERSEDED`.
   - **Same cause elsewhere.** `inference_check` and the self-audit boundaries used the same
     enforcement, so they also still blocked on a retracted constraint.
   - **Reproduction.** The 9 `test_science_engine.RetractionSemantics` tests, run against the
     `eb6d95d` source, give 5 failures and 1 error
     (`gate3-evidence/retraction-defect-on-eb6d95d.log`). The three controls that need no fix pass
     on both versions: correction keeps unreviewed constraints protective, superseded versions do
     not act, and an unrelated retraction changes nothing.

   **Fix (minimal; the suitability mechanism is not redesigned).**
   - `get_boundaries()` now marks a product constraint `retracted` when its current version is
     `RETRACTED_OR_SUPERSEDED`, and does not enforce it.
   - `context_for_change()` neither cites nor applies a retracted constraint. It lists it under
     `retracted_boundaries`, which `nbe_context` passes on. That key appears only when a retraction
     exists, so every other context is byte-identical.
   - Scenario relevance (`scenario_applicability`) still reads the constraint's modality and
     property, because that describes what the scenario concerns, not a restriction.

   **How each class of record is now treated:**
   | Class | Treatment |
   |---|---|
   | Active protective constraint | Enforced |
   | Unreviewed constraint, or one awaiting reconciliation (a correction that is not a retraction) | Enforced: stays protective until governance removes it |
   | Retracted constraint (current version `RETRACTED_OR_SUPERSEDED`) | Not enforced; listed as a historical reference |
   | Superseded version | Never acts: only the latest version of each boundary is read |
   | Historical references | Kept: earlier boundary versions, the `Correction` node, the earlier release, which still enforces it under its own pinned hash, and earlier recommendation versions that recorded the narrowing |
   | Independently authorised operational safety policy | Untouched: care policy is a separate engine, and science is `contributes: false` |

   **Tests** (`test_science_engine.RetractionSemantics`, 9 tests, all pass on this branch), mapped
   to the nine controls of Devin's Update 5:
   | # | Required control | Test |
   |---|---|---|
   | 1 | Adoption narrows suitability | `test_a_retraction_restores_the_contract_and_keeps_history` (fixture release narrows first); `ScientificSuitability` |
   | 2 | Governed correction restores where appropriate | `test_corrections_keep_unreviewed_constraints_protective` (a narrower correction applies its corrected content; an unreviewed one stays protective) |
   | 3 | Governed retraction restores where appropriate | `test_a_retraction_restores_the_contract_and_keeps_history`: candidates equal the no-science candidates exactly, so nothing is widened beyond the contract; the retracted ref is not cited |
   | 4 | An independent active constraint still prevents restoration | `test_an_overlapping_current_constraint_keeps_the_restriction` (S4 keeps `diagnosis` prohibited after S9's retraction, on S4's basis) |
   | 5 | An unrelated retraction changes nothing | `test_an_unrelated_retraction_changes_nothing` (S1) |
   | 6 | Superseded versions do not act as current restrictions | `test_superseded_versions_never_act_as_current_restrictions` (S9 v1 prohibited `diagnosis`; its corrected v2 does not, and `diagnosis` is allowed) |
   | 7 | Historical queries keep the historically applicable boundary | `test_historical_reads_keep_the_boundary_that_applied` (an as-of read between adoption and retraction equals the narrowed recommendation; a current read equals the contract); also the old release still enforces under its own hash, and the earlier recommendation version keeps its narrowing |
   | 8 | Built-in and deployment-added candidates use the same mechanism | `test_deployment_added_kinds_use_the_same_mechanism` (an added kind excluded by the boundary is restored to its pre-science eligibility, reason and class 1, with its contract's tests only); built-in kinds in test 3 |
   | 9 | Urgent candidate protection remains intact | `test_urgent_candidates_stay_untouched` (the same urgent object is returned, unchanged, under both the live and the retracted context) |
   - `test_retracted_constraints_restrict_no_other_check`: `inference_check` allows `diagnosis`
     after the retraction, and other constraints still hold.

   The retraction does not create evidence, grant authorisation, change feasibility, widen a
   contract or touch care decisions. The tests compare whole candidates, including eligibility,
   priority, actor and cost.

## 2. Review areas A, D, E, F, G: locator

All modules are under `src/unspoken/` and all tests under `tests/v2/` at `eb6d95d`.

**Fixture builders:**
- `_support.py` (`T0`, `FIXTURE`), `_mem.py` (`World`, `det`, `grant`, `A`/`B`), `_hyp.py`
  (`world`, `view`, `fact`, `PHASE6_GRANTS`), `_inv.py` (`world`, `run_investigation`, `ANALYST`);
- `test_science_engine.py` (`registry()`, `adoption()`, `ADOPTER`);
- `make_phase7_judge.py` (`reviewed_registry`).

**Dependencies:** relate-db 1.6.0 and jsonschema 4.26.0.

| Area | Source (function : line) | Public interface | Existing tests (module : line, method) | Contract docs | Gap (no dedicated test found) |
|---|---|---|---|---|---|
| **A1** fixture review cannot gain policy approval | `science/governance.py:124` `review`, `:175` `approve_policy_scope` | governance functions; no public session path | `test_science_registry.py:271` `Governance.test_synthetic_fixture_review_has_governance_consequences`; `:222` `test_policy_scope_needs_a_separate_approver_and_activates_nothing`; `:121` `Import.test_policy_proposals_are_disabled_and_nothing_imported_is_policy_eligible` | `docs/v2/science/` | — |
| **A2** adoption needs `adopt_science_release` | `hypothesis/engine.py:274-290` | `science_adoption` request record | `test_science_engine.py:222` `Adoption.test_unauthorised_adoption_cites_nothing` | `docs/v2/phase7/frontend-contract-phase7.md` | — |
| **A3** superseded source keeps the historical receipt pinned | `science/governance.py:205` `record_correction`; `trace/receipt.py:110` `_superseded_inputs`, `:128` `receipt` | `ReadAPI.receipt` (`trace/api.py:99`) | `test_science_engine.py:296` (receipt pinned); `test_science_registry.py:303` `Governance.test_correction_is_a_new_version_clears_review_and_flags_only_affected_references` | | — |
| **A4** unresolved conflict stays visible | `science/importer.py:281` (`ScientificConflict`), `science/model.py:59,92` | registry `nodes("ScientificConflict")` | `test_science_registry.py:137` `Import.test_reconciliation_items_are_unresolved_and_explanations_always_include_unknown` (reconciliation and unknown only) | | **No test asserts that a `ScientificConflict` stays visible and is not averaged away** |
| **A5** no public path mutates the registry | `science/store.py:44-48` (read-only `relate.connect`), `:117` (refusal), `:191` `open_release` | `RegistryStore.open_release` | `test_science_registry.py:332` `Persistence.test_release_reopens_read_only_with_the_same_hash_and_tampering_is_refused` | | There is no HTTP layer at `eb6d95d` (that is Phase 8) |
| **D1** a rejected substitute refuses the operation | `whatif/engine.py:75` `what_if`, `:158` `_finish`; `whatif/branch.py:89` `apply` (`:132`, `:137`) | `what_if(store, journal, gateway, grant, scope, Operation)` | `test_whatif_families.py:166` `EveryFamily.test_a_record_the_branch_refuses_fails_the_report`; `:187` quarantined; `:194` `test_partial_execution_is_never_reported`; `test_whatif.py:77` `test_substitution_cannot_change_identity` | `docs/v2/phase7/frontend-contract-phase7.md` | — |
| **D2** authoritative content hash unchanged | `whatif/engine.py:44` `fingerprint` | — | `test_whatif_families.py:142` `test_every_family_is_authorised_parity_checked_isolated_and_labelled`; `test_whatif.py:160` `IsolationGuard.test_a_changed_fingerprint_fails_the_report` | | — |
| **D3** another household's grant refused without disclosure | `whatif/engine.py:75` | — | `test_whatif.py:90` `test_unauthorised_requester_is_refused_before_anything_is_built` | | — |
| **D4** withdrawn or erased subject refused | `whatif/engine.py:75`; `whatif/branch.py:64` `actual_records` | — | `test_whatif.py:184` `Withdrawn.test_withdrawn_household_is_not_reconstructed`; `test_whatif_families.py:211` `test_an_erased_household_is_never_reconstructed` | | — |
| **D5** `horizon_replay` labelled reconstructed | `whatif/branch.py:156` `ReplayClock` | — | `test_whatif.py:82` `test_historical_replay_is_a_reconstruction` | | — |
| **D6** no branch leak after an exception | `whatif/engine.py:151-155` (`finally: hyp.close()`, `base.close()`); `whatif/branch.py:197` `Branch.close` | — | `test_whatif.py:173` `IsolationGuard.test_a_whatif_store_cannot_be_a_file` (in memory only) | | **No test injects an exception mid-branch and checks cleanup** |
| **E1** foreign and nonexistent ids give the same refusal | `hypothesis/requests.py:56-58` (`NOT_FOUND = "not_found_in_scope"`), `:157` `judge` | evidence-request events | `test_hypothesis_rules.py:532` `test_foreign_and_missing_objects_get_the_same_refusal`; `test_phase6_completion.py:264` `EvidenceRequests.test_foreign_evidence_is_indistinguishable_from_missing_and_motion_cannot_fulfil` | `docs/v2/hypothesis/` | — |
| **E2** fulfilment does not resolve the proposition | `hypothesis/requests.py:89` `outcome_of`, `:101` `match` | `ReadAPI.evidence_requests` (`trace/api.py:136`) | `test_phase6_completion.py:197` `EvidenceRequests.test_lifecycle_from_recommendation_to_exact_fulfilment_without_becoming_evidence` | | — |
| **E3** two channels on one device are not independent | `hypothesis/independence.py:36` `interpret`, `:71` `groups` | — | `test_phase7_semantics.py:156` `DeviceSourceIndependence.test_two_channels_of_one_device_are_a_shared_source`; `:164` | | — |
| **E4** NBE determinism and abstention | `hypothesis/nbe.py:362` `select` | `ReadAPI.hypotheses` (`trace/api.py:124`) | `test_hypothesis_rules.py:416` `test_selection_is_deterministic_under_reordering`; `test_nbe_inventory.py:141` `ScienceAndAbstention.test_with_no_authorised_actor_the_recommendation_abstains_and_says_why` | | — |
| **F1** a planned sensor is never acquired evidence | `capability/planning.py:100` `capability_records`; `whatif/branch.py:89` | — | `test_whatif_families.py:94` `Families.test_10_capability_adds_a_sensor_but_never_its_data`; `test_selfaudit_capability.py:149` `CapabilityPlanning.test_capability_records_feed_a_whatif_branch` | | — |
| **F2** self-audit agrees with What-if capability and boundaries | `audit/selfaudit.py:74` `self_audit`; `capability/planning.py:71` `plan`, `:59` `dominates` | — | `test_selfaudit_capability.py:45` `SelfAudit.test_sensing_questions_feed_capability_planning`; `:62` `test_registry_boundaries_become_unsupported_claims`; `:53` `test_the_audit_writes_nothing` | | Agreement with the What-if `capability` report is shown through `:149` only |
| **G1** comparable episodes never cross households | `memory/episodes.py:36` `comparable_episodes` | — | `test_episodes_labels.py:74` `ComparableEpisodes.test_another_household_is_never_joined_or_read`; `:108`, `:126` (horizon, no look-ahead) | | — |
| **G2** label audit refused for every role except the offline scorer | `audit/labels.py:52` `label_audit`; `governance/gateway.py` (label partition) | — | `test_episodes_labels.py:167` `LabelAudit.test_audit_over_the_label_partition` (scorer allowed; `AccessDenied` asserted at `:189`) | | Refusal is asserted for one other role; **not every role is enumerated** |

## 3. G3-02: judge archive

| Item | Local path on the owner machine (`~` is the owner home; absolute paths given in the chat handoff) |
|---|---|
| **Safe replacement archive** | `~/Desktop/unspoken-relate-sci/var/release/rc-933cfae/unspoken-phase7-judge-933cfae.tar.gz` (369,266 bytes, SHA-256 `c9ca45719e75a7f21743f7eb8160bed2b7411d28e1eec208454a4553e33dcb4a`) |
| Checksum file (archive plus all 43 extracted files) | `~/Desktop/unspoken-relate-sci/var/release/rc-933cfae/SHA256SUMS` |
| Manifest | `manifest.json` inside the archive; committed copy `docs/v2/phase7/rc/judge-manifest-rc.json` at `eb6d95d`. The `content_hashes` are identical: household `1bbe19e1a43b…`, registry `83e9fcd2551b…` |
| Reproduction instructions | `docs/v2/phase7/judge-artifact.md` (§ "Regenerate and open", line 49); `docs/v2/phase7/rc/release-candidate.md` (lines 77-104) |
| Generation commit | `933cfae` (tree `62f6225`, the same as the private `28a5abf`) |
| Intended pre-release target | `933cfae` (RC tip `eb6d95d` adds only `docs/v2/phase7/rc/`) |
| **Unsafe archive, never to be published** | `unspoken-phase7-judge-5e80927.tar.gz`. Its tar headers carry the local account name. It was never published and is left untouched |

Independent check, as rerun locally today
(`gate3-evidence/verify_judge_archive.py`, stdlib plus relate-db 1.6.0):

```
python -I verify_judge_archive.py unspoken-phase7-judge-933cfae.tar.gz SHA256SUMS <empty-dir>
1 archive sha256 MATCH c9ca45719e75…dcb4a
2 entries 43 non-neutral or unsafe: none          # uid/gid 0, root/root, relative paths
3 extracted files 43 checksum differences: none
4 … 9 queries re-executed read-only (7 household, 2 registry) … queries identical: 9/9
```

Devin cannot verify this until the pre-release is published, because the archive is local only.
Devin can already reproduce the content hashes at `eb6d95d` with `make_phase7_judge.py`, and has done so.

## 4. G3-03: V1 PASS 21

| Item | Value |
|---|---|
| Script | `public_verify/verify_public.py`. Level 1 reads only files in the repository; it reads the private archive only with `--private-root`, and downloads no data |
| Dependencies | `requirements-lock.txt`: 23 packages pinned by version (numpy 2.5.5, scikit-learn 1.9.1, scipy 1.18.1, …). **Pinned by version only, not by hash** (`--hash` count 0), although `requirements-v2.txt` describes the V1 files as hash-pinned |
| Documented procedure | `README.md:64-66` and `REPRODUCIBILITY.md:5-8` |
| Historical evidence | `README.md:68`: PASS 21 on the baseline and after the foundation review, 2026-12-09. `docs/v2/review/gate2-closure.md:119`: PASS 21 at `871107f` |
| **Current execution (new)** | **Rerun today on `eb6d95d`**: `RESULT: PUBLIC LEVEL-1 CHECKS PASSED; LEVEL 2/3 CHECKS LISTED ABOVE WERE NOT EXECUTED`, exit 0. Summary `{"PASS": 21, "NOT_RUN_NEEDS_PUBLIC_DATA": 3, "NOT_RUN_WITHHELD": 1, "UNAVAILABLE_PRIVATE": 8}`. Full output: `gate3-evidence/v1-pass21-eb6d95d.log` (no local paths) |
| Environment | A new venv in a scratch directory, separate from the V2 venv and from the private archive: `python3.14 -m venv <dir> && <dir>/bin/python -m pip install -r requirements-lock.txt`, then `<dir>/bin/python public_verify/verify_public.py` from the root of the `eb6d95d` checkout. macOS 15 arm64, Python 3.14.0. No V1 file was modified |

## 5. G3-04 to G3-07: corrections (applied on `v2/gate3-corrections`; `eb6d95d` unchanged)

Applied in the commit after `3271d04`. The V1-locked `REPRODUCIBILITY.md` and `requirements-lock.txt` are unchanged. The version-versus-hash wording is corrected in `README.md` and `requirements-v2.txt`.

| ID | Document : line at `eb6d95d` | Correction |
|---|---|---|
| G3-04 | `docs/v2/phase7/gate3-review-boundary.md:84-88` (§6 item 4) | Replace "No readable repository document … defines R28–R33 … unaddressed" with a pointer to `docs/v2/phase7/acceptance-r28-r33.md`, which defines and addresses them |
| G3-05 | `schemas/read-0.3-provisional.schema.json:1757` (findings description); `src/unspoken/trace/api.py:143-147` (docstring); `docs/v2/phase7/frontend-contract-phase7.md:99-100`; `docs/v2/phase7/acceptance-r28-r33.md:209` | State that a findings `as_of` selects findings whose execution became available by `as_of`: `cutoff` is the execute event's `available_at`, and `known_by` is its `recorded_at` (`hypothesis/engine.py:705`, `:827`). It does not select by the investigated observation period, which lies earlier. A wording change only; semantics unchanged |
| G3-06 | `README.md:38` (`pip install -e .`, without the extra) and `:51`; dependency declared in `pyproject.toml:15` (`dev = ["jsonschema==4.26.0"]`) and `requirements-v2-dev.txt` | Install with `pip install -e '.[dev]'` (or `-r requirements-v2-dev.txt`). `jsonschema` is imported by `test_science_engine`, `test_gate2_gaps`, `test_phase6_completion` and `test_investigation_lifecycle` (`:14`) |
| G3-07 (proposed, P3) | `tests/v2/test_science_engine.py:360`; `tests/v2/make_phase7_judge.py:166` | Remove the false statement that no built-in kind relies on household sensing (§1.5). The frozen archive is not regenerated |

### 5.1 G3-08: engine-level privacy (reproduced on `eb6d95d`, fixed on this branch)

**Two leaks, both confirmed on `eb6d95d` and both fixed here at the engine and store:**

1. **Count / classification leak (Devin, Update 5 and the runtime reproduction in Update 6).**
   `trace/lineage.py` `_read` split unreadable inputs into "withheld as another household's" and
   "unavailable" (nonexistent). `lineage` returned `withheld_outside_scope` (a count) beside
   `unavailable` (ids). Receipts carried both (`missing_disputed_unavailable`), and
   `shared_ancestry` branched on them. So a caller could tell a foreign input from a nonexistent
   one.
   - Devin's probe (`docs/v2/review/gate3-probes/g308_foreign_vs_missing.py`, `33fe782`), run
     unchanged except for its `sys.path` line: on `eb6d95d` the nonexistent id is classified
     separately (`True`); on this branch it is not (`False`). Both ids fall in one set, which holds
     only the ids the caller itself asked about. Log: `gate3-evidence/g3-08-devin-probe-before-after.log`.
   - At the lineage level, on `eb6d95d`: a version given one foreign input returns
     `withheld_outside_scope: 1, unavailable: []`, and given one nonexistent input
     `withheld_outside_scope: 0, unavailable: [<id>]` (`gate3-evidence/g3-08-defect-on-eb6d95d.log`).
2. **Refusal leak (found while investigating).** `lineage`, `receipt` and `explain`, given a
   version id of another household, raised `AccessDenied: scope_not_granted: 1 records found
   outside the named subjects`. For a missing id they raised `LookupError` or `ContractError`.

Engine-written stores contain no cross-household edge: a scan of two two-household worlds found 0
of 2,258 edges, including with hostile references (`gate3-evidence/g3_cross_household_scan.py`).
But the store did not forbid one, and the read paths classified it if present. Both are fixed.

**Fix (engine and store; nothing relies on the service, HTTP or frontend layer):**
- `trace/lineage.py`: `_read` returns readable nodes and one set of ids not available to the
  caller, with no reason. `lineage` returns `inputs_not_available_to_caller` (a count, no ids) in
  place of `withheld_outside_scope` and `unavailable`. Such inputs are never read, named or
  traversed, so they change no depth, `max_nodes` limit, node or edge returned.
- `trace/receipt.py`: `missing_disputed_unavailable.inputs_not_available_to_caller` replaces
  `unavailable_inputs` and `withheld_outside_scope`. Any such input makes `lineage_access`
  `incomplete` and `reproducibility` `not_reproducible:inputs_not_available`, so a scoped receipt
  never claims complete or reproducible evidence.
- `trace/lineage.shared_ancestry`: `lineage_complete` is false when any input is not available,
  so independence becomes `independence_unknown`, without saying why.
- `Store.get_in_scope` (`store/base.py`): the grant and household are checked first (a caller
  without access is still refused); a record of another subject is then answered exactly like an
  absent id. `lineage` (so `receipt`), `shared_ancestry` and `ObservationEngine.explain` read
  through it.
- `Store._check_subjects` (`store/base.py`): every write refuses an edge that joins two data
  subjects (`cross_subject_edge`); records that name no subject may still be shared.
- Contract: `schemas/read-0.3-provisional.schema.json` (lineage field; reproducibility value),
  `docs/v2/trace/receipt-contract-draft.md`, `docs/v2/trace/frontend-read-contract.md`, and the
  13 affected `docs/v2/trace/examples` (field renamed only; all values were 0 / empty).
  The reviewed judge archive (`phase7-rc.1`) is not changed; a new artifact is built from the
  correction commit.

**Paths inspected:** lineage, receipt, shared ancestry, `explain`, the TRACE API wrappers that call
them, and the hypothesis independence analysis (it consumes `lineage_complete` only). Historical
receipts and as-of reads go through the same lineage, so they get the same treatment. Internal
audit paths use the store with an operator grant and are unchanged.

**Tests** (`tests/v2/test_gate3_privacy.py`, 7 tests):
- `ForeignAndMissingInputsAreOneCategory.test_foreign_and_nonexistent_inputs_are_byte_identical`:
  one home-a version given a real home-b input, and the same version given a nonexistent input,
  produce byte-identical lineage, receipt and shared ancestry (`json.dumps`, sorted keys). Neither
  contains the foreign id, `home-b` or "withheld". Both say incomplete
  (`inputs_not_available_to_caller: 1`, `lineage_access: incomplete`, `independence_unknown`).
  The edge is presented through a read-only view (`InjectedInput`), since the store refuses it.
- `…test_authorised_positive_control`: without the injected input the lineage is complete
  (count 0); with it, nodes, edges, depths and breaches are unchanged (no effect on traversal).
- `ForeignIdIsAMissingId` (3): the same exception type, code and message (id masked) for a foreign
  and a missing subject id across `lineage`, `receipt` and `explain`; a caller without access
  still refused; authorised lineage and receipt unchanged.
- `NoRelationshipAcrossHouseholds` (2): the store refuses a cross-household edge; hostile
  references create none.
- Against the `eb6d95d` source, 4 of these 6 applicable tests fail or error
  (`gate3-evidence/g3-08-defect-on-eb6d95d.log`).

The Phase 8 graph layer (`v2/phase8-backend` `02d4a6f`) already drops the count and maps a
foreign id to not-found; it receives these engine fixes with provenance.

### 5.2 Targeted mutants (G3-08, G3-09)

Eight targeted mutants, one per decision the fixes make. Each runs on a full copy of this tree,
with a check that the mutated module is the one loaded. **8/8 caught.** Runner:
`gate3-evidence/g3_targeted_mutants.py`; results: `gate3-evidence/g3-targeted-mutants.log`.
This is not a broad mutation campaign: no earlier campaign was rerun.

| Id | Mutation | Caught by |
|---|---|---|
| G3M01 | `get_boundaries` enforces a retracted constraint again | `test_retracted_constraints_restrict_no_other_check` |
| G3M02 | `context_for_change` still cites a retracted constraint | 5 `RetractionSemantics` tests |
| G3M03 | a reconciliation-pending (unreviewed) constraint is treated as retracted | 3 tests, including `test_corrections_keep_unreviewed_constraints_protective` |
| G3M04 | `get_in_scope` returns a foreign record | 3 privacy tests |
| G3M05 | the store admits a cross-household edge | `test_engine_paths_create_none_and_the_store_refuses_one` |
| G3M06 | the receipt claims complete lineage despite an unavailable input | `test_foreign_and_nonexistent_inputs_are_byte_identical` |
| G3M07 | shared ancestry claims completeness despite an unavailable input | same |
| G3M08 | a nonexistent input is classified apart from a foreign one | same |

### 5.3 Regression

**Full V2 suite** (`python -m unittest discover -s . -p "test_*.py"` in `tests/v2`, in-memory
Relate): `Ran 612 tests in 3292.9s`, with 2 failures, 1 error and 1 skip. All three were caused by
this correction, and both causes are fixed:
- `test_phase7_semantics.DeviceSourceIndependence` (2): the first version of `_check_subjects`
  treated a subject node (`Platform`, `Resident`, `Household` are Scope labels) as its own
  subject, so a channel's link to its device was refused. An edge to a subject node is structure,
  governed by the scope rules, and is no longer compared.
- `test_trace.LineageAndReceipts.test_another_household_cannot_read_a_receipt` asserted the old
  answer that G3-08 removes: a record of household A, named under household B (which the caller
  may read), was refused with `scope_not_granted`, so the refusal confirmed it existed. It now
  asserts that the answer equals the answer for a nonexistent id. The no-grant case, which the
  same test checks first, is still refused.

**After the fix (impact-based):** `test_trace`, `test_phase7_semantics` and `test_gate3_privacy`
give 31 tests, all OK. Mutants G3M04 and G3M05 were rerun on the changed store and are still caught.
The store change only relaxes the invariant for edges that end on a subject node, so it can change
only writes that were refused before. In the full run, the only refused writes were in the
two `DeviceSourceIndependence` tests. A full rerun on the correction commit is recorded below
when it completes.

**Final regression on the correction commit `fae6a2b` (clean tree), recorded separately.** Each of
the three runs below has its own log in `gate3-evidence/`:

| Run | Tree | Result | Log |
|---|---|---|---|
| 1. Initial full run | correction, before the two fixes above | `Ran 612`: 2 failures, 1 error, 1 skipped (FAILED) | `regression-1-initial-failed.log` |
| 2. Corrections | the two fixes above | impact-based reruns (31 OK; G3M04/05 caught) | this section |
| 3. Confirming full run | `fae6a2b`, clean | `Ran 612 tests in 3862.7s`, `OK (skipped=1)` | `regression-3-final-fae6a2b.log` |

Exact accounting of run 3: **612 run, 611 passed, 0 failures, 0 errors, 1 skipped.**
- The skipped test is not counted as passing. It is
  `test_science_registry.OwnerSources.test_owner_matrix_imports_all_150_cells_with_nothing_approved`.
  It runs only where the owner's local, untracked research sources exist, and this checkout has
  none.
- That test was run on its own against the owner's local `docs/` (read-only) and passed. See
  `regression-3b-skipped-test-run-separately.log`. It is reported apart from run 3 and is not added
  to its pass total.

**Final targeted mutation evidence.** `g3_targeted_mutants.py` was rerun on the clean `fae6a2b`
tree. G3M01–G3M08 were all caught, 8/8, each on a full tree copy with the loaded module checked.
See `g3-targeted-mutants-final-fae6a2b.log`; the earlier pre-commit run stays in
`g3-targeted-mutants.log`.

This is regression evidence for the G3-08 and G3-09 corrections only. Gate 3 remains a
**CONDITIONAL PASS**, pending the remaining original probes. Nothing here claims full acceptance.

### 5.4 Independent verification instructions (Devin)

From a checkout of the correction commit (`v2/gate3-corrections`), with the usual environment
(Python 3.14, relate-db 1.6.0, jsonschema 4.26.0):

```bash
cd tests/v2 && PYTHONPATH=../../src UNSPOKEN_TEST_STORE=memory python -m unittest test_gate3_privacy test_science_engine.RetractionSemantics
```

1. **G3-08, your probe.** Run `docs/v2/review/gate3-probes/g308_foreign_vs_missing.py` with its
   `sys.path` line pointed at this checkout's `tests/v2` and `PYTHONPATH` at its `src`. Expect
   `nonexistent classified separately: False`. On `eb6d95d` it prints `True`.
2. **G3-08, public outputs.** Criterion 3 (byte-identical structure for a foreign and a nonexistent
   input): `ForeignAndMissingInputsAreOneCategory`. Pagination and depth: the positive control
   shows the unavailable input changes no node, edge, depth or breach. Refusals:
   `ForeignIdIsAMissingId`.
3. **G3-09.** The nine controls map to tests as in §1.6. To reproduce the defect, run
   `RetractionSemantics` with `PYTHONPATH` at an `eb6d95d` checkout's `src`.
4. **Mutants.** `python gate3-evidence/g3_targeted_mutants.py <empty-work-dir>` after setting
   `SRC` and `PY` at its top to your checkout and interpreter.
5. **Regression.** The whole V2 suite: `python -m unittest discover -s . -p "test_*.py"` in `tests/v2`.

## 6. Summary

| Finding / area | Source path | Function | Test path and method | Command | Expected evidence | Remaining gap |
|---|---|---|---|---|---|---|
| G3-01 discrimination | `science/reasoning.py:195`; `hypothesis/engine.py:565-572` | `nbe_suitability` | `test_nbe_inventory.py:117`; `test_investigation_lifecycle.py:342` | §1.2 | built-in `tests` narrowed (§1.3) | none for discrimination |
| G3-01 eligibility | same; `hypothesis/nbe.py:152` | `nbe_suitability`, `validate_contracts` | `test_science_engine.py:391` | §1.2 | `executable_now` → `unsupported_or_prohibited`, class 1 → 3, selection changed (added kinds) | accepted by owner ruling (§1.6) |
| G3-09 retraction | `science/registry.py` `get_boundaries`; `science/reasoning.py` `context_for_change` | `get_boundaries`, `context_for_change` | `test_science_engine.RetractionSemantics` (9) | `python -m unittest test_science_engine.RetractionSemantics` | retracted → restored to contract; overlap kept; history kept | fixed on this branch; awaiting Devin's confirmation |
| G3-01 controls | `hypothesis/engine.py:898-903`, `:274` | revision trigger, `_science_context` | `test_science_engine.py:254`, `:296`, `:440`, `:247` | §1.2 | unrelated update changes nothing; relevant correction revises | — |
| A1–A5 | §2 | §2 | §2 | `python -m unittest test_science_registry test_science_engine` | — | A4 test, A5 HTTP (Phase 8) |
| D1–D6 | `whatif/engine.py`, `whatif/branch.py` | `what_if`, `apply` | `test_whatif`, `test_whatif_families` | `python -m unittest test_whatif test_whatif_families` | — | D6 exception injection |
| E1–E4 | `hypothesis/requests.py`, `independence.py`, `nbe.py` | `judge`, `interpret`, `select` | `test_hypothesis_rules`, `test_phase6_completion`, `test_phase7_semantics`, `test_nbe_inventory` | `python -m unittest <modules>` | — | — |
| F1–F2 | `audit/selfaudit.py`, `capability/planning.py` | `self_audit`, `plan` | `test_selfaudit_capability`, `test_whatif_families` | `python -m unittest test_selfaudit_capability` | — | direct What-if agreement |
| G1–G2 | `memory/episodes.py`, `audit/labels.py` | `comparable_episodes`, `label_audit` | `test_episodes_labels` | `python -m unittest test_episodes_labels` | — | G2 roles not enumerated |
| G3-02 | — | — | `verify_judge_archive.py` | §3 | 9/9 identical, neutral ownership | publish the pre-release (owner) |
| G3-03 | `public_verify/verify_public.py` | — | — | §4 | PASS 21 (rerun today) | none on `eb6d95d` |
| G3-04–07 | §5 | — | — | — | — | applied on this branch |
| G3-08 privacy | `store/base.py` `_check_subjects`, `get_in_scope`; `trace/lineage.py`; `trace/receipt.py`; `observability/engine.py` `explain` | `lineage`, `receipt`, `shared_ancestry`, `explain` | `test_gate3_privacy` (7) | `python -m unittest test_gate3_privacy` | foreign input ≡ nonexistent input (byte-identical); foreign id ≡ missing id; no cross-household edge | fixed on this branch; awaiting Devin's confirmation |
