# Unspoken Relate

Entry in preparation for the [Relate by Neo4j Hackathon](https://relate.devpost.com/): a connected-context layer, built with Relate, for Unspoken, a research prototype that studies whether camera-free home sensors can show when an older adult is struggling with an everyday task.

> **Status on 2026-12-09: repository initialized, Relate integration not started.**
> This repository was created from the Unspoken public research release at commit `3a57d4d` (tag `unspoken-baseline`). Everything in it at that commit is prior work. No Relate code, graph or store exists yet. The sections below follow the hackathon's README template and say plainly which parts are still empty. They will be filled in only as the work is done.

## Use case

**Not finalized.** The specific use case for the Relate integration, and which relationships it will model, have not been decided.

What exists today is the prior work this entry builds on. Unspoken used public CASAS smart-home recordings, a preregistered protocol, a locked holdout set and a one-time final evaluation. Its headline result is *no conclusive evidence of benefit beyond simple task-and-time baselines*. It is not a clinical or monitoring tool. See [UNSPOKEN_RESEARCH_README.md](UNSPOKEN_RESEARCH_README.md) for the full release notes and [docs/prior-work.md](docs/prior-work.md) for what is prior work and what is new.

## How it uses Relate

- Mode: **not chosen yet** (in memory | directory | single file)
- Why this mode: not decided
- What the graph models: not decided

Relate is not used anywhere in this repository yet. There is no Relate dependency, no Cypher, and no graph.

One constraint is already fixed. Participant-level and household-level records were deliberately withheld from the public release ([RELEASE_EXCLUSIONS.md](RELEASE_EXCLUSIONS.md), [PRIVACY_DISCLOSURE.md](PRIVACY_DISCLOSURE.md)), and the contest rules say not to use Relate with sensitive data. Any graph built here will use only material that is already public in this repository (aggregates, protocol and provenance records, the rounded public demo, invented synthetic scenarios) or new synthetic data.

## Setup and run

**Relate:** nothing to run yet.

**Prior work (works today):** the Level-1 public check of the research release. It needs Python 3.14 and no data, key or network after install.

```bash
python3.14 -m venv .venv && .venv/bin/python -m pip install -r requirements-lock.txt
.venv/bin/python public_verify/verify_public.py
```

Expected ending: `RESULT: PUBLIC LEVEL-1 CHECKS PASSED; LEVEL 2/3 CHECKS LISTED ABOVE WERE NOT EXECUTED`. This was run on the baseline commit on 2026-12-09 and ended with that line (21 checks passed; the rest are listed by the script as not run or unavailable, with reasons).

No API key is needed for anything in this repository at present. The historical LLM comparison in the prior work used the Anthropic API; it is closed and is not re-run by the check above.

## Where the data lives

**There is no Relate store in this repository yet.** Its path will be recorded here when it exists.

Prior-work data already in the repository: aggregate result files under `data/` and `results/`, the rounded public demo and aggregates under `longitudinal/public/`, and invented scenarios under `trace-synthetic/`. Raw CASAS data is not redistributed.

## Prior work and what is new

| | |
|---|---|
| Source repository | https://github.com/ys3508/Unspoken (public research release) |
| Baseline commit | `3a57d4d9e5d4895862b9c485d4becc6b28389d17` (2026-12-06), tag `unspoken-baseline` |
| New in this repository | `git log unspoken-baseline..HEAD` |

Full account: [docs/prior-work.md](docs/prior-work.md).

## Tools and AI use

- **Relate capabilities used:** none yet.
- **Third-party tools and data in the prior work:** Python 3.14, NumPy, SciPy, scikit-learn and the Anthropic SDK (pinned in `requirements-lock.txt`); CASAS public datasets (not redistributed).
- **AI tools:** the prior work was developed with substantial help from AI coding assistants, and this repository was set up with Claude Code. Details are in [docs/prior-work.md](docs/prior-work.md).

## Licence

Code: MIT ([LICENSE](LICENSE)). CASAS source data and the derived data files under `data/` are CC BY 4.0 (Diane Cook, CASAS, Washington State University). Media notes and attribution are in [UNSPOKEN_RESEARCH_README.md](UNSPOKEN_RESEARCH_README.md#data-and-licences) and `longitudinal/public/ATTRIBUTION.txt`.
