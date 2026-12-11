# Phase 7 verification ledger, with provenance

Logs and source snapshots are in `verification-logs/`, with local paths replaced by `<worktree>`,
`<tmp>` and similar placeholders.
- A snapshot file (`snap_*.sha`) lists the SHA-256 of every file under `src/`, `tests/`,
  `schemas/` and `fixtures/` at the moment a run started.
- Its own SHA-256 is given below. This identifies a tree that was not a commit.

## 1. How the mutation runner works (relevant to provenance)

- `tests/v2/mutation_check.py` copies the **working tree** at the start of each mutant, so a run
  measures the tree as it was then, committed or not. The header of each log names the HEAD commit
  and says `+ UNCOMMITTED CHANGES` or `(clean)`.
- `--targeted` runs the mapped test modules first. A mutant counts as **caught** only on an assertion
  failure. An error-only result falls through to the full suite, with a 900 s limit per run.
- Outcome classes are kept apart, and only `CAUGHT` counts as caught:
  - `CAUGHT`: assertion failure;
  - `MISSED`: all tests pass;
  - `ERROR_ONLY`: only errors, even in the full suite;
  - `INVALID`: the run could not conclude (here, every case was a full-suite timeout).

## 2. Mutation campaigns, in order

| # | Campaign | Code / snapshot | Result as recorded | What happened next |
|---|---|---|---|---|
| M1 | 7G, 14 mutants | `2a86aac` + uncommitted 7G work (no snapshot file; before snapshots were taken) | 12 caught, **2 missed** (`HYP non-executable candidate may be requested`, `P7G recomputed version counted as new evidence`) | Tests strengthened (pending-candidate assertion; no-horizon reopening case). The 2 were rerun: caught. Committed in `dccf0b8`. Superseded by M6 |
| M2 | 7D–F, 12 mutants | `6314ae0` + uncommitted 7D–F work | **Stopped by me at 4/12** (4 caught); 2 were then running the full suite as error-only | Tests strengthened while M2 ran. Because the runner copies the tree per mutant, M2's later mutants may have seen different tests. M2 is not counted; all 12 were rerun in M3 |
| M3 | 7B, 7D, 7E, 7F, 29 mutants | `3fb9541` + uncommitted; snapshot `snap_mut7all.sha` = `d9f5909a…`; no source or test edits during the run | 23 caught, **1 missed** (`P7E episodes look forwards`), **4 invalid** (full-suite timeouts: `P7B scientific context counted as contributing`, `P7B adoption does not trigger revision`, `P7B TRACE omits the scientific section`, `P7E episodes read every household`), **1 error-only** (`P7EF unknown dimension compared`) | Each mechanism was investigated directly on a scratch copy (§3), then closed with direct semantic assertions |
| M4 | the 6 unresolved M3 mutants + 2 new What-if mutants | `3fb9541` + uncommitted; snapshot `snap_rerun.sha` = `17286b3b…` | 7 caught, 1 error-only (new: `P7DF capability simulation may add observations`) | The test read `reason` before `status`; the refusal status is now asserted first |
| M5 | the 2 `P7DF` mutants | snapshot `snap_rerun2.sha` = `aa7af18c…` | 2/2 caught | — |
| M6 | 7G, 14 mutants, on the final 7G-relevant source | `184008a` (**clean**) | **14/14 caught** | Replaces M1, because 7B and the WHAT_IF mode changed 7G-relevant files after M1 |

### Carry-forward from M3 to the committed code

Between M3's snapshot and `184008a`, the non-test changes were:
- the `SYNTHETIC_FIXTURE` value added to a vocabulary tuple (`science/model.py`);
- a docstring (`care/lifecycle.py`);
- new mutant definitions.

Test changes were additions of assertions and tests only. No M3 mutant's target text changed (the
runner refuses a mutant whose target is absent). An added assertion can only catch more. The 23
M3 catches are therefore carried forward to `184008a`, and the 6 others were resolved in M4 and M5.
Phase 7 mutants are therefore **not** a single-snapshot result. They accumulate M3+M4+M5 on three
snapshots, and the table above records exactly which. Earlier Gate 1 and Gate 2 campaigns were not
rerun. Phase 7 changed none of their target files in a way that removes their target text. The
regression below covers their tests.

