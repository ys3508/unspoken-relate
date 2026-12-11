# Phase 7 release candidate: sanitized history and provenance

The original Phase 7 branch `v2/science-whatif-intelligence` stays local and unchanged. Six of its
commits (`dccf0b8`..`feae61d`) contain absolute local paths in two files, so it is not published.
The release candidate (RC) is a separate branch, `v2/science-whatif-intelligence-rc`. It holds the
same commits with those paths removed, in the same order, on the published base `2a86aac`.

## 1. How the RC was built

- Each original commit after `2a86aac` was rewritten with `git commit-tree`, non-destructively.
  - Same message, author name, author email and author date.
  - The committer date is the time of sanitization, not altered or backdated.
  - The original commits and branch are untouched.
- In each tree, only the two affected files change, and only by the replacement that the
  original branch itself made later, in `6a18864`:
  - `docs/v2/science/phase7-preflight.md`: the worktree path is replaced by "in a separate git
    worktree".
  - `tests/v2/test_science_registry.py`: the hard-coded owner-source paths are replaced by
    `UNSPOKEN_OWNER_DOCS` (default: the checkout's `docs/`), plus `import os`. Without the owner's
    local sources the check is skipped, as before.
- From `6a18864` onwards every RC tree is byte-identical to its original.
  - In particular, the RC commit `933cfae` has the same tree as `28a5abf`.
  - So the M11 mutation campaign and the full regression recorded on `8c4365a` apply unchanged
    to its RC equivalent `40ce206`, which has an identical tree. See
    `phase7-verification-ledger.md` §13–14.
- The full mapping is in `rc-mapping.json`.

| Original | RC | Tree | Subject |
|---|---|---|---|
| `dccf0b8` | `a595fd7` | differs: `docs/v2/science/phase7-preflight.md` | Phase 7G: semantic completion of Phase 6 |
| `6314ae0` | `a819f97` | differs: `docs/v2/science/phase7-preflight.md`, `tests/v2/test_science_registry.py` | Phase 7A/7C: scientific knowledge registry, importer and governance; p |
| `3fb9541` | `93bc3e1` | differs: `docs/v2/science/phase7-preflight.md`, `tests/v2/test_science_registry.py` | Phase 7H: freeze the connected-context evaluation protocol before exec |
| `184008a` | `6ec9a66` | differs: `docs/v2/science/phase7-preflight.md`, `tests/v2/test_science_registry.py` | Phase 7B/7D/7E/7F: science in the engines, general What-if, self-audit |
| `5e80927` | `9481453` | differs: `docs/v2/science/phase7-preflight.md`, `tests/v2/test_science_registry.py` | Phase 7H: frozen connected-context evaluation results, bounded backend |
| `feae61d` | `0f57bcb` | differs: `docs/v2/science/phase7-preflight.md`, `tests/v2/test_science_registry.py` | Phase 7H: judge artifact outputs generated at 5e80927 (store binaries  |
| `6a18864` | `5dbab04` | identical | Phase 7: verification ledger and Gate 3 boundary; remove absolute loca |
| `82209f7` | `c792aeb` | identical | Phase 7 ledger: rerun after the path fix |
| `2c5102b` | `c0cb85d` | identical | Phase 7 delivery report |
| `e5fdabf` | `fbfa9d2` | identical | Phase 7 acceptance reconciliation: R28-R30, R33 engine changes and tes |
| `0298f28` | `8ee3bd0` | identical | Phase 7 remaining reconciliation: R28 suitability, R29 adoption and TR |
| `6d4a86f` | `67df1f3` | identical | Phase 7 R28 candidate inventory: research-derived household kinds with |
| `f4aafbd` | `b4025aa` | identical | Phase 7 R28: complete research-derived investigation lifecycle |
| `8c4365a` | `40ce206` | identical | Phase 7 R28: investigation findings read; mutation-safe lifecycle test |
| `28a5abf` | `933cfae` | identical | Phase 7 R28: acceptance, ledger (M9-M11, final regression) and handoff |

The RC adds one commit with no original: this provenance record (docs only, under `docs/v2/phase7/rc/`).

## 2. Outgoing-history screen

Screened: every commit `2a86aac..v2/science-whatif-intelligence-rc`, covering 264 blobs, every
message and every author or committer line.
- Local paths, temporary-directory paths, personal identifiers, tokens and private keys: none,
  apart from the four pre-existing, allowlisted detector files (the release screen's own allowlist
  and the export detector).
- Owner untracked material (`docs/UIB/`, `docs/v2_update/`, `docs/project-record/`,
  `docs/research/biomni/`, `docs/v2/observability-engine-spec.md`): none.
- Store files (`.rl`, `.db`, `.journal`): none tracked.
- Author and committer: the same identity as on the branches already published.
- `public_verify/screen_release.py` on a `git archive` export of the RC tip: 0 unexplained
  findings, 24 pre-existing allowlisted entries.

## 3. Artifacts regenerated on the RC

All were run at RC commit `933cfae` with no uncommitted changes. The originals are kept unchanged
next to them, because the frozen protocol and the original results are preserved.

| Artifact | Original | RC copy | Difference |
|---|---|---|---|
| Connected-context evaluation | `docs/v2/evaluation/connected-context-results.json` (code `184008a`, frozen `3fb9541`) | `connected-context-results-rc.json` | Only `evaluated_code` (`933cfae`) and `frozen.commit` (`93bc3e1`, the RC equivalent of `3fb9541`). Totals unchanged: Unspoken 11/12, flat context 1, events only 2. Protocol and case hashes identical, `protocol_unchanged_since_freeze` true. No rescoring. |
| CC07 follow-up | `docs/v2/evaluation/cc07-followup.json` | `cc07-followup-rc.json` | Only `evaluated_code`. The separate follow-up, which reads `priority_class` from `candidates[]` as the public contract defines, still finds CC07 met with the frozen predicate. The frozen evaluation still reports CC07 not met (11/12) and is not rescored. |
| Backend comparison | `docs/v2/evaluation/backend-comparison.json` (code `5e80927`) | `backend-comparison-rc.json` | Only the commit and runtimes (wall-clock, single machine). It does not establish causal isolation of the backend. |
| Judge manifest | `docs/v2/phase7/examples/manifest.json` (`5e80927`) | `judge-manifest-rc.json` | Code changed since `5e80927`, so content differs. The registry hash changed with the R29/R30 science changes in `e5fdabf` and `0298f28`. The household hash and contracts changed with R28 (schema 7). |
| Release checksums | `docs/v2/phase7/examples/RELEASE-SHA256SUMS` | `RELEASE-SHA256SUMS-rc` | New bundle (below). |

## 4. RC judge bundle

The bundle is `unspoken-phase7-judge-933cfae.tar.gz` (369 KB). It was built from
`tests/v2/make_phase7_judge.py` at `933cfae` and kept locally (git-ignored). Its SHA-256 and the
per-file list are in `RELEASE-SHA256SUMS-rc`.

Checks:
- **Determinism:** generated twice, with identical store content hashes. Output differences are
  limited to 14 runtime `computed_at` fields, and the binary store files and manifest entries that
  follow from them.
- **Queries:** all 9 recorded queries re-executed on the read-only reopened stores (7 household,
  2 registry), with identical rows. A write to the reopened household store is refused.
- **Registry:** the content hash is checked against its manifest on opening.
- **Archive metadata:** archive entries carry neutral ownership (`root`/`root`, uid/gid 0), and
  there are no macOS extended attributes or AppleDouble files.
- **Screen:** 0 hits for local paths or personal identifiers in the decompressed stream (contents
  and headers). `screen_release.py` on the extracted bundle: 0 findings.

**Finding on the original bundle.** The earlier local bundle `unspoken-phase7-judge-5e80927.tar.gz`
was never published.
- Its tar headers record the local account name as owner. Its earlier screen covered file
  contents only, not archive metadata.
- It must not be published. The RC bundle supersedes it for release, and it is left unchanged
  locally.

## 5. Status

- The RC branch is published after these checks, under the Phase 7 release authorization. Nothing
  was merged into `main`, and `main` is unchanged.
- The judge pre-release is attached to the RC commit as described in the Gate 3 handoff.
- Gate 3 is not declared passed: that is an independent decision.
