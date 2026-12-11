# Phase 7D–7F: General What-if, self-audit, sensor capability planning

Status: implemented on synthetic data, in-memory Relate. Prepared for Gate 3 review; no Gate 3
verdict is claimed here.

## 7D General What-if (C09)

Code: `src/unspoken/whatif/` (`runtime.py`, `branch.py`, `compare.py`, `engine.py`).
Tests: `tests/v2/test_whatif.py`.

**Same engines, not a simulator.** `runtime.Runtime` wires the observability engine, memory,
care, hypothesis and the revision worker in product code. Before Phase 7 this wiring existed
only in the test harness. Every What-if branch is a `Runtime` over a fresh in-memory Relate
store in mode `WHAT_IF`.

**Mode `WHAT_IF`.**
- Enabled, synthetic (`E.SYNTHETIC_MODES`), and in-memory Relate only: `Store.open` refuses a
  file path or another backend.
- Records are re-offered through the real ingestor with origin `WHAT_IF`.
- An actual store refuses such a record (`mode_mismatch`): the ingestor and the writer both
  require origin = store mode.

**Authorised reconstruction** (`branch.actual_records`):
- The requester's own grant is verified by the real gateway for the household. Consent,
  withdrawal and revocation all apply, and a refusal happens before anything is built.
- A withdrawn scope is refused.
- Only applied journal entries are used. Rejected offers are excluded, and erased entries are
  stubs with no body, so they cannot be rebuilt.
- Only the household's records are used, plus the global release and platform registry.
  Records without their own scope resolve through their channel.
- Outcome labels are excluded: the engines never see them in the actual store either.
- An optional journal horizon gives a historical replay. It is labelled
  `reconstructed_replay`: what was legitimately knowable at that journal position, not the
  assessment actually made then.
- Each re-offered record keeps its actual journal recording time (`ReplayClock`), so
  knowledge-time rules behave as they did. Hypothetical records are stamped just after the
  record they follow.

**Operations** (`branch.KINDS`):

| Kind | Effect |
|---|---|
| `baseline` | No change |
| `additive` | Adds any record kind |
| `scoped_removal` | Removes listed records |
| `substitution` | Changes fields of a record, never its identity fields |
| `source_ablation` | Removes a reporter or a channel, and everything on that channel |
| `modality_ablation` | Removes every channel of a modality |
| `horizon_replay` | Cuts the journal at a sequence number |
| `coverage_variation` | Adds coverage, verification or device status only |
| `context_variation` | Adds or removes context facts only |
| `request_outcome` | Adds request, verification, context or care events only |
| `capability` | Adds channel, placement, coverage and verification only |

- An operation that tries to add a record outside its kind is refused.
- Every record in a branch carries `whatif_basis`: `actual`, `hypothetical` or
  `hypothetical_substitution`.

**Baseline parity before reporting.**
- A branch rebuilt from the authorised records with no operation must reach the same
  conclusions as the actual store. The comparison is the semantic projection of every derived
  object's latest version; run metadata (journal positions, times, triggers, version numbers)
  is left out.
- If parity fails, no counterfactual is reported, only the differences (`parity_failed`).
- Tested with a store whose revision lags its accepted evidence.

**Comparison.**
- Baseline branch against hypothetical branch: objects only in one side, and changed fields
  with both values, counted by label.
- The report is labelled hypothetical: "not an observation, not evidence, not a prediction".

**Isolation invariants, checked rather than assumed.**
- Fingerprints are taken before and after every report: store content hash, journal length
  and head, queue state, notification count, and the scientific registry hash when one is
  given.
- Any difference marks the report `isolation_violated`.
- Branches use their own in-memory store, their own temporary journal (deleted on close) and
  their own gateway with a copy of the consents. No branch writes a notification outside
  itself.

**Metamorphic tests.**
- Removing nothing changes nothing.
- The same operation gives the same comparison.
- Removing a modality equals removing each of its records by key.

**Known limits.**
- Only synthetic stores are branched in Phase 7. A `RESEARCH_REPLAY` store is refused
  (`whatif_only_for_synthetic_stores_in_phase_7`).
