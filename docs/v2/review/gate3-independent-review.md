# Gate 3 independent review: Phase 6–7 release candidate

Date: 2026-12-11. Reviewer: Devin (independent of the implementation). Protocol: `docs/v2/review/gate3-review-protocol.md` (`9340c5e`). Review branch: `v2/gate3-review`, in a separate worktree. The reviewed source was not modified. No hidden UIB material was accessed.

## 1. Verdict

**CONDITIONAL PASS.** I found no P0 or P1 product defect in what I examined. Provenance, artifact reproducibility, the R28 investigation lifecycle tests, the What-if family tests, the science registry tests and the findings knowledge-time contract hold. But this is **not a PASS**: several protocol areas were checked only through developer-authored tests or at source level, and the conditions in §8 are open. The two that matter most are the scientific effect on NBE candidate eligibility (owner-mandatory, not yet confirmed) and the unpublished judge pre-release.

## 2. Verified review target (independent)

| Commit | Tree | Verified fact |
|---|---|---|
| `8c4365a` (private code head; M11 and full regression ran here) | `ba30657` | **Identical full tree** to `40ce206`. Not on any remote branch |
| `40ce206` (RC equivalent) | `ba30657` | Developer verification on `8c4365a` applies to this tree exactly |
| `28a5abf` (private docs) | `62f6225` | Identical full tree to `933cfae` |
| `933cfae` (artifact generation, intended pre-release target) | `62f6225` | — |
| **`eb6d95d` (RC tip, review target)** | `4b63364` | `src/`, `tests/`, `schemas/` and `fixtures/` are identical to `8c4365a` and `933cfae`. `933cfae..eb6d95d` adds only 7 files under `docs/v2/phase7/rc/` (871 lines) |

## 3. Release and provenance

| Check | Result |
|---|---|
| Local paths or account strings in published history (`git grep` over every tree from `b21503d` to the RC tip) | None |
| Commit identity | One owner identity (normal) |
| Binaries in the tree | None (no tar, gz, zip, rl, db) |
| **Judge artifact reproduction (independent)** | `make_phase7_judge.py` at `eb6d95d` (3 min 21 s): content hashes `household 1bbe19e1…` and `registry 83e9fcd2…` **match** `judge-manifest-rc.json`; 9 queries executed |
| Replacement archive `unspoken-phase7-judge-933cfae.tar.gz` (SHA-256 `c9ca4571…dcb4a`, as reported) | **Not verified**: the file is local to the owner's worktree and the pre-release is not published. Archive checksum, tar ownership and extracted contents remain open (§8) |
| Old `5e80927` archive | Not published; must not be |
| V1 | 236/236 hashes as reported; **PASS 21 was not rerun by the developer** (no V1 environment). I did not rerun it on this target either. Open |

## 4. Developer evidence vs independent evidence

- **Reported:** M11 91/91; 596 run, 595 passed, 1 skipped (owner-source); frozen evaluation 11/12; CC07 follow-up.
  - **What I verified:** the tree identity, which makes these results apply to the review source.
  - **Not verified:** I did not re-run M11 or the full suite (out of budget, and the reported results are attributable by tree identity). The owner-source skip is **not** a pass.
- **I executed, on `eb6d95d`, in-memory Relate, 1 worker:**
  - `test_investigation_rules`, `test_whatif_families`, `test_science_registry`: 56 run, OK, **1 skipped** (owner-source), 5 min 20 s;
  - `test_investigation_lifecycle`: 9 OK, 1 min 37 s. This needed `jsonschema==4.26.0`, the `dev` extra in `pyproject.toml`.
  - These are developer-authored tests; running them is reproduction, not independent design.

## 5. Areas A–I

| Area | Status | Evidence |
|---|---|---|
| A Registry and governance | Partly verified | Registry tests pass (owner-source check skipped). Synthetic-fixture approval refusal not independently re-tested |
| B Scientific intelligence | **Open condition** | Science shaping requirements, explanations and boundaries is in the tests. **Science changing NBE candidate eligibility and discrimination (owner-mandatory) is not confirmed**; Claude Code states it will check and write it into the contract |
| C Temporal and care | Partly verified | Findings knowledge time verified at source (§6). Gate 1 G1-R05 is carried forward |
| D What-if (11) | Partly verified | `test_whatif_families` pass. Source: substitution refuses with `substitution_target_not_found` or `substitution_cannot_change_identity` (`whatif/branch.py:132,137`). Independent D1–D6 probes **not executed** |
| E Phase 6 completion | Not re-executed | Relies on developer tests |
| F Self-audit and planning | Not re-executed | — |
| G Historical and research | Partly verified | R28 lifecycle tests pass; capabilities present in the ledger |
| H Verification and release integrity | Verified (provenance, tree identity, artifact content); open (archive, PASS 21) | §2–3 |
| I Reproducibility | Verified (content hashes, queries run) | §3. Synthetic evaluation, not clinical validation; improvement must not be attributed solely to Relate |

## 6. R28: findings historical read (§5 of the assignment)

- `HypothesisEngine.investigation_findings` (`hypothesis/engine.py:827`) filters historical reads by `cutoff <= as_of`.
- A finding's `cutoff` is the execute event's `available_at`, and its `known_by` is the event's `recorded_at` (`engine.py` `_execute`, about line 711). The investigation reads its data at that horizon.
- So a finding cannot appear in a historical read before the execution that produced it became known. **No future-knowledge leak under the contract.**
- **P3 contract note:** the investigated window (for example multi-week trends) is earlier than the finding's cutoff. The read contract should state that `as_of` refers to the finding's availability, not the investigated period.

## 7. Findings register

| ID | Sev | Category | Finding |
|---|---|---|---|
| G3-01 | P1 (if unresolved) | Specification discrepancy / owner-mandatory scope | Scientific effect on NBE candidate eligibility and discrimination is not demonstrated |
| G3-02 | P2 | Publication blocker | Judge pre-release not published; replacement archive not independently verifiable |
| G3-03 | P2 | Verification gap | V1 PASS 21 not rerun on the RC |
| G3-04 | P3 | Documentation | `gate3-review-boundary.md` §6 item 4 still says R28–R33 are undefined (superseded by `acceptance-r28-r33.md`) |
| G3-05 | P3 | Contract clarity | Historical `as_of` semantics for findings (§6) |
| G3-06 | P3 | Environment | The investigation tests need the `dev` extra (`jsonschema`); document it in the test instructions |

No confirmed P0 or P1 implementation defect.

## 8. Conditions for PASS

1. **G3-01:** demonstrate, with an engine-path test, that admitted science changes NBE candidate eligibility or discrimination, plus an unrelated-update control. Otherwise the owner must formally rule on it.
2. **G3-02:** publish the pre-release on `933cfae` / `eb6d95d`. Then I verify the archive checksum, tar ownership (uid/gid 0), extracted contents, and that its stores match the reproduced content hashes.
3. **G3-03:** run PASS 21 in the V1 environment on the RC.
4. **Independent adversarial probes not yet executed:** protocol A1–A5, D1–D6, E1–E4, F1–F2, G1–G2. These are to run on the same target (or its correction successor) before the final verdict.
5. Fix G3-04 on the correction branch.

Scientific limitations: the registry content is synthetic fixtures plus owner-local sources (the owner-source check was skipped here). The thresholds (21, 14 and 14 days, two channels) are provisional synthetic settings, not clinical standards. Synthetic authority is not authentication.
