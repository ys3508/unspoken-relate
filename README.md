# Unspoken Relate

**A home that remembers everyday patterns, investigates meaningful changes, and keeps every conclusion connected to its evidence: built on Relate.**

![Unspoken: hear what they don't say](docs/images/00-homepage-hero.png)

Unspoken is a privacy-first research prototype about camera-free household sensing for older adults. This repository is its entry for the [Relate by Neo4j Hackathon](https://relate.devpost.com/). It adds a connected-context intelligence layer to the earlier Unspoken research, with a native Relate graph ([`relate-db`](https://pypi.org/project/relate-db/) 1.6.0) as the authoritative store.

| | |
|---|---|
| **Live demo** | **https://unspoken-relate.onrender.com**: opens straight into the product. No sign-in. Synthetic data only. Labelled *not independently accepted*. |
| **Judge artifact (persistent Relate stores)** | Release [`judge-corrected.1`](https://github.com/ys3508/unspoken-relate/releases/tag/judge-corrected.1): [archive `unspoken-judge-corrected-fae6a2b.tar.gz`](https://github.com/ys3508/unspoken-relate/releases/download/judge-corrected.1/unspoken-judge-corrected-fae6a2b.tar.gz) · [`SHA256SUMS.txt`](https://github.com/ys3508/unspoken-relate/releases/download/judge-corrected.1/SHA256SUMS.txt) |
| **Branch** | `v2/phase8-product-integration` (product, service and deployment) |
| **Status** | Research prototype. Synthetic data and synthetic authorisation only. Not a medical device, safety monitor or emergency service. No clinical, accuracy or benchmark claim. |

---

## See Unspoken in action

<p align="center">
  <img src="docs/v2/media/gallery/hero.png" alt="Unspoken — a privacy-first home that remembers and investigates meaningful changes" width="100%">
</p>

### A home that remembers

Living Memory preserves the household's reference rhythm, marks coverage limits, and keeps missing time from silently becoming zero.

<p align="center">
  <img src="docs/v2/media/gallery/living-memory.png" alt="Living Memory timeline with preserved reference and coverage-aware daily observations" width="100%">
</p>

### Investigation, not guessing

Six competing explanation families stay open while the engine identifies the next evidence that would reduce uncertainty—with privacy, authority, cost, and limitations visible.

<p align="center">
  <img src="docs/v2/media/gallery/investigation.png" alt="Investigation workspace showing competing explanations and Next Best Evidence" width="100%">
</p>

### Learning without forgetting

New evidence revises only the knowledge that depends on it. Earlier versions remain queryable, so the product can show exactly what changed, what did not, and why.

<p align="center">
  <img src="docs/v2/media/gallery/learning-without-forgetting.gif" alt="Evidence acquisition followed by selective belief revision" width="100%">
</p>

### Native Relate graph and TRACE

Relate is the reasoning substrate: temporal facts, typed evidence roles, exact-version dependencies, reverse impact, and human-readable TRACE receipts all come from the authoritative graph.

<p align="center">
  <img src="docs/v2/media/gallery/relate-graph-trace.gif" alt="Interactive native Relate evidence graph and TRACE receipt" width="100%">
</p>

### What-if intelligence

Eleven operations run on an isolated Relate branch. Actual and hypothetical outcomes are shown side by side, while the household record remains intact.

<p align="center">
  <img src="docs/v2/media/gallery/what-if.png" alt="What-if comparison showing actual and hypothetical branches" width="100%">
</p>

---

## What you can do in the demo

Each visitor gets a private, freshly built synthetic household: a native Relate store held in memory for that session. Building it takes about 20 seconds. Pick a household and a point of view ("Viewing as" a carer, clinician, analyst and so on). Every value on screen comes from the live engine, and nothing is static.

| Investigation: six explanations stay open, and the engine asks what to learn next | Selective revision: only the affected explanation moves to version 2 |
|---|---|
| ![Investigation and next best evidence](docs/images/03-investigation-next-best-evidence.png) | ![Selective belief revision](docs/images/05-selective-belief-revision.png) |

| Area | What it shows |
|---|---|
| **Guided Investigation** | Seven steps, from an observed change through evidence, open explanations, next evidence, revision and receipt |
| **Household & Living Memory** | What each sensor could actually observe; coverage-aware daily memory; reference and candidate baselines; baseline approval (needs an `approve_baseline` grant: the engine refuses anyone else) |
| **Investigation** | Competing explanations kept open (presence and relationship assessed separately); typed evidence; knowledge gaps; next-best-evidence with privacy cost, authorisation and limits |
| **Evidence Graph & TRACE** | An interactive graph of the exact lineage of any conclusion; human-readable evidence receipts |
| **Care & Revision** | Care decisions under a labelled *synthetic* policy, care-case lifecycle, belief revision when evidence changes (selective: only dependants are revised) |
| **What-if** | 11 operations on isolated branch stores (baseline parity, add, remove, substitute, source and modality ablation, horizon replay, coverage and context variation, request outcome, capability); the household record is never touched |
| **Research** | A reviewed scientific knowledge registry used as context, never as evidence; four reanalysis investigations; science-release adoption; a governed retraction |

**Three synthetic households** (selector in the session bar):
1. **Judge household:** the default scenario.
2. **Investigations:** enough history for all four research investigations to run end to end (requested → accepted → executed).
3. **Retraction:** the same household under a science release in which a constraint was formally retracted.

**18 engine capabilities** are published by the service's discovery endpoint, and **11 What-if schemas** by `/api/1/what_if/schemas`. What each actor may use is decided by the engine and shown in the app ("Your access").

## How it uses Relate

![Native Relate evidence graph: a change traced to its day summaries, sensors and coverage](docs/images/06-native-relate-evidence-graph.png)

### Two modes, one engine

| Mode | Where | Files | Why |
|---|---|---|---|
| **Persistent single-file store (primary)** | Judge artifact, and the service's `persistent` mode | `household.rl` + `household.journal` (+ `.lock` files); `registry.rl` + `registry.manifest.json` | One process owns each store. A single `.rl` file can be reopened, verified against its manifest and queried read-only by anyone. Crash-safe erasure rewrites a store into a fresh file, which needs single-file mode. |
| **In-memory native Relate (public demo)** | `UNSPOKEN_MODE=ephemeral` (the live site) | none on disk: one in-memory Relate store per visitor session; its journal sits in a private temporary directory | Every visitor needs an isolated household that nobody else can see or change, built from the same synthetic records through the ordinary ingest path. The host has no persistent disk. |

Both modes run the same engine, schema, ingest path, transactions and constraints. Only the storage medium differs.

On-disk persistence and durability across hosting restarts are different things:
- Persistent mode reopens its `.rl` file and journal after a restart.
- The demo's sessions end with the process (a redeploy or restart), and the app then says the session is no longer valid and offers a fresh one ([deployment notes](docs/v2/phase8/render-staging.md)).

### Exact persistent store paths

| Generated by | Path |
|---|---|
| `tests/v2/make_phase7_judge.py var/judge` | `var/judge/stores/household.rl` · `var/judge/stores/household.journal` · `var/judge/stores/registry.rl` · `var/judge/stores/registry.manifest.json` · `var/judge/manifest.json` · `var/judge/queries.json` |
| Release archive `judge-corrected.1` | the same layout: `stores/household.rl`, `stores/household.journal`, `stores/registry.rl`, `stores/registry.manifest.json`, `manifest.json`, `queries.json` (checksummed in `SHA256SUMS.txt`) |
| Service, `UNSPOKEN_MODE=persistent UNSPOKEN_DATA=<dir>` | `<dir>/household.rl` · `<dir>/household.journal` |

Store files are never committed: a repository test fails if any `.rl`, `.db` or `.journal` file is tracked. They are rebuilt deterministically, or downloaded from the release.

### What the graph does (not just storage)

- **Typed relationships:** households, channels, devices, placements, observations, coverage, context facts, assessments, hypotheses, decisions, care cases and requests, connected by typed, role-bearing edges (direct support, direct contradiction, coverage, derived input, reported event). Schema: `src/unspoken/store/schema.py`.
- **Temporal memory:** every fact carries event, valid, known-at and recorded times. *As-of* reads answer "what did the system know then?" without rewriting history.
- **Evidence lineage:** TRACE walks the exact versions behind a conclusion and classifies the overlap between sources. Shared evidence, a shared physical source, a shared coverage basis (context only) and no known overlap are distinguished, and independence is never claimed from the graph alone.
- **Dependency-based revision:** when evidence changes, reverse-impact traversal over dependency edges finds the dependants. Only those are revised, and old versions stay as history.
- **Transactions and constraints:** multi-statement transactions with rollback; key, uniqueness, existence and type constraints, re-checked when a store is opened; statement classification keeps raw queries read-only.
- **A separate science store:** the scientific registry is its own Relate store with pinned, content-hashed releases. Adoption and retraction are governed events, never silent edits.

## Run it yourself

Python 3.11+ (verified on 3.14), macOS or Linux.

```bash
python3 -m venv .venv && .venv/bin/python -m pip install -e .            # relate-db==1.6.0
UNSPOKEN_TEST_STORE=memory .venv/bin/python -m unittest discover -s tests/v2

# Persistent judge stores (refuses an existing directory)
PYTHONPATH=src .venv/bin/python tests/v2/make_phase7_judge.py var/judge
```

**Read-only query of the persistent science store:**
```python
from unspoken.science.store import RegistryStore
reg = RegistryStore.open_release("var/judge/stores/registry.rl", "var/judge/stores/registry.manifest.json")  # checks the pinned hash
reg.query("MATCH (c:ScientificClaim) RETURN c.id AS id, c.scenario_key AS s ORDER BY id")
```

- **Nine executable read-only queries** in `queries.json` (each with its Cypher text, parameters and the rows it returned; re-executed against the reopened read-only stores before release, with identical rows; committed copy: [docs/v2/phase7/examples/queries.json](docs/v2/phase7/examples/queries.json)):

  | Query | Store | What it answers |
  |---|---|---|
  | `exact_version_lineage` | household | the exact-version evidence lineage of the current H5 hypothesis |
  | `reverse_impact` | household | the derived versions that depend, directly or transitively, on one coverage verification |
  | `recommendation_dependencies` | household | what the current recommendation tests and depends on |
  | `selective_revision` | household | every version of each hypothesis, and what superseded what |
  | `coverage_to_observation` | household | the observations each channel produced, and its coverage windows |
  | `coverage_windows` | household | coverage windows per channel, with status and basis |
  | `request_fulfilment` | household | an evidence request and the exact evidence that fulfilled it |
  | `typed_scientific_relationships` | registry | typed relationships out of one S9 claim |
  | `applicability_path` | registry | product constraints of the motion modality and the scenarios they bound |
- **Household store:** opens through `unspoken.store.base.Store.open("relate", path, ...)` behind the authorisation gateway. A raw read-only Cypher query needs a researcher grant, and only on a synthetic store.
- **More:** the [judge artifact guide](docs/v2/phase7/judge-artifact.md).

**The full product locally** (service plus frontend):
```bash
cd tests/v2 && PYTHONPATH=../../src python make_phase8_bundle.py ../../var/bundle && cd ../..
PYTHONPATH=src python -m unspoken.http.server --bundle var/bundle --port 8775 --allow-origin http://127.0.0.1:4185
# serve frontend/ on 127.0.0.1:4185 and open workspace.html?api=http://127.0.0.1:8775
```
The deployed image is `deploy/staging/Dockerfile` (one container: the service on localhost plus a gateway). Its settings are in `render.yaml`.

## Verification and review status

| Item | Status |
|---|---|
| **Gate 3 (Phase 7 engine)** | **Independently verified PASS on `fae6a2b` and accepted by the owner.** The reviewer reproduced the full regression: 611 pass, 0 failures, 1 disclosed skip. |
| **Engine in this branch** | The Gate 3 engine corrections are carried into Phase 8 (`72a1f56`, from `fae6a2b`). The independent reviewer confirmed the engine is identical apart from the new service layers, a read-only store helper, EF-001 and a docstring (F4-05, now restored). |
| **EF-001** (shared source vs shared coverage context) | Corrected; the independent engine-level controls PASS (Gate 4 checkpoint 1). |
| **Linux** | GitHub Actions run [48859358848](https://github.com/ys3508/unspoken-relate/actions/runs/48859358848) on `4275113`: the x86_64 and arm64 jobs succeeded (tests plus a container build). |
| **Gate 4 (independent, in progress)** | Checkpoint 1 raised F4-01 (P1: public-demo session capacity), F4-02/F4-03/F4-04 (P2: command outcomes, readiness) and two advisories. Corrections are committed on this branch with tests ([render-staging.md](docs/v2/phase8/render-staging.md#session-lifecycle-and-quotas-gate-4-f4-01-f4-04-f4-06)) and await the reviewer's recheck. **Gate 4 has not passed, and UIB acceptance has not been claimed.** |
| **Phase 8 product** | Implemented and tested by the developer; not independently accepted. |

Review records: [docs/v2/review/](docs/v2/review/).

## Connected-context comparison

[Results](docs/v2/evaluation/connected-context-results.md). The protocol was frozen before the evaluator existed; 12 cases, one per family.

| Arm | Cases met |
|---|---|
| Events only (rule baseline) | 2 / 12 |
| Flat context (rule baseline) | 1 / 12 |
| **Unspoken (connected-context engine)** | **11 / 12** |

- **CC07 not met:** the engine puts the urgent verification first, but the frozen predicate named a field the contract does not have. The result is reported as scored.
- **What this shows:** which questions need connected context. It is **not** an accuracy measure.
- **Limitations:** synthetic data, one case per family, baselines written by the same author, not an independent benchmark.
- **No superiority claim:** nothing here claims Relate is superior to SQLite ([bounded comparison](docs/v2/evaluation/backend-comparison.md)).

## Prior work (V1) and what is new (V2)

| | |
|---|---|
| **V1, prior work** | The public research release [ys3508/Unspoken](https://github.com/ys3508/Unspoken) and its website, unchanged. This repository starts from commit `3a57d4d` (tag `unspoken-baseline`). V1 used public CASAS smart-home recordings, a preregistered protocol and a locked holdout. Its headline result was **no conclusive evidence of benefit beyond simple task-and-time baselines**. See [UNSPOKEN_RESEARCH_README.md](UNSPOKEN_RESEARCH_README.md) and [docs/prior-work.md](docs/prior-work.md). |
| **V2, built for this hackathon** | Everything in `git log unspoken-baseline..HEAD`: the Relate data layer, journal and governance (`src/unspoken/`); observability, temporal memory, TRACE, care decisions and revision, competing hypotheses and next best evidence, the science registry, What-if, self-audit and capability planning; the HTTP service; the Phase 8 product frontend; and the deployment. |
| **Disclosure** | On 2026-12-09 an external tool computed pooled aggregates over CASAS session files that include V1 holdout persons. No model was fitted, and no V1 result changed ([record](docs/v2/holdout-exposure-disclosure-2026-12-09.md)). |

## Limits, plainly

- **Synthetic only.** Every household, actor, grant, care policy and science release in V2 is synthetic. There is no participant data, and nothing is sent to anyone.
- **Synthetic authorisation.** Actors are labelled "synthetic, unauthenticated". The engine enforces their grants, but there is no real identity system.
- **Development rules.** Memory, hypothesis and care parameters are unvalidated development values. The engine names no cause, computes no risk and makes no diagnosis.
- **Science as context.** The registry is a synthetic, reviewed fixture. It informs reasoning but is never counted as household evidence.
- **Demo capacity.** One instance holds up to 12 private households (about 3.6 MB each, measured). A browser may hold 2, a network half. A reload continues the same household. Closed tabs free their slot after 45 s, idle sessions after 15 minutes. When all slots are in use, the app says when one frees and offers a retry. Demo sessions live in memory and do not survive a redeploy ([details](docs/v2/phase8/render-staging.md#session-lifecycle-and-quotas-gate-4-f4-01-f4-04-f4-06)).

## Tools and AI use

- **Built with:** Relate (`relate-db` 1.6.0), Python and plain JavaScript; Playwright for browser tests; Render for hosting.
- **AI tools:**
  - The V2 engine, service and integration were implemented with Claude Code. The frontend was started by Devin, and Claude Code completed it.
  - Independent reviews were done by Devin ([docs/v2/review/](docs/v2/review/)). The Gate 4 reviewer has disclosed a conflict on the frontend, which therefore needs a separate reviewer.
  - V1 was developed with AI coding assistants ([docs/prior-work.md](docs/prior-work.md)).

## Licence

Code: MIT ([LICENSE](LICENSE)). CASAS-derived data under `data/`: CC BY 4.0 (Diane Cook, CASAS, Washington State University). See [UNSPOKEN_RESEARCH_README.md](UNSPOKEN_RESEARCH_README.md#data-and-licences).
