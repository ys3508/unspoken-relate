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
