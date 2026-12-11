# Phase 7 delivery report

**Gate 3 has not passed.** Phase 7 is ready for independent review. This report claims no
scientific validation and no clinical efficacy.

Branch `v2/science-whatif-intelligence`. Local only: **not pushed** (§4) and not merged into `main`.

## 1. Commits since Phase 6 (`2a86aac`)

| Commit | Content |
|---|---|
| `dccf0b8` | 7G: semantic completion of Phase 6 |
| `6314ae0` | 7A/7C: scientific registry, importer, governance; pure 7B reasoning |
| `3fb9541` | 7H: connected-context protocol and cases frozen before execution |
| `184008a` | 7B in the engines, 7D What-if (ten families), 7E self-audit, episodes and label audit, 7F capability planning, reopening-time tests, mutant reconciliation |
| `5e80927` | Evaluation results, backend comparison, judge generator (all families), docs |
| `feae61d` | Judge outputs (`examples/`); store binaries kept in a local release bundle |
| `6a18864` | Verification ledger, Gate 3 boundary, removal of absolute local paths |
| `82209f7` | Ledger: rerun after the path fix |

## 2. Verification

Full table: `gate3-review-boundary.md` §9. Provenance: `phase7-verification-ledger.md`.
- Full V2 regression: 533 tests OK, 0 skipped, on the clean commit `feae61d`.
- Store tests pass on both file Relate and SQLite.
- Mutation testing:
  - 7G: 14/14 caught on the clean commit `184008a`;
  - other Phase 7 mutants: 31, all caught by assertion across three recorded snapshots. The first
    campaign's misses, timeouts and error-only results are kept as recorded; none was counted as
    caught.
- Connected-context evaluation (frozen protocol):
  - the engine met 11 of 12 cases. CC07 was **not met**: the predicate names a field the contract
    lacks. It was not re-scored.
  - baselines: events-only 2/12, flat context 1/12.
- Backend comparison: semantic parity and revision scope identical on Relate and SQLite. SQLite
  rebuilt faster in one small run, reported as measured.
- Judge artifact: all 9 queries reproduce from the reopened read-only stores, and store hashes
  are deterministic across regenerations.
- Release screen: HEAD tree, bundle, examples and logs, 0 unexplained findings each.
- V1 public integrity: PASS 21. Tracked store files: 0.

## 3. Owner decisions and blockers

1. **Push (blocking).** Commits `dccf0b8` to `feae61d` contain an absolute local path, which
   includes the macOS user name, in two files. HEAD is clean, and history already pushed
   contains no such path. Under the standing rule to stop public pushes when a risk is found, the
   push is held. Options:
   - (a) push as is. The path reveals the macOS user name, which matches the public commit
     author name;
   - (b) rewrite the unpushed commits before the first push. This is not a force push, but it
     changes hashes cited in the frozen evaluation, the judge bundle and the ledger, so all of
     them would need regenerating and re-recording;
   - (c) squash into one new commit on a fresh branch, with the same regeneration cost.
2. **R28–R33.** No readable document defines them. The search of `docs/v2_update/` was denied and
   not worked around. Supply the text or its location. Until then they are unaddressed, not
   claimed met.
3. **Judge bundle publication.** `var/release/unspoken-phase7-judge-5e80927.tar.gz` is prepared,
   checksummed and screened, but not published. The command is in `judge-artifact.md`.
4. Whether the synthetic registry fixtures (`SYNTHETIC_FIXTURE` review depth) are an acceptable
   public stand-in for the owner's Biomni sources.
5. Phase 8 bridge ownership with Codex.

## 4. Next actions

- Push the branch, once the owner chooses an option in §3.1.
- Independent Gate 3 review against `gate3-review-boundary.md`.
- Optional: a corrected CC07 predicate as a new protocol version, with new results.
- Linux and Windows runs were not executed.
