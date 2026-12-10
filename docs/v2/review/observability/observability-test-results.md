# Phase 2 observability — test results, before and after

All runs on 2026-12-09. Baseline `a1cbaad346fd2ced547eb52324585f53b0d0333e`. After = `v2/observability-review`. Commands ran in a separate git worktree of each commit. The owner's main working copy holds uncommitted changes (apparently Claude Code's) and was not used.

## 1. Environment

| Item | Value |
|---|---|
| OS | macOS 15.7.7, Darwin 24.6.0, arm64 |
| Pythons | 3.14.0 and 3.11.18 (scratch venvs with only `relate-db==1.6.0`; no editable install, so tests import the worktree's own `src/`) |
| V1 verification | separate venv from `requirements-lock.txt` (Python 3.14.0) |
| Load | Another agent's test runs shared the machine throughout (load average 4–7), so durations are not comparable with the implementation report's and say nothing about performance |
| Not available | Linux, Windows |

## 2. Baseline reproduction

| Claim | Command | Exit | Result |
|---|---|---|---|
| 178/178 tests | `py3.14 -m unittest discover -s tests/v2` | 0 | `Ran 178 tests in 411.490s OK` |
| same, Python 3.11 | `py3.11 -m unittest discover -s tests/v2` | 0 | `Ran 178 tests in 239.014s OK` |
| 52 Phase 2 tests | `py3.14 -m unittest discover -s tests/v2 -p test_observability.py` | 0 | `Ran 52 tests OK` |
| 49/49 mutants (14 observability) | `py3.14 tests/v2/mutation_check.py . --jobs 4` in a clean worktree of `a1cbaad` | 0 | `BASELINE OK`, then **49/49 mutations caught** (35 foundation + 14 observability) |
| Demo | `PYTHONPATH=src py3.14 -m unspoken.observability.demo` | 0 | Output byte-identical to `docs/v2/observability-demo-output.txt` |
| Release screen, 25 changed files | `screen_release.py` on a copy of the 25 files added or modified in `6e27f7c..a1cbaad` | 0 | 25 files, 0 findings |
| V1 Level-1 | `<v1venv> public_verify/verify_public.py` | 0 | `PASS: 21`, `PUBLIC LEVEL-1 CHECKS PASSED` |
| 236 locked hashes | independent SHA-256, plus `git diff 6e27f7c a1cbaad` over the locked paths | — | 236/236 match; no locked path changed |
| Relate/SQLite parity | existing tests, plus every reproduction below on both stores | — | Holds, including for each defect: every defect reproduced identically on both stores |

Note on the first mutation attempt: `mutation_check.py` copies the working tree for *each* mutant at the moment the mutant runs. My first baseline run used the review worktree while I was editing it, so its later mutants would have tested partly fixed code. I stopped it after 10 mutants (all caught) and reran the baseline in a pristine worktree of `a1cbaad`. Lesson for whoever runs the check: keep the tree frozen for the whole run.

## 3. Defect reproductions at the baseline

Throwaway scripts (`/tmp/unsp-audit/obs/repro1–5.py`, `migrate.py`) against real stores. Excerpts:

```
[O1 space=kitchen] ('detected', 'verified_available', 'supported') ['…observation:m-0810@1']    OBS-R01
[O1 space=garage]  ('detected', 'unknown', 'supported') ['…observation:m-0810@1']
[O2 invalid]   ('not_detected', 'verified_available', 'contradicted') reasons []                OBS-R02
[O2 no_record] ('not_detected', 'verified_available', 'contradicted') reasons []
[O2 imputed]   ('not_detected', 'verified_available', 'contradicted') reasons []
[O11 counts] {'explicit_negatives': 1, 'outside_scope_or_unplaced': 1}                         OBS-R03
[O11 negative cited] False  hall obs cited: False   deps include negative: False
[O9 stored stale?] True  explain status: supported                                             OBS-R04
[O5 source_role=resident|system|caregiver] independently_verified                              OBS-R05
[O5 presence report verifies door_open] independently_verified
[relate] window 08-09 as of 12:00: ['…k-mv@1'] | window 10-11: ['…k-mv@2']                     OBS-R06
[sqlite] window 08-09 as of 12:00: ['…k-mv@1'] | window 10-11: ['…k-mv@2']
old schema-1 store: RuntimeError store schema is incomplete: 97 constraints missing             OBS-R07
[O4 all] stored v1: not_detected/verified/contradicted; re-evaluated at same cutoff after a
         channel registered: no_record/partial/unresolved                                      OBS-R09
[O4 property] not_applicable → unknown after registry grows
[O16 relate]  pending changes: 1  stored(): current not_detected contradicted                  OBS-R10
[O16 sqlite]  pending changes: 1  stored(): current not_detected contradicted
[O17 discovery failed] queue failed: 1  stored: current not_detected                           OBS-R11
[O15 as-of 09:30 after revision] 1 stale (None, None, None)                                    OBS-R12
[O18 rebuilt store] assessments: 0  last revision: affected [] written []                      OBS-R13
[O8 versions] [(1,'09:30','contradicted'), (2,'12:00','contradicted'), (3,'12:00','supported')] OBS-R14
[O8 as_of 10:00] stored v1 contradicted  vs recomputed now: supported
```

Verified correct at the baseline:
- **Placement correction:** moving a channel from the kitchen to the hall revised both rooms (kitchen v2 `unresolved`, hall v2 `supported`).
- **Erasure:** removed rooms, placements, statuses, assessments and their queue rows, with 0 residue of `home-a`, `kitchen` or the canary in any file. Assessments of the other household were kept.
- **Migration by rebuild:** a schema-1 store and journal were built with the foundation code (`6e27f7c`), then rebuilt from the same journal under schema 2: facts identical apart from the schema id, 35/35 entries applied.

## 4. New regression tests against the baseline

`tests/v2/test_observability_review.py` and `_obs_child.py` were copied into a clean worktree of `a1cbaad` and run against its `src/`:

```
Ran 29 tests — FAILED (failures=19, errors=3, expected failures=8)
```

Five tests passed on the baseline at first. Two of them did not yet exercise their defect:
- the schema test did not yet drop schema-2 constraints;
- the erasure test did not yet register a later label.

I strengthened both, and they now fail on the baseline (re-run: `FAILED (failures=1, errors=1)`). The remaining three are documented as pinning correct behaviour or a positive control: the real-process revision kill test, and `test_a_clean_negative_still_contradicts` on both stores. The 8 acceptance tests fail on the baseline, as intended.

## 5. After remediation

| Check | Command | Exit | Result |
|---|---|---|---|
| Suite, Python 3.14.0 | `py3.14 -m unittest discover -s tests/v2` | 0 | `Ran 207 tests in 483.729s OK (expected failures=8)` |
| Suite, Python 3.11.18 | `py3.11 -m unittest discover -s tests/v2` | 0 | `Ran 207 tests in 629.250s OK (expected failures=8)` |
| New mutants only | `mutation_check.py . --jobs 3 --only OBS-R` | 0 | `BASELINE OK (expected failures=8)`, **8/8 caught** |
| All mutants | `mutation_check.py . --jobs 3` | — (stopped) | **Incomplete.** `BASELINE OK (expected failures=8)`; the first **49 of 57** ran, all caught (35 foundation + 14 observability, Claude's re-targeted mutant included). I stopped the run at the owner's request before the last 8. Those 8 (OBS-R01…R08) were run separately on the same unchanged code (`--only OBS-R`, 8/8 caught), so every mutant has been caught once, but **not in one run**. A single full run is deferred to the integrated Phase 2+3 tree |
| Demo | as above | 0 | Byte-identical to the committed output |
| V1 Level-1 | as above | 0 | `PASS: 21` |
| Locked files | SHA-256 + `git diff a1cbaad` over the locked paths | — | 236/236; none changed |
| Release screen | every file added or modified since `6e27f7c`, plus this branch's new files | 0 | 33 files including this one: 0 findings, 0 unexplained |

Test counts: 178 baseline (none edited) + 29 new = 207. Of the new ones, 21 are regression tests (one is a real-process kill test, and several run on both stores) and 8 are acceptance tests marked `expectedFailure`.

Mutation finding (acceptance-test weakness): in the full run two mutants, "stale marking on supersede removed" and "OBS stale assessment served as current", made the `HistoricalFreshness` acceptance test pass unexpectedly. Both mutants were still caught by other tests. But it means that test can be satisfied by code that simply serves stale values as current. Requirement for whoever implements historical freshness: also assert that the as-of answer carries a separate current-fitness field reporting stale or superseded. That field's name is for that work to choose, so I did not add it.

Leftover: the stopped run left temporary `unspoken-mutant-*` copies under the system temp directory. Claude's runs use the same prefix, so I did not delete any.

Mutation notes: 57 mutants = 35 foundation + 14 observability (Claude) + 8 new. Claude's "outage window filled as zero activity" was re-targeted to the line OBS-R02 changed; its meaning is unchanged.

## 6. Fault injection

| Case | Result |
|---|---|
| Child process dies inside the revision transaction (`Store.apply` with `done_change`), parent reopens | `recovered_changes == 1`; history still `[v1]` (nothing half-written); one worker run gives exactly `[v1 superseded, v2 supported]`; a second run does nothing (`RevisionSurvivesAKill`) |
| Existing: crash after claim (clean close), duplicate delivery, failure → stale → parked | Pass (Claude's tests) |
| Pending window across that restart | The assessment reads as `current` until the worker runs: the OBS-R10 window, persisted across a restart |
