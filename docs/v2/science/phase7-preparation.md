# Phase 7 preparation: scientific evidence and what-if (entry points only)

Status: preparation. Nothing here implements Phase 7, imports a source, grades a claim or creates
a policy. No new literature review was done. Inputs read: the owner's local
`docs/v2_update/scientific-evidence-integration-spec.md` (not committed; owner file) and the Biomni
materials under `docs/research/biomni/` (owner files, untracked, not committed).

Non-negotiable boundary carried into Phase 7: scientific evidence never substitutes for household
evidence. A scientific claim can inform applicability, requirements and the next-evidence
rationale. It is never support for a resident's or household's factual proposition, and never an
independent corroborating root.

## 1. What scientific evidence is available today, and its provenance

| Artifact (owner, untracked) | Content | Status for Phase 7 |
|---|---|---|
| `evidence_scenario_matrix_final.csv` | S1–S10 × 15 columns (150 cells): signals, alternative explanations, association / measurement / decision evidence text, conflicts, next-best-evidence text, uncertainty, escalation class, evidence grade, references, prohibited conclusions, review depth | Latest matrix. Descriptive, **not one assertion per cell** (spec §3). Every `escalation_class` cell reads "PROPOSED, UNVALIDATED POLICY". Imported only as immutable SourceCells, with checksum |
| `evidence_scenario_matrix.csv` | Earlier S1–S10 matrix | Historical. Kept; superseded only for the corrected fields |
| `report_unspoken_evidence_boundaries (1).md` | Biomni rev.2 narrative, mostly abstract-level | Narrative source. Residual overstatements flagged by the spec (SE-R06, R07, R10) |
| `report_unspoken_evidence_boundaries.md`, `report_unspoken_next_generation*.md` | Earlier reports (the two next-generation files are byte-identical) | Historical |
| `inventory_*.csv`, `observability_matrix.csv`, `relationship_inventory.csv`, `scores_shortlist.csv`, `research_experiments.csv`, `search_log.md` | Dataset and hardware inventories, observability matrix, search log | Measurement-possibility context (E0–E3 is not clinical validation); the search log bounds any `NOT_FOUND` |
| `reproduce_casas_profile.py` | Owner script | Not run. Phase 7 needs no participant data |

Grades in the matrix (e.g. "association: B", "measurement: N-EF") are Biomni's **source grades**.
Phase 7 keeps them verbatim as `source_grade` with `reviewed_strength = UNASSESSED`. They are not
GRADE ratings and not weights (spec §4). Reference lists are scenario-wide: they become
`CANDIDATE_REFERENCE` links, never claim-specific support (SE-R10). Unresolved items SE-R01…R12
(spec §3) stay as `NEEDS_RECONCILIATION` reviews, not resolved here.

## 2. Reusable components (exact locations)

