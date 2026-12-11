# TRACE evidence receipt contract `unspoken.trace.receipt/0.1-provisional`

**Status:** implemented on `v2/trace-provisional`, which branches from the frozen Gate 1 commit `8609493`. It stays provisional until Gate 1 passes. Synthetic data only. No care decision and no clinical claim.

- **Code:** `src/unspoken/trace/lineage.py` (exact lineage, shared ancestry) and `src/unspoken/trace/receipt.py` (receipts).
- **Tests:** `tests/v2/test_trace.py` and `test_memory.MemoryRoleEdges`.
- **Examples:** `docs/v2/trace/examples/`.

## 1. What a receipt is

A receipt is **computed on request** from one stored derived version (`ObservationAssessment`, `Feature`, `RoutineVersion`, `ChangeRecord`) and the stored graph. It is not stored and adds no new persistent object type. The stored versions and edges are the record; a receipt is a deterministic reading of them. It never embeds a narrative.

| Field | Content |
|---|---|
| `receipt_id` | Hash of the subject version plus every lineage node's version and roles. It changes when any explained version changes. It does **not** change when only today's standing changes (stale, pending, superseded). |
| `kind` | `historical_assessment` (a stored version) or `replay` (`replay_receipt`: computed now at an old cut-off, never stored, and says so) |
| `subject` | Exact version id, logical id, version, household |
| `conclusion` or `historical_conclusion` | `conclusion` only when fit for current use. Otherwise the same values appear under `historical_conclusion`, as history, not as an answer. |
| `evidence.contributions` | Each input by role, with its exact version: `direct_support`, `direct_contradiction`, `coverage`, `context`, `registry`, `derived_input` |
| `evidence.excluded` | Days a baseline left out, each with its completeness and reasons. They are cited, never traced into. |
| `missing_disputed_unavailable` | The version's own record: uncertainty reasons, missing requirements, invalid, unusable and unplaced counts, conflicts; for a Feature, missing and unusable intervals and `disputed_ids`. Also `inputs_not_available_to_caller` (a count) and `erased_inputs` (a count). |
| `knowledge_horizon` | `knowledge_seq`, `known_by`, `cutoff`, the journal context (store, dataset, release), and `breaches` (evidence recorded after `known_by`, or contributing evidence available after the cut-off; expected to be empty) |
| `configuration` | `rule_version`, memory `params` (marked unvalidated), graph schema id and version |
| `times` | `computed_at` (runtime), `trigger`, `evidence_time_axis` (recorded_at is journal ordering time), `physical_receipt_time: not_recorded` |
| `current_standing` | `fitness` is `current`, `pending_revision` (with the change id), `stale` (with the reason), `superseded` (with `superseded_by`), or `not_fit_for_current_use` (with `reasons` such as `stale_inputs`, `erased_inputs` or `horizon_breach`) |
| `reproducibility` | `reproducible_from_journal_prefix`; `not_verified:journal_entries_redacted` (some entry up to `knowledge_seq` was redacted: conservative, since the stub does not say whose entry it was); `not_reproducible:evidence_erased`; `unchecked:no_journal` |
| `lineage_access` | `complete` or `incomplete` |
| `generated_at` | When this receipt was produced. Not part of `receipt_id`. |

## 2. Lineage rules

