# Phase 2 observability — readiness gate

Verification caveat: the full mutation run after the fixes is incomplete (49/57 in one run, plus 8/8 separately; see the test-results file), and the uncommitted spec was not read.

Date: 2026-12-09. Scope: `v2/observability-review` (baseline `a1cbaad` plus the fixes in this folder). Five separate judgements; they are not combined.

## 1. Phase 2 semantic correctness — **PASS after remediation, on synthetic data, with owner-review items**

| Requirement | State |
|---|---|
| Missing ≠ zero; heartbeat/reconnect ≠ validity; detection ≠ full coverage; one channel's failure isolated | Verified at baseline (tests and reproductions) |
| Records from a channel not placed in the space never support a fact about it | Fixed (OBS-R01) |
| Invalid, declared-missing, imputed or suspect records never yield a negative | Fixed (OBS-R02) |
| Partial spatial coverage never becomes verified (`union`, `all`) | Verified |
| Contradictions stay visible; no arrival-order resolution | Verified |
| Household signals never become resident facts; no diagnosis or safety clearance reachable | Verified |
| Independent verification needs authority, space and property | Fixed; fails closed until the contract has `property` (OBS-R05, I-05) |
| Corrections that move events or placements: old version gone from old window | Fixed (OBS-R06, foundation) |
| Relate/SQLite agreement for every scenario and every defect | Verified |

Owner-review items (not blocking synthetic work): the placement trust rule (I-17), the independent-verification roles (I-05), the coverage-in-advance rules, detection during declared outage, and context interval matching (OBS-R18, R19). The governing spec (`observability-engine-spec.md`) is uncommitted and was not read, so conformance to it is **not independently verified**.

## 2. Phase 3 (Temporal Memory) integration readiness — **CONDITIONAL: do not integrate baselines until items 1–3 land**

Phase 3 development may start against the current interfaces, on synthetic data, but must not treat stored assessments as a durable, reproducible history until:

1. **Durable requests and watches** (OBS-R13, I-01): otherwise memory is lost or frozen after any rebuild.
2. **Registry known-at** (OBS-R09, I-02): otherwise historical windows depend on today's registry.
3. **Pending-revision freshness** (OBS-R10, R11, I-04): otherwise memory may ingest an answer that a committed fact already invalidates.

Settle before the Phase 3 schema: version identity and historical persistence (I-09), change events from derived writes (I-07), and the historical-freshness split (I-08). Acceptance tests for 1–3 and I-08 are in `tests/v2/test_observability_review.py` (they fail by design today).

**Integration prerequisite:** Phase 3 work in `v2/observability-closure` and `v2/temporal-memory` conflicts with this branch in `privacy.py` and `view.py`. Resolve the conflicts as in audit §6: keep the generic erasure loop; keep OBS-R06's version-then-window order; route every `View` query through `_sel()`. Without OBS-R06, Phase 3 windows inherit superseded facts.

## 3. TRACE provenance readiness (Phase 4) — **NOT READY; interface decisions outstanding**

Ready: every counted observation is now in the lineage (OBS-R03); explanations no longer present stale or replaced versions as current (OBS-R04); versions are immutable and cite exact evidence version ids; the write layer refuses dependencies known after the cut-off.

Not ready:

- A knowledge horizon (journal position) on every version (OBS-R14, I-03, I-14). Without it a receipt "as of T" can denote two different evidence sets.
- Roles on lineage edges, and registry inputs in the lineage (I-06).
- Historical freshness split (I-08).

## 4. Remaining long-term architectural risks

Version-chain model vs historical persistence (I-09); derived-to-derived revision (I-07); household-only identities (I-10; the key format already accommodates other scopes); non-UTC time bases (I-16); watch-scan cost at memory scale (I-15, I-19, unmeasured); scientific evidence kept outside `Evidence` (I-13, currently satisfied by the schema). Details and classes: [downstream-interface-risk-register.md](downstream-interface-risk-register.md).

## 5. Real-data deployment blockers — **BLOCKED (unchanged from the foundation gate)**

No authentication or process isolation (AUD-28); erasure of real data pending governance review; holdout guard voluntary; no real-data adapters; Linux unverified. Phase 2 adds: placement and device-status records describe the inside of a home and are sensitive by themselves; durable watch requests will name subjects and must be covered by withdrawal and erasure (I-01 requirement 4). No clinical, safety or caregiving effectiveness claim is supported.
