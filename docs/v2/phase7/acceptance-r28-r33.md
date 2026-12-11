# R28–R33 acceptance account (from ChatGPT's independent architecture and scientific review)

This document says what is implemented, what tests it, and which example shows it. It also says
what is not done. It claims no Gate 3 result: Gate 3 is assessed independently.

Three levels are kept apart throughout:
- **Architecture:** the code path exists.
- **Synthetic coverage:** a test or judge example exercises it on synthetic fixtures.
- **Real-source integration:** it works on the owner's real registry. Here that is limited to
  structural applicability and the product-constraint boundaries, because nothing real is
  reviewed.

## R28 — Meaningful scientific reasoning

| Reasoning path | Engine path | Architecture | Synthetic coverage | Real-source integration |
|---|---|---|---|---|
| Scientific applicability | `science.reasoning.scenario_applicability`, called per change by `HypothesisEngine._science_context` | yes | `test_science_reasoning.test_four_classes`; scenario D `scenarios` | yes: structural fields only |
| Measurement boundaries | `context_for_change` → H5 `requirements.scientific_rationale`, `science_context.boundaries` | yes | `test_science_adds_a_rationale_and_moves_no_personal_state` | yes: the specification's product constraints |
| Candidate explanations | `context_for_change` templates (reviewed for `candidate_reasoning`) | yes | `test_reviewed_templates_expand_candidates_…` | no: needs a real review |
| Evidence requirements | `_with_rationale` adds measurement conditions; what is required is unchanged | yes | same test, and the relevant-correction test | boundaries only |
| Hypothesis generation (where authorised) | `candidate_propositions`: unresolved, scoped, with requirements and limits | yes | scenario D `H4_candidate_propositions` | no |
| NBE candidate eligibility (scientific suitability) | `science.reasoning.nbe_suitability`, called by `HypothesisEngine._recommend` after the hard constraints and before selection | yes | `test_science_engine.ScientificSuitability`; scenario D `scientific_suitability` | boundaries only (see below) |
| Candidate discrimination | NBE `candidate_rationale` per verification candidate; `unobservable_questions` | yes | scenario D `recommendation_science` | boundaries only |
| NBE rationale | `recommendation.science_context` | yes | scenario D | boundaries only |

**The required example.** Admitted science changes an applicable evidence requirement and an
investigation boundary, both engine-generated:
1. **Evidence requirement.** Adopting the release changes H5's requirement content: it gains the
   measurement conditions and boundary, with exact registry versions. A relevant retraction then
   removes exactly the retracted claim from that requirement and nothing else. See
   `test_a_relevant_scientific_correction_revises_the_measurement_requirement_it_informed` and the
   judge example `scenarios/D_scientific_inference_boundary.json` (`relevant_correction`).
2. **Investigation boundary.** The NBE's `unobservable_questions` and each candidate proposition's
   `not_establishable_by_available_modality:*` limits come from enforced registry boundaries for
   the change's modality. Without an adopted release, these fields are absent.

3. **Candidate eligibility (scientific suitability).** See the next section.

### Scientific suitability of NBE candidates (implemented in this reconciliation)

An earlier report said admitted science could not change NBE eligibility. That was a scope gap
against the Phase 7B authorisation, and it is now closed. Four questions are kept apart:

| Question | Decided by | Can science change it? |
|---|---|---|
| **Evidence acquisition authorisation**: may this actor be asked, now? | the household's grants (`care.authority`), consent, availability facts | **No** |
| **Scientific suitability**: can this kind of evidence answer this specific proposition? | admitted measurement boundaries for the household's modality (`nbe_suitability`) | **Yes, narrow-only** |
| **NBE eligibility and discrimination**: which candidates are executable, which parts they test, which dominate | the NBE hard constraints, then suitability, then the declared ranking (`nbe.select`) | only through suitability |
| **Operational care-policy authorisation**: may a care action follow? | the care policy registry and its approval path | **No** (`approve_policy_scope` refuses fixture reviews; no scientific object activates a policy) |

