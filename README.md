# Unspoken Relate

Entry in preparation for the [Relate by Neo4j Hackathon](https://relate.devpost.com/): a connected-context layer, built with Relate, for Unspoken, a research prototype that studies whether camera-free home sensors can show when an older adult is struggling with an everyday task.

> **Status on 2026-12-10: storage and governance foundation implemented and independently audited; observability (Phase 2), household-level temporal memory (Phase 3), TRACE evidence receipts (Phase 4, provisional) synthetic care decisions with belief revision (Phase 5, provisional), competing hypotheses with next best evidence (Phase 6, provisional) and, on branch `v2/science-whatif-intelligence`, the scientific knowledge registry, general What-if, self-audit and capability planning (Phase 7, awaiting the Gate 3 review) implemented on development branches. Synthetic data only; every care policy is a labelled synthetic development policy, nothing is sent, and no clinical claim is made.**
> This repository was created from the Unspoken public research release at commit `3a57d4d` (tag `unspoken-baseline`). Everything in it at that commit is prior work. The work since then is research documentation (`docs/research/`), design proposals (`docs/main/`), an assessment and implementation plan (`docs/v2/`), a Relate capability spike (`spikes/relate/`), and the V2 foundation in `src/unspoken/` with its tests in `tests/v2/`: data contracts, governance gates, an event journal, a Relate store and a SQLite comparison store ([implementation report](docs/v2/foundation-implementation-report.md), [independent audit](docs/v2/review/foundation-independent-audit.md), [readiness gate](docs/v2/review/foundation-readiness-gate.md)). On branch `v2/observability`, Phase 2 adds the observability engine (`src/unspoken/observability/`): scoped coverage, observation results and propositions on synthetic data, with versioned assessments and selective revision in the Relate graph ([implementation report](docs/v2/observability-implementation-report.md)). Branch `v2/observability-closure` adds durable monitoring requests, fail-closed reads before revision, historical freshness and runtime-versus-knowledge time (report section 9). On branch `v2/temporal-memory`, Phase 3 adds household-level temporal memory (`src/unspoken/memory/`): coverage-aware day summaries, reference and candidate baselines, descriptive change records and journalled approvals, all versioned graph objects with dependency-based revision ([implementation report](docs/v2/temporal-memory-implementation-report.md)). Its parameters are development values, marked unvalidated; it names no cause and computes no risk. It makes no health, safety or care-effectiveness claim. On branch `v2/trace-provisional`, Phase 4 adds TRACE (`src/unspoken/trace/`): exact evidence lineage, on-demand receipts and the UI read contract ([status](docs/v2/trace/phase4-status.md)). On branch `v2/care-decision`, Phase 5 adds care decisions (`src/unspoken/care/`): RECORD, REVIEW, URGENT_VERIFY, COVERAGE_LOST and ABSTAIN under a synthetic policy, versioned care cases with an authorised lifecycle, sandbox notifications, synthetic authority grants, placement-verification provenance, and revision of decisions when their evidence changes ([implementation report](docs/v2/care/phase5-implementation-report.md)). On branch `v2/hypothesis-intelligence-provisional`, Phase 6 adds `src/unspoken/hypothesis/`: six competing hypothesis families per observed change, each a two-part proposition (the factor was present; it explains the change) with applicability, typed evidence, conflicts, knowledge gaps and conservative source-independence analysis, plus a deterministic next-best-evidence recommendation with hard constraints, Pareto dominance and explicit abstention. No probabilities, scores or diagnoses; rules are unvalidated development rules ([implementation report](docs/v2/hypothesis/phase6-implementation-report.md)). The sections below follow the hackathon's README template and say plainly which parts are still empty.

## Use case

An observability-aware, temporally versioned evidence and decision graph ([docs/main/unspoken-intelligence-spec-v0.2.md](docs/main/unspoken-intelligence-spec-v0.2.md)); technical review and plan in [docs/v2/](docs/v2/README.md).

| | |
|---|---|
| Implemented and verified (synthetic data) | Ingest contract `unspoken.ingest/1`; per-release time bases; append-only hash-chained journal with crash recovery; write-layer validation; Relate store and SQLite comparison store with matching content and query results; as-of reads with a read log; revision-task queue; authorisation gateway; household isolation; withdraw consent; crash-safe erasure; export gate; holdout guard |
| Implemented with limitations | Authorisation is in-process and actors are not authenticated; erasure is checked on the active files only and is enabled for synthetic stores only; the holdout guard is a voluntary path check |
| Implemented on development branches, provisional (synthetic data) | Observability and coverage reasoning; household-level temporal memory; TRACE lineage and receipts; care decisions under a labelled synthetic policy, care-case lifecycle, sandbox notifications (nothing sent) and belief revision; competing hypotheses, evidence independence and next best evidence (unvalidated rules) |
| Phase 7 branch, awaiting Gate 3 review (synthetic data) | Scientific knowledge registry in its own Relate store, with review, conflicts and pinned releases; science-informed hypotheses, evidence requirements and NBE (context only, never evidence); general What-if over isolated in-memory branches; self-audit; capability planning; same-subject comparable episodes; synthetic label-provenance audit; frozen connected-context evaluation; judge artifact ([Phase 7 docs](docs/v2/phase7/), [capability ledger](docs/v2/phase7/capability-ledger.md)) |
| Planned, not implemented | Resident-level attribution, escalation rules, an HTTP bridge for the frontend, real-data adapters, the user interface (separate owner) |
| Blocked for real data and deployment | Real research-data ingestion, household deployment, and any clinical or caregiving effectiveness claim ([readiness gate](docs/v2/review/foundation-readiness-gate.md)) |

What exists today is the prior work this entry builds on. Unspoken used public CASAS smart-home recordings, a preregistered protocol, a locked holdout set and a one-time final evaluation. Its headline result is *no conclusive evidence of benefit beyond simple task-and-time baselines*. It is not a clinical or monitoring tool. See [UNSPOKEN_RESEARCH_README.md](UNSPOKEN_RESEARCH_README.md) for the full release notes and [docs/prior-work.md](docs/prior-work.md) for what is prior work and what is new.

## How it uses Relate

- Mode: **single file** (`.rl`) for every store the code creates; in memory in some tests. Directory mode opens, but erasure refuses it because compaction is not validated there.
- Why this mode: one process owns each store (Relate allows one writing connection per process), and erasure rewrites the store into a fresh file, which needs a single file.
- What the graph models: dataset releases, households, participants and platforms as subject scopes; channels; versioned observations, coverage windows and context facts with event, valid, known-at and recorded times; source records; reference labels in a separate partition; tombstones; and the declared vocabulary for derived assessments and decisions, with dependency and version edges kept acyclic by the write layer. Schema: `src/unspoken/store/schema.py`.

Relate is the authoritative store (`src/unspoken/store/relate_store.py`). SQLite (`sql_store.py`) is a comparison store holding the same information, built only by replaying the journal, so every result can be checked across two engines. The capability spike that shaped this ([spikes/relate/](spikes/relate/relate_capability_spike.py), [findings](docs/v2/relate-capability-spike.md)) is unchanged.

One constraint is already fixed. Participant-level and household-level records were deliberately withheld from the public release ([RELEASE_EXCLUSIONS.md](RELEASE_EXCLUSIONS.md), [PRIVACY_DISCLOSURE.md](PRIVACY_DISCLOSURE.md)), and the contest rules say not to use Relate with sensitive data. Any graph built here will use only material that is already public in this repository (aggregates, protocol and provenance records, the rounded public demo, invented synthetic scenarios) or new synthetic data.

## Setup and run

**V2 foundation (synthetic data only):** Python 3.11 or later.

```bash
python3 -m venv .venv && .venv/bin/python -m pip install -e '.[dev]'   # relate-db==1.6.0, plus jsonschema==4.26.0 for the tests
# (or: pip install -r requirements-v2-dev.txt). The test suite needs the `dev` extra: test_science_engine,
# test_gate2_gaps, test_phase6_completion and test_investigation_lifecycle import jsonschema.
.venv/bin/python -m unittest discover -s tests/v2                 # 218 tests (126 foundation, 52 observability, 20 closure, 20 memory)
.venv/bin/python tests/v2/mutation_check.py . --jobs 4            # 68 mutants, full suite per mutant (integration gates)
.venv/bin/python tests/v2/mutation_check.py . --targeted --only MEM   # mapped tests first, full suite on a miss
.venv/bin/python -m unspoken.observability.demo                   # synthetic observability walkthrough
.venv/bin/python -m unspoken.memory.demo                          # synthetic multi-day memory walkthrough
```

Verified on macOS (arm64) with Python 3.11, 3.12, 3.13 and 3.14 on 2026-12-09 ([test results](docs/v2/review/foundation-test-results.md)); the observability additions were run on Python 3.14 only. Linux has not been tried; Windows is not supported (POSIX file locks).

**Phase 7 (branch `v2/science-whatif-intelligence`):** run on macOS 15 (arm64), Python 3.14.0, relate-db 1.6.0.

```bash
UNSPOKEN_TEST_STORE=memory .venv/bin/python -m unittest discover -s tests/v2     # in-memory Relate first
.venv/bin/python tests/v2/make_phase7_judge.py var/judge                          # persistent judge stores, scenarios A-F, contract examples, queries, manifest
.venv/bin/python tests/v2/eval_connected_context.py var/cc-results.json           # frozen connected-context evaluation
.venv/bin/python tests/v2/eval_backend_comparison.py var/backend.json             # bounded Relate vs SQLite-comparator check
```

Judge artifact: [docs/v2/phase7/judge-artifact.md](docs/v2/phase7/judge-artifact.md). Gate 3 review boundary: [docs/v2/phase7/gate3-review-boundary.md](docs/v2/phase7/gate3-review-boundary.md).

**Relate capability spike:** install `spikes/relate/requirements.txt` into a virtual environment and run `spikes/relate/relate_capability_spike.py`; the recorded output is `spikes/relate/spike-output.txt`.

**Prior work:** the Level-1 public check of the research release. It needs Python 3.14 and the V1 dependencies (a separate environment from the V2 one), and no data, key or network after install.

```bash
python3.14 -m venv .venv && .venv/bin/python -m pip install -r requirements-lock.txt
.venv/bin/python public_verify/verify_public.py
```

`requirements-lock.txt` pins package **versions** (`==`), not package hashes: it has no `--hash` entries,
so `pip install --require-hashes` does not apply. The file itself is locked by its SHA-256 in
`RELEASE_MANIFEST.json`. Last run: PASS 21 on the Gate 3 target `eb6d95d` (2026-12-11, Python 3.14.0,
macOS arm64, a fresh environment from this lock); output in `docs/v2/review/gate3-evidence/v1-pass21-eb6d95d.log`.

Expected ending: `RESULT: PUBLIC LEVEL-1 CHECKS PASSED; LEVEL 2/3 CHECKS LISTED ABOVE WERE NOT EXECUTED`. This was run on the baseline commit on 2026-12-09, and again after the V2 foundation review, and ended with that line both times (21 checks passed; the rest are listed by the script as not run or unavailable, with reasons). It reports "235 files" for the manifest's 236 entries, a counting quirk in the locked script; all 236 match.

No API key is needed for anything in this repository at present. The historical LLM comparison in the prior work used the Anthropic API; it is closed and is not re-run by the check above.

## Where the data lives

**No store is committed, and none should be.** Stores and journals are created at run time under `var/` (git-ignored as a whole) or in temporary directories by the tests, as `<name>.rl`, `<name>.journal` and lock files, plus `<name>.db` for a SQLite comparison store. A test fails if any store file is ever tracked. The only committed V2 data is hand-written synthetic fixtures: `fixtures/synthetic/kitchen-morning/` (17 records) `fixtures/synthetic/observability-day/` (17 records) and `fixtures/synthetic/memory-days/` (239 records).

Prior-work data already in the repository: aggregate result files under `data/` and `results/`, the rounded public demo and aggregates under `longitudinal/public/`, and invented scenarios under `trace-synthetic/`. Raw CASAS data is not redistributed.

## Prior work and what is new

| | |
|---|---|
| Source repository | https://github.com/ys3508/Unspoken (public research release) |
| Baseline commit | `3a57d4d9e5d4895862b9c485d4becc6b28389d17` (2026-12-06), tag `unspoken-baseline` |
| New in this repository | `git log unspoken-baseline..HEAD` |

Full account: [docs/prior-work.md](docs/prior-work.md).

**Disclosure added after the baseline.** On 2026-12-09 an external research tool computed pooled aggregates over all session files of the scripted CASAS dataset, which include the original study's holdout persons. No model was fitted and no original result is changed. The record is [docs/v2/holdout-exposure-disclosure-2026-12-09.md](docs/v2/holdout-exposure-disclosure-2026-12-09.md).

## Tools and AI use

- **Relate capabilities used:** single-file stores; explicit multi-statement transactions with rollback; graph types for relationship endpoints; key, uniqueness, existence and type constraints (checked again whenever a store is opened); zoned, local and date temporal types with range indexes; reverse-impact traversal over dependency edges (one-hop queries iterated in the application; variable-length paths in the test suite's audit queries); plan-time statement classification (`Connection.classify`) to keep raw queries read-only. The spike also exercised directory stores and quantified path patterns.
- **Third-party tools and data in the prior work:** Python 3.14, NumPy, SciPy, scikit-learn and the Anthropic SDK (pinned in `requirements-lock.txt`); CASAS public datasets (not redistributed).
- **AI tools:** the prior work was developed with substantial help from AI coding assistants. This repository was set up and the V2 foundation implemented with Claude Code; the foundation was then independently audited and corrected by Devin ([docs/v2/review/](docs/v2/review/)). Details are in [docs/prior-work.md](docs/prior-work.md).

## Licence

Code: MIT ([LICENSE](LICENSE)). CASAS source data and the derived data files under `data/` are CC BY 4.0 (Diane Cook, CASAS, Washington State University). Media notes and attribution are in [UNSPOKEN_RESEARCH_README.md](UNSPOKEN_RESEARCH_README.md#data-and-licences) and `longitudinal/public/ATTRIBUTION.txt`.
