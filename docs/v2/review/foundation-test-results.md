# Foundation test results — before and after

All runs on 2026-12-09, in the working copy of `ys3508/unspoken-relate`. Baseline = `499a22e5c5b4aaf757a8e598eace857468ca1262`. After = branch `v2/foundation-review` with the changes described in [foundation-remediation-report.md](foundation-remediation-report.md). Exit codes are those of the commands shown.

## 1. Environment

| Item | Value |
|---|---|
| OS | macOS 15.7.7 (build 24G720), Darwin 24.6.0, arm64 |
| Python (V2 `.venv`) | 3.14.0 (python.org build), pip 25.2 |
| Other Pythons (created with `uv venv` in a scratch directory) | 3.11.18, 3.12.16, 3.13.18 |
| V2 dependencies | `relate-db==1.6.0` only (plus the editable `unspoken` package); SQLite 3.50.4 from the standard library |
| V1 verification environment | separate venv, Python 3.14.0, `pip install -r requirements-lock.txt` (numpy 2.5.5, scipy 1.18.1, scikit-learn 1.9.1, anthropic 2.16.0, …) |
| Locking | POSIX `fcntl.flock` |
| Git | 2.50.1 |
| Not available in this session | Linux, Windows — **not verified** |

The repository `.venv` holds only `relate-db` and `unspoken`; `public_verify/verify_public.py` run with it reports `FAIL` for 7 checks (`ModuleNotFoundError: No module named 'numpy'`). That is an environment mismatch, not a regression: with the V1 lock file installed it passes (below). The handoff did not say which environment produced its "PASS 21".

## 2. Baseline reproduction (before any change)

| Claim | Command | Exit | Result | Reproduced |
|---|---|---|---|---|
| 89/89 V2 tests | `.venv/bin/python -m unittest discover -s tests/v2` | 0 | `Ran 89 tests in 17.676s OK` | Yes |
| Same on other Pythons | `/tmp/…/py3.{11,12,13}/bin/python -m unittest discover -s tests/v2` | 0, 0, 0 | 89 OK each (23.4 s, 23.2 s, 19.4 s) | Yes (new evidence) |
| 12/12 mutations | `.venv/bin/python tests/v2/mutation_check.py .` | 0 | `12/12 mutations caught` | Yes (the script mutated the working tree while running — AUD-20) |
| V1 Level-1 PASS 21 | `<v1venv>/bin/python public_verify/verify_public.py` | 0 | `SUMMARY {"NOT_RUN_NEEDS_PUBLIC_DATA": 3, "NOT_RUN_WITHHELD": 1, "PASS": 21, "UNAVAILABLE_PRIVATE": 8}` — `RESULT: PUBLIC LEVEL-1 CHECKS PASSED` | Yes, with V1 deps |
| 236 locked files match | independent SHA-256 of every `RELEASE_MANIFEST.json` entry | — | 236 entries, 0 mismatched; `git diff 2cd3bc3 499a22e` over the 236 paths plus the manifest: empty | Yes (the verifier prints "235 files": AUD-26) |
| Release screen, zero findings | `public_verify/screen_release.py <copy> --allow public_verify/screen_allow.json` | 0 | All 94 files added between `2cd3bc3` (repository init) and `499a22e`: 0 findings, 0 unexplained | Yes for a superset; the "74 files" count matches no commit range I could find (53, 58, 71, 94 for the candidate ranges) |
| 17 fixture records synthetic | read `fixtures/synthetic/kitchen-morning/records.jsonl` | — | 17 records, namespace `synthetic`, origin `SYNTHETIC_LAB`, fixture pointers only | Yes |
| No V1 locked file modified | as above | — | none | Yes |
| No model training | code reading: no training, fitting or model files in `src/`, `tests/v2/` | — | none | Yes |

