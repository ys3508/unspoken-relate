# Bounded backend comparison (Phase 7H §40)

Script: `tests/v2/eval_backend_comparison.py`. Results: `backend-comparison.json`. Code `184008a`,
macOS 15.7 (arm64), Python 3.14.0, relate-db 1.6.0. One synthetic household: the Phase 6/7 world
plus one late coverage correction, built on native Relate (file store). Its journal was replayed
into the existing SQLite comparator, and the same engines ran over that store.

| Question | Result |
|---|---|
| Semantic parity | **Identical** on all four sections: hypotheses (states, reasons, conflicts, requirements, versions), recommendation, evidence requests, care decision |
| Revision scope after the correction | Relate: H5 only. SQLite comparator: H5 only |
| Read-only Cypher (`raw_query`) | Relate only. The comparator refuses it (`raw_query_blocked`) |
| Scientific registry | Relate only, by design. The registry is its own Relate store; there is no SQLite registry |
| What-if with the comparator as the actual store | Works: `reported`, baseline parity identical. Branches are always in-memory Relate stores |

## Runtime (one run, wall clock, not a benchmark)

| Step | Seconds |
|---|---|
| Relate: build the world (ingest and engines, incrementally) | 5.55 |
| Relate: incremental revision after the correction | 0.11 |
| Relate (second file store): full journal replay plus all engines | 1.97 |
| SQLite comparator: full journal replay plus all engines | 0.20 |

On this small synthetic household, the SQLite comparator rebuilt about ten times faster than a
Relate file store. The comparison was run once, on one tiny world. It says nothing about scale,
concurrency or query planning, and it is reported as measured.

What this shows:
- the engines' conclusions do not depend on the backend;
- selective revision has the same scope on both backends.

What this does not show: that Relate is better than SQLite, or the reverse. The reasons Relate is
the authoritative store are capabilities, not speed: graph-typed relationships, read-only Cypher
for the judge queries, variable-length traversal, and the separate scientific registry store.
