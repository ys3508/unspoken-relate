# What-if operation matrix (ten approved families)

Common to every family:
- **Entry point:** `unspoken.whatif.engine.what_if(store, journal, gateway, requester_grant, scope_id, Operation(kind, params), science=None)`.
- **Execution path:**
  1. Verify the requester's grant for the scope, and refuse unless the store is `SYNTHETIC_LAB`.
  2. Collect the scope's applied journal records (labels excluded; withdrawn scopes refused).
  3. Rebuild a **baseline** branch: an in-memory Relate store in mode `WHAT_IF`, with a temporary
     journal and the same engines (observability, memory, care, hypothesis, revision worker).
  4. Compare the baseline with the actual store. A difference gives `parity_failed`, and no
     counterfactual is reported.
  5. `branch.apply(op)` edits the record list, refusing anything outside the family's record kinds.
  6. Rebuild the **hypothetical** branch the same way.
  7. Compare the baseline with the hypothetical branch (`compare.diff`: only_actual,
     only_hypothetical, changed, with knowledge-time-only changes reported apart).
  8. Recompute the four isolation fingerprints (store content, journal entries and head, queue,
     notifications). Any change gives `isolation_violated`.
- **Isolation tests:** `test_whatif.IsolationGuard`, `test_whatif.WhatIf.assert_isolated` (on every
  report there), and `test_whatif_families.Families.op` (on every report there). Store-level
  guards: `Store.open` refuses a file or non-Relate `WHAT_IF` store, and an actual store's ingestor
  refuses `WHAT_IF` origin (`test_the_actual_store_refuses_a_hypothetical_record`).
- Every added record is marked `whatif_basis: hypothetical` in the report. The label says it is not
  an observation, not evidence and not a prediction.

| # | Family | `kind` and input contract | Representative semantic test | Engine-generated example | Remaining limitation |
|---|---|---|---|---|---|
| 1 | Additive evidence | `additive`, `{records: [ingest records]}` (any kind) | `test_whatif.test_additive_records_are_marked_hypothetical` | `contracts/whatif_additive.json` | Added records pass the same ingest validation, so a record the contract rejects is reported, not forced |
| 2 | Evidence removal | `scoped_removal`, `{keys: [[entity_type, source_key]]}` | `test_whatif_families.test_2_evidence_removal_of_exact_records` (only the affected day's feature changes) | `contracts/whatif_scoped_removal.json` | Removes all versions of a logical record; one version alone cannot be removed |
| 3 | Counterfactual substitution | `substitution`, `{key: [entity_type, source_key], fields: {...}}`; identity fields refused | `test_whatif.test_substitution_cannot_change_identity`; judge scenario E | `contracts/whatif_substitution.json` | Applies to first versions only (`supersedes_version` absent) |
| 4 | Evidence-source ablation | `source_ablation`, `{reporter}` or `{channel_key}` | `test_whatif.test_source_ablation_changes_the_branch_and_never_the_actual_store` | `contracts/whatif_source_ablation.json` | — |
| 5 | Sensor-modality ablation | `modality_ablation`, `{modality}`; refused if no channel of that modality | `test_whatif.test_removing_a_whole_channel_by_source_or_by_modality_agrees` (metamorphic), `test_modality_ablation_needs_a_channel_of_that_modality` | `contracts/whatif_modality_ablation.json` | — |
| 6 | Historical knowledge-horizon replay | `horizon_replay`, `{seq}`; `result_kind: reconstructed_replay` | `test_whatif.test_historical_replay_is_a_reconstruction` | `contracts/whatif_historical_replay.json` | Replays the scope's records up to a journal position. Engine code is today's, so it is not a replay of past code versions |
| 7 | Coverage variation | `coverage_variation`, records of kinds coverage_verification, coverage, device_status, placement_verification | `test_whatif_families.test_7_coverage_variation_changes_the_sensing_explanation_only`; scenario A | `contracts/whatif_coverage_variation.json` | — |
| 8 | Household context variation | `context_variation`, `{records: [context_fact], remove: [[context_fact, key]]}` | `test_whatif_families.test_8_context_variation_adds_and_removes_household_context` (removing the only report gives `unresolved`, not "not supported") | `contracts/whatif_context_variation.json` | — |
| 9 | Evidence-request outcome simulation | `request_outcome`, records of kinds evidence_request, coverage/placement verification, context_fact, care_event | `test_whatif_families.test_9_evidence_request_outcome_simulation` | `contracts/whatif_request_outcome.json` | The simulated outcome is supplied by the requester; the engine does not predict outcomes |
| 10 | Capability-level simulation | `capability`, records of kinds platform, channel, placement, coverage, placement/coverage verification (from `capability.planning.capability_records`). **Observations refused** | `test_whatif_families.test_10_capability_adds_a_sensor_but_never_its_data`; scenario F | `contracts/whatif_capability.json` | A hypothetical sensor has coverage but no data, so the branch shows what becomes *observable*, never what would be observed |

Refusals (`contracts/whatif_refused.json`, `contracts/whatif_invalid_operation.json`):
- an out-of-scope requester (`not_authorised:scope_not_granted`);
- an unknown kind;
- a record outside the family's kinds (`<kind>_cannot_add:<entity_type>`);
- substitution of identity fields;
- modality ablation without a channel of that modality;
- a withdrawn scope;
- a store that is not `SYNTHETIC_LAB`.
