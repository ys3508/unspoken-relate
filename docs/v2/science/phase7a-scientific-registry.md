# Phase 7A/7C — Scientific knowledge registry and governance

Status: implemented on `v2/science-whatif-intelligence`. This is a development registry under
synthetic governance. No claim is approved, no policy is eligible or active, and no clinical
validity is claimed. Spec: `scientific-evidence-integration-spec.md` v0.1-draft (owner file,
§2–§12).

## Store

- `unspoken.science.store.RegistryStore` is a separate Relate store with its own schema
  (`unspoken-science/1`). It is never merged with a household store and holds no resident
  identifiers. Every object carries `SciObject` and its own label.
- Constraints: unique `id`, `(logical_id, version)` node key, required properties and property
  types. There are relationship endpoint contracts for every edge type in spec §6, plus:
  - `CELL_OF`, `CONCERNS`, `UNDER_AUTHORITY`, `APPROVES_SCOPE_OF` and `CORRECTS`;
  - `HAS_CLAIM`, `HAS_CONFLICT` and `HAS_EVIDENCE_CANDIDATE`.
- Versions are immutable: writing an existing id is refused. A change is a new version with
  SUPERSEDES.
- Release pinning: `release()` writes a manifest with the release id, the store sequence and a
  SHA-256 over all nodes and edges. `open_release()` opens read-only and refuses any mismatch.
  Relate 1.6.0 does not lock writers out while readers are open (measured in the preflight), so the
  hash is the guard.
- Building the owner sources twice gave the same hash (`97a612e8…`): the build is deterministic.

## Import (`unspoken.science.importer`, rule `science-import/0.1`)

| Source column | Registry objects |
|---|---|
| every cell, both matrices | `SourceCell`, verbatim with text SHA-256. Final matrix = version 2 of each cell, SUPERSEDES the earlier matrix's version 1 |
| scenario_id, scenario, observable_signals | `ScenarioDefinition` |
| alt_explanations | `CandidateExplanation` per explicit category label; always one `OTHER_OR_UNKNOWN` |
| association / measurement / decision_evidence | one `ScientificClaim` per layer, text kept whole |
| evidence_grade | `source_grade` / `source_grade_raw` verbatim per layer; compound grades flagged; never GRADE, never a weight |
| conflicting_evidence | `ScientificConflict` (candidate counterevidence, no automatic refutation) |
| next_best_evidence | `EvidenceCandidate` per enumeration marker, no ranking |
| remaining_uncertainty, prohibited_conclusions | `InferenceBoundary` (`open_question`, `source_prohibition`), whole cell |
| escalation_class | `PolicyProposal`, `status=disabled`, `policy_eligible=false`, absolute language flagged |
| references | `Study` per DOI; `CANDIDATE_REFERENCE` from the cell and the scenario's claims; never `SUPPORTED_BY_STUDY` |
| review_depth | the claims' review-depth flags (data-file inspection is not paper appraisal) |

Further rules:

- **Atomicity.** Free text is not split on punctuation. The only splits are explicit markers:
  category labels, layer labels, enumeration markers and the DOI list. Finer atomic claims
  within a layer need a human-reviewed transformation (spec §7).
- **Spec content.** The importer also registers the SE-R01…R12 items (`UNRESOLVED`) and the §8
  product constraints (`routing.py`). These are cited with section pointers and are not literature.
- **Search status.** The legacy grade `N` becomes `NOT_FOUND` only when the grade says "none
  found". Otherwise it becomes `NOT_REVIEWED` with the flag `legacy_N_ambiguous` (SE-R05).
- **Citation keys.** Internal citation keys anywhere in a row are reported unresolved (SE-R10).

### Owner sources, read locally

| Item | Count |
|---|---|
| Source cells | 150 + 150, all 150 current cells accounted for (`normalized`) |
| Corrected fields | 21, explicit |
| Claims | 30 (13 `NEEDS_RECONCILIATION`) |
| Explanations | 50 |
| Evidence candidates | 50 |
| Boundaries | 37 |
| Unique candidate DOIs | 43 |
| Unresolved citation keys | 8, in 5 cells |
| Policy proposals | 10, all disabled; 4 with absolute language |
| Unresolved reconciliation items | 12 |
| Approved objects | 0 |

