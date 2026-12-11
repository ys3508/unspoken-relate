# V2 technical foundation — assessment, capability spike and plan

Date: 2026-12-09. These files respond to the design documents in `docs/main/`. The assessment, spike, review and plan were written before any V2 code existed; they are kept as dated records. Steps 0–1 of the plan have since been implemented in `src/unspoken/` and independently audited: see [foundation-implementation-report.md](foundation-implementation-report.md) and [review/](review/). No model has been trained and no real data was read.

| File | What it is |
|---|---|
| [repository-assessment.md](repository-assessment.md) | What the repository contains, what is hash-pinned, what of the V1 code can be reused, the inventory of `docs/main/`, and how the proposed ontology fits the existing code |
| [relate-capability-spike.md](relate-capability-spike.md) | What Relate 1.6.0 does and does not support: API, Cypher, persistence, transactions, time, traversal. Observed by running `spikes/relate/relate_capability_spike.py` |
| [spec-technical-review.md](spec-technical-review.md) | 26 points where the specification or ontology asks for something Relate does not provide, contradicts itself, cannot be met with the data in hand, or collides with this repository |
| [protocol-conflicts.md](protocol-conflicts.md) | 24 conflicts between the earlier protocols (V1, longitudinal, the audit's draft, the Biomni experiments) and the V2 documents. A register; nothing is resolved by it |
| [implementation-plan.md](implementation-plan.md) | Code layout, data contracts, graph schema, modules, order of work and the test plan |
| [foundation-implementation-report.md](foundation-implementation-report.md) | What steps 0–1 implement, with status per capability |
| [observability-implementation-report.md](observability-implementation-report.md) | Phase 2: what the observability engine does, contract and schema changes, decisions for review, test traceability, mutants, limitations |
| [temporal-memory-scenarios.md](temporal-memory-scenarios.md) | Phase 3: expected behaviour of the synthetic memory scenarios, written before the code |
| [temporal-memory-implementation-report.md](temporal-memory-implementation-report.md) | Phase 3: temporal memory objects, graph chain, revision, tests and traceability, mutants, limitations, Phase 4 readiness |
| [trace/phase4-status.md](trace/phase4-status.md) | Phase 4 TRACE: lineage, receipts, read contract (provisional) |
| [care/phase5-implementation-report.md](care/phase5-implementation-report.md) | Phase 5: care decisions, lifecycle, authority, placement provenance, revision, tests, mutants, limitations |
| [hypothesis/phase6-implementation-report.md](hypothesis/phase6-implementation-report.md) | Phase 6 (provisional): competing hypotheses, evidence independence, knowledge gaps, next best evidence, verification, Gate 2 dependencies |
| [care/command-interface.md](care/command-interface.md) | Synthetic commands for the UI (ingest records) |
| [review/](review/) | Independent audit, remediation, test results, care lifecycle transition review and readiness gate for the foundation |
| [holdout-exposure-disclosure-2026-12-09.md](holdout-exposure-disclosure-2026-12-09.md) | Dated disclosure that an external tool parsed scripted-CASAS session files including holdout persons. Original results unchanged |

## Main findings

1. **Relate 1.6.0 covers the storage core.** Durable single-file and directory stores, atomic multi-statement transactions that survive a process kill, key, existence, type and edge-endpoint constraints, temporal types with range indexes, and the lineage, reverse-impact and version-chain traversals the design needs all work as required (29 of 42 checks).
2. **Eleven checks differ from what the specification assumes.** No engine-level history; no triggers; one user graph per store; one writing connection per process; no savepoints; no index use on relationship properties; one target label per relationship type; open vocabulary and no enumerations; store bytes not canonical; and two time-comparison behaviours that can silently lose rows from an as-of filter. Passing checks and the documentation add three more limits: no users or roles, no acyclicity constraint, and maps not storable as properties. Each can be handled in application code, and the plan says where.
3. **Three things cannot be delivered by engineering.** Authorisation enforced by the store; verified sensor coverage or measured arrival times on any dataset in hand; and answer keys that are independent of the implementer. The first and third need an owner decision; the second needs different data.
4. **The V1 personal-baseline result rests on annotated activity episodes.** It does not transfer to sensor-derived episodes, which is what every other dataset and any deployment would have.
5. **Six protocol conflicts concern data already used or exposed.** The most consequential: the development-person list that the new holdout guard needs is not in this repository, so the guard can only pass here by refusing every scripted-CASAS file.

## Constraints kept

- No file listed in `RELEASE_MANIFEST.json` was edited. `public_verify/verify_public.py` still passes.
- Nothing in `docs/main/`, `docs/research/biomni/` or the audit record was changed.
- The Biomni CASAS script was not run.
- Only the Relate Python client was installed, in a scratch environment outside the repository. It sends no usage data. The `relate` CLI, which does by default, was not installed.
