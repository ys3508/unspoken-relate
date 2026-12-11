# Capability scope ledger (Phase 7H §41)

This ledger reconciles C01–C12 of intelligence spec v0.2, the original roadmap, and the list in
§41 of the Phase 7 authorisation. Every row is in one of four states:
- **implemented (synthetic)**: code, tests and mutants exist on this branch;
- **Phase 8 (product)**: a product-layer feature, kept in the integration contract
  (`frontend-contract-phase7.md`);
- **governance-blocked**: real-data research that governance or data availability blocks. It is
  not a missing hackathon feature;
- **not done**: with the reason.

Nothing feasible on synthetic data has been dropped.

| Capability | Spec | State | Where (code / tests) |
|---|---|---|---|
| Observability (sense, scope, missingness) | C01, C02 | implemented (synthetic) | `observability/`; `test_observability*`, `test_closure` |
| Coverage reasoning (verified, declared, impaired; no inference from absence) | C02 | implemented (synthetic) | `observability/`, coverage verification (Phase 6); `test_phase6_completion` |
| Temporal memory (summaries, change records) | C03 | implemented (synthetic) | `memory/engine.py`, `memory/logic.py`; `test_memory` |
| Reference and candidate baselines, approval | C03 | implemented (synthetic) | `memory/`; `test_memory`, `test_gate1_review` |
| Same-subject historical retrieval (comparable episodes, authorised) | C03 | implemented (synthetic), Phase 7E | `memory/episodes.py`; `test_episodes_labels` |
| Competing hypotheses H1–H6, evidence independence | C04 | implemented (synthetic) | `hypothesis/`; `test_hypothesis*`, `test_phase7_semantics` |
| Next Best Evidence | C04 | implemented (synthetic) | `hypothesis/rules.py`; `test_hypothesis_rules` |
| Care decisions | C05 | implemented (synthetic, synthetic policies) | `care/`; `test_care` |
| Belief revision (selective, queue-driven) | C06 | implemented (synthetic) | `observability/revision.py` and handlers; `test_gate2_*` |
| TRACE (exact lineage, receipts, historical pinning, scientific section) | C07 | implemented (synthetic) | `trace/`; `test_trace`, `test_science_engine` |
| Care lifecycle (cases, reopening, cancellation) | C08 | implemented (synthetic) | `care/lifecycle.py`; `test_care`, `test_phase7_semantics` |
| What-if (11 operation kinds, isolation, parity) | C09 | implemented (synthetic), Phase 7D | `whatif/`; `test_whatif` |
| Researcher replay (historical horizon) | C09 | implemented (synthetic) | `whatif` `horizon_replay`; `test_whatif` |
| Modality toggle | C09 | implemented (synthetic) | `whatif` `modality_ablation`; `test_whatif` (metamorphic) |
| Self-audit (technical/epistemic gaps, unsupported claims) | C10 | implemented (synthetic), Phase 7E | `audit/selfaudit.py`; `test_selfaudit_capability` |
| Capability planning (Pareto frontier, unknown dimensions) | C10 | implemented (synthetic), Phase 7F | `capability/planning.py`; `test_selfaudit_capability` |
| Governance (gateway, consent, authority grants, partitions) | C11 | implemented (synthetic authority, not authenticated identity) | `governance/`; `test_governance` |
| Scientific knowledge registry, review, conflicts, release pinning | C12 | implemented (synthetic fixtures; owner sources stay local) | `science/`; `test_science_registry`, `test_science_reasoning`, `test_science_engine` |
| Label provenance audit | — | implemented (synthetic); **governance-blocked** for real labels | `audit/labels.py`; `test_episodes_labels` |
| Matched evaluation | — | implemented (synthetic): connected-context evaluation, bounded backend comparison | `docs/v2/evaluation/`; `eval_connected_context.py`, `eval_backend_comparison.py` |
| HTTP bridge and isolated synthetic sessions for the frontend | — | **Phase 8 (product)** | to be agreed with Codex (Gate 3 item) |
| Product UI | — | **Phase 8 (product)**, by Codex | contract: `frontend-contract-phase7.md` |
| Real notifications and real care actions | — | not done, by instruction (sandbox notifications only) | — |
| Real-data adapters (roadmap step 10), real-data validation, label audit on TIHM/MAISON | — | **governance-blocked** (participant data, holdout rules, data access) | — |
| Model training | — | not done, by instruction | — |
