# Phase 3 / Gate 1 — remediation report

Reviewed `b49062e`; branch `v2/gate1-review`. Findings: [temporal-memory-independent-audit.md](temporal-memory-independent-audit.md).

## 1. Changes

| File | Change | Finding |
|---|---|---|
| `src/unspoken/memory/logic.py` | A day with unusable entries is not eligible; per-key minimum of defined days; an empty interval set is `insufficient_history` (with `undefined_keys`); a day with every key undefined is `value_undefined` | G1-R01, R02 |
| `src/unspoken/memory/engine.py` | `day()` carries the Phase 2 counts `invalid`, `declared_missing` and `unusable` as `records_<kind>`; `approve()` refuses `approval_by_producer` (`system`) and `approval_target_pending` | G1-R01, R06, R08 |
| `src/unspoken/memory/revision.py` | Approval target read unscoped; a different household is refused (`approval_scope_mismatch`) instead of parking the change | G1-R07 |
| `src/unspoken/observability/logic.py` | Only `independently_verified` placements verify coverage or place a channel | G1-R03 (ruling) |
| `src/unspoken/store/ingest.py` | `registry_known_at_required` for a new channel without `available_at` after the release's first evidence | G1-R04 (ruling) |
| `src/unspoken/journal/journal.py` | `now()` is strictly increasing | G1-R05 |
| `tests/v2/test_gate1_review.py` (new) | 12 tests (Relate and SQLite where stores are involved) | all |
| `tests/v2/test_memory.py` | `test_m16`: semantic assertions before the detailed tuple | G1-R09 |
| `tests/v2/_support.py`, `_obs.py`, `_mem.py` | `registry_first()` for initial worlds; fixture placements `independently_verified` | rulings |
| `fixtures/synthetic/observability-day/day.jsonl`, `memory-days/days.jsonl` | Placements `independently_verified`; registry records first in `days.jsonl` | rulings |
| `tests/v2/mutation_check.py` | Area `G1` (targets `test_gate1_review`, `test_memory`); 10 mutants | — |

No V1 file, specification, answer key or benchmark material changed. Both demo outputs are byte-identical after the changes.

## 2. Behaviour changes for consumers

- A memory day with any invalid, declared-missing, imputed or suspect record is reported (`eligible=False`, `reasons` include `records_<kind>`) and classified `incomplete_sensing`. This lowers `support_days`.
- Baselines may now be `insufficient_history` with `undefined_keys` where they were previously `established` with no intervals.
- A new change-record day class: `value_undefined`.
- Coverage is `verified_available` only with an `independently_verified` placement. A `source_reported` placement makes the segment `unknown` with `verified_placement` missing, and its channel's detections are context only.
- Ingest outcome `rejected / registry_known_at_required`.
- Approval refusals: `approval_target_pending`, `approval_scope_mismatch`, `approval_by_producer` (in the worker log; no approved node is written).

## 3. Verification actually run (targeted, as budgeted)

| Run | Purpose | Result |
|---|---|---|
| Reproduction scripts `/tmp/unsp-audit/g1/repro1–3.py` | Confirm each defect on real stores; probe correction-move, retirement, erasure and rebuild | Defects G1-R01, R02, R06–R08 reproduced; probes correct |
| `unittest test_memory` | Memory semantics after the memory and fixture changes | 21 OK (78 s) |
| `unittest test_observability test_observability_review test_closure` | Shared fixtures changed by the placement and registry rulings | 106 OK (84 s) |
| `unittest test_journal test_store test_governance test_contracts` | The journal-time and ingest rules touch the foundation | First run 2 failures (check order: registry rule before the reference and duplicate checks); after correcting the order, the two failing classes OK. The other 84 of the 86 were OK in the first run |
| `unittest test_gate1_review` | New tests | 12 OK |
| The same new tests against baseline `src/` (`b49062e` worktree, with the new test helpers) | Prove they detect the defects | 9 FAIL; the 3 that pass are documented positive controls or pins |
| `mutation_check.py --targeted --only G1-R --jobs 2` | New logic | Baseline 33 OK; **10/10 caught, 0 missed, 0 invalid**, every catch a failed assertion (`failures=1`) |
| `mutation_check.py --targeted --only "MEM revised candidate"` | G1-R09 | **Caught with `failures=1`** (previously an error) |
| Both demos | Fixture changes | Output identical to the committed files |
| V1 Level-1, locked hashes, release screen (17 changed or new files) | Integrity | PASS 21; 236/236 unchanged; 0 findings |

**Not run, by instruction:** full suite; full mutation suite (93 mutants now defined); re-run of reported totals. The integrated tree needs the planned single full run.

## 4. Remaining limitations

- G1-R08: approver authority is not authenticated (production).
- G1-R03 residual: placement-verification provenance is not modelled.
- G1-R10: typed role edges for memory objects (TRACE decision).
- G1-R11: a conflicting detection counted by memory (needs a decision; not reproduced end to end).
- G1-R12: recomputation cost and the journal scan for channel offers (unmeasured).
- No decommissioning (`valid_to`) for registry entries.
- Conformance to the owner's local specifications is not claimed (not read).
- macOS only.
