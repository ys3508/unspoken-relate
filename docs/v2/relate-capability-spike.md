# Relate capability spike

Date: 2026-12-09. Version tested: **`relate-db` 1.6.0** (Python client; published on PyPI 2026-12-08; the documentation states "Verified against relate 1.6.0"). Platform: macOS arm64, Python 3.14.0.

Every row marked **F** below was observed by running `spikes/relate/relate_capability_spike.py`; the recorded output is `spikes/relate/spike-output.txt` (and `.json`). Rows marked **D** come from the official documentation at relatedb.ai and were not exercised. The script uses only values fabricated inside the file. No research data was read.

Reproduce:

```bash
python3 -m venv .venv-relate && .venv-relate/bin/pip install -r spikes/relate/requirements.txt
```

```bash
.venv-relate/bin/python spikes/relate/relate_capability_spike.py
```

Result of the recorded run: 29 checks behave as the V2 design needs, 11 differ, 2 are informational.

## 1. What Relate is

| Fact | Source |
|---|---|
| An embedded graph database: the engine runs inside the application process. There is no server unless `relate serve` is started | D |
| Apache License 2.0; source at `github.com/relatedb/relate`; semantic versioning from 1.0.0 | D |
| Python package `relate-db`, import name `relate`, no runtime dependencies, DB-API style (`connect`, `execute`, `commit`, `rollback`), named `$parameters` | F (A01, A02) |
| The whole graph and its indexes are held in memory. No paging, no spill to disk | D; consistent with F (X01) |
| Query language: Cypher 25 only. No APOC library (a handful of `apoc.*` procedures exist), no Graph Data Science library | D; F (G07) |
| The Python client, the other client libraries and the WebAssembly build send no usage data and open no network connection. **The `relate` CLI binary sends anonymous usage events by default**; `DO_NOT_TRACK=1`, `RELATE_TELEMETRY=0` or `relate telemetry off` disables them | D |
| No encryption at rest is documented. `relate serve` has no TLS and one shared credential | D |

## 2. Results by area

### 2.1 Persistence

| ID | Question | Result |
|---|---|---|
| P01 | Single-file store (`.rl`) survives close and reopen | Yes (F) |
| P02 | Directory store survives; snapshot codec selectable (`parquet` default, `json`, `markdown`) | Yes (F). With `json` the store is a readable `graph.json`, a manifest, a schema file and WAL segments |
| P03 | Committed work survives a hard kill with no `close()`; uncommitted work does not appear | Yes (F). Default durability mode is `full`: a commit returns after its log record is synced (D) |
| P04 | A second writer process is refused | Yes (F): `storage locked`. A `.rl` file cannot even be opened read-only while a writer holds it |
| P05 | A directory store can be read by another process while the writer is open | Yes (F) |
| P06 | `read_only=True` refuses writes and leaves the store bytes unchanged | Yes (F) |
| P07 | A copied store opens as an independent branch; the original is unchanged | Yes (F), when the copy is taken from a closed store |
| P08 | Identical content gives identical store bytes | **No** (F). File hashes differ between two identical builds |
| P08b | A content hash computed by query is stable | Yes (F) |
| P09 | A store can hold more than one user graph | **No** (F, D). Namespaces are fixed: `neo4j` and `system`. `CREATE DATABASE` is refused |

Further limits (D): one commit's log record is at most 64 MiB; the store format migrates forward on open and cannot be downgraded; a `.rl` file grows to its high-water mark and does not shrink (`relate clone` writes a compact copy).

### 2.2 Transactions

| ID | Question | Result |
|---|---|---|
| T01 | Several statements commit or roll back together | Yes (F), with `autocommit = False` |
| T02 | A failed statement leaves nothing partial | Yes (F). The transaction is poisoned: every later statement and the commit fail until rollback |
| T03 | Uniqueness is checked when the statement runs | Yes (F) |
| T04 | One process can hold several writing connections to a file store | **No** (F). A second `connect()` to the same path in the same process is refused, and the Python `Database` class has no `connect()` |
| A03 | A connection can be used from another thread | **No** (F): `ProgrammingError`, kind `WrongThread` |
| T05 | Nested transactions or savepoints | **No** (F, D). Single level only |
| T06 | `MERGE` on a keyed node is idempotent | Yes (F) |

Documented and not exercised, because Python cannot open two writers on one file store: writers are optimistic; two transactions that write the same element conflict at commit with a retryable error; **write skew is not detected** (two transactions that each read what the other writes both commit).

Consequence for V2: all writes go through one connection on one thread in one process. Atomic publication of a decision with its receipt and its supersession edge is supported directly.

### 2.3 Schema

| ID | Question | Result |
|---|---|---|
| S01 | Uniqueness, existence, property-type and node-key constraints, on nodes and relationships | Enforced (F). Type constraints accept temporal types such as `ZONED DATETIME` |
| S02 | Edge domain and range | Enforced (F) through a graph type: `ALTER CURRENT GRAPH TYPE SET { (:A)-[:T]->(:B) }` creates source-label and target-label constraints. Not a preview feature in 1.6.0 |
| S02b | A relationship type with several allowed target labels | **No** (F). A union is a syntax error and two elements for one type are refused. One source label and one target label per relationship type |
| S02c | Closed vocabulary: unknown labels, unknown relationship types, undeclared properties, values outside an enumeration | **Not enforced** (F). All four writes are accepted. There is no enumeration constraint |
| S03 | Ontology document stored with the store and applied (`db.ontology.*`) | Works (F), under `preview="ontology"`. Preview syntax may change between releases (D) |
| S04 | Property values | Homogeneous lists: yes. **Maps: refused. Mixed-type lists: refused** (F) |
| G05 | Acyclicity of a relationship type | **Not enforced** (F). A cycle-closing edge is accepted; a query finds it |

