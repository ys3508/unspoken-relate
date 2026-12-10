# Gate 2 independent review — Phase 4 TRACE, Phase 5 Care, cross-layer

Date: 2026-12-09. Reviewer: Devin, independent of the implementation. Review branch: `v2/gate2-review`, in a separate worktree. Synthetic data only. The hidden UIB material was not accessed.

## A. Executive recommendation

**CONDITIONAL PASS.** One blocking P0 defect (G2-C15, permanent loss of a required care event) and one P2 defect (G2-T09) were found and fixed on this branch. Each fix has a regression test that fails before and passes after, and a targeted mutant that is caught.

Gate 2 can close when:
1. this branch's two fixes are integrated;
2. Claude Code's planned single full V2 regression passes on the frozen integration commit (in-memory Relate plus the pinned file-store tests);
3. the owner decides the items in §J (none blocks synthetic development).

The urgent-case safety (C03), atomic cross-layer revision (C11), late placement verification (C08) and synthetic authority (C06/C17) scenarios that I tested all **held** on the reviewed code. No further P0 or P1 product defect was established in the areas I reviewed. Several areas were reviewed at source level only, or only partly. They are listed in §N and must not be read as passed.

## B. Review scope

| Item | Value |
|---|---|
| Frozen target | `7c6bbd3c481938ecf0b892d9b19426bf3c1228a8` (`origin/v2/care-decision`) |
| Ancestry, verified | `b21503d` (Gate 1) → `1153aaf`, `bc0da56`, `5cb115c`, `a386bbd`, `bf10002`, `4e610d9` (Phase 4) → `eb296ac` (Phase 5 code) → `7c6bbd3` (report only: `git diff --stat eb296ac 7c6bbd3` touches only `docs/v2/care/phase5-implementation-report.md`) |
| Delta reviewed | `git diff b21503d 7c6bbd3 -- src schemas tests`: 36 files, +4,037/−39 |
| Shared infrastructure changed | `observability/revision.py` (`after()` pass, `no_handler`), `observability/requests.py`, `store/ingest.py` (care event, grant and verification rules), `store/mapping.py`, `store/schema.py` (graph schema 3), `memory/engine.py` (approval through grants), `contracts/records.py`/`enums.py` |
| Specifications read | Spec v0.2, Ontology v0.1, the implementation plan, `care-lifecycle-transition-review.md` (L1–L11, I1–I5, Q1–Q9), the Gate 1 documents, the Phase 4 and Phase 5 reports, and the owner's local `docs/v2_update/observability-engine-spec.md` and `scientific-evidence-integration-spec.md` (confirmed accessible; read as references, not modified or committed) |
| Not read | The `UIB-hidden-evaluation-protocol.md` (excluded by instruction) |
| Backend | Native in-memory Relate through the harness (`in_memory=True` / `UNSPOKEN_TEST_STORE=memory`). No SQLite infrastructure was added |

## C. Finding register

| ID | Sev | Category | Finding | Status |
|---|---|---|---|---|
| G2-C15 | **P0** | Confirmed product defect | The revision worker **completed** a care request, care event, placement verification or memory/approval request as `no_handler` when no extension took it. A worker restored with the handler then had nothing to process, so the event was permanently lost | **Fixed** |
| G2-T09 | P2 | Confirmed product defect | The public `ReadAPI` never passed the care engine to receipts (only the test world set `mem.care`), so every care receipt read `fitness: unknown`. It failed closed and never showed false "current" | **Fixed** |
| G2-C15b | P2 | Architectural limitation | A parked change has no operator requeue path; `Store.open` requeues only `in_flight`. It stays observable and keeps dependants withheld, but needs manual action | Owner decision (§J) |
| G2-C12 | P2 | Specification ambiguity | Reopening (L7) compares the decision's `known_by` (recorded time) with the case's. L7 says "known-at time". A previously available fact replayed into the journal after closure therefore counts as new | Owner decision |
| G2-C08 | — | Test gap (closed) | Late placement verification versus a historical decision | Pinned: holds |
| G2-C03 | — | Test gap (closed) | Urgent case after the triggering signal is withdrawn, then ordinary motion | Pinned: holds |
| G2-C11 | — | Verification weakness (closed) | Failure inside the final `after()` handler | Pinned: nothing published; decision withheld |
| G2-C14 | P3 | Verification weakness | 11 Care mutant results came from an unrecorded, uncommitted tree; no source hash or snapshot exists | Closed: 13/13 caught on committed code (§K) |

## D. Phase 4 — TRACE

