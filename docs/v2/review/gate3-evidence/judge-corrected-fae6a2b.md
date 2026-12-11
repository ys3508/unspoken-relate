# Corrected-engine judge artifact (fae6a2b)

A new, separately screened synthetic judge artifact generated from the Gate 3 correction commit
`fae6a2b0451bff6af43084a3345e9e057b0592f7`. The `phase7-rc.1` tag and its archive
(`unspoken-phase7-judge-933cfae.tar.gz`, generation commit `933cfae`) are preserved unchanged.
This artifact sits beside it and supersedes nothing.

**Status.** Gate 3 is a **CONDITIONAL PASS**. G3-08 and G3-09 were verified independently and
closed. The remaining original probes and final acceptance are pending. This artifact does not
represent full Gate 3 acceptance, and its `ARTIFACT-NOTE.txt` says the same.

| Item | Value |
|---|---|
| Archive | `unspoken-judge-corrected-fae6a2b.tar.gz`, 359,135 bytes, 44 files |
| Archive SHA-256 | `1f0e377cde9eac0532359d921a7d3878980c3a73455f49836f73a164e8acdeaa` |
| Per-file checksums | `judge-corrected-fae6a2b-SHA256SUMS` (this directory) |
| Generator | `tests/v2/make_phase7_judge.py` at `fae6a2b`, from a clean detached checkout (manifest `code.uncommitted_changes: false`) |
| Store content hashes | household `1bbe19e1…7c83`, registry `83e9fcd2…94c6` |
| Engine change visible in outputs | lineage and receipts carry `inputs_not_available_to_caller` (G3-08) |

**Packaging.**
- Every entry has a `./`-relative path, mode 0644, uid/gid 0, `root/root`, and mtime equal to the
  commit time of `fae6a2b`.
- The gzip header has no name and mtime 0, so the archive bytes are deterministic for given
  contents.

**Checks run** with `verify_judge_archive.py`, the same independent verifier used for `phase7-rc.1`:
1. the archive SHA-256 matches `SHA256SUMS`;
2. all 44 entries are neutral and safe;
3. every extracted file matches its checksum;
4. both Relate stores were reopened read-only and the 9 queries in `queries.json` re-executed:
   9/9 gave identical rows. The store bytes were unchanged afterwards.

**Privacy screen.** No local path, account name or personal identifier appears anywhere in the
decompressed archive, binaries included (0 findings).

**Reproducibility.** The artifact was regenerated a second time from the same checkout:
- the store content hashes were identical;
- the only differing output fields were runtime `computed_at` timestamps, in 12 files.

**Published (owner-approved).** GitHub pre-release `judge-corrected.1`, published
2026-12-11T19:33:38Z: https://github.com/ys3508/unspoken-relate/releases/tag/judge-corrected.1.
- The annotated tag `judge-corrected.1` peels to `fae6a2b`.
- The release is not marked latest.
- Store files are still never tracked in the repository (V2-04).

**Assets verified after upload.** Both assets were downloaded from their public URLs into an empty
directory:

| Asset | Size | SHA-256 |
|---|---|---|
| `unspoken-judge-corrected-fae6a2b.tar.gz` | 359,135 | `1f0e377cde9eac0532359d921a7d3878980c3a73455f49836f73a164e8acdeaa` |
| `SHA256SUMS.txt` | 4,644 | `eb0062c4ed38776b3a54233eb8edc5885623f894914fcc69f1e6c9e7c7daf1ca` |

- Both are byte-identical to the prepared files, and GitHub's own asset digests agree.
- `verify_judge_archive.py` on the downloaded copy:
  1. the archive checksum matches;
  2. all 44 entries are neutral and safe;
  3. every extracted file matches its checksum;
  4. after reopening the stores read-only, the 9 queries return identical rows, and both store
     files are unchanged.
- The published description contains the full archive checksum, the store content hashes and the
  statement that this is not full Gate 3 acceptance.

**`phase7-rc.1` is unchanged:**
- its tag object is still `89f6a256…`, peeling to `933cfae`;
- `unspoken-phase7-judge-933cfae.tar.gz` is still `c9ca4571…cb4a`;
- `SHA256SUMS.txt` is still `abba4478…1308`, identical to the original local files.