## 3. Inconclusive mutants: mechanism found directly

Each mutant was applied to a scratch copy and run against `test_science_engine` (or the relevant
module) alone, with both the campaign's test version and the strengthened one.

| Mutant | Original mechanism (M3 test version) | Closing assertion |
|---|---|---|
| contributing | `jsonschema.ValidationError` (schema const) raised before any assertion, so error-only, then the full suite took 900 s | `assertIs(h5["science_context"]["contributes"], False)`, placed before the schema check, which is kept |
| adoption does not trigger revision | `KeyError: 'science_context'` | the adoption must create a new H5 version, which must carry the context |
| TRACE omits the section | `KeyError: 'scientific_context'` | `assertIn("scientific_context", receipt)` |
| episodes read every household | the store refused the unscoped read (`AccessDenied`), so error-only | the call must not raise. With a grant that can read both households, the result holds only home-a's records |
| episodes look forwards (missed) | the knowledge-horizon filter masked the period check in the fixture | a test where the later change is inside the horizon but its period is later |
| unknown dimension compared | `TypeError` comparing `None` | `dominates()` on an unknown dimension must return `(False, [])` without raising |

## 4. Clean regression and other checks on the frozen source

Recorded in §9 of `gate3-review-boundary.md`. The full regression (533 tests OK) ran on the clean
commit `feae61d`. During the run, `test_science_registry.py` was edited to replace an absolute
path constant. Discovery had already loaded every module, so that edit could not affect the run.
The module was rerun after the commit (§5).

## 5. After the path-fix commit

`test_science_registry` on the path-fix commit: OK, with 1 skipped. `OwnerSources` is skipped
because this worktree does not hold the owner's local sources. With `UNSPOKEN_OWNER_DOCS` pointing
at the checkout that holds them, it ran: 1 test OK (150 matrix cells, 30 claims, none approved).

## 6. Later campaigns (remaining reconciliation)

| # | Campaign | Code | Result | Notes |
|---|---|---|---|---|
| M7 | P7R, 10 new mutants (R28–R33 first pass) | `e5fdabf` (**clean**) | **10/10 caught** (`mut7r.log`) | Baseline 39 tests OK. One planned mutant was equivalent (retraction already clears `eligible_uses`, so removing the clearing changes nothing). It was replaced before the run by `retracted claim still informs the requirement`, and never ran |
| M8 | impact-selected rerun: 54 earlier mutants whose scope changed, plus the 12 new P7S mutants | `0298f28` (**clean**) | **65 caught, 0 missed, 1 invalid, 0 error-only** (`mut8.log`) | The invalid one was `P7S care read ignores a superseded basis` (full-suite timeout), resolved below. Baseline 242 tests OK |
| M9 | impact-selected rerun after the R28 inventory commit: all 66 M8 mutants plus 8 new P7I mutants | `6d4a86f` (**clean**) | see §10 | Every M8 mutant's scope includes `hypothesis/engine.py` or `hypothesis/nbe.py`, both changed by the inventory commit |

### The M8 invalid mutant

I applied it to a scratch copy of `0298f28`, then ran `test_reopen_time` alone. The test read
`c["basis_superseded"]` before asserting anything, so the mutant produced `KeyError`, which is an
error and not a catch. The runner then fell through to the full suite, which timed out. The test
now asserts `assertIn("basis_superseded", c, ...)` first (`6d4a86f`). The mutant is rerun in M9.
It is **not** counted as caught in M8.

## 7. Impact-based carry-forward (R31)