- **T08 carry-forward: verified.** `git diff a386bbd bf10002 -- src` changes only `trace/lineage.py`, replacing the constant `NOT_FOLLOWED` with a comment. `git grep NOT_FOLLOWED a386bbd` shows the definition only, no use. It was dead code, so the 8 results from `a386bbd` carry forward.
- **T09:** fixed (G2-T09). Care receipt standing now equals the care engine's freshness through the public construction path.
- **T01–T07:** reviewed at source level only. Lineage follows exact version ids and DEPENDS_ON stays the revision backbone; role edges sit beside it (`_followed()` traces contributing roles only, never context, registry or excluded). I built **no** new adversarial run for T01, T04, T05 or T06. See §N.

## E. Phase 5 — Care

- **C02, separation (source):** `lifecycle.py` keeps care and notification lifecycles apart; `apply_notification_event` never touches a case, and notification acknowledgement is never a care acknowledgement.
- **C03, urgent safety (executed):** the decision stopped recommending URGENT_VERIFY after the signal was withdrawn, but the urgent case stayed `OPEN` (`decision_no_longer_recommends`), and stayed open after ordinary motion. Policy cancellation of URGENT_VERIFY is always refused.
- **C16, scope fallback (executed, pure rule):** a missing space list gives case scope `["household"]`. Resolution needs `verification_scope ⊇ case_scope`, so a room verification does not resolve a household case and a household verification does not resolve a room case (both `UNRESOLVED`). The fallback does not weaken resolution.
- **C06/C17, authority (executed, pure rule):** these are refused: the system itself, an unknown actor, a foreign household, an operation not granted, a grant not yet effective, a revoked grant, and a grant known only after the report (no backdating). A revocation known after the report leaves the earlier act authorised as it was known then. Grant lookup is household-scoped, so a foreign grant yields `no_grant_for_actor` through the engine and discloses nothing of the other household.
- **C08, late placement verification (executed):** the historical decision id as of 17:19:30 is unchanged after a verification recorded on D18.
- **C11, atomicity (executed):** with the final handler failing, no new assessment, summary, baseline, change record, decision or case is published; the change is parked; the decision reads `pending_revision`.
- **C15:** fixed (blocking).
- **C04/C05 (owner policies):** the existing code keeps URGENT `UNRESOLVED` as closed, with no automatic escalation, and refuses every policy cancellation of URGENT_VERIFY. The proposed administrative cancellation is **not** implemented and was not introduced (§J).

## F. Cross-layer (Gate 1 guarantees)

| Guarantee | Changed code | Check |
|---|---|---|
| Durable processing of every journalled request | `revision._request` (`no_handler`) | **Broken, now fixed** (G2-C15): a memory or approval request in a world without the memory handler was also completed silently |
| Pending-read protection | `after()` pass | C11 test: holds |
| Phase 3 memory, approvals | `memory/engine.py` approval via grants | `test_memory` 21 OK unchanged in the targeted run |
| Closure semantics | `revision.py` | `test_closure` OK in the targeted run |
| Erasure, schema 3 rebuild, ingest contracts (X01–X03) | schema, ingest, mapping | Not independently re-executed; relies on the final full regression (§L) |

## G. Adversarial scenarios (actual results)

| Scenario | Result |
|---|---|
| Care request and events in a world without the care handler; handler restored | **Before:** completed `no_handler`; restored worker processed 0 changes; 0 decisions. **After:** parked as failed (observable, dependants withheld); after a requeue the restored worker writes the decision |
| Care receipt through `ReadAPI(..., care=care)` with a plain memory engine | **Before:** `unknown`. **After:** `current`, equal to the care read |
| Signal withdrawn by correction, then kitchen motion | Urgent case `OPEN` throughout |
| Placement verification recorded after the decision | Historical decision unchanged |
| Care handler fails midway through a pass | Nothing published; `pending_revision` |
| Room vs household verification scopes | `UNRESOLVED` both ways; same scope `RESOLVED` |
| Authority counterexamples (7, plus backdating and late revocation) | All refused or kept exactly as specified |

## H. Verification ledger

All on macOS arm64, Python 3.14, relate-db 1.6.0. "fixed" means `7c6bbd3` plus this branch's fixes.