Baseline performance (`/tmp/unsp-audit/perf.py`, 2,000 synthetic observations, idle machine): ingest 18.53 s = **108 rec/s**; as-of read returning 1,006 rows 29.4 / 26.4 / 23.4 ms; journal load of 2,017 entries 144 ms. (The handoff's 173 rec/s and 37 ms used a different workload; not comparable.)

## 3. Defect reproductions at the baseline

Throwaway scripts outside the repository (`repro1–4.py`), real files reopened after each operation. Output excerpts:

```
[F1 select other household] ['synthetic:v1:observation:hm-0800@1']                      AUD-01
[F1 get other household] ['synthetic:v1:household:home-b', 'synthetic:v1:observation:hm-0800@1']
[F2 replaced grant exports] 17      export decisions logged: 0                          AUD-08
[F3 unscoped select after withdraw] 6   [F3 export after withdraw contains home-a] True AUD-02
[F4 rebuilt store knows withdrawal] False                                               AUD-06
[F5 withdrawn subject readable with earlier clock] 6                                    AUD-07
[F6 ids.parse trailing newline] synthetic:v1:household:home-a                           AUD-17
[F7 value_num 10**400] EXC OverflowError                                                AUD-11
[F7 row_end 2**70 offer] EXC DataError: integer parameter is out of range for a 64-bit Relate integer
[F7 next offer after] EXC StoreError: journal entry 19 offered after 17
[F8 day '2026-W01-1'] 2025-12-29                                                        AUD-22
E2 erase → journal still contains '"home-a"': True                                       AUD-04
E3 torn side file still holds canary: True                                              AUD-04
E4 catch_up on stale control → 1; control still has home-a rows: 6                      AUD-05
E5 rebuilt store has erased obs: 6; journal still has home-a: True                      AUD-03
E6 home-b late obs in store: 0, in journal: True                                        AUD-10
E7 read log holds erased ids after erasure: True                                        AUD-19
J1 outcome: accepted seq 11 applied 17 in store: False                                  AUD-09
T2 naive dt on _utc prop: relate 0, sqlite 1; ISO string: relate 0, sqlite 4            AUD-13
T3 as-of 13:00 before: 5 records; after an earlier-known correction: 6                  AUD-12
T4 coverage available before end: accepted                                              AUD-15
R1 raw write → hash changed by raw query: True                                          AUD-14
H1 file symlink: allowed; dir symlink: allowed; RawData/ZZ901.txt.gz: allowed
H3 archive: allowed; H4 dataset_id 'CASAS-Scripted': allowed; H5 hard link: allowed     AUD-18
surrogate value_text → EXC UnicodeEncodeError, journal grew: 0                          AUD-21
directory store erasure → OSError [Errno 66] Directory not empty (after redaction)      AUD-24
```

Engine behaviour reproduced: re-running `ALTER CURRENT GRAPH TYPE SET` dropped constraints 240 → 72 and the reopen refused (`168 constraints missing`); a dropped constraint was refused on reopen; cross-thread use refused by Relate; a deleted canary stayed in the `.rl` file after delete + checkpoint + reopen (5 occurrences) and was gone after compaction once its queue row was also removed.

## 4. New regression tests against the baseline

`tests/v2/test_foundation_review.py` copied (with `_support.py` and `_child.py`) into a worktree of `499a22e` and run against its `src/`:

```
PYTHONPATH=src python -m unittest discover -s tests/v2 -p test_foundation_review.py
Ran 36 tests — FAILED (failures=22, errors=17)       # subtests counted separately
```

31 of 36 tests failed or errored; the 5 that passed are documented in their docstrings as pinning already-correct behaviour or positive requirements. Errors are partly new API (e.g. the `journal` argument of `withdraw_consent`); each behaviour was also reproduced by the scripts in §3 independently of the API. The 37th test (`DirectoryStoresAreNotErased`) was written after this run; its baseline reproduction is the last line of §3.

## 5. After remediation

| Check | Command | Exit | Result |
|---|---|---|---|
| V2 suite, Python 3.11.18 | `py3.11/bin/python -m unittest discover -s tests/v2` | 0 | `Ran 126 tests in 34.688s OK` |
| V2 suite, Python 3.12.16 | same | 0 | `Ran 126 tests in 43.370s OK` |
| V2 suite, Python 3.13.18 | same | 0 | `Ran 126 tests in 44.858s OK` |
| V2 suite, Python 3.14.0 | `.venv/bin/python -m unittest discover -s tests/v2` | 0 | `Ran 126 tests in 43.246s OK` |
| Mutation check | `.venv/bin/python -u tests/v2/mutation_check.py . --jobs 4` | 0 | `BASELINE OK`, then **35/35 mutations caught** (12 original — one adapted to the new seal check — and 23 new) |
| V1 Level-1 | `<v1venv>/bin/python public_verify/verify_public.py` | 0 | `PASS: 21`, `RESULT: PUBLIC LEVEL-1 CHECKS PASSED; LEVEL 2/3 CHECKS LISTED ABOVE WERE NOT EXECUTED` |
| Locked files | independent SHA-256 + `git diff 499a22e` over the 236 paths and `RELEASE_MANIFEST.json` | — | 236/236 match; no locked path changed; manifest SHA-256 `073f9b55…0a706` unchanged |
| Release screen | see §7 | 0 | 0 findings, 0 unexplained |

Test count: 89 baseline tests (one assertion re-expressed, AUD-02; one test simplified, AUD-27) + 37 new = 126.

Mutation notes: the original mutation "grant seal not checked" now targets `self._sealed(grant)` (the code it mutated was replaced). One candidate mutant — replaying an unfinished erasure with an empty skip set — was **equivalent** (the replayed records are deleted and the file compacted in the same recovery) and was replaced by "interrupted erasure not finished on restart", which is caught. Two candidate mutants (AUD-03 above, AUD-10) were initially missed; AUD-10 exposed a test that hit a different guard first, and the test was reordered and `apply_withdrawal` given its own sequence check.

## 6. Fault injection

Real child processes (`tests/v2/_child.py`) that call `os._exit(9)` at a chosen point; the parent reopens the files.

| Case | Before (baseline) | After |
|---|---|---|
| Kill after k fixture records (existing) | recovers | recovers |
| Journal entry k written, store never saw it (existing) | applied once on restart | applied once on restart |
| Erasure, die after intent / after store transaction / after marker / after redaction / after compaction — restart with the store | n/a (no intent); store-only pending flag | 5/5 finish: no pending state, `applied_seq == len(journal)`, chain verifies, one marker, no canary/`home-a`/`km-0700` bytes in any file, hash equals an uninterrupted erasure, SQLite rebuild matches, ingest continues |
| Same five points, store file deleted before restart (rebuild from journal) | erased subject resurrected (E5) | 5/5 as above |
| Withdrawal, die after the journal entry | n/a (not journalled) | finished on restart; gateway and store both know it |
| In-process: `journal.redact` raising mid-erasure (existing) | finished on next start | finished on next start |
| In-process: lost store write of entry 18, then erasure | another subject's record silently skipped (E6) | refused; nothing written; replay applies the record |

## 7. Release screening and sensitive-information review

`/tmp/unsp-audit/screen.sh` copies the listed files (from git or the working tree) into a scratch directory preserving paths and runs `public_verify/screen_release.py <dir> --allow public_verify/screen_allow.json`.

- Baseline: the 94 files added since repository initialisation, at `499a22e`: 0 findings.
- Final: every file added or modified since `2cd3bc3` plus every file this branch adds (102 files), from the final working tree: exit 0, **0 findings, 0 unexplained**.

Manual review of every new and modified file: synthetic identifiers only (`synthetic:` namespace, `home-a`, `home-b`, `ZZ90x` invented session names, `CANARY-7f3c-erasure-probe`); no absolute user paths, e-mail addresses, keys, tokens, participant or household identifiers of any real dataset; no scripted-CASAS, holdout or private-archive content; no answer keys. The untracked local Biomni/UIB files and three further untracked paths that appeared during the session (`docs/UIB/`, `docs/v2_update/`, `docs/v2/observability-engine-spec.md`) were not read and are not committed.

## 8. Performance after remediation

Same script and machine: ingest 14.40 s = **139 rec/s**; as-of read (1,006 rows) 28.1 / 25.7 / 27.0 ms; journal load 129 ms. No regression (run-to-run spread exceeds the differences). Profile of 500 records: Relate `execute` ≈ 71% of ingest time, `validate_batch` (run twice per record: `check`, then `apply`) ≈ 16%. No optimisation was made.