The spec notes earlier counts of 41 and 42 DOIs. The 43 here are unique lower-cased identifiers
across the scenario-wide lists, and none is verified.

The owner files are not committed. Tests use `fixtures/science/` (fabricated text with the same
structure). A built release of the owner sources contains their cell text, so it stays local
unless the owner decides otherwise.

## Queries (`unspoken.science.registry`, spec §9)

- `get_boundaries(modality, prop, scenario)`:
  - applicability is one of `applicable`, `partially_applicable`, `not_applicable` or
    `undetermined`;
  - product constraints are enforced, since they only restrict;
  - source prohibitions and open questions are context.
- `get_candidate_explanations(scenario)`: only reviewed templates are usable; `OTHER_OR_UNKNOWN`
  is always present.
- `get_evidence_candidates(scenario)`: reviewed candidates only, no ranking. Availability and
  consent are gated by the household caller.
- `explain_scientific_context(object_id)`: exact cells (artifact, SHA-256, row, column), reviews,
  candidate references (`candidate_references_are_support: false`), unresolved reconciliation items
  and every version.
- `affected_by_science_revision(refs)`: pinned references whose object has a newer version return
  `stale_review_required`. That is never a medical conclusion and never a receipt change.
- `ref(...)`: the only cross-store link:
  `{registry_release, registry_hash, object_id, logical_id, version, review_status, role}`.

## Governance (`unspoken.science.governance`, rule `science-governance/0.1-synthetic`)

- **ReviewAuthority** records give synthetic actors the operations `review_scientific_claim`,
  `approve_policy_scope` or `record_correction`. The importer holds none of them.
- **Review** writes an `EvidenceReview`, with named sections, depth and limitations, plus a new
  version of its subject. Rules:
  - `approved_for_scope` is refused while any unresolved reconciliation item concerns the subject
    or its cells;
  - reconciliation items are `resolved`, never approved;
  - policy proposals are never approved from source text;
  - a review never sets `policy_eligible`.
- **Policy-scope approval** requires all of: a separate approver (approver ≠ reviewer), a claim
  approved with `policy_consideration`, and `approve_policy_scope`. It writes
  `policy_eligible=true` with a `PolicyScopeApproval` whose `activates_policy` is false. No
  PolicyVersion is created anywhere, and care policy is unchanged.
- **Store guard.** A write containing `policy_eligible=true` without an approval of that exact
  version in the same write is refused, so neither an importer nor any other path can set it
  (SCI-A05).
- **Correction or retraction** creates a new version and a `Correction` record. It clears review,
  eligible uses and policy eligibility, and earlier versions stay readable. Provenance edges are
  carried to every version.

## Tests

- `test_science_registry`: import, governance, persistence (file Relate) and the owner check.
  The owner check runs locally only.
- `test_science_reasoning`: 7B, pure.

Acceptance coverage:

| Requirement | Covered by |
|---|---|
| SCI-A01 | every cell verbatim and accounted for |
| SCI-A02 | layer atomicity, verbatim grades, legacy N |
| SCI-A03 | candidates are not support |
| SCI-A04/A08 | no personal identifiers |
| SCI-A05 | disabled proposals and the store guard |
| SCI-A06 | unknown always present |
| SCI-A07 | correction and selective stale references |
| SCI-A09 | boundaries restrict, never certify coverage |
| SCI-A10 | restart, read-only and tamper refusal |

## Open owner decisions

These carry over from spec §12:

- who holds review authority in reality (here synthetic only);
- the allowed candidate templates before full-text review;
- the exact reference mapping;
- the policy approval workflow and retention;
- whether a built release of the owner sources may be published.

The household schema still declares the earlier placeholder labels: Study, ScientificClaim,
EvidenceReview, PolicyVersion. They are unused, because science lives only in the registry store.