- **Exact versions only.** Lineage follows edges between version ids and never resolves a logical id, so a newer version of an input never enters an older version's lineage. Registry `Channel` nodes are the only unversioned nodes.
- **What is followed.** Traversal follows `DEPENDS_ON` (the backbone) and the role edges. Only derived inputs that *contributed* are traced further. Context, registry entries and excluded inputs are cited but not followed.
- **Authorisation.** The subject is read with the caller's grant under the subject's household, and a refusal is raised (`AccessDenied`) if the caller holds no grant for that household. A version id of another household is answered exactly like one that does not exist. Inputs the caller cannot read in the household (they no longer exist, or they are not this household's) are one category, never read, named or traversed, only counted (`inputs_not_available_to_caller`); the reason is never given (Gate 3, G3-08). Any such input makes `lineage_access` `incomplete` and `reproducibility` `not_reproducible:inputs_not_available`. A tombstone is `erased`, and its content is not shown.
- **Time labels.** A derived node's `recorded_at` is its write time (runtime), so lineage reports it as `computed_at`. Only evidence carries `recorded_at`, which is the journal ordering time.

## 3. Role edges (direction: derived → input; all parallel `DEPENDS_ON`, none drives revision)

| Edge | Source → target | Meaning |
|---|---|---|
| `SUPPORTED_BY` | ObservationAssessment → Evidence | Counted in favour |
| `CONTRADICTED_BY` | ObservationAssessment → Evidence | Counted against |
| `COVERAGE_BASIS` | ObservationAssessment → Evidence | Decided what could be observed |
| `CONTEXT_FOR` | ObservationAssessment → Evidence | Cited, not counted |
| `READ_REGISTRY` | Derived → Channel | A registry entry that decided the answer |
| `SUMMARISES` | Feature → ObservationAssessment | The per-space answers a day summary reads |
| `BASELINE_FROM` | RoutineVersion → Feature | An eligible day in the baseline |
| `EXCLUDED` | RoutineVersion → Feature | A day in the window that was left out |
| `APPROVED_FROM` | RoutineVersion (approved) → RoutineVersion (candidate) | The exact candidate version an activation names |
| `COMPARED_AGAINST` | ChangeRecord → RoutineVersion | The baseline version compared with |
| `MONITORED` | ChangeRecord → Feature | A monitoring day compared. Kept separate from `BASELINE_FROM`: these days are compared *against* a baseline, not part of one. |

Context facts cited by a ChangeRecord are reached through `DEPENDS_ON` (role `dependency`). A typed edge for them is not added yet.

## 4. Shared ancestry (input for Phase 6; no hypothesis reasoning here)

`shared_ancestry(ids)` reports, for each pair:
- `shared_evidence`, also broken down `shared_by_role`;
- `shared_derived`;
- `shared_channels` and `shared_direct_channels`;
- `shares_coverage_basis`;
- `lineage_complete`.

`overlap_status` is the field to read: `independence_unknown` (a lineage is incomplete), `known_shared_evidence` (shared evidence in any role but coverage, or a shared derived object), `known_shared_source` (a shared channel), `shared_coverage_basis` (only coverage records shared), `no_known_overlap` (nothing shared in complete lineages; this is **not** independence). `verified_independence` is always false at this layer: graph separation never establishes independence, only a scoped verification record can (Phase 6).

**Deprecated:** `independent_direct_sources` is kept for 0.2/0.3 readers. It is true only when both lineages are complete and the pair shares no direct evidence, no derived object and no channel that produced direct evidence. Several detections from one channel are one source. A shared coverage basis (for example the same placement) is reported separately: it correlates the two, and Phase 6 must decide how much weight it carries.

## 5. Selective invalidation

There is no second mechanism. A new or corrected input creates new versions only of what `DEPENDS_ON` reaches, through the existing revision worker. A receipt of an unaffected version keeps its `receipt_id` and stays `current`. A receipt of an affected version:
- is `pending_revision` while the change is queued (values withheld; the engines' own pending rules);
- is `superseded` after the revision, with the same `receipt_id`, its historical lineage unchanged, and `superseded_by` naming the new version;
- the new version gets a new receipt that includes the late evidence.

A failed revision (stale input) makes a dependent receipt `not_fit_for_current_use`.

## 6. Open (owner decisions before receipts drive Phase 5)

1. Whether receipts are stored (`EvidenceReceipt`, `USED` and `HAS_CLAIM` exist in the ontology) or always computed, as now.
2. Placement-verification provenance: fixture `independently_verified` placements are assumptions.
3. Approver authority: synthetic approvals are unauthenticated.
4. The physical receipt time is not recorded.
5. `reproducibility` after redaction is conservative across households.
