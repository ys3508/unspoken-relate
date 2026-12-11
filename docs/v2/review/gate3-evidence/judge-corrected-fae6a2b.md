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

**Not published.** The archive is kept locally (`var/release/corrected-fae6a2b/`, git-ignored),
and store files are never tracked (V2-04). Attaching it to a GitHub Release needs the owner's
approval.