- Records that resolve to no scope at all are not reconstructed, and the report does not yet
  count them.
- A branch is rebuilt per request. On the synthetic worlds this takes seconds; no caching is
  attempted.

## 7E Monitoring self-audit (C10)

Code: `src/unspoken/audit/selfaudit.py`. Tests: `tests/v2/test_selfaudit_capability.py`.

`self_audit(store, grant, scope, cutoff=, registry=)` is read-only and graph-derived. It
reports:
- which channels are usable, and why not;
- which properties are observable, and in which spaces;
- the last placement and coverage verification, counted only from an authorised verifier,
  never a fixture assumption;
- the gaps, classified;
- the claims that cannot be supported: hypothesis gaps that cannot be addressed, and the
  registry's enforced product constraints for the household's modalities.

Gap taxonomy:

| Kind | Classes |
|---|---|
| technical | `no_active_placement`, `device_reported_fault`, `coverage_window_gap`, `placement_unverified`, `coverage_unverified`, `coverage_impaired_verified` |
| epistemic | `structurally_unobservable`, `not_establishable_by_modality`, `missing_information`, `unverified_context`, `conflicting_evidence`, `missing_sensing_verification`, `outside_model` |

No gap is a statement about the resident, and no coverage percentage is computed.
`sensing_questions` lists the (property, space) pairs a channel was meant to sense but cannot be
relied on for; this is the input to 7F.

## 7F Sensor capability planning

Code: `src/unspoken/capability/planning.py`. Tests: `tests/v2/test_selfaudit_capability.py`.

**Dimensions:**
- unresolved-question coverage: the set of sensing questions a candidate addresses;
- feasibility;
- privacy intrusion;
- cost band;
- evidence quality, from the registry review state, never a grade turned into a weight.

**Method: a Pareto frontier, no weighted score.**
- One candidate dominates another only if every dimension is known for both, none is worse,
  and at least one is better.
- Gap sets compare by inclusion only. Disjoint sets are a trade-off, whatever their sizes.
- `unknown` is never treated as best or worst. It blocks dominance and is listed per candidate.
- If a gap does not state what it needs, coverage is unknown rather than guessed.

**What-if integration.** `capability_records` turns a candidate into hypothetical channel,
placement (unverified) and coverage records for a `capability` What-if, which runs the same
engines to show which conclusions would actually change.

## Targeted mutants (`mutation_check.py`, areas P7D and P7EF)

Twelve mutants:
- isolation assumed;
- parity skipped;
- horizon ignored;
- hypothetical records marked actual;
- operation kind not checked;
- journal left out of the fingerprint;
- a WHAT_IF store may persist;
- requester authority not checked;
- verified impairment leaves a channel usable;
- unknown dimension compared;
- gap sets compared by size;
- a gap without a stated need guessed.

Results are in the Phase 7 verification ledger.

## Same-subject comparable episodes (C03) and the label-provenance audit

`memory.episodes.comparable_episodes` (rule `episodes/0.1-synthetic`) retrieves the household's
own earlier change records with the same construct, property and spaces. It compares them by exact
(key, direction) pairs. There are no similarity scores, no thresholds, and no other household or
person; the grant must cover the household. An earlier record is used only if its journal position
is at or before the current change's, and only if its whole monitoring period ended before the
current one began. Earlier periods without an observed pattern change are listed with their status;
a `not_assessable` period stays unknown. The output is descriptive, not a prediction or a cause.

`audit.labels.label_audit` (rule `label-audit/0.1-synthetic`) runs under an offline scorer's grant,
the only grant the label partition admits. For each label it reports:
- its generating process, selection mechanism, time semantic and independence;
- findings: circular with sensing, model-selected, independence unknown, onset not established,
  time semantic unknown, process unknown;
- whether it can serve as an independent outcome.

Ingest already refuses an outcome-eligible label that is not independent. The audit also checks
that no derived engine version depends on a label. Applying the audit to real labels is a
governed real-data activity, blocked by governance and data availability. It is not a missing
hackathon feature.

Tests: `tests/v2/test_episodes_labels.py`, with seven targeted mutants (`P7E`).