**Rule.** A kind whose answer relies on the household's own sensing declares
`relies_on: "household_sensing"` and, for each part it tests, the construct an answer would have
to establish (`answers_construct`). An admitted product-constraint boundary may prohibit
concluding that construct from the household's modality. In that case the part is removed from
what the candidate tests (`scientific_narrowing`, with boundary ids). A candidate left testing
nothing is excluded: `scientifically_unsuitable_measurement`, priority class 3, with
`eligibility_before_science` and `reason_before_science` kept. The rule never:
- adds a test;
- changes an actor, an authorisation, an availability, burden, privacy or cost;
- touches an urgent obligation (class 0);
- makes an excluded candidate eligible.

Selection stays deterministic. `selection_changed_by_science` and
`selection_parts_changed_by_science` are now computed by comparing the selection with and without
the step. They are no longer a constant `false`.

**Engine example (synthetic validation).** Scenario D `scientific_suitability`, and
`ScientificSuitability.test_an_admitted_boundary_narrows_or_excludes_household_sensing_candidates_only`.
A deployment adds two household-sensing kinds:
- *Before adoption:* both test H1 presence, and one also tests H2 presence.
- *After adoption:* the S9 motion boundary prohibits concluding `diagnosis` from `motion_pir`.
  - The two-part kind is narrowed to H2.
  - The one-part kind is excluded.
- *Unaffected:* every built-in candidate is identical, actors and authorisation included, and no
  personal epistemic state moves.
- *Effect on the selection:* the excluded and deferred lists change; the recommended set does
  not. The engine reports exactly that (`selection_parts_changed_by_science`).

No recommendation change was manufactured.

**Which kinds suitability can affect.** Verification kinds measure the device, clarification
kinds are human reports, and functional observation is clinical. None of these relies on
household sensing, so suitability never touches them. Before the inventory, the only
household-sensing kind was `additional_ambient_observation`, which tests nothing (the engine's
own contract); its decision says so (`tests_nothing_before_suitability`). The research-derived
kinds below rely on household sensing, so admitted boundaries now apply to them, on the product
path.

### Research-derived investigations: inventory (`6d4a86f`) and complete lifecycle (this reconciliation)

The owner research's household investigations are built-in kinds in the product's own
candidate generation (`hypothesis/nbe.py` §7). They are executed and recorded through the
existing evidence-request lifecycle (`hypothesis/investigation.py`, `requests.py`). There is no
judge fixture and no second engine. Markers in `research_basis` point at the owner matrix; its
text stays local.

| Kind | Tests | Prerequisite (household records at the horizon) | Analysis and outcomes | Cannot establish |
|---|---|---|---|---|
| `multi_week_trend_review` | H1, H2 presence | `comparable_history`: ≥ 21 eligible baseline days and ≥ 14 change days | departure share per complete week. Support: ≥ 0.5 in every week. Contradict: ≤ 0.2 in the last week. Inconclusive: < 2 weeks, a week with < 4 eligible days, or mixed weeks | a diagnosis or cause; it is a reanalysis |
| `seasonal_baseline_comparison` | H1, H2, H4 presence | `same_season_history`: ≥ 14 eligible summaries of the same series (space, property, construct) in the change interval one year earlier, ±14 days | share of those days departing from the current baseline interval in the change's sustained direction. Contradict (recurs): ≥ 0.5. Support (novel): ≤ 0.2. Otherwise inconclusive | a diagnosis; it is a reanalysis |
| `sensor_health_log_review` | H5 presence | `device_status_records`: communication-status records for the channels in the change's spaces | Support: any non-ok record. Contradict: ok records covering the whole interval for every channel. Otherwise inconclusive | verified sensing coverage (communication availability only) |
| `cross_sensor_consistency_check` | H5 presence | `second_channel`: ≥ 2 channels placed in the change's spaces | per-channel detection rate on departure days against reference days. Contradict: every channel changed the same way **and** an authorised IndependenceVerification covers each pair. Never support. Otherwise inconclusive | certified coverage; source independence |