`impact.py` computes each mutant's execution scope: its target file, its mapped test modules, and
everything those modules import transitively (`src/unspoken` and the tests' own helpers). It then
compares that scope between the mutant's campaign snapshot and the final commit. If any file in
the scope changed, the result is not carried forward and the mutant is rerun.

- **vs `0298f28`** (`impact-0298f28.json`): 55 earlier mutants (M3 23 + M4 6 + M5 2 + M6 14 + M7 10).
  One was carried forward: `G2-D2 known evidence reopens a closed case` (from M6). No file in its
  scope changed. The other 54 were rerun in M8.
- **vs `6d4a86f`** (`impact-6d4a86f.json`): all 66 M8 mutants are affected and rerun in M9.
  `G2-D2` is still carried forward with an empty changed-in-scope list.
- **45 vs 44.** The Phase 7 set before the remaining reconciliation is 45 mutants: 31 from M3/M4
  (29 + 2 new What-if) and 14 from M6. A first trial of the impact selection matched 44. Its
  name pattern missed `P7EF a gap without a stated need is guessed`. The pattern was corrected
  before any selection was used. No result depends on the 44-mutant trial.

## 8. Mutation inventory

| Set | Count |
|---|---|
| Historical mutants in the runner before Phase 7 remaining reconciliation (Foundation to Phase 7 M6) | 201 |
| P7R (R28–R33 first pass) | 10 |
| P7S (suitability, adoption origin, review basis, current fitness, rejection semantics) | 12 |
| P7I (R28 candidate inventory) | 8 at `6d4a86f`; 7 at `f4aafbd` (one retired) |
| P7J (R28 investigation lifecycle, `f4aafbd`) | 17 |
| **Runner total** | **231 at `6d4a86f`; 247 at `f4aafbd`** |

- **Equivalent:** 1, the original retraction mutant. It was replaced before any run and is not
  in the runner.
- **Re-anchored:** 1. `HYP same reporter counted as a new source`: the line it targets gained the
  reanalysis condition in `6d4a86f`. The mutant still removes the reporter check and nothing else.
- **Re-anchored at `f4aafbd`:** 4 P7I mutants. Their code moved or was rewritten; each still
  injects the same fault:
  - `a deferred research kind can be recommended`;
  - `an inadequate baseline accepted`, `one channel counts as cross-sensor` and
    `same-season history not required`, which now target `investigation.py`.
- **Retired:** 1 at `f4aafbd`, `P7I assessed telemetry treated as new evidence`. It forced the
  exclusion of existing device-status records off. R28 removed that exclusion on purpose: an
  analysis of records already held stays available and is never a new source. That property is
  now covered by `P7J finding counted as a new source` and by the inventory test
  `existing_telemetry_is_analysable_and_is_not_new_evidence`. Its M9 result (caught) stays in
  `mut9.log` as history.
- **Counting rule:** timeouts, error-only results and invalid runs are never counted as catches.

## 9. Event: a stray file in `tests/v2` during M8

While M8 ran, a copy of the impact script was written into the worktree as
`tests/v2/impact_check.py.pending`. It existed from about 23:29:31 to 23:33:32 local time, and
was then removed. The runner copies `tests/v2` once, when each mutant starts.

- **Exact snapshot integrity.**
  - Two mutants started inside the window (23:29:33): a `science/reasoning.py` mutant and a
    `science/governance.py` mutant.
  - Their temporary copies were inspected while they ran. Both held 42 entries in `tests/v2`,
    the same as the worktree without the file, so neither copy contained it.
  - The other two job slots had started before the window (23:27:41 and 23:27:47) and were still
    running.
  - No other mutant started in the window, so no mutant snapshot included the file.
- **Semantic impact.** None: the file is not a `.py` module, nothing imports it, and unittest
  discovery (used only by full-suite runs) loads `test_*.py` files only.
- **Decision.** No rerun is justified by this event. (The M9 rerun is caused by the inventory
  commit, §7, not by this event.)

## 10. M9 results

M9 ran on clean `6d4a86f`: 74 mutants (the 66 M8 mutants plus the 8 P7I mutants), jobs 4, timeout 900 s.

- Result: **74 caught, 0 missed, 0 invalid, 0 error-only** (log `verification-logs/mut9.log`).
- `P7S care read ignores a superseded basis`: CAUGHT by a real assertion failure in the targeted
  run (`test_a_correction_that_withdraws_supp...`), after the `assertIn` fix in `6d4a86f`.
- The M8 outcomes for this mutant stand unchanged in §6 and are not overwritten by M9:
  - the M8 targeted run produced only an error (KeyError), not a catch;
  - the M8 fallback full suite timed out after 900 s;
  - reproduction on scratch gave the same KeyError.

  M8 counts it as invalid; M9 is a separate campaign on a different commit.
- M9 covers the source at `6d4a86f`. The R28 lifecycle work after it changes `engine.py`,
  `nbe.py`, `requests.py` and adds `investigation.py`, so M9 does not carry forward to the final
  commit. The affected mutants are rerun in the post-lifecycle campaign (§12).

## 11. Clean regression on `0298f28`

- Result (`regression-0298f28-summary.log`): 550 tests in 3018 s. 1 skipped (`OwnerSources`, no
  owner sources in this checkout).
- 1 failure, `test_repository.NoTrackedStores.test_the_working_area_is_ignored`. This is
  environmental: the regression ran in a `git archive` export, which is not a git repository, so
  `git check-ignore` printed nothing.
- In the git worktree, on an identical `src/`, `tests/` and `.gitignore`, `test_repository`
  passes (3 tests OK).
- The release-candidate regression runs inside a git worktree.

## 12. R28 lifecycle commit `f4aafbd`: impact and M10

- **Impact vs `f4aafbd`** (`impact-f4aafbd.json`):
  - The Phase 7 set has 74 mutants with earlier results: M9's 74, less the retired one, plus
    `G2-D2` from M6.
  - Carried forward: 1, `G2-D2 known evidence reopens a closed case`. No file in its scope
    changed since `184008a`.
  - Must rerun: 73. Every scope includes a changed file (`engine.py`, `nbe.py`, `requests.py`,
    the schema or contracts modules, or the test helpers).
- **M10:** the 73, plus the 17 new P7J mutants, makes 90. Clean `f4aafbd`, jobs 4, timeout
  900 s, targeted (`mut10.log`).
- **M10 result: 82 caught, 0 missed, 8 invalid, 0 error-only.** None of the 8 counts as a catch.
  In each, the targeted run did not end in a failed assertion. The fallback full suite then timed
  out: it takes about 40 minutes, longer than the 900 s per-run limit.
- **Reproduction on a clean scratch copy of `f4aafbd`.** Targeted modules, mutant applied:
  - 7 P7J mutants (execution ignores unmet prerequisites, any actor may execute, supplied
    evidence fulfils an investigation, a non-investigation can be executed, finding not listed on
    tested hypotheses, an executed investigation is offered again, configuration not recorded on
    candidates): **error-only**. The tests read result fields by subscript (`r["reason"]`,
    `["analytical_findings"]`, `["finding_id"]`, `["config"]`) or unpacked single results, so the
    changed behaviour raised KeyError or TypeError before the assertion. Because
    `RefusalsAndUnmetPrerequisites` shares one world, a mutant that let an earlier refusal succeed
    also made a later request fail with KeyError.
  - `P7I a missing fulfilment contract is ignored`: **passed** (not caught). After R28, every
    built-in kind with prerequisites has a fulfilment contract, so with the shipped catalogue the
    guard is unreachable. Its effect shows only for a deployment-added kind.
  - The unmutated copy passes the same modules (45 tests).
- **Fix (tests only; no assertion was weakened).**
  - Result fields are read with `.get()` or a nested `at()`, and single results with an asserted
    `one()`, so a changed outcome fails the assertion that states the expected value.
  - `all(indep.values())` now also requires the independence map to be non-empty; it was
    vacuously true when empty.
  - New engine-path test `test_nbe_inventory.DeploymentAddedKinds`: a deployment-added kind with
    prerequisites and no fulfilment contract lists both `prerequisites_not_evaluated` and
    `no_fulfilment_contract`.
  - Rechecked on scratch: all 8 are caught by a failed assertion, and so are the three new
    read-surface mutants (§13).
- **Runner timeout.** A 900 s limit cannot let the full-suite fallback finish. M11 uses 3600 s so
  that an uncaught targeted mutant is judged by the full suite, not reported invalid.
- The M10 results stand as recorded. The 8 invalid are rerun in M11 on the next commit; they are
  not reclassified.

## 13. Read surface and test hardening `8c4365a`: impact and M11

- `8c4365a` adds `ReadAPI.investigation_findings` and its contract, regenerates the
  engine-generated TRACE examples (53), and hardens the lifecycle and inventory tests (§12).
- **Mutants:** three new P7J mutants for the read (values served while revision is pending, the
  historical horizon ignored, a revised change's finding presented as fit). Runner total: 250.
- **Impact vs `8c4365a`** (`impact-8c4365a.json`): 83 mutants with earlier catches (M10's 82,
  plus `G2-D2`).
  - Carried forward: 3. `G2-D2 known evidence reopens a closed case`,
    `HYP a hypothesis accepted as acquired evidence for a request` and
    `HYP non-executable candidate may be requested`: no file in their scopes changed since their
    campaign.
  - Must rerun: 80.
- **M11:** the 80, plus M10's 8 invalid, plus the 3 new mutants, makes 91. Clean `8c4365a`,
  jobs 4, timeout 3600 s, targeted (`mut11.log`).
- **M11 result: 91/91 caught; missed 0, invalid 0, error-only 0.** Every catch is a failed
  assertion in the targeted modules; no fallback to the full suite was needed.
  - The 8 that M10 recorded as invalid are now caught. M10's record is not reclassified: those
    8 remain invalid for M10. The change is in the tests at `8c4365a` (§12), not in the earlier
    result.
  - The 3 read mutants are caught by `CompleteLifecycle.test_the_lifecycle`.
- **Mutant coverage of the final implementation (`8c4365a`):** 91 caught in M11 plus the 3
  carried forward, so all 94 mutants that bear on the R28 lifecycle and its scopes are caught
  on, or carried forward to, `8c4365a`.
- **M8 outcomes are preserved unchanged** (§10): the superseded-basis mutant's targeted
  error-only `KeyError`, its full-suite fallback timeout after 900 s, and the scratch
  reproduction `KeyError`. M8 still counts it invalid. Its M9 catch on `6d4a86f` is a separate
  record.


## 14. Final regression on `8c4365a`

- **Full V2 suite:** run in a detached git worktree of `8c4365a` with
  `UNSPOKEN_TEST_STORE=memory python -m unittest discover -s tests/v2` on Python 3.14.0. Result:
  **596 tests, OK (skipped 1)**, in 1827 s (`regression-8c4365a-summary.log`).
  - The skip is `test_science_registry`'s owner-source check: owner sources are local only and
    absent from a clean worktree, by design.
  - `test_repository.NoTrackedStores.test_the_working_area_is_ignored` passes here. The failure
    recorded for `0298f28` (§11) came from running outside a git worktree, which is an
    environmental cause.
  - Store backends: `test_store` and the `@S.file_store` classes exercise Relate on disk
    (authoritative) and sqlite (engineering control) inside this run.
- **V1 locked files:** 236/236 `RELEASE_MANIFEST.json` SHA-256 values match at `8c4365a`.
  - The manifest itself is unchanged since `2cd3bc3`. That commit made the documented
    README → `UNSPOKEN_RESEARCH_README.md` rename on initialization; no Phase 7 commit touches it.
  - `verify_public.py` Level-1 (PASS 21) was **not run** for this record: no V1 research
    environment (numpy/sklearn) is installed on this machine, and installing one requires
    downloading packages. The hash check above is the manifest part of that script.
- **Mutation:** see §13. 91/91 caught in M11, plus 3 carried forward.