| Command | Commit | Backend | Scope | Result | Wall | Workers |
|---|---|---|---|---|---|---|
| repro `c15.py` | 7c6bbd3 | memory | C15 | defect reproduced | 5 s | 1 |
| repro `t09.py` | 7c6bbd3 | memory | T09 | defect reproduced | ~10 s | 1 |
| repro `c03.py`, `c11.py` | 7c6bbd3 | memory | C03, C08, C11 | hold | 6 s, ~8 s | 1 |
| `unittest test_gate2_review` | fixed | memory | 7 new tests | 7 OK | 27 s | 1 |
| same, against 7c6bbd3 `src/` | 7c6bbd3 | memory | 7 new tests | C15 and T09 FAIL; 5 pins OK | ~30 s | 1 |
| `unittest test_care test_trace test_closure test_memory` | fixed | memory | modules touching the changed files | **91 OK** | 6 min 21 s | 1 |
| `mutation_check.py --targeted --only G2-` | fixed | targeted | 2 new mutants | **2/2 caught by assertion**, 0 invalid | 36 s | 1 |
| `mutation_check.py --targeted --only "CARE "` | fixed (care code = eb296ac) | targeted, file store | 13 Care mutants (C14) | **13/13 caught**, 0 invalid, 0 error-only | ~22 min | 1 |

## I. Fixes

| File | Change |
|---|---|
| `src/unspoken/observability/revision.py` | `_request`: a `ConsentGrant` completes (`grant_recorded`). Any other non-observation request, event or verification that no extension takes raises, so it fails and stays open; it is never completed |
| `src/unspoken/trace/receipt.py`, `trace/api.py` | `fitness()`/`receipt()` take `care=`; `ReadAPI.receipt` passes `self.care`; `mem.care` kept as a fallback |
| `tests/v2/test_gate2_review.py` (new) | 7 tests: 2 regressions, 5 pins |
| `tests/v2/mutation_check.py` | Area `G2`; 2 mutants |

## J. Unresolved owner decisions (not defects)

1. **Requeue of parked changes** (G2-C15b): an explicit, logged operator action, or automatic requeue on open when the handler set changes.
2. **L7 temporal dimension** (G2-C12): reopen on new recorded evidence (current behaviour) or only on evidence whose `available_at` is after closure.
3. **UNRESOLVED urgent follow-up** (C04) and **administrative cancellation** (C05): both are proposals and are not implemented. The architecture can host them as new care events with their own operation and grant, without changing existing contracts.
4. **Placement-verification taxonomy** (C08): methods and verifier roles are synthetic.
5. **Lifecycle Q1–Q9**: still open.

## K. Verification carry-forward

| Result | Classification | Basis |
|---|---|---|
| Gate 1 (95 mutants) | Carried forward, except the request-processing path | That path changed (`no_handler`), and G2-C15 was a real regression of it; covered now by the G2-C15 mutant |
| TRACE 8 on `a386bbd` | **Verified carry-forward** | The only product change after it was a dead constant (T08) |
| TRACE 2 on `bf10002` | Verified (same code as `4e610d9`) | — |
| Care 11 on the uncommitted tree | **Unverified from records**: no hash or snapshot exists. Rerun targeted on committed code | **Now verified:** 13/13 caught by failed assertions on committed code (care modules identical to `eb296ac`), 0 missed, 0 invalid, 0 error-only; baseline 31 tests OK; about 20 min, 1 worker, file store |
| Care 2 on `eb296ac` | Carried forward | Care modules unchanged by this branch |

## L. Gate 2 closure checklist

- [ ] Integrate `v2/gate2-review` (2 fixes, 7 tests, 2 mutants).
- [ ] Claude Code: one final full V2 regression (memory plus pinned file tests), `test_store` on file, both demos, regenerated examples, schema validation, release screen, V1 PASS 21, 236 hashes. This also covers X01–X03 and erasure of the new labels, which this review did not re-execute.
- [ ] Owner decisions in §J.

## M. Frontend integration impact (Codex)

There are no breaking contract changes. `ReadAPI.receipt` now returns real fitness (`current`, `pending_revision`, `stale`, `superseded`) for `DecisionVersion`, `CareCase` and `Notification`, where it previously always returned `unknown`. The UI should expect these values. All of this is Python-level; no HTTP service exists.

## N. Remaining limitations and untested behaviour

**Untested in this review** (source-reviewed at most):
- T01 exact-version lineage counterexample;
- T04 cross-household receipt and lineage disclosure;
- T05 erasure-aware receipts after redaction;
- T06 shared-ancestry semantics;
- C07 approval revocation effects;
- C09 decision provenance completeness;
- C10 revision fan-out per change type;
- C12 reopening with replayed evidence (ambiguity only);
- C13 refused-command audit after restart;
- §10 erasure of the new persistent labels;
- X01–X03 schema and contract changes;
- §11 schema validation of the read contract;
- the representative file-backed interruption test.

These need either the final regression or a follow-up review. **Known limitations:** synthetic authority is not authentication; the policy and the placement taxonomy are synthetic; the physical receipt time is not recorded; parked changes have no requeue path; macOS only.