**Lifecycle.**
1. **Candidate.** Prerequisites are read at the knowledge horizon, including this revision
   pass's unwritten versions.
   - Unmet: `requires_external_availability`, `evidence_class: request_for_unavailable_records`,
     with every unmet prerequisite and its numbers. The candidate is deferred and never
     recommended.
   - Met: `evidence_class: analysis_of_authorised_records`. It then needs an actor holding the
     new operation `run_investigation`; otherwise `requires_authorization`.
   - The candidate carries its configuration (`config`).
2. **Request, accept.** Unchanged Phase 6/7G events. A request needs the candidate to be
   `executable_now` in the named recommendation version.
3. **Execute** (new journalled event `execute`, operation `run_investigation`). The executor must
   be the candidate actor the request named, and authorised at the event. The engine re-reads the
   records at the event's horizon and re-checks the prerequisites:
   - unmet: the request becomes `UNOBTAINABLE` with `prerequisite:<first unmet>`, and no finding
     is written;
   - met: the analysis runs and one `InvestigationFinding` version is written. The request becomes
     `FULFILLED` by it, and its assessment says `qualified: true`,
     `evidence_class: derived_analytical_finding`, `new_source: false`.
   - `fulfil` with supplied evidence is refused for an investigation
     (`investigation_is_fulfilled_by_execution`). Only an investigation can be executed
     (`candidate_not_an_investigation`).
4. **Record.** The finding holds:
   - the kind, the narrowed tests, the outcome and its plain `answer`, the reason and measures;
   - every input version (`DEPENDS_ON`, also to the execute event);
   - the configuration id, version, status and values, the executor and grant, the limitations;
   - the scientific narrowing and basis (adoption, registry hash, suitability rule, review basis)
     when science was applied.

   TRACE lineage and receipts cover it; erasure removes it.
5. **Selective revision.**
   - A recorded finding reassesses its change. Only the families it tests get a new version,
     listing it under `analytical_findings` with `counts_toward_state: false`.
   - Presence and relationship states, gaps and contributions do not change. Execution resolves
     no proposition.
   - The recommendation then lists the kind as `already_investigated` (with `finding_id`) for this
     version of the change.
6. **Correction and history.**
   - When the change is revised (for example, a late observation), the finding stays, marked
     `fit_for_current_use: false` (`change_record_revised`, `inputs_superseded`). Its TRACE
     receipt reads `stale`, and the investigation is offered again with `previous_finding`.
   - Historical reads (`as_of`) show the state before execution.

**Existing versus new evidence (the six distinctions).**

| Category | Where it is visible |
|---|---|
| Analysis of already authorised records | candidate `evidence_class: analysis_of_authorised_records` |
| Request for currently unavailable records | candidate `evidence_class: request_for_unavailable_records`, `unmet_prerequisites` |
| Newly acquired evidence | Phase 6/7G kinds fulfilled by `fulfil` with supplied evidence (`new_source` true only for a new reporter) |
| Derived analytical finding | `InvestigationFinding`, `evidence_class: derived_analytical_finding` |
| Previously assessed underlying observations | the finding's `input_ids` and lineage; the care engine's underlying-evidence tracing walks through a finding to them |
| Independent corroboration | never from a finding (`independent_corroboration: false`); only a verified independent pair (IndependenceVerification) |

- Useful analysis of existing records is no longer excluded. The `6d4a86f` exclusion of existing
  device-status records was removed: that review is now an analysis of records already held, and
  is never a new source.

**Configuration.** `investigation.CONFIG` is id `nbe-investigation-thresholds`, version
`0.1-development`, status `development_unvalidated`.
- A deployment may supply another configuration. It must be complete (`validate_config`), and
  every candidate and finding names the configuration it used.
- The default values are not lowered. The synthetic long-history household sits exactly on them
  (21 reference days, 14 monitoring days).
- Boundaries (21 met, 20 unmet, and so on) and sensitivity tables are tested.
- Validating the values is an owner decision.

**Corrections made while completing the lifecycle.**
- *Horizon clock (also present in `6d4a86f`).* Derived records were filtered by their runtime
  `recorded_at_utc` against a journal-time horizon, so the same-season search could never find
  prior-year summaries. On the default household the reported "0 days" was right only by
  coincidence. Derived records are now compared by `known_by_utc`.
