# Phase 7 preflight (implementation authorization of 2026-12-10)

Branch `v2/science-whatif-intelligence` (in a separate git worktree), based on
`2a86aac` (Phase 6 head). Ancestry verified: Gate 2 integration `6ba48a0` and Devin's review `c7ee031`
are both ancestors. Nothing on earlier branches is modified. No main merge.

## 1. Specifications read

Repository: intelligence spec v0.2 (§2 C01–C12, §7–§13), graph ontology v0.1, implementation plan
(§6 module map, §7 steps), Phase 6 completion and report, Phase 7 preparation, Gate 2 closure and
independent review, care lifecycle transition review, read/command contracts, Relate capability spike.
Owner local: `docs/v2_update/scientific-evidence-integration-spec.md` (§1–§12, authoritative for the
scientific ontology, enums and SE-R01…R12), `observability-engine-spec.md`. Biomni artifacts under
`docs/research/biomni/` (owner files: read, imported by checksum, never modified or committed).
Not opened: `UIB-hidden-evaluation-protocol.md`, hidden cases or answers, holdout data.

## 2. C01–C12 scope ledger

| ID | Capability | State at `2a86aac` | Phase 7 work |
|---|---|---|---|
| C01 | Sense | Implemented (contracts, ingest, observability) | — |
| C02 | Know (scope, missingness, coverage) | Implemented | Scientific measurement boundaries (7B) |
| C03 | Remember | Baselines, change records implemented. **Comparable-episode retrieval (same subject) not implemented** | 7E adds authorised same-subject historical retrieval of comparable episodes (exact feature match/difference, no cross-person) |
| C04 | Investigate | Hypotheses H1–H6, NBE, gaps, requests | 7B science-informed candidates and requirements; 7G fulfilment matching |
| C05 | Decide | Care 0.1–0.3 | Unchanged semantics; 7G cancellation evidence |
| C06 | Revise | Revision worker, selective | 7C scientific-context revision through the same queue |
| C07 | Explain (TRACE) | Implemented | Scientific roles (non-contributing) |
| C08 | Care lifecycle | Implemented | 7G reopening novelty, cancellation sufficiency |
| C09 | What-if | **Not implemented** | 7D general engine (10 operation families) |
| C10 | Self-audit | **Not implemented** (`audit.selfaudit` planned, never built) | 7E self-audit, 7F capability planning |
| C11 | Governance | Implemented | Request scoping fix (7G); What-if governed reconstruction |
| C12 | Scientific knowledge | Labels declared only | 7A registry, 7C governance |
| — | Label provenance audit | Not implemented | Real-data activity (TIHM/MAISON labels): **governance-blocked** for real data; synthetic label-lineage audit over `Label` records added in 7E |
| — | Researcher replay / replay clock | Journal rebuild only | 7D historical horizon replay |
| — | Modality toggle | Not implemented | 7D modality ablation |
| — | Matched evaluation | SQLite comparator exists for Phases 0–3 | 7H connected-context evaluation and bounded backend comparison |
| — | Real-data adapters (plan step 10) | Not implemented | **Governed future real-world research**, not a hackathon feature |

Genuine technical blockers found so far: none. Constraints found (§4) change the design, not the scope.

## 3. Scientific source inventory

`evidence_scenario_matrix_final.csv` (S1–S10 × 15 = 150 cells), `evidence_scenario_matrix.csv`
(earlier, kept as a superseded source version), `report_unspoken_evidence_boundaries*.md`,
`report_unspoken_next_generation*.md` (two byte-identical copies, registered once with both names),
`inventory_*.csv`, `observability_matrix.csv`, `relationship_inventory.csv`, `scores_shortlist.csv`,
`research_experiments.csv`, `search_log.md`. All are owner files. The registry stores, per artifact,
filename, SHA-256, size, role and precedence (spec §2), and per CSV cell the exact text with row and
column. Reports are registered as artifacts with checksum and section headings only (narrative is
not split into claims automatically). No participant-level file is read.

## 4. Relate feasibility (measured, relate 1.6.0)

| Question | Result |
|---|---|
| Several stores in one process (file + file + `:memory:`) | Works |
| `read_only=True` | Writes refused (`WriteOnReadOnlyAccessDatabase`); several read-only opens work |
| Writer while readers are open | **Not locked by Relate**: a read-write open succeeds. The registry release is therefore pinned by a content hash in a manifest, checked on open, and the application keeps its own lock file |
| Threads | A connection is bound to its creating thread (`ProgrammingError` otherwise): one connection per thread |
| Isolated What-if | `:memory:` stores are private to their connection and vanish on close |

Design consequence: the scientific registry is its own Relate store (`science/registry.rl` for a
release, built by an importer, then opened read-only), never merged into a household store. A
household object refers to science only through an application-level reference
`{registry_release, registry_hash, object_id, version}`; no native cross-store edge exists.

## 5. Designs

- **Scientific authority.** Grants with operations `review_scientific_claim`, `approve_policy_scope`
  (synthetic actors only). The importer can never set `policy_eligible`. Uses: `candidate_reasoning`,
  `measurement_boundary`, `policy_consideration` are separate review eligibilities; none activates a
  care policy.
- **What-if.** New mode `WHAT_IF`: only in-memory stores may open in it, every record in it carries
  origin `WHAT_IF`, and authoritative stores already refuse any record whose origin differs from
  their mode. A branch is built by re-ingesting the authorised, scope-filtered, horizon-limited,
  non-erased actual journal records (rewritten to origin `WHAT_IF` with `whatif_basis: actual`) through
  the real ingestor and revision worker, then applying the declared operation. The same engines run.
  A baseline branch (no operation) is compared with the actual stored state for parity before any
  counterfactual is reported.
- **Historical replay.** A branch cut at a journal position (`knowledge_seq`) reconstructs what was
  legitimately knowable then; it is labelled `reconstructed_replay`, never an actual past assessment.
- **Self-audit / capability planning.** Graph reads over Channel, Placement, Coverage,
  CoverageVerification, observations and the registry's measurement claims. Planning compares
  candidates by dominance (Pareto) on: questions addressable, evidence quality (review depth), privacy,
  deployment burden, cost category (unknown stays unknown). No weighted score.

## 6. Phase 6 semantic fixes (7G)

Confirmed: evidence-request processing reads with `scope_ids=None` and refuses with
`recommendation_other_household` / `evidence_other_household`, which disclose that a foreign object
exists. Fix: scoped reads and a single `not_found_in_scope` refusal. Also: candidate-specific fulfilment
matching, reason-specific administrative cancellation evidence, reopening by underlying lineage,
scoped H5 measurement impact, channel-source independence.

## 7. Verification plan

Pure tests for every rule (applicability, matching, cancellation, novelty, planning, comparison);
in-memory Relate for graph and engine behaviour; file Relate for registry persistence, journal replay,
erasure, and the judge artifact. About 2–3 targeted mutants per module, each mapped to its smallest
test. One coordinated full regression on the frozen integrated commit.

## 8. Estimate (actual time)

7G 3–4 h; 7A/7C 4–5 h; 7B 3 h; 7D 5–6 h; 7E/7F 3 h; 7H 4 h; final verification about 1.5 h of
machine time (full suite about 15 min, mutants about 45 min). Total roughly 23–27 h of work. This
exceeds one session; work is committed per module so each piece is usable and reviewable on its own.
