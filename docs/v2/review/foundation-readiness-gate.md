# Foundation readiness gate

Date: 2026-12-09. Scope: `v2/foundation-review` after remediation. Evidence: [foundation-test-results.md](foundation-test-results.md), [foundation-independent-audit.md](foundation-independent-audit.md). Five separate judgements; they are deliberately not combined into one score.

## 1. Foundation engineering correctness — **PASS, with listed limitations**

Within its stated scope (steps 0–1: contracts, governance gates, journal, write layer, two stores, as-of view, revision-queue infrastructure) on synthetic data:

| Requirement | State |
|---|---|
| Every reproduced P0/P1 defect in the synthetic environment fixed with a regression test | Yes: AUD-01 to AUD-14, AUD-16, AUD-18 |
| Suite green on Python 3.11, 3.12, 3.13, 3.14 (macOS arm64) | Yes, 126 tests |
| Mutation check: every mutant caught, run off the working tree | Yes, 35/35 |
| Crash injection with real processes at each erasure step, with and without the store file | Yes, 10/10 |
| Relate/SQLite parity on content, view results, read log, queue; comparator cannot silently go stale | Yes |
| V1 untouched (236/236 locked hashes; Level-1 PASS 21) | Yes |

Limitations that do not block this gate but must be known: power-loss durability untested (AUD-29); a backend refusal after a durable journal entry stops ingest until repaired by hand (AUD-30); directory-mode stores cannot be erased (AUD-24); Linux not verified (AUD-35).

## 2. Phase 2 synthetic intelligence development — **GO, with conditions**

Phase 2 (observability, memory, TRACE, decisions, revision, reasoning) may start on synthetic fixtures. Conditions, each cheap and each tied to a finding:

1. Reasoning code reads only through `View` (or `Store` with explicit scopes); never `store._b`, never `raw_query` (AUD-28, AUD-32).
2. Every derived node carries a cut-off in its evidence's time family (now enforced, AUD-16) and, before it is shown to a scoped reader, a subject scope (AUD-01 residual).
3. The first read API for derived records must refuse or label stale records (AUD-31); the revision engine must recompute derived nodes after a rebuild (they are not journalled).
4. Answer keys are written independently of the implementation and committed first (TR-21); the label partition stays offline-scorer only; `raw_query` is not used in scoring runs (AUD-32).
5. The care lifecycle is implemented only after the owner answers `care-lifecycle-transition-review.md` §5, or with every open question encoded as an explicit, failing-closed policy parameter.
6. Owner review of the coverage-in-advance rule (AUD-15).

## 3. Real research-data ingestion (`RESEARCH_REPLAY` with real datasets) — **BLOCKED**

| Blocker | Why |
|---|---|
| No authentication; in-process enforcement only; files readable by anyone with file access (AUD-28) | Real records need OS-level and service-level isolation, file permissions, encryption at rest |
| Erasure of non-synthetic data is `pending_governance_review` | Physical deletion, backups, snapshots, branch purge and lawful minimal metadata not reviewed |
| Holdout guard is voluntary and path-based (AUD-18 residual) | Cannot see hard links or copies; real scripted-CASAS access also needs the development allowlist, which is not in the repository and must not be |
| Consent model is in memory and unauthenticated (AUD-33) | No real consent records exist |
| No real-data adapters exist | Step 10 of the plan; each needs its own audit gate |
| Linux/production platform unverified (AUD-35) | |

What is permitted now in `RESEARCH_REPLAY`: fabricated records in a made-up namespace, as the tests do.

## 4. Actual household deployment (`PROSPECTIVE_PILOT`, `LIVE_CARE`) — **BLOCKED**

Both modes are defined and refused by code. Beyond everything in §3: no consent process, no safety protocol, no reviewed escalation policy (care lifecycle §5), no notification sender (sandbox only), no observability engine, no operational monitoring, no incident process, no ethics or governance approval. None of these is in scope for this phase.

## 5. Clinical or caregiving effectiveness claims — **NOT SUPPORTED**

Nothing in this repository supports any claim that Unspoken detects, predicts, prevents or improves any health or care outcome. The V1 headline result remains "no conclusive evidence of benefit beyond simple task-and-time baselines". The foundation stores evidence; it makes no assessment. Association evidence, measurement evidence and decision evidence (research reconciliation) are separate layers and none of the decision layer exists. No GDPR, HIPAA or other compliance claim is made, and no production security certification is implied.
