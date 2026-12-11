# Independent Gate 3 review protocol (Phase 6–7 backend)

Prepared 2026-12-09 by Devin. **Not executed.** Gate 3 runs only against Claude Code's final frozen release candidate (RC). `2c5102b` and `e5fdabf` are not targets. Hidden UIB cases, expected answers and scoring keys are not accessed.

## 1. Required freeze evidence (before execution)

1. RC commit on `origin` (privacy-safe history), plus its ancestry from `2a86aac` (Phase 6) and `c7ee031` (Gate 2 review).
2. A source manifest: SHA-256 of every `src/`, `schemas/`, `fixtures/` and `tests/v2/` file at the RC.
3. A mutation campaign ledger: per mutant the commit or snapshot hash, the outcome (caught, missed, timeout, error-only, invalid), equivalence and replacement notes, and the carry-forward rationale for each result not run on the RC.
4. A final clean regression (single run on the RC), schema validation, release screen, V1 PASS 21, and the 236 locked hashes.
5. A judge bundle: the persistent Relate artifact, the science registry artifact, the queries, the manifest with checksums, and reproduction instructions.
6. Read, command, phase7 and receipt contracts and the graph schema version at the RC.

## 2. Method

- Source inspection of the delta `2a86aac..RC`, then of the full Phase 6–7 scope.
- Independently designed adversarial tests on native in-memory Relate. File Relate is used only for restart, recovery and erasure.
- Targeted mutants only for confirmed fixes or invalidated carry-forward.
- Findings are categorised as: confirmed defect, potential risk, test gap, specification discrepancy, scientific limitation, owner decision. **Severity:** P0 integrity, privacy, safety or epistemic; P1 material semantic; P2 moderate; P3 documentation or verification.
- Gate 1 and Gate 2 are reopened only on evidence that a change affects an accepted guarantee.

## 3. Review areas and prepared adversarial tests

| Area | Key checks | Prepared adversarial tests |
|---|---|---|
| **A Registry and governance** | provenance, immutable source versions, supersession, review basis, real vs synthetic origin, candidate vs confirmed, unresolved conflicts, policy eligibility, versioned adoption, historical references | A1: a `SYNTHETIC_FIXTURE` review seeking operational policy approval must be refused. A2: an adoption without an `adopt_science_release` grant must be refused. A3: a superseded source must keep the historical receipt pinned while the current reads change. A4: an unresolved conflict must stay visible and not be averaged away. A5: no public session path may mutate the registry |
| **B Scientific intelligence** | applicability, explanations, evidence requirements, measurement boundaries, hypothesis generation, **NBE candidate eligibility**, discrimination, rationale | B1: admitted science changes requirements or boundaries (positive). B2: the same science must be able to affect NBE eligibility; **this is an open scope discrepancy, reported as P1 unless the RC resolves it or the owner rules otherwise.** B3: a relevant correction revises the dependants; an unrelated update leaves reasoning untouched. B4: citation display without reasoning effect is detected |
| **C Temporal and care** | occurred/available/recorded time, `knowledge_seq`, clock rollback, equal timestamps, duplicate replay, restart, rebuild, corrections, historical validity vs current fitness, reopening novelty | C1: a suspect correction to evidence behind a closed case must keep the historical resolution basis while the current receipt is no longer `current`. C2: correction-driven reopening, persistent across restart. C3: a backward clock must leave `knowledge_seq` and the read bound consistent (Gate 1 G1-R05 carry-forward). C4: duplicate replay must create no new versions |
| **D What-if (11 kinds)** | parity, isolation, authorisation, horizon, withdrawal, erasure, partial execution, rejected or quarantined records, semantic comparison, refusal reasons, cleanup | D1: a substitution with a rejected substitute must make the operation refused, never reported as a removal or replacement. D2: every kind must leave the authoritative content hash unchanged. D3: another household's grant must be refused with no disclosure. D4: a withdrawn or erased subject must be refused. D5: `horizon_replay` must be labelled reconstructed. D6: no branch store may leak after an exception |
| **E Phase 6 completion** | candidate-specific fulfilment, foreign vs nonexistent request privacy, receipt vs qualification, fulfilment vs resolution, administrative cancellation, urgent obligations, H5 measurement impact, physical-device independence, NBE determinism and abstention | E1: a foreign request id and a nonexistent request id must give indistinguishable refusals. E2: a fulfilled request must not resolve the proposition by itself. E3: two channels on one physical device must not be reported as independent. E4: NBE must be deterministic across runs and abstain (`no_useful_authorized_evidence`) |
| **F Self-audit and planning** | graph-backed audit, unsupported propositions, coverage limits, capabilities, boundaries, prospective sensors | F1: a planned sensor must never appear as acquired evidence. F2: self-audit must agree with the What-if `capability` and the science boundaries |
| **G Historical and research** | same-subject retrieval, comparable episodes, reconstruction, replay, label audit, modality ablation, matched evaluation | G1: comparable episodes must never cross households. G2: the label audit must be refused for every role except the offline scorer. G3: each original capability must have an executable path (no silent removal) |
| **H Verification and release integrity** | snapshots, hashes, mutation history (misses, timeouts, error-only, equivalent), targeted reconciliation, carry-forward impact, clean regression, schema, release screen, V1, privacy-safe history | H1: recompute the source manifest. H2: per carried mutant, show that the mutated code and the covering tests are unchanged since its run; matching anchors alone are insufficient. H3: rerun only the mutants whose code or tests changed |
| **I Competition reproducibility** | frozen connected-context evaluation (11/12, CC07 follow-up), matched Relate vs SQLite comparison, persistent artifact, registry artifact, queries, checksums, read-only reopening, instructions | I1: reopen the artifacts read-only from the bundle and rerun the queries. I2: check that the claims attribute improvement only as far as the evidence supports, and never as clinical validation |

## 4. Gate 3 acceptance matrix

| Outcome | Condition |
|---|---|
| PASS | All areas A–I reviewed on the RC; no open P0 or P1; freeze evidence complete |
| PASS WITH DOCUMENTED LIMITATIONS | Only P2/P3 or owner-scoped items open |
| CONDITIONAL PASS | Specific checks or owner decisions outstanding (for example the B2 discrepancy ruled on by the owner) |
| FAIL | Any unresolved P0 or P1 |

Gate 3 is distinct from Phase 8 integrated-product acceptance. Neither is declared passed by this document.
