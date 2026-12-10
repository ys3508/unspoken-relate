# Phase 7G — Phase 6 semantic completion

Status: implemented on `v2/science-whatif-intelligence`. Synthetic development rules only; no
clinical or behavioural validity is claimed. Gate 3 review boundary: Devin.

## 1. Candidate-specific evidence-request fulfilment (`hypothesis/requests.py`, `evreq/0.2-synthetic`)

- `FULFILMENT` names, for each requestable candidate kind, the evidence label, the operation an
  authorised source must hold, the predicate (for context facts) and whether channel, space and
  interval must match the change. Each named id gets an assessment
  `{id, received, relevant, qualified, outcome, reason}`. Only qualified evidence fulfils.
- Not qualified: acquired evidence of the wrong type or predicate; evidence known before the
  request, or not available when the fulfilment was reported; revoked or superseded evidence;
  the wrong interval, channel or space; no source, the wrong actor, or no authority; an
  unverified functional observation; any derived or request-machinery label.
- The outcome is `support`, `contradict` or `inconclusive`, and only for the candidate's
  proposition. A request never becomes evidence. The supplied evidence revises hypotheses through
  its own change.
- A new event, `unable_to_obtain` (ACCEPTED → UNOBTAINABLE), records evidence that could not be
  had. Urgent verification is not requestable here: it belongs to the care lifecycle.
- **Privacy:** reads are scoped to the household. A nonexistent id and another household's id
  both give the same refusal (`not_found_in_scope`, `recommendation_not_found_in_scope`). No
  foreign id, label or household name appears in the request history. Test:
  `test_phase6_completion.EvidenceRequests.test_foreign_evidence_is_indistinguishable_from_missing_and_motion_cannot_fulfil`.
- **Remaining unscoped reads** in the care and hypothesis engines:
  - the subject of a queued change, and the inputs of a stored decision;
  - placements in the coverage basis.

  They resolve only ids that the engine itself recorded on same-household versions. A caller
  never supplies them and they never appear in a refusal, so they disclose nothing. They are
  listed for the Gate 3 reviewer.

## 2. Reason-specific administrative cancellation (`care/lifecycle.cancellation_evidence`)

| Reason | Evidence that establishes it |
|---|---|
| `confirmed_duplicate` | A canonical CareCase of the same household and action class. It must be another case, opened no later, not itself cancelled, and share at least one exact basis evidence version. |
| `test_case` | A ContextFact `case_is_synthetic_test` whose value names this case key. The reporter must hold `cancel_administratively` at the time. |
| `incorrectly_attributed` | Device evidence about a channel behind the case's basis (`_case_channels`, one hop over the basis versions). That is a placement correction (version > 1), or an authorised PlacementVerification, or an authorised CoverageVerification finding impairment. |

- For every reason the evidence must be known when the cancellation is reported, and active (not
  revoked). Foreign and erased ids are absent and refused as `cancel_evidence_not_found`.
- An unrelated motion observation from the same household establishes nothing. The urgent signal
  itself does not establish a test case. On refusal the case keeps its state and its outstanding
  obligation.
- Tests:
  - pure: `test_phase7_semantics.CancellationEvidence`;
  - wired: `test_gate2_closure.AdministrativeCancellation`. Its earlier assertion that a help
    signal sufficed for `test_case` was replaced: that signal is now refused, and authorised
    test provenance cancels.

## 3. Reopening by underlying evidence (`care/lifecycle.reopen_assessment`)

- A new derived version is not new evidence. Each basis version the closed case had not relied on
  is traced (`CareEngine._underlying`: DEPENDS_ON, or the recorded input lists for versions
  written in this pass) down to acquired evidence versions.
- Evidence reopens a case only if both hold:
  - it was not already under the closed basis;
  - it entered the journal after the case's knowledge horizon.

  A recomputation from unchanged evidence, a replay and a duplicate reopen nothing.
- Lineage that cannot be traced (an erased input, an input outside the household, no input list)
  is never called new evidence. It reopens under `reopen/0.2-synthetic:provenance_unknown_requires_verification`.
- The case records `reopen_rule`, `reopen_evidence_ids` (basis versions) and
  `reopen_underlying_ids` (the exact new evidence).
- Tests: `test_gate2_closure.Reopening`, `test_care.Lifecycle`.

## 4. Scoped H5 measurement impact (`hypothesis/rules._h5_impact`)

- The H5 relationship is now the proposition "a sensing limitation affected the measurement on
  the departure days". It is never a statement about what the resident did:
  `resident_behaviour` is always `unknown`.
- Per departure day, `HypothesisEngine._day_coverage` gives the coverage status of every channel
  behind the change: impaired, confirmed or unverified, via `authority.coverage_status`.
- Outcomes:
  - impairment on every departure day: `independently_verified`;
  - impairment on some days: `supported`, naming those days;
  - confirmed on every day: `contradicted`;
  - otherwise: unresolved.

  The scope is stored as `relationship_scope`.
- Tests: `test_phase7_semantics.H5MeasurementImpact` and
  `test_phase6_completion.CoverageVerification`. In the second, the impairment covers [13, 14),
  so day 13 only: 1 of 5 departure days, status `supported`.

## 5. Device-level source independence (`trace/lineage.shared_ancestry`)

- A channel is not the physical unit. Two channels on one platform (`platform_id`) are one
  source: `shared_devices` and `shared_direct_devices`, and `overlap_status` reports
  `known_shared_source`.
- A channel with no recorded platform sets `device_relation_unknown`.
- Graph separation is still never independence: `no_known_overlap` is not `verified_independent`.
- Test: `test_phase7_semantics.DeviceSourceIndependence` (in-memory Relate, with a shared and a
  separate-device world).

## 6. Lifecycle dispositions are synthetic boundaries

The following are synthetic development rules, not validated care practice:

- every request and care state, transition and refusal code;
- the cancellation reasons;
- the reopening rules;
- the H5 day rule.

They exist so the engine can be audited end to end on synthetic data. A deployment would need
reviewed policy, and no policy activation is automatic.

## 7. Verification

- Targeted regression on in-memory Relate: 179 tests in 8 modules passed. The modules were
  `test_phase7_semantics`, `test_phase6_completion`, `test_hypothesis_rules`, `test_hypothesis`,
  `test_care`, `test_gate2_closure`, `test_gate2_gaps` and `test_trace`.
- The read schema was extended for the new fields: request state `UNOBTAINABLE`,
  `candidate_actor`, `requested_at`, `evidence_assessment`, `outcomes`, `reopen_underlying_ids`
  and `relationship_scope`. A fulfilled request view is validated against `$defs/evidenceRequest`.
- The ingest schema was regenerated.
- Mutants: 5 re-anchored (same mutations) and 9 new `P7G` mutants. All 170 anchors match exactly
  once. The results are in the Phase 7 verification ledger.