- *Pending versions.* Inside a revision pass, prerequisites and fitness now read the pass's
  unwritten versions. Without this, a correction read 13 change days instead of 14.

**Science.** Admitted boundaries narrow the research kinds (H1 `diagnosis` removed from trend and
seasonal). A finding executed after adoption answers only the narrowed question, records the
narrowing and the scientific basis, and does not reach H1. Cross-sensor answers
`coverage_certification`; no structured boundary prohibits it yet (SE-R08).

**Tests (engine path unless marked).**
- `test_investigation_lifecycle` (4 synthetic long-history worlds, 9 tests):
  - prerequisites met at the exact thresholds;
  - authorised execution, recording, qualification, lineage (to raw observations) and receipt;
  - selective revision with unchanged states, and historical reconstruction;
  - all four outcomes in both directions;
  - correction, `stale` receipt and re-investigation;
  - refusals: not executable, not accepted, wrong executor, withdrawn grant, supplied evidence,
    non-investigation;
  - prerequisites unmet at execution, giving `UNOBTAINABLE` and no finding;
  - erasure, the urgent obligation kept first, and scientific qualification.
- `test_nbe_inventory` (8): unmet prerequisites with numbers on the default household, existing
  telemetry analysable, abstention, urgency and narrowing.
- `test_investigation_rules` (28, pure): configuration provenance, boundaries, sensitivity, and
  every analysis branch. Cross-sensor support is never produced.

**Mutants.**
- P7I: 7. One was retired, because the behaviour it targeted was removed on purpose. Four were
  re-anchored to the same fault.
- P7J: 17, covering execution, authority, fulfilment, recording, lineage, revision, fitness,
  horizon and each analysis rule.

**Acceptance boundary (engine vs Phase 8).** The engine exposes the complete authorised semantics:
- the `execute` event in the ingest contract;
- `HypothesisEngine.apply_request_event` (the revision worker runs it for a journalled event);
- `ReadAPI.investigation_findings` (read kind `investigation_findings`, listed in capabilities).
  It withholds values while the change's hypotheses await revision, gives fitness for current
  use, labels historical reads, and refuses other households. A historical read (`as_of`) selects the findings whose execution was known by `as_of`: a finding's `cutoff` is its execute event's `available_at` and its `known_by` the event's `recorded_at`. `as_of` does not select by the investigated observation period, which lies earlier (for example the weeks a multi-week trend compares). (Gate 3 G3-05);
- `analytical_findings` in the hypothesis read;
- TRACE lineage and receipts;
- engine-generated examples `46`–`53` in `docs/v2/trace/examples`, all schema-valid.

The bridge adds no rule: an execute command is an ingest record (`evidence_request`, event
`execute`), as in the Phase 8 plan's command model and ADR-02.

Phase 8 (service and command interface, Devin's frontend) must:
- expose `execute` as a command, with the session's actor;
- show deferred, executable, investigated and not-fit states;
- never present a finding as new evidence, or as resolving a hypothesis.

Until that is implemented and independently accepted, the integrated product cannot run an
investigation from the UI; the engine path is complete and tested. This is tracked in the
Phase 8 handoff, not closed here.

**Real-source dependencies for suitability.** On the owner's real registry, the boundaries used
are the specification's product constraints (§8 routing). They are applied in synthetic modes
only until the owner admits a real release. A fixture release is refused outside the synthetic
modes; see R29. Real suitability beyond those constraints needs owner decisions listed in
`science-real-vs-synthetic.md` §4:
- **SE-R08:** heartbeat and self-test versus coverage. A coverage check answered by telemetry.
- **SE-R11:** human verification is scoped, time-dependent and fallible. A recall window for
  human reports.
- **SE-R12:** radar capability is device-specific.
- A reviewed mapping from the registry's free-text evidence candidates to executable kinds (today
  `not_mapped_to_an_executable_kind`).

None of these is decided here.

## R29 — Real versus synthetic scientific review

`SYNTHETIC_FIXTURE` is enforced, not only a label: see `science-real-vs-synthetic.md` §1a. That
document also keeps the seven kinds of material apart:
- real source material;
- extracted candidate claims;
- actual review depth;
- unresolved reconciliation;
- synthetic fixtures;
- admitted context;
- operational policy authorisation.

