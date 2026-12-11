# Phase 8 demonstrations: supported comparisons only

Recorded with `python tests/v2/make_phase8_demos.py docs/v2/phase8/demos` (from `tests/v2`, with
`PYTHONPATH=../../src UNSPOKEN_TEST_STORE=memory`). Every file holds:
- the exact service requests, which are the HTTP requests the browser sends;
- the engine's own answers.

Nothing here is computed outside the engine. All data is synthetic, and none of it is a clinical
result.

| Demonstration | State | Engine operation | What the engine reported |
|---|---|---|---|
| `coverage_context` | hypothetical | What-if `coverage_variation` | Same observations plus a verified coverage impairment: H5 moves from `unresolved` to `independently_verified`. Store, journal, queue and notifications are untouched. |
| `household_context_present_vs_absent` | hypothetical | What-if `context_variation` | A caregiver's routine-change report: one hypothesis moves from `unresolved` to `supported`. |
| `historical_memory_present_vs_absent` | historical (reconstructed) | What-if `horizon_replay` at journal position 60 | Records that exist now but not at position 60 (`only_actual`). Nothing present in both differs. |
| `evidence_ancestry_source_removed` | hypothetical | What-if `source_ablation` of `kitchen-pir` | 35 derived objects (features, assessments, routine, decision, recommendation) depend on that sensor. |
| `shared_ancestry_vs_independent_evidence` | authoritative | graph `shared_ancestry` over every hypothesis pair | Every pair is `known_shared_evidence` with complete lineage. This household has no independent pair (`independent_pair_present: false`), and that is reported, not hidden. |
| `scientific_measurement_boundaries` | authoritative | `inference_check`, `science_registry` | Promoting `activity` to `diagnosis` is refused (`prohibited_by_product_constraint`). The motion_pir constraint is `enforced` and `IMPORTED_UNREVIEWED`. |
| `evidence_acquisition_then_selective_revision` | authoritative (session store) | real commands: request, accept, coverage verification, fulfil; then `revision_compare` | The request reaches `FULFILLED`. Only H5 is revised (`@1` to `@2`, `unresolved` to `independently_verified`, triggered by the verification). H1–H4 and H6 are unchanged. |

**Not supported, so not simulated** (see `manifest.json`, `not_supported`):
- removing a single graph relationship while keeping both records;
- running the same reasoning without the graph store.

No claim is made that the graph store causes better reasoning. These files show what changes when
a connection or record is present or absent, as the engine itself reports it.

**Hashes.** Each file's SHA-256 is in `manifest.json`, together with the engine commit and fixture
provenance. Timestamps such as `computed_at` record when that store was built. A new run produces
the same structure but different timestamps.
