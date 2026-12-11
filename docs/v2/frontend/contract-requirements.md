# Frontend contract requirements (proposal for Claude Code)

From the frontend owner (Devin), for agreement with the backend owner. This lists what the browser must receive, and nothing more. Field names in `code` that are marked *proposed* are suggestions; the backend decides. The engine's own payload contracts (read, receipt, phase7) stay authoritative and are passed through unchanged.

## 1. Transport (what `assets/platform/transport.js` expects)

| Need | Requirement |
|---|---|
| Route table | A published map from route names to paths. The client binds it (`client.bind({api, read, routes})`) and calls nothing that is not listed |
| Version headers | The client sends `Accept-Contract` (its accepted read contracts) and `X-Api-Contract` (*proposed* names). An unsupported major version gets **406** with `error.supported: [..]` |
| Envelope | Every response: `contract`, `kind`, `synthetic` (boolean), `data`, plus `provenance` with the R34 versions (api, read, receipt, phase7, graph_schema, science_release, engine commit, fixture id) |
| Errors | `{error: {code, message}}` with **401** (session invalid or expired), **403** (refused: authorisation, scope, consent, erasure; `code` must not disclose other households), **406**, **409** (command id conflict), **422** (record failed validation, with ingest refusal code), **5xx** |
| Capabilities | `GET capabilities`: `implemented[]`, `not_implemented[]` using the kind names in `assets/platform/capabilities.js` (or a published mapping), plus `provenance` |

## 2. Session

`POST session` → `{token, expires_at, actors: [{actor_id, role, purposes[]}], fixture: {id, sha256}}`; `POST session/actor` selects an actor; `POST session/reset`; `DELETE session`. The token goes in `Authorization: Bearer`. Identity is labelled `synthetic_unauthenticated`.

## 3. Commands (R35, R38)

`POST command` with body `{command_id, kind, record}`, where `record` is an ingest record. The response is `{outcome: accepted|duplicate|rejected|quarantined, refusal?, revision: accepted|pending|completed|failed|retryable|superseded, journal_seq?}`. `GET command_status?command_id=` returns the same. The same `command_id` with the same body returns the stored outcome; with a different body, 409. Bounded inline wait: a request parameter, *proposed* `wait_ms`, capped by the server.

## 4. Per-capability data the UI renders

Every object that can be revised must carry its freshness (`current | pending_revision | stale | superseded | not_fit_for_current_use`), and for historical reads `historical: true` with `current_freshness`.

| Capability | Must include |
|---|---|
| Observability | segments with capability and reasons; verified sub-windows; channels and rooms (ids, labels) |
| Memory | summaries, baselines (stage, activation, `approved_from`), change records, with version ids |
| Hypotheses / NBE | H1–H6 with support, contradiction, independence state (known shared, no known shared, unknown), `science_context`; recommendation including its scientific effect on **candidate eligibility and discrimination** (owner decision: mandatory) or an explicit abstention |
| Evidence requests | lifecycle state, candidate actor, receipt vs qualification vs resolution as separate fields; refusal codes |
| TRACE / graph | `nodes[{id, label, kind, version, state}]`, `edges[{from, to, rel}]`, all in one response; erased and unavailable nodes as nodes with a state, never omitted silently |
| Graph queries (R40) | typed operations: lineage, expand(rel), shared_ancestry, dependants, version_history, scientific_context, observability_path, compare(as_of A, B), hypothetical diff; each with depth and fan-out limits stated in the response |
| Care | cases (state, case_scope, refusals), notifications (separate), policy id, version and hash, case history |
| Revision compare | two version ids, their conclusions, and the triggering change id |
| Science | claims with `source_origin`, `review_basis`, status (candidate or confirmed), conflicts, release id; applicability; inference boundaries |
| What-if (11 kinds) | for each kind, an **operation input schema** (JSON Schema) with *proposed* `x-unspoken-role` annotations on fields (`evidence`, `selection`, `scope`, `source`, `modality`, `position`, `window`, `capability`, `context`, `request`, `outcome`, `sensor`, `time`, `space`). These let the UI pick purpose-built controls (journal scrubber, evidence selector, room picker…) while validation stays schema-driven; report with `result_kind`, actual vs branch summaries, `hypothetical_records[{id, outcome: applied|duplicate|rejected|quarantined}]`, `refused` plus `refusal_reason` |
| Self-audit / planning | gaps (technical, epistemic), unsupported propositions; Pareto candidates with unknown dimensions |
| Episodes / replay | comparable episodes (same subject); replay labelled `reconstructed_replay` with its journal position |
| Label audit | offline-scorer only; 403 for every other role |

## 5. Not needed by the browser

Raw Cypher, grants, journal bodies, and evidence values beyond what each read already returns.

## 6. Frontend status (for the binding step)

Implemented in `frontend/assets/platform/` and unbound: transport, states, commands, capability registry, the 11 What-if definitions, graph model and layout, components. The only remaining steps are binding to the agreed route table and schemas and replacing nothing else.
