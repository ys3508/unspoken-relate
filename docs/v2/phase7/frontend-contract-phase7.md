# Phase 7 frontend contract: `unspoken.phase7/0.1-provisional`

Audience: Codex (frontend and product integration).
Status: provisional and versioned. Every example under `docs/v2/phase7/examples/` was written
by `tests/v2/make_phase7_judge.py`, which runs the real engines on the synthetic judge world.
None is hand-written.

## What kind of interface each example is

Every example file is an envelope:

```json
{"contract": "unspoken.phase7/0.1-provisional", "kind": "...", "interface": "python_api",
 "status": "example_snapshot | hypothetical_result | refusal", "synthetic": true, "data": {...}}
```

| Term | Meaning here |
|---|---|
| Implemented Python API | The function named below exists and produced the example |
| HTTP bridge | **Not implemented in Phase 7.** Bridge ownership and isolated synthetic sessions are to be agreed with Codex (Gate 3 item) |
| Deployed endpoint | None. No Python method here is a network service |
| Example snapshot | One engine output on the synthetic judge world, at the generator's fixed clock |
| Hypothetical result | A What-if report. Never an observation, evidence or a prediction; rendered as such |
| Unavailable / pending | Explicit states in the data (`registry_unavailable`, `adoption_not_authorised:*`, `parity_failed`, `refused`, `pending_revision`); never shown as empty success |

The frontend renders these states. It never recomputes them: authoritative inference stays in the
engines.

## Interfaces

| Need | Python API | Example |
|---|---|---|
| Registry browsing: claims | `science.registry.claims(reg, scenario, layer=None)` | `registry_claims_S9.json` |
| Source provenance, study and population links, revision history | `science.registry.explain_scientific_context(reg, object_id)` | `registry_explain_claim.json` |
| Candidate explanations (templates) | `science.registry.get_candidate_explanations(reg, scenario, include_unreviewed=)` | `registry_candidate_explanations_S9.json` |
| Evidence candidates | `science.registry.get_evidence_candidates(reg, scenario, include_unreviewed=)` | `registry_evidence_candidates_S9.json` |
| Inference boundaries | `science.registry.get_boundaries(reg, modality=, prop=, scenario=)` | `registry_boundaries_motion.json` |
| Applicability assessment | `science.reasoning.scenario_applicability(reg, scenario, modalities=, prop=)` | `registry_applicability.json` |
| Inference check (may X be concluded?) | `science.reasoning.inference_check(reg, modalities=, prop=, promotion=)` | `inference_check.json` |
| Scientific reviews, conflicts, corrections, policy scope approval | `science.governance.review / record_correction / approve_policy_scope` (write); read as registry nodes | `phase7a-scientific-registry.md` |
| Science-informed hypotheses and evidence requirements | `HypothesisEngine.read(grant, change_key, scope)`: `hypotheses[].science_context`, `requirements.scientific_rationale` | `science_hypothesis.json`, `science_candidate_propositions.json` |
| Science-informed NBE | the same read: `recommendation.science_context` | `science_nbe_recommendation.json` |
| Scientific TRACE | `trace.api.ReadAPI.receipt`: `scientific_context` section (`contributes: false`) | `science_trace_receipt.json`, `trace_receipt_historical_pinned.json` |
| Evidence-request lifecycle | `HypothesisEngine.evidence_requests(grant, change_key, scope)` | `evidence_request_lifecycle.json` |
| Self-audit | `audit.selfaudit.self_audit(store, grant, scope, cutoff=, registry=)` | `self_audit.json` |
| Same-subject comparable episodes (C03) | `memory.episodes.comparable_episodes(store, grant, scope, change_id)` | `comparable_episodes.json` |
| Label-provenance audit (offline scorer only) | `audit.labels.label_audit(store, scorer_grant, scope)` | `label_audit.json` |
| Capability planning | `capability.planning.plan(candidates, questions, evidence_quality=)` | `capability_plan.json` |
| What-if submission, validation and actual-vs-hypothetical comparison | `whatif.engine.what_if(store, journal, gateway, requester_grant, scope_id, Operation(kind, params))` | `whatif_substitution.json`, `whatif_capability.json` |
| Historical replay | the same call, `Operation("horizon_replay", {"seq": n})` (`result_kind: reconstructed_replay`) | `whatif_historical_replay.json` |
| Scope and authorisation refusal | the same call, with another household's grant | `whatif_refused.json` |
| Scenario validation failure | the same call, with an operation adding a record outside its kind | `whatif_invalid_operation.json` |