### 2.4 Time

| ID | Question | Result |
|---|---|---|
| M01 | Zoned datetime, local datetime and date are distinct stored types | Yes (F). They return as Python `datetime` (aware or naive) and `date`; a named-zone value returns as a `relate.Temporal` object |
| M02 | Python `datetime` and `date` parameters | Accepted (F): aware → zoned, naive → local |
| M03 | The same instant written with two offsets compares as equal | **No** (F). `09:00Z = 10:00+01:00` is false and `>=` is false, although `epochMillis` is equal. The offset takes part in ordering |
| M03b | Comparing a zoned value with a local datetime or a date | **Returns null, without error** (F). In a `WHERE` clause the row silently drops out |
| M04 | Bitemporal as-of filter: event window overlap and `available_at <= cutoff` | Correct (F), served by `NodeIndexSeekByRange` |
| M05 | Range index on a datetime **node** property | Used (F): about 1 ms over 50,000 nodes |
| M05b | Range index on a datetime **relationship** property | **Not used** (F, D): the plan expands every relationship of the type; about 40 ms over 50,000 |
| M06 | Time travel: reading the graph as of an earlier commit | **No** (F, D). No such syntax or procedure; `time-travel` is not a known preview feature |
| M07 | `datetime.truncate`, `duration.between`, `duration.inSeconds`, component access | Available (F) |

### 2.5 Traversal

| ID | Question | Result |
|---|---|---|
| G01 | Forward lineage over mixed edge types with a bound (`[:DEPENDS_ON|DERIVED_FROM*1..6]`) | Correct (F) |
| G02 | Reverse impact from a source record; unrelated decisions excluded | Correct (F) |
| G03 | Quantified path patterns | Accepted (F) |
| G04 | Latest version and full `SUPERSEDES` chain | Correct (F) |
| G05 | Bounded traversal terminates on cyclic data | Yes (F) |
| G06 | `shortestPath`, `SHORTEST 1`, `EXISTS {}`, `COUNT {}`, `COLLECT {}`, `CALL (x) {}`, `UNION`, `OPTIONAL MATCH`, label expressions, `reduce`, `CASE` | All accepted (F) |
| G07 | Triggers, change feed, subscriptions | **None** (F, D) |

An explicit variable-length bound is limited to 500 hops by default, 2000 at most (D).

### 2.6 Rough cost (not a benchmark)

X01 (F), single run on a laptop: 200,000 observation nodes with one edge each were written in about 4 s (about 50,000 per second, batches of 10,000 by `UNWIND $rows`); the process then held about 199 MB for the graph; the store file was 61 MB; reopening took under 1 s. An index range count returned in tens of milliseconds on first execution and about 1 ms in M05.

That is roughly 1 kB of memory per small observation node. For scale: the TIHM activity file has 1,030,559 rows and the sleep file 461,423 (`docs/research/audit-output/tihm_profile.txt`). Loading every raw row as a node is possible on one machine and is not a sensible use of an in-memory store.

## 3. What this means for the design

| # | Finding | Consequence |
|---|---|---|
| 1 | No engine-level history | Bitemporal behaviour is modelled: immutable version nodes, `SUPERSEDES` edges, and `available_at` and `recorded_at` properties filtered in every as-of query. This works and is indexed |
| 2 | Relationship-property indexes are not used | Anything with a validity interval that is queried by time is a node (`CoverageWindow`, a placement, a context fact), not an edge property |
| 3 | Offset-sensitive ordering; silent null on mixed types | One time type per property, fixed by a type constraint. Zoned values are normalised to UTC before writing. Local-clock datasets use separate `*_local` properties. A test plants a mixed-type value and checks that the write layer rejects it |
| 4 | No maps, no mixed lists | Contracts are flattened: `scope_kind` and `scope_id`, `value_num` and `value_text`. Sets of references are edges |
| 5 | One target label per relationship type; open vocabulary; no enumerations | Shared super-labels (`:Evidence`, `:Version`, `:Scope`) carry the edge contracts. A write layer in the application is the only place that creates nodes and edges, and it checks labels, relationship types, property names and enumerated values |
| 6 | No acyclicity constraint | The write layer checks for a cycle inside the same transaction before commit; an audit query runs in the test suite |
| 7 | No triggers or change feed | Watches and revision run in application code, in the writing process, after each accepted change |
| 8 | One writer, one thread, one connection | The graph store is a single-owner component. Other processes read a directory store, or receive copies |
| 9 | Fixed namespaces | A what-if branch is a separate store (a copy, or an in-memory store built from an export), never a second graph in the authoritative store |
| 10 | Store bytes are not canonical | "Authoritative state unchanged" is tested with the query-level content hash, and with the file hash only across a read-only open |
| 11 | No users, roles or privileges; no encryption at rest | Consent and authorisation cannot be enforced by the store. See `spec-technical-review.md` TR-01 |
| 12 | Whole graph in memory | Raw streams stay in files. The graph holds normalised observations at the granularity a decision needs, with pointers to row ranges |
| 13 | CLI telemetry on by default | The Python client is the only interface used with any real-data store. If the CLI is used at all, telemetry is turned off first |
| 14 | Forward-only store format | `relate-db` is pinned to an exact version; a store is backed up before any upgrade |

## 4. Not tested

- Write-write conflicts and write skew (not reachable from one Python process on a file store).
- `relate serve` (HTTP, Bolt, MCP), the CLI, `relate clone`, backup and restore, `--read-only=live`.
- Vector and full-text search.
- Behaviour beyond 200,000 nodes, long-running stores, upgrade between versions.
- Any platform other than macOS arm64.
