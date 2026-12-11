# Frontend compatibility handoff: Gate 3 corrections (G3-08, G3-09)

For: Devin Session 2 (frontend product completion). From: backend (Claude Code).

## Exact backend

| What | Value |
|---|---|
| Repository | `ys3508/unspoken-relate` |
| Branch | `v2/phase8-backend` |
| Contract and source of the change | `9637e3e36182555488adc217307038dade1ce889` |
| Engine correction it carries | `fae6a2b0451bff6af43084a3345e9e057b0592f7` (`v2/gate3-corrections`), cherry-picked as `72a1f56` with `-x` |
| Gate 3 status | G3-08 and G3-09 closed by Devin (Update 8, `a5ef25e`); Gate 3 is **CONDITIONAL PASS**, not PASS |
| Contract | `docs/v2/phase8/backend-contract.md` (section "POST reads", privacy paragraph) |
| Read schema | `schemas/read-0.3-provisional.schema.json` (`$defs.lineage`, `$defs.receipt`) |
| TRACE read contract | `docs/v2/trace/frontend-read-contract.md`, `docs/v2/trace/receipt-contract-draft.md`, examples in `docs/v2/trace/examples/` |

Contract families are unchanged (`unspoken.api/1`, `unspoken.read/0.3-provisional`). The field
changes below are inside the provisional read family.

## Changed response fields

| Field | Where | Before (`eb6d95d`) | Now | What the UI must do |
|---|---|---|---|---|
| `inputs_not_available_to_caller` (integer ≥ 0) | `read/lineage` | `withheld_outside_scope` (count) and `unavailable` (ids) | one count, no ids | Show "N inputs are not available to you". Never say why, and never draw them |
| same | `read/receipt` → `missing_disputed_unavailable` | `unavailable_inputs` (ids), `withheld_outside_scope` | one count | same |
| same | every `graph/*` result | not present | present | same |
| `complete` (boolean) | every `graph/*` result | false only when a limit cut the walk | **also false when `inputs_not_available_to_caller > 0`** | Never present a graph as complete unless `complete` is true. `truncated` says which limit, if any |
| `lineage_access` | `read/receipt` | `complete` / `incomplete` | the same, now also `incomplete` for unavailable inputs | Say "the record behind this is incomplete for you" |
| `reproducibility` | `read/receipt` | 4 values | adds `not_reproducible:inputs_not_available` | Never claim reproducible unless the value is `reproducible_from_journal_prefix` |
| `lineage_complete`, `overlap_status` | `read/shared_ancestry`, `graph/shared_ancestry` | — | `false` and `independence_unknown` when any input is unavailable | Say independence is unknown. Do not say "independent" |
| node `state` | `graph/lineage` | `present`, `stale`, `erased`, `unavailable` | `unavailable` nodes are **no longer returned** | Draw only returned nodes and edges between them |
| `retracted`, `enforced` | `read/science_registry?query=boundaries` (product constraints) | `enforced` true for a retracted constraint | a constraint whose current version is `RETRACTED_OR_SUPERSEDED` has `retracted: true, enforced: false` | Show it as history ("retracted"), never as an active restriction |
| `retracted_boundaries` (list of `{ref, scenario, review_status}`) | the `science_context` recorded on hypotheses and recommendations (`read/hypotheses`, `graph/scientific_context`) | absent | present only when a retraction exists | List as historical references, separate from `boundary_details` / `cited` (the current basis) |
| `result.allowed` | `read/inference_check` | blocked by a retracted constraint | not blocked by it | Use the backend's answer as is |

Unreviewed constraints (`IMPORTED_UNREVIEWED`) and constraints awaiting reconciliation
(`NEEDS_RECONCILIATION`) stay `enforced` when applicable. Show them as current restrictions with
their review status. Historical (`as_of`) reads still show the boundary that applied then.

## Errors

| Situation | HTTP | Code | UI |
|---|---|---|---|
| An id of another household, or an id that does not exist | 404 | `not_found_in_scope` | One message, e.g. "Not found in this household". The two cases are byte-identical; never offer a different message, retry or hint |
| A household the actor holds no grant for (real or unknown) | 403 | `scope_not_granted` | A real refusal: "You do not have access to this household" |
| Any other 403 | 403 | engine code | A real refusal: the service no longer turns refusals into 404 |