| Phase 7 need | Reuse | Location | Gap to fill in Phase 7 |
|---|---|---|---|
| Literature graph storage | Label/RelSpec registry, schema versioning (`unspoken-graph/N`), Relate store, journal and ingest pipeline | `store/schema.py`, `store/mapping.py`, `store/ingest.py`, `contracts/records.py` | `Study`, `ScientificClaim`, `EvidenceReview`, `PolicyVersion`, `EvidenceReceipt` are already **declared** labels; add property contracts. Add `ScientificSource`, `Population`, `Construct`, `MeasurementMethod`, `SourceCell`, `InferenceBoundary`, `PolicyProposal` and the spec §6 edges. Scientific ids: own namespace (`science:<registry-release>:…`), no resident ids |
| Scientific claims, atomic, one layer each | Versioned records with `SUPERSEDES`, correction-only-by-new-version rule | `ingest._check_correction`, `mapping.build` | A `scientific_claim` entity type with the §4 enums (layer, direction, search_status, measurement_boundary, review_depth, review_status, `policy_eligible=false` fixed by the importer) |
| Population and applicability | Scoped propositions and applicability (`applicable` / `not_applicable` / `undetermined`) | `hypothesis/rules.py: applicability()` | `STUDIED_IN` edge plus an applicability check against the household's known scope. Unknown applicability stays `undetermined` |
| Measurement limitations | Observability capability vocabulary (communication ≠ measurement ≠ coverage); coverage and placement verification provenance | `observability/`, `care/authority.py: coverage_status, placement_status` | `MEASURES_CONSTRUCT` / `HAS_INFERENCE_LIMIT` read by the hypothesis requirements text and by NBE `cannot_establish` (today hard-coded per candidate) |
| Scientific provenance in TRACE | Typed role edges, exact-version lineage, knowledge horizon, erasure-aware receipts | `trace/lineage.py: ROLE`, `trace/receipt.py` | New role `SCIENTIFIC_CONTEXT` (cited, never followed into the resident's support, never `CONTRIBUTING`), so the receipt shows the claim and review version used |
| Policy eligibility | Fail-closed policy registry: unknown or not-admitted policy refused; synthetic policies only in `SYNTHETIC_LAB` | `care/policy.py: resolve()` | `PolicyVersion -INFORMED_BY-> EvidenceReview`. The importer can never set `policy_eligible`. CSV escalation text becomes a `PolicyProposal` only |
| Independence (no circular corroboration) | Overlap categories; `DOWNSTREAM_LABELS`; repeated citations are not independent | `trace/lineage.overlap_status`, `hypothesis/independence.py` | Add scientific labels to the "never a corroborating root" set |
| Isolated historical replay | Journal replay into a fresh store; knowledge horizon (`knowledge_seq`, `known_by`); historical reads (`as_of`) | `journal/`, `S.Env(..., journal=…)` rebuild pattern (`test_hypothesis.test_rebuild…`), engines' `read(as_of=…)` | A replay that writes only to its own store and labels every output `replay` (Gate 1 rule: a replay is not an assessment that happened then) |
| What-if on native in-memory Relate | `relate.connect(":memory:")` via `S.Env("relate", in_memory=True)`; the same engines and Reviser | `tests/v2/_support.py`, `_mem.World` | A `WhatIf` runner: copy the authorised journal prefix up to a horizon into an in-memory store, add **hypothetical records marked `origin=HYPOTHETICAL`** (new mode, refused by every non-what-if store), run the Reviser, then discard. Never written to the real store or journal |
| Actual vs hypothetical comparison | Engine reads are deterministic and versioned; `hypothesis.read`, `care.read`, `receipt` | `hypothesis/engine.py`, `care/engine.py`, `trace/api.py` | A pure diff over the two read results (family states, gaps, NBE selection, action classes), labelled `hypothetical`. Hypothetical evidence never appears as actual |

## 3. Entry points prepared by Phase 6 (already in the code)

- `ReadAPI.capabilities()` lists `scientific_evidence` and `what_if` as `not_implemented` (`trace/api.py: FUTURE`).
- Hypothesis `requirements` (per family and part) and NBE `cannot_establish` are the text slots a
  scientific `InferenceBoundary` will feed. Today they are fixed synthetic strings in
  `hypothesis/rules.py: REQUIREMENTS` and `nbe.py: DISCRIMINATION`.
- The evidence request lifecycle (`hypothesis/requests.py`) names the exact evidence versions
  that fulfil a request. A what-if can later ask "what if this candidate were fulfilled with
  outcome X" by adding a **hypothetical** record of that kind.
- The schema keeps `EvidenceReceipt`, `Claim`, `Study`, `ScientificClaim`, `EvidenceReview` and
  `PolicyVersion` declared, with the `REVIEWS`, `ABOUT_STUDY` and `INFORMED_BY` relations.

## 4. Open decisions for the Phase 7 authorization (owner)

1. Separate scientific store or a logical namespace in the same graph (spec §12).
2. Review authority, and the candidate-template scope allowed before full-text review.
3. Whether the `HYPOTHETICAL` origin is a new store mode or a per-record flag inside a dedicated in-memory store (recommended: a new mode, so it fails closed everywhere else).
4. The single what-if scenario for the demonstration (recommended: "what if the coverage verification on D13–D14 had found coverage confirmed": it exercises H5, NBE and COVERAGE_LOST without any clinical content).
