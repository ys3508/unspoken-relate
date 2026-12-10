# Gate 1 interface readiness (Phase 2 + Phase 3)

Reviewed `b49062e`; review branch `v2/gate1-review`. Judgements are separate, not combined. Synthetic data only.

## 1. Recommendation

**Gate 1 can close after this branch's fixes are integrated and the planned single full regression and mutation run passes on the frozen tree.** I found no remaining Gate 1 blocker after remediation. Seven class-1 defects were found and fixed: G1-R01 to R07 (R08 in part).

**Pre-TRACE interface decisions** (class 2), to settle before Phase 4 code:

1. **Typed evidence roles on memory objects** (G1-R10). Observation assessments have `SUPPORTED_BY`, `CONTRADICTED_BY`, `COVERAGE_BASIS`, `CONTEXT_FOR` and `READ_REGISTRY` edges. Memory objects (`Feature`, `RoutineVersion`, `ChangeRecord`) carry roles only as properties. Decide the edge set (for example `SUMMARISES`, `BASELINE_FROM`, `COMPARED_AGAINST`, `EXCLUDED`, `APPROVED_FROM`) before receipts cite them. Otherwise every receipt format changes later.
2. **Receipt citation unit.** Cite `(version id, knowledge_seq)`; G1-R05 makes `knowledge_seq` faithful. Do not cite `known_by` times alone.
3. **Placement verification provenance** (G1-R03 residual). `independently_verified` on a placement is accepted as recorded. Decide who may record it and with what evidence (an installation check record, an operator, a time), mirroring the fail-closed context contract.
4. **Approver authority** (G1-R08). Approvals are recorded, not authenticated. Phase 5 care decisions will rest on activated baselines, so define the approver contract (scope, role authority, revocation) before activation drives any decision.
5. **Version identity for replay** (I-09). Actual history is one chain per question; a replay at an earlier cut-off writes nothing. This complies with the ruling. If Phase 7 what-if needs stored replays, they need a separate identity (question, cut-off, branch), never the actual chain.

## 2. Phase-by-phase readiness

| Consumer | Ready? | Conditions |
|---|---|---|
| Phase 3 completion | Yes, after integration | G1-R11 (a conflicting detection counted by memory) to be decided; parameters remain `mem/0.1-unvalidated` |
| Phase 4 TRACE | Conditional | Decisions 1–3 above. Lineage exists through `DEPENDS_ON` and the content id lists; historical values and current fitness are separate in `stored`, `explain` and `objects` |
| Phase 5 Care Decision and belief revision | Conditional | Decision 4. Pending, parked and stale states are withheld everywhere (R10–R12); new derived layers plug into `Reviser(extensions=…)` and are erased by the generic loop if they carry `scope_id` |
| Phase 6 Hypotheses / next best evidence | Interfaces adequate | Household-only memory; resident attribution needs new evidence types, and identities already include the scope |
| Phase 7 Scientific evidence / what-if | Deferred | Decision 5; scientific labels stay outside `Evidence` |

## 3. Extension architecture (Reviser handlers)

One durable change is completed once, in one transaction, for every derived layer (`owns / revise / request`). Pending propagation follows `Store.dependents` over `DEPENDS_ON`. This is sufficient for TRACE, Care Decision and Hypotheses handlers without structural rework, provided that each new derived label:

- carries `scope_id`, which gives it authorisation, pending propagation and generic erasure;
- names its inputs by version id in its content, and through `DEPENDS_ON`;
- records `cutoff`, `known_by` and `knowledge_seq`;
- refuses to act on inputs that are pending (as G1-R06 now does for approvals).

The risk is cost, not structure (G1-R12): every change recomputes the request's upper layers.

## 4. Real-data and deployment blockers

Unchanged and still blocked:
- no authentication or service boundary;
- erasure governance;
- voluntary holdout guard;
- Linux unverified;
- approver and placement-verification provenance (new, items 3–4 above).

No clinical or caregiving effectiveness claim is supported.
