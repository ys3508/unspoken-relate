# Phase 7 judge artifact

A persistent, synthetic Relate artifact that judges can regenerate and query.

## What is committed and what is not

Committed under `docs/v2/phase7/`:
- `examples/`: the generator's outputs. These are `manifest.json`, `queries.json` (the
  executable queries with their actual rows), `scenarios/A–F` and `contracts/` (the Codex
  examples).
- The generator, `tests/v2/make_phase7_judge.py`.

**Store files are not committed.** The repository's rule (test V2-04 in
`tests/v2/test_repository.py`) fails if any `.rl`, `.db` or `.journal` file is tracked, and it
was not weakened. The generator therefore rebuilds the two stores deterministically:
- `stores/household.rl` and its journal: the judge household, native Relate, mode `SYNTHETIC_LAB`;
- `stores/registry.rl` and `registry.manifest.json`: the reviewed synthetic scientific registry
  release, opened read-only and checked against its pinned content hash.

The manifest records the content hash of each store. A judge who regenerates the stores can compare
them; the household hash covers the engine-visible content, not run times. If the owner later wants
the store files themselves published, that needs a narrow allowlist for one generated directory,
which is an owner decision (Gate 3 item). Data protection has not been loosened to allow it.

## Downloadable release bundle (prepared, not published)

`unspoken-phase7-judge-5e80927.tar.gz` (337 KB) was generated from the clean commit `5e80927`.
It holds the two Relate stores, the household journal, the registry manifest and every output.
Its SHA-256 and a per-file list are in `examples/RELEASE-SHA256SUMS`. It is kept locally at
`var/release/` (git-ignored) and is **not published**: publishing needs the owner's approval.

Checks run on the bundle:
- release screen: 0 findings, nothing allowlisted;
- no local path or personal identifier in any file, binaries included;
- all 9 queries re-executed against the read-only reopened stores, with identical rows;
- the registry content hash matches its manifest;
- regenerated twice, with identical store content hashes. Output differences are limited to 14
  runtime timestamp fields (`computed_at`, `recorded_at`).

If the owner approves, the bundle can be attached to a GitHub Release without changing the
repository's rule against tracked store files:

```bash
gh release create phase7-judge-5e80927 var/release/unspoken-phase7-judge-5e80927.tar.gz var/release/SHA256SUMS \
  --target 5e80927 --prerelease --title "Phase 7 synthetic judge artifact (pre-Gate 3)" \
  --notes "Synthetic only. Regenerate with tests/v2/make_phase7_judge.py; see docs/v2/phase7/judge-artifact.md."
```

## Regenerate and open

```bash
PYTHONPATH=src python tests/v2/make_phase7_judge.py var/judge      # refuses an existing directory
```

Then, in Python:

```python
from unspoken.science.store import RegistryStore
reg = RegistryStore.open_release("var/judge/stores/registry.rl", "var/judge/stores/registry.manifest.json")
reg.query("MATCH (c:ScientificClaim) RETURN c.id AS id, c.scenario_key AS s ORDER BY id")
```

The household store opens through `unspoken.store.base.Store.open("relate", path, ...)` with a
gateway. A read-only Cypher `raw_query` needs a researcher grant, and only on a synthetic store.
The statements in `queries.json` are the entry points: each carries its text, parameters and the
rows it returned.

## Inputs pinned by the manifest

The manifest pins:
- the generator commit (and whether the tree was clean);
- the SHA-256 of the science fixtures and synthetic builders;
- the graph schema id and care policy;
- the registry release manifest (release id, registry hash, schema);
- a SHA-256 for every output file.

The data is synthetic only: no participant, resident, holdout or hidden-benchmark data.

## Relate queries versus the application layer (§37)

| Evidence question | Where it is answered |
|---|---|
| Exact-version lineage of a hypothesis | Relate query (`exact_version_lineage`); TRACE assembles the receipt in the application layer |
| Reverse impact of one coverage verification | Relate variable-length query (`reverse_impact`). The revision worker uses `Store.dependents`, one-hop queries iterated in the application |
| Recommendation dependencies | Relate query (`recommendation_dependencies`) |
| Selective revision (supersession chains) | Relate query (`selective_revision`); the decision to revise is the application's revision worker |
| Coverage to observation | Relate queries (`coverage_to_observation`, `coverage_windows`); coverage reasoning (verified, declared, impaired) is the observability engine |
| Evidence-request fulfilment | Relate query (`request_fulfilment`); fulfilment matching is the hypothesis engine |
| Typed scientific relationships, applicability path | Relate queries on the registry store (`typed_scientific_relationships`, `applicability_path`); applicability rules are `science/reasoning.py` |
| Shared raw or device ancestry | Application layer (`trace.lineage.shared_ancestry`) over exact lineage edges read from Relate (scenario B) |
| Scoped science references | Application layer: the hypothesis engine reads only the adopted, hash-pinned release |
| What-if reconstruction and changed/unchanged comparison | Application layer over two in-memory Relate stores (baseline and branch); comparison in `whatif/compare.py` |
