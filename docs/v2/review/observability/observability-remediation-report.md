# Phase 2 observability — remediation report

Baseline `a1cbaad`. Branch `v2/observability-review`. Findings: [observability-independent-audit.md](observability-independent-audit.md).

Rules followed: a targeted fix per reproduced defect; nothing that duplicates Claude Code's assigned areas (durable requests, pending-revision protection, historical freshness, temporal metadata, Phase 3); no specification, fixture answer, V1 file or manifest changed; and no existing test weakened or edited. All 52 Phase 2 tests and all 126 foundation tests pass unchanged.

## 1. Changes by file

| File | Change | Finding |
|---|---|---|
| `src/unspoken/observability/logic.py` | `channel_segment` records `placed` and segments list `placed_channels`; the reducer counts records only from placed channels; `not_detected` also needs no invalid, declared-missing or unusable record (`clean`); `verifies()` rule with `INDEPENDENT_ROLES` and a property binding; a considered-but-unqualified report is cited; `_cite_all` cites every classified observation | R01, R02, R03, R05 |
| `src/unspoken/observability/engine.py` | `evaluate` passes the request property to the proposition rule; `explain` reports `freshness`, `stale_status`, `stale_reason`, `superseded_by`, `original_status`, and never a stale status as current | R04, R05 |
| `src/unspoken/store/view.py` | `_as_of` and `placements` take the newest version known by `as_of` *before* applying the window | R06 |
| `src/unspoken/store/relate_store.py` | `setup` returns early on a schema or version mismatch, so `Store.open` names it | R07 |
| `src/unspoken/governance/privacy.py` | `_subject_nodes` covers every active label with `scope_id` or `channel_id` | R08 |
| `tests/v2/test_observability_review.py` (new) | 21 regression tests (fixed findings, both stores where applicable, one real-process kill) and 8 acceptance tests (`expectedFailure`) for Claude-owned areas | all |
| `tests/v2/_obs_child.py` (new) | Child process that dies inside the revision transaction | 6.4 |
| `tests/v2/mutation_check.py` | 8 new mutants (`OBS-R01` to `OBS-R08`); Claude's mutant "outage window filled as zero activity" re-targeted to the changed line, same meaning | — |
| `docs/v2/review/observability/` | The five deliverables | — |

## 2. Behaviour changes downstream code must know

- **Spatial attribution:** a record from a channel whose placement in the requested space is unknown or conflicting is never `supporting`. It is counted under `outside_scope_or_unplaced` and cited in `context_ids`. Capability is unchanged: an unplaced channel still makes a segment `unknown`, not `not_applicable`.
- **Negatives:** `not_detected` needs verified coverage *and* clean records. With an invalid record the result is `invalid`; with a declared-missing, imputed or suspect one it is `no_record`. Both are `unresolved`.
- **Lineage:** `context_ids`, and so the `DEPENDS_ON` edges, now include every observation counted. Assessments therefore have more dependencies, and a correction of any counted record reaches them by dependency, not only by the watch.
- **`independently_verified`:** unreachable until context facts carry a `property` field (I-05). Verified reports are cited as context.
- **`View` reads with a window:** a version that a newer known version replaced never appears, even if only the older one lies in the window.
- **`explain`:** new fields (`freshness`, `superseded_by`, `stale_status`, `stale_reason`, `original_status`). `status` is `None` for a stale version and `superseded` for a replaced one.
- **Erasure:** any future active label with `scope_id` or `channel_id` is erased by subject automatically.
- **Store open:** a schema-1 store is refused with `StoreError` naming the schema. The migration is: rebuild from the journal (verified: identical facts).

The demo's printed output is unchanged (verified after the fixes: byte-identical).

## 3. Rationale for choices that could be argued

- **Unverified placement still places a channel (R01).** I closed only the case where no placement names the space, which is the reproduced defect. Whether an *unverified* placement may support a detection is policy (I-17). I did not decide it.
- **R02 keeps capability `verified_available`.** The coverage record still says the channel could measure; it is the records that say the data is bad. Lowering capability would mix "could observe" with "did observe cleanly", which the specification keeps apart. The proposition and result carry the doubt.
- **R05 fails closed rather than inventing a convention.** Encoding the property into `value_text` or `predicate` would be an undocumented contract change. The rule is written and tested, so adding `property` to the context contract switches it on.
- **R06 reads candidates then versions.** Dropping the window from the query would also be correct, but it would lose the index on large stores. The second query is by `logical_id IN (...)`, which is indexed.
- **Acceptance tests as `expectedFailure`.** They reproduce each defect in an area Claude owns and state the requirement as an assertion. When the requirement is met, unittest reports an "unexpected success" and the suite fails until the decorator is removed. This stops the test being forgotten without blocking anyone now.

## 4. Remaining risks

| Risk | Status |
|---|---|
| OBS-R09 registry known-at, R14 knowledge horizon | Open (CC temporal metadata); Phase 3 blocker for baselines over registry changes; TRACE blocker for receipts |
| OBS-R10, R11 pending revision; R12 historical freshness; R13 durable requests | Open (CC); acceptance tests in place |
| R15–R17 interface decisions (version chains, edge roles, derived change events) | Open; decide before the Phase 3 schema |
| Placement trust rule (I-17), verification roles (I-05), detection during outage and cross-channel conflicts (R18), context interval (R19) | Owner |
| Spec conformance | The governing spec is uncommitted and was not read; semantic findings rest on Spec v0.2 and the implementation report |
| Platform | macOS arm64 only; Linux unverified |
| Real data and deployment | Blocked (foundation AUD-28 and erasure governance) |
