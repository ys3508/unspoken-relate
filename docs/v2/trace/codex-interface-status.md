# Interface status for the product UI (Codex)

Authoritative as of branch `v2/hypothesis-intelligence-provisional` (the commit that adds this file). It supersedes any earlier note. Everything is synthetic and provisional.

## What exists, and what does not

| Layer | Status |
|---|---|
| Read API | **Implemented as a Python API**: `unspoken.trace.api.ReadAPI`. Every method returns a JSON-serialisable envelope `{"contract", "kind", "synthetic", "data"}` or an error envelope |
| Commands (writes) | **Implemented as ingest records** offered to the journal (`Ingestor.offer`). The revision worker derives every new version. See `docs/v2/care/command-interface.md` |
| HTTP service | **Not implemented.** There is no deployed backend, no HTTP route, no authentication. An HTTP layer would wrap `ReadAPI` and `Ingestor.offer` one to one; it remains to be built |
| Real notifications | None. Notifications are sandbox records only |

## Versions

- Read contract **`unspoken.read/0.3-provisional`**, schema `schemas/read-0.3-provisional.schema.json`. It is validated with `jsonschema` (draft 2020-12) against every example by `tests/v2/test_gate2_gaps.py`. The dev dependency is listed in `requirements-v2-dev.txt` and `pyproject.toml [dev]`.
- Ingest contract **`unspoken.ingest/1`**, schema `schemas/ingest-1.schema.json`. This schema now also states which fields each `request_kind` and each care `event` requires or forbids. These are the same tables the Python contract checks.
- Graph schema **`unspoken-graph/6`**:
  - `/3` added the Phase 5 care labels;
  - `/4` added the Gate 2 case fields and states;
  - `/5` added the Phase 6 hypothesis labels;
  - `/6` added coverage and independence verification and evidence requests (Phase 6 completion).

  Synthetic stores rebuild from the journal.

## Endpoints (all Python `ReadAPI` methods)

| Method | Returns | Examples |
|---|---|---|
| `capabilities()` | What is implemented, what is not, and the freshness states | 01 |
| `memory_objects(grant, request, scope, as_of=None)` | Day summaries, baselines and change records | 02, 10 pending, 14 historical |
| `receipt(grant, version_id, scope)` | TRACE receipt of one exact version (memory, care, hypothesis, recommendation) | 03, 04, 11, 12, 13, 15, 18, 25, 33, 34 |
| `lineage(...)`, `explain(...)`, `coverage(...)`, `monitoring_summary(...)` | Exact lineage; evidence by role; observability | 05–08 |
| `shared_ancestry(grant, version_ids, scope)` | Pairwise overlap | 09 |
| `care_view(grant, care_request, scope, as_of=None)`, `care_case_history(...)`, `care_policy(...)` | Phase 5 care | 20–24, 26 |
| `hypotheses(grant, change, scope, as_of=None)`, `hypothesis_history(...)` | Phase 6 hypotheses and next-best-evidence recommendation | 27–38, 41, 42 |
| `evidence_requests(grant, change, scope)` | Evidence requests on one change: state, history, exact recommendation acted on, exact evidence supplied; `is_evidence: false` always | 39 pending, 40, 45 receipt |
| `care_view(...)` under `synthetic-care@0.3`, `care_policy("synthetic-care", "0.3")` | Care reading verified coverage and functional evidence directly | 43, 44 |

## Changes the UI must handle (since 0.2)

**Care cases**
- **New state:** `CANCELLED_ADMINISTRATIVELY`. It is a reviewed cancellation. Never show it as resolved, verified or safe.
- **New fields:**
  - `unresolved_reason`: `verification_scope_narrower_than_case`, `verification_inconclusive` or `verification_lapsed`;
  - `reopen_rule` and `reopen_evidence_ids`;
  - `cancel_reason` and `cancel_evidence_ids`.
- **Renamed obligation:** `urgent_verification_outstanding` (formerly `urgent_verification_unresolved_escalation_rule_pending`). Under a policy with no escalation route it comes with `escalation_rule_pending`.
- **UNRESOLVED is not closed work.** An `UNRESOLVED` `URGENT_VERIFY` case still carries `urgent_verification_outstanding`, and the Phase 6 recommendation keeps it first. Render it as open urgent work.

**Care commands** (ingest `care_event`)
- `follow_up_verification`;
- `escalate`: synthetic, sandbox only, and only where the policy names a route (`synthetic-care@0.2`);
- `administrative_cancel`: needs a listed `reason` and `evidence_ids`, which are exact version ids from the same household.

**Care receipts** now report real fitness through `ReadAPI.receipt`: `current`, `pending_revision`, `stale` or `superseded`. Before, every care receipt said `unknown` (G2-T09).

**Shared ancestry**
- **New fields:**
  - `overlap_status`: `independence_unknown`, `known_shared_evidence`, `known_shared_source`, `shared_coverage_basis` or `no_known_overlap`;
  - `verified_independence`: always `false` at this layer.
- `no_known_overlap` is **not** independence.
- **Erased inputs:** a lineage with an erased input is incomplete, and the pair reads `independence_unknown`.
- **Deprecated:** `independent_direct_sources`. Do not display it.

**Phase 6** hypotheses and recommendations: see the Phase 6 rendering rules in `frontend-read-contract.md`.

**Phase 6 completion (additive within 0.3; graph `/6`)**
- New endpoint `evidence_requests`. A request is a lifecycle record, never evidence. Show `fulfilled_by` as "supplied", not as support.
- Hypotheses: H5 can now be `independently_verified` (authorised impairment finding) or `contradicted` (verified placement **and** confirmed coverage). Verified placement alone stays `unresolved` (`placement_verified_coverage_unverified`). An authorised but unverified functional observation now shows as an `unverified` contribution with an `unverified_context` gap (it was an exclusion).
- Independence: a pair may read `verified_independent` with a `verification_id`; `independence_claimed` can now be `true` (only when every pair across groups is verified). `verified_pairs` lists them.
- Care `synthetic-care@0.3`: rules `coverage_verified_impaired` (COVERAGE_LOST) and `authorised_functional_observation` (REVIEW). Neither touches `URGENT_VERIFY`.
- New ingest commands: `coverage_verification`, `independence_verification`, `evidence_request` (see `docs/v2/care/command-interface.md`).
- Still no HTTP service: all of the above are Python `ReadAPI` methods and ingest records.

## Pending and historical reads (unchanged rules)

- **Current reads** (`as_of` absent) show values only for `current` objects. Objects that are `pending_revision`, `stale` or `superseded` carry their freshness and **no values**.
- **Historical reads** (`as_of` given) return the versions known by that time. They are labelled historical, with today's standing alongside and never mixed in.
- **Receipts** of a non-current version show `historical_conclusion` and never `conclusion`. `reproducibility` says whether the journal still supports recomputation; after an erasure it reads `not_reproducible:evidence_erased` or `not_verified:journal_entries_redacted`.
- **Refused reads:** an erased or withdrawn household is refused (`access_denied`), for current and historical reads alike. Error envelopes carry no content.