The owner decisions and files the real layer depends on are in §4 there. Nothing was approved
for real, and no care policy is activated by any scientific object.

Enforcement now covers every surface:

| Surface | Enforcement | Test |
|---|---|---|
| Review | fixture depth only on fixture content, and only fixture depth on fixture content | `test_science_registry.test_synthetic_fixture_review_has_governance_consequences` |
| Policy authorisation | `synthetic_fixture_review_is_not_policy_grade` | same, and `test_policy_scope_needs_a_separate_approver_and_activates_nothing` |
| Adoption | a release with any fixture source is refused outside `SYNTHETIC_LAB`/`WHAT_IF`: `adoption_refused:synthetic_fixture_release_outside_synthetic_mode`; no rationale, template or suitability is applied | `test_science_engine.Adoption.test_a_fixture_release_is_refused_outside_the_synthetic_modes`; `G.adoption_admissible` in the policy-scope test |
| Registry references | `ref()` carries `review_depth` and `synthetic_fixture_review` | `test_science_registry` (P7R mutants) |
| TRACE | the receipt's `scientific_context.review_basis` (depths, fixture flag, note) | `Adoption.test_science_adds_…`; `test_a_relevant_scientific_correction_…` (pinned receipt) |
| Public rationale | requirement rationale, templates and propositions carry `review_basis` ("synthetic fixture review, not a reading of any source") | `test_a_relevant_scientific_correction_…` |
| Suitability | each decision carries `boundary_origins` (`synthetic_fixture` for the fixture specification) | `ScientificSuitability` |

The review basis is part of the read contract (`schemas/read-0.3-provisional.schema.json`:
`review_basis` on both science blocks). A Phase 8 interface that drops it would break the
contract; see `frontend-integration-handoff.md`.

## R30 — Reopening temporal semantics

| Time | Meaning | Who sets it |
|---|---|---|
| `occurred_at` (`event_start/end`) | when the thing happened in the world | the source record |
| `available_at` | when the source says the record became available | the source record; checked against cut-offs |
| `recorded_at` | when the journal accepted it | `Journal.append`: strictly after the previous entry, whatever the clock says |
| `knowledge_seq` | the journal position a derived version was computed from | the revision worker |

**Invariant.** `recorded_at` strictly increases with journal sequence, so
`recorded_at <= T` always selects a journal prefix. It is kept where entries are written
(`Journal.append` moves any time at or before the last entry, including caller-supplied times),
not only in `Journal.now`. After a restart, the last time is read back from the file. The store
copies each entry's time; it never takes its own. A schema redesign is therefore not needed.

| Case | Test |
|---|---|
| Clock stepped back | `test_reopen_time.test_clock_stepped_back_still_reopens_new_evidence_and_keeps_order` |
| Equal timestamps (frozen clock) | `test_a_frozen_clock_gives_distinct_ordered_times` |
| Duplicate replay | `test_duplicate_offer_after_rollback_reopens_nothing`; `test_gate2_closure.test_a_replay_of_known_evidence_does_not_reopen` |
| Persistent restart (file journal reopened, clock a year behind, caller-supplied earlier time) and rebuild with the journal's own times | `PersistentRestart.test_reopened_journal_keeps_time_order_under_a_rolled_back_clock` |
| Rebuild / reconstruction (twin store replayed) | `test_rebuild_from_the_journal_recomputes_without_new_reopening` |
| Recalculation from old evidence (a new derived version is not new evidence) | `test_gate2_closure.test_rule_on_underlying_evidence_and_the_closure_horizon` |
| Late-arriving evidence that was available before closure | `test_late_arriving_evidence_available_before_closure_reopens_with_its_rule` |
| Genuine new correction after closure: reopens and names the exact new version | `test_a_genuine_correction_after_closure_reopens_and_names_the_new_version` |
| A correction that withdraws support: assessment revised, nothing reopened, closed basis not rewritten, and the basis no longer presented as current | `test_a_correction_that_withdraws_support_revises_the_assessment_but_reopens_nothing` |
| Before any correction, the closed case rests on current evidence | `test_before_any_correction_the_closed_case_rests_on_current_evidence` |