Hypothetical TRACE: a What-if report carries `hypothetical_records` (each with its `whatif_basis`)
and the baseline-versus-branch comparison. Receipts are issued only for actual stored versions. A
receipt for a branch object is not offered in 0.1, because the branch is discarded when the report
is returned.

## Breaking changes from earlier contracts

- **Read schema `read-0.3-provisional` (additive).** `hypothesis.science_context`,
  `hypothesis.relationship_scope` (7G) and `evidenceRecommendation.science_context` are new.
  `evidenceRequest` gains `UNOBTAINABLE`, `candidate_actor`, `requested_at`,
  `evidence_assessment` and `outcomes` (7G). `careCase` gains `reopen_underlying_ids` (7G). No field
  was removed or renamed.
- **Graph schema `unspoken-graph/7`.** Stores of schema 6 are not opened. Synthetic stores rebuild
  from their journal.
- **Ingest contract (additive).** Origin `WHAT_IF` (refused by every actual store); request kind
  `science_adoption`; grant operation `adopt_science_release`.
- **TRACE receipt (additive).** `scientific_context` appears only on versions that have one.
  Receipt ids of versions without scientific context are unchanged.

## Rendering rules

1. `contributes: false` sections are shown as context, never as evidence or support.
2. A candidate proposition always shows `status: unresolved` with its limitations. A template is
   not personal evidence.
3. Science never re-ranks or unlocks a candidate. It may narrow or exclude a candidate that relies
   on household sensing (`science_context.suitability`, `scientific_narrowing`,
   `scientifically_unsuitable_measurement`). Show the boundary ids and `boundary_origins`, and
   show `selection_parts_changed_by_science` when non-empty. Show `review_basis` wherever science
   is shown; a synthetic fixture review is never labelled "reviewed" alone.
4. What-if output always shows the hypothetical label and the isolation result. `parity_failed`
   is shown as "no counterfactual: the rebuilt baseline disagrees with the actual store".
5. Capability planning shows the frontier as trade-offs with unknown dimensions. It is never a
   single score or a ranking.
6. A current care case may carry `basis_superseded` and `basis_fit_for_current_use: false`. Show
   the case state as history and the basis as not current. A receipt with reason
   `superseded_inputs` shows `historical_conclusion`, never a current answer.
7. What-if `refused` with `branch_record_not_accepted:<basis>:<outcome>:<code>` has no
   comparison. `hypothetical_duplicates` are records that changed nothing; show them as such,
   not as errors.
8. A candidate with `unmet_prerequisites` is deferred (`request_for_unavailable_records`). Show
   every listed prerequisite, including the numbers it names, never a "recommended" or
   "available" state. `research_basis` is a set of markers, not citations to show as clinical
   support. `analysis_of_authorised_records` with `new_source: false` means the result cannot
   corroborate the evidence it re-reads. Show `cannot_establish` next to the kind, and `config`
   as a development configuration.
9. An executed investigation is an `InvestigationFinding` (read kind `investigation_findings`,
   `ReadAPI.investigation_findings`) and an entry in a hypothesis's `analytical_findings`. In that
   read, `pending_revision` withholds values: show nothing of the finding until it is current. A
   historical read labels each finding `historical`, with `current_fit_for_use` alongside. A historical read (`as_of`) selects the findings whose execution was known by `as_of`: a finding's `cutoff` is its execute event's `available_at` and its `known_by` the event's `recorded_at`. `as_of` does not select by the investigated observation period, which lies earlier (for example the weeks a multi-week trend compares).
   Label the date as when the result became available, not as the period investigated. Show its `answer` text with the outcome, and its
   limitations. Never show it as new evidence, as corroboration, or as changing the hypothesis
   (`counts_toward_state: false`). An entry with `fit_for_current_use: false` is history; show
   `not_fit_because`. A candidate `already_investigated` links to its `finding_id`; one with
   `previous_finding` is offered again after the change was revised. A request made
   `UNOBTAINABLE` by execution shows its `reason` (`prerequisite:...`); nothing was found.