Affected endpoints for the 404 rule: `read/lineage`, `read/receipt`, `read/explain`, and every
`graph/*` operation (`lineage`, `expand`, `dependants`, `version_history`, `scientific_context`,
`observability_path`, `revision_compare`, `shared_ancestry`, `historical_compare`).
`graph/hypothetical_diff` takes a What-if operation, not an id.

## Added after `9637e3e`

- `GET /api/1/capabilities/availability?scope=<id>[&at=<time>]`: per kind and capability,
  `implemented`, `authorized` (`basis`, `reason`, `operations_held`), `prerequisites`
  (`not_evaluated` when not authorized) and `eligible`. Show them separately: "not built",
  "not permitted for you", "nothing to act on yet" and "available" are different messages. Route
  name `capability_availability` in `GET /api/1/capabilities` → `routes`.

- Time-window reads (`observation_assessment`, `assessment_history`, `coverage`,
  `monitoring_summary`) now work over HTTP. Before this they all answered 400 `ambiguous_time:start`.
  Send zoned ISO times; `+01:00` may be sent unencoded. A time without a zone is 400
  `time_without_zone`; an inverted window is 400 `bad_window`.

## Current backend for integration (`2e0f93a`)

Integrate against `v2/phase8-backend` at `2e0f93a535285de881a3e5fa77c607b6e4ca6bcb`. Since
`9637e3e`, the changes are the two additions above plus evidence. No other response field changed.

**Four-way parity: the browser leg.** Each row of `docs/v2/phase8/parity/parity-matrix.json` has an
`http` request (method, path, body).
- To pass, the frontend replays every row against one live session (actor as given) and hashes
  what it received. It removes `generated_at` everywhere, serialises with sorted keys, and takes the
  SHA-256 of `data`; for the two science rows, of `data.result`. That hash must equal the
  service's answer to the same request in the same session.
- Hashes are per session. Derived records carry `computed_at`, so compare within a session, not
  against the recorded hashes.
- Report a mismatch with the row's `scenario`; do not patch the data.

**Demonstrations.** `docs/v2/phase8/demos/` holds seven recorded interactions, with requests and
answers, that the UI can present.
- Each is labelled `authoritative`, `hypothetical` or `historical`. Keep the label visible. A
  hypothetical result must never be shown as the household's state.
- `not_supported` lists comparisons the engine does not offer. Do not build them in the browser.

**The Gate 3 judge artifact is not a frontend input.** The corrected judge archive (`fae6a2b`) is
local and unpublished. The UI reads only the service.

## Not allowed in the frontend

- Rebuilding unavailable nodes, ids or edges from other reads, caches or earlier sessions.
- Any wording or styling that separates "belongs to another household" from "does not exist".
- Turning a 403 into "not found", or a 404 into "no access".
- Deriving scientific restrictions, independence or completeness in the browser. Show the
  backend's fields.
- Keeping a graph result after the actor, session or household changes. A response that arrives
  for an earlier actor or session must be dropped.

## Startup (reproducible)

```bash
python tests/v2/make_phase8_bundle.py <bundle-dir>
```

```bash
PYTHONPATH=src python -m unspoken.http.server --bundle <bundle-dir> --allow-origin http://localhost:<frontend-port>
```

Add `--mode persistent --data <data-dir>` for a durable store (crash recovery, `/ready` reports
`recovery`). Environment: Python 3.14, relate-db 1.6.0, jsonschema 4.26.0. Synthetic data only.
`GET /api/1/capabilities` lists what this build serves.

## Backend tests that pin this contract

- `tests/v2/test_phase8_service.py`:
  - `GraphWithholding` (foreign and nonexistent ends byte-identical; limits unaffected);
  - `ServiceReads.test_another_households_id_is_indistinguishable_from_a_missing_one`
    (all graph operations, `lineage`, `receipt`, `explain`);
  - `ServiceReads.test_a_retracted_boundary_is_served_as_history_not_as_a_restriction`.
- `tests/v2/test_gate3_privacy.py` (engine), `tests/v2/test_science_engine.py` `RetractionSemantics` (engine).