**Historical resolution versus current fitness (added in this reconciliation).** A case's state
is lifecycle history, and it reopens only under the reopening rule: new material evidence of
need, or renewed verification. A "suspect" correction removes support. It is not new evidence of
need, so the case stays `RESOLVED`. Before this reconciliation, the closed case and its receipt
were still presented as resting on current evidence. A defect was found and fixed:
- **Current care read.** A current case whose basis has been superseded now carries
  `basis_superseded` (`{basis id: newest version id}`) and `basis_fit_for_current_use: false`.
  Historical reads (`as_of`) are unchanged.
- **Receipt.** A version that rests on a superseded input is `not_fit_for_current_use` with
  reason `superseded_inputs` and `inputs_superseded`. Its conclusion is shown as
  `historical_conclusion`. The receipt id is unchanged, because the explanation identity is the
  same.

Together, the four outcomes stay coherent:
- a genuine correction reopens;
- invalidated evidence is named;
- the historical assessment and case versions are preserved;
- current fitness is reported separately.

## R31 — Mutation snapshot integrity

See `phase7-verification-ledger.md`. It covers:
- original outcomes and stopped campaigns;
- snapshots;
- the mutant inventory (45 versus 44 explained there);
- impact-based carry-forward and the reruns it required;
- the sanitized release candidate's verification.

## R32 — Persistent judge artifact

See `judge-artifact.md`: household and registry Relate stores, 9 executable queries,
engine-generated examples, manifest and checksums, read-only reopening and release screening.
The bundle is regenerated on the sanitized release candidate. The private-store tracking test
(V2-04) is unchanged: stores ship only in the release bundle.

## R33 — Complete general What-if intelligence

See `whatif-operation-matrix.md`. For every family it gives the entry point, input contract,
execution path, semantic test, isolation test, example and limitation. Added in this
reconciliation:
- `test_whatif_families.EveryFamily` checks all ten families in one household for:
  - authorisation refusal of another household's requester;
  - baseline parity;
  - unchanged fingerprints, taken independently of the report;
  - hypothetical labelling;
  - an actual semantic change.
- erasure: an erased household is never reconstructed, by any family.
- **defect fixed:** a branch whose ingestor refused a record was still `reported`, so an invalid
  substitution silently became a removal. It is now `refused` with
  `branch_record_not_accepted:<basis>:<outcome>:<code>` and carries no comparison.

Rejection semantics, each tested in `test_whatif_families`:

| Requirement | Behaviour | Test |
|---|---|---|
| Substitution cannot become removal | a refused substitute refuses the report | `test_a_record_the_branch_refuses_fails_the_report` (reason `…:hypothetical_substitution:rejected:…`) |
| No partial simulation reported | one refused record among several refuses the report; `refused_records` counts them | `test_partial_execution_is_never_reported` |
| Accurate, scoped reason | basis (`hypothetical`, `hypothetical_substitution` or `actual`), outcome (`rejected` or `quarantined`) and the ingestor's code; the requester's own household only | `test_a_quarantined_record_refuses_the_report_with_its_own_reason` |
| No mutation of authoritative state | fingerprints taken by the test before and after every refused or reported run | the same three tests (`run_op`) |
| Duplicates distinct from rejection and quarantine | a duplicate is reported in `hypothetical_duplicates`, never in `branch_rejected`, and does not refuse the report | `test_a_duplicate_is_neither_a_rejection_nor_an_effect` |
| Parity, erasure, authorisation, horizon, isolation in every family | — | `EveryFamily` (all ten), `test_an_erased_household_is_never_reconstructed` |

**Eleven operations versus ten families.** `whatif.branch.KINDS` has eleven entries: `baseline`
plus the ten authorised families. `baseline` is not a family. It is the no-operation branch that
every run builds first, for the parity check. Exposed on its own, it lets a caller verify parity
without changing anything (`test_whatif` baseline report). It stays: it is valid, it adds no new
capability, and removing it would remove a useful verification. `EveryFamily` asserts that the
ten families are exactly `KINDS` minus `baseline`.
