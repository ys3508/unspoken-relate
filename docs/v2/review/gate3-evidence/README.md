# Gate 3 evidence for the independent reviewer

The frozen review target is `eb6d95d7fb1913a385fb0a62c3755ba384339c6e`, and it is not modified.
Everything here sits on `v2/gate3-corrections`, which branches from it. Read
[../gate3-implementation-locator.md](../gate3-implementation-locator.md) first. All evidence here
was produced on synthetic data only.

| File | What it is | How it was produced |
|---|---|---|
| `science-nbe-tests-eb6d95d.log` | Verbose run of the science suitability, adoption and lifecycle tests (9 tests, OK) | See command A |
| `g3_science_nbe_demo.py`, `g3-science-nbe-demo-eb6d95d.json` | Built-in NBE candidates before and after an admitted release (engine output) | See command B |
| `g3_science_restoration_check.py`, `g3-science-restoration-eb6d95d.json` | Adoption switched between the fixture release, a governed correction and a governed retraction (locator §1.6) | See command B, with this script |
| `retraction-defect-on-eb6d95d.log` | `test_science_engine.RetractionSemantics` run against the `eb6d95d` source: the retraction defect (G3-09) reproduced | The branch's tests with the frozen `src` |
| `g3-08-defect-on-eb6d95d.log` | `test_gate3_privacy` run against the `eb6d95d` source: a foreign input counted apart from a nonexistent one; a foreign id refused differently from a missing id; cross-household edge accepted | The same way |
| `g3-08-devin-probe-before-after.log` | Devin's probe `gate3-probes/g308_foreign_vs_missing.py` (`33fe782`), run on `eb6d95d` (nonexistent classified separately: True) and on this branch (False) | Its `sys.path` line pointed at each tree's `tests/v2` |
| `g3_targeted_mutants.py`, `g3-targeted-mutants.log` | Eight targeted mutants of the G3-08 and G3-09 fixes, each on a full tree copy: 8/8 caught | `python g3_targeted_mutants.py <work-dir>` |
| `regression-1-initial-failed.log` | First full V2 run of the correction, before its two fixes: 612 run, 2 failures, 1 error, 1 skipped (paths replaced by `<checkout>`) | `unittest discover` in `tests/v2`, in-memory Relate |
| `regression-3-final-fae6a2b.log` | Confirming full V2 run on the clean commit `fae6a2b`: 612 run, 611 passed, 1 skipped, OK | The same |
| `regression-3b-skipped-test-run-separately.log` | The one skipped test (owner sources), run on its own against the owner's local docs: OK; not counted in run 3 | `UNSPOKEN_OWNER_DOCS=<owner>/docs`, `-m unittest -v test_science_registry.OwnerSources` |
| `g3-targeted-mutants-final-fae6a2b.log` | G3M01–G3M08 rerun on the clean `fae6a2b` tree: 8/8 caught | `python g3_targeted_mutants.py <work-dir>`, with `SRC` set to the checkout |
| `judge-corrected-fae6a2b.md`, `judge-corrected-fae6a2b-SHA256SUMS` | Corrected-engine judge artifact, published as pre-release `judge-corrected.1` and verified after upload (`phase7-rc.1` unchanged): provenance, checks, checksums | `make_phase7_judge.py` at `fae6a2b`, deterministic packing, `verify_judge_archive.py` |
| `g3_cross_household_scan.py` | Scans two-household worlds for relationships between households (0 found, at `eb6d95d` and on this branch) | Run from `tests/v2`, like command B |
| `v1-pass21-eb6d95d.log` | Complete output of the V1 Level-1 public check on `eb6d95d`: PASS 21, exit 0 | See command C |
| `verify_judge_archive.py` | Independent verifier for the judge archive | See command D |

## Commands

**Environment for A and B:**
- Python 3.14.0, relate-db 1.6.0, jsonschema 4.26.0;
- install with `pip install -e '.[dev]'` from a checkout of `eb6d95d`;
- run from `tests/v2` with `PYTHONPATH=../../src UNSPOKEN_TEST_STORE=memory`.

Copy the two scripts into `tests/v2` of the `eb6d95d` checkout, or run them from there with the
checkout's `tests/v2` as the working directory. They import its test helpers.

```
# A
python -m unittest -v test_science_engine.ScientificSuitability \
  test_science_engine.Adoption.test_an_unrelated_scientific_update_changes_no_reasoning \
  test_science_engine.Adoption.test_a_relevant_scientific_correction_revises_the_measurement_requirement_it_informed \
  test_science_engine.Adoption.test_reviewed_templates_expand_candidates_and_inform_nbe_without_changing_selection \
  test_science_engine.Adoption.test_without_an_adoption_nothing_changes \
  test_investigation_lifecycle.ScientificQualification
python -m unittest -v test_nbe_inventory.ScienceAndAbstention

# B (memory only; writes nothing to disk)
python <path>/g3_science_nbe_demo.py > demo.json
python <path>/g3_science_restoration_check.py > restoration.json

# C: separate environment, V1 dependencies, from the root of the eb6d95d checkout
python3.14 -m venv <venv> && <venv>/bin/python -m pip install -r requirements-lock.txt
<venv>/bin/python public_verify/verify_public.py

# D: once the archive and SHA256SUMS are published with the phase7-rc.1 pre-release
python -I verify_judge_archive.py unspoken-phase7-judge-933cfae.tar.gz SHA256SUMS <empty-dir>
```

**Expected results:**
- **A:** `OK`. The first command runs 9 tests and the second runs 3.
- **B:** identical to the committed JSON files.
- **C:** ends with `RESULT: PUBLIC LEVEL-1 CHECKS PASSED; LEVEL 2/3 CHECKS LISTED ABOVE WERE NOT
  EXECUTED`, with summary `PASS 21, NOT_RUN_NEEDS_PUBLIC_DATA 3, NOT_RUN_WITHHELD 1,
  UNAVAILABLE_PRIVATE 8`.
- **D:**
  - archive hash `c9ca4571…dcb4a` MATCH;
  - 43 entries, all with neutral ownership (uid/gid 0, root/root);
  - 43 extracted files with no checksum difference;
  - 9 of 9 recorded queries identical when re-executed read-only.

**Pinning.** `requirements-lock.txt` pins package **versions** (`==`), not package hashes: it has no
`--hash` entries. The file itself is locked by its SHA-256 in `RELEASE_MANIFEST.json`.

**Run environment for C** (recorded 2026-12-11):
- macOS 15 (Darwin 24.6.0), arm64, CPython 3.14.0;
- a new virtual environment, used for nothing else;
- no private archive, no data download, no network after install;
- no V1 file modified.

**Historical PASS 21 runs** were recorded earlier and are preserved unchanged: `README.md` (baseline
and foundation review, 2026-12-09) and `docs/v2/review/gate2-closure.md` (at `871107f`). The run
above is the only one made on `eb6d95d`.

**Tag.** `phase7-rc.1` (an annotated tag) peels to `933cfae1d6e07c118c0f8493992f7170b4975a2a`, the
judge archive's generation commit. That commit is an ancestor of the published RC tip `eb6d95d`.
