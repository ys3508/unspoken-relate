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
