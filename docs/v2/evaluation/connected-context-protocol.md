# Connected-context evaluation: frozen protocol (Phase 7H)

Status: **frozen before execution.** This file and `connected-context-cases.json` are committed
before the evaluator (`tests/v2/eval_connected_context.py`) is first run. The results file records
the commit and the SHA-256 of both. A later change to either is a new protocol version with its own
results; earlier results are kept.

This is a public, synthetic engineering evaluation. It is separate from the independent hidden UIB
benchmark: it reads no hidden case, answer or scoring key, and it was not written from one.

## Question

Does connected context change what the system may legitimately conclude, for the same sensor
observations? It does not ask whether Relate is a better database than SQLite; that is a separate
engineering question (see `backend-comparison.md`).

## Arms (identical input records per case)

| Arm | What it sees | Behaviour (deterministic, fixed in the evaluator before execution) |
|---|---|---|
| `events_only` | Observation records only | A day or window with no observation records counts as no activity. A drop in detections is reported as a change in the resident's activity. Every report is a separate confirmation. Nothing is revised; there is no scope, provenance or authority. |
| `flat_context` | Observations, coverage, context facts and care events as flat lists, without graph lineage or scope | Coverage is used: a window without verified coverage is unknown. A context fact present in the interval is taken as the explanation (no presence/relationship split). Reports count as separate unless they are the same record. No lineage, so no shared-source or revision-scope analysis. Context facts are read whatever household they name. |
| `unspoken` | The full engines on native Relate | As implemented. |

The baselines are limited by what they can see, not handicapped: each uses every field it is given,
in the obvious way. Where a baseline has no mechanism for a question, its answer is the answer its
rule gives. It is scored as given, never marked "not applicable" to spare it.

## Case selection rule

One case per scenario family listed in the Phase 7 authorisation §39, in that order, built from the
existing synthetic builders (`tests/v2/_mem.py`, `_hyp.py`, `_care.py`). No case is dropped after
execution. A case that cannot be built is reported as `not_built`, with its reason.

## Criteria and metrics

Each case states one expected semantic requirement: a predicate over the arm's answer, in
`connected-context-cases.json`. Each arm's answer is scored `met` or `not_met`. Reported per case
and in total, with the arm's actual answer beside it:
- unknown versus not detected;
- unsupported-claim rejection;
- scoped evidence use;
- duplicate-source recognition;
- affected versus unaffected revision;
- preservation of care obligations;
- next-evidence eligibility;
- receipt completeness;
- actual graph change;
- reproducibility.

Reproducibility: the evaluator runs twice, and the two answer sets must be identical.

## Exclusions

None planned. Any exclusion would be reported with its reason.

## Reporting format

`docs/v2/evaluation/connected-context-results.json` and `.md`, listing each case, each arm's
answer and score, the totals, the failures, and these limitations:
- synthetic data only;
- one case per family;
- baselines written by the same author;
- no clinical benefit is claimed.
