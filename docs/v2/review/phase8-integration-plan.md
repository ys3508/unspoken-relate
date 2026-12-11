# Frontend audit reconciliation and Phase 8 integration plan

Date: 2026-12-09. Author: Devin (independent reviewer). Docs only: no frontend or backend code is changed. Phase 8 implementation ownership follows §8. I will not accept modules I implement myself.

## 1. Corrected audit reconciliation

Verified by `git merge-base --is-ancestor` and by reading content through git; Claude Code's worktree was not touched.

| Fact | Evidence |
|---|---|
| Gate 2 review (`c7ee031`) is already integrated | It is an ancestor of `v2/gate2-integration` `6ba48a0`, of Phase 6 `v2/hypothesis-intelligence-provisional` `2a86aac`, and of Phase 7 `2c5102b`. **It must not be merged again.** My frontend audit's step "integrate `v2/gate2-review`" is withdrawn |
| Phase 7 delivery | `v2/science-whatif-intelligence` at `2c5102b`. It exists **only locally**, in Claude Code's worktree, and is **not on `origin`**. Its ancestry: `2a86aac` (Phase 6) → … → `2c5102b` |
| Read contract at Phase 7 | **`unspoken.read/0.3-provisional`** (`trace/api.py:35`, `schemas/read-0.3-provisional.schema.json`), not 0.2. The frontend pins 0.1 (FE-02 stands, with target 0.3 or later) |
| Graph schema | `unspoken-graph/7`; schema-6 stores are refused and rebuilt from the journal |
| Phase 7 product contract | `docs/v2/phase7/frontend-contract-phase7.md`, `unspoken.phase7/0.1-provisional`: **Python-level only**. "HTTP bridge: not implemented in Phase 7", "Deployed endpoint: none" |
| `ReadAPI` coverage | Exposes observability, memory, lineage, shared ancestry, receipts (with `scientific_context`), care, hypotheses and evidence requests. **Science and What-if are not in `ReadAPI`**: `FUTURE = ("scientific_evidence", "what_if")`. They are callable only as module functions (`science.registry/reasoning/governance`, `whatif.engine.what_if`, `audit.selfaudit`, `audit.labels`, `capability.planning`, `memory.episodes`) |
| What-if families | The capability ledger lists **11 operation kinds** (C09). The authorised scope said 10; reconcile the naming in Gate 3 |
| Frozen target | **Not yet frozen.** Claude Code is preparing a privacy-safe release candidate. Every contract item below is provisional until that freeze |

Audit findings after reconciliation: FE-01 (no bridge) stands, and is confirmed by Phase 7's own contract. FE-02 now targets read 0.3, plus the phase7 contract for science and What-if. FE-03 (stale "care not implemented" text) stands. FE-04 (pre-Phase-5 snapshots) stands. FE-05 (no command binding) stands. FE-06 stands.

## 2. Gate 3 is kept separate

Gate 3 is the independent acceptance of the Phase 6–7 backend, including R28–R33, against the frozen release candidate. It does not wait for Phase 8. Phase 8 has its own integrated-product acceptance gate (§9).

## 3. Phase 8 engineering plan

### A. Versioned API and contract engineering
- **One versioned HTTP contract, `unspoken.api/1`.** Each read endpoint returns the existing envelope unchanged (`contract`, `kind`, `synthetic`, `data`). The read payload contract stays `read/0.3+`, which keeps the Python and HTTP layers in lockstep.
- **Promote science, What-if, self-audit, label audit, capability planning and episodes into `ReadAPI`, or into a sibling `ProductAPI`, inside the engine package (backend owner).** The bridge must call engine methods, never reassemble module functions. This is a contract change, and it is required before the bridge.
- **Commands are journalled ingest records only:** care events, evidence requests and their outcomes, baseline approvals, science adoption. Each is validated by the existing `records.validate` and ingest checks. The bridge adds no business rule.
- **Schemas** for every request and response (JSON Schema, generated from code where possible); contract tests in CI; explicit deprecation notes.

### B. Application service and thin HTTP bridge
- **Layering.** `unspoken.service` (application service: session registry, engine wiring, command dispatch) sits under `unspoken.http` (transport: routing, serialisation, errors only). Both live in the backend repository and are owned by the backend owner.
- **The engine is called directly in process.** One worker thread per session store, respecting Relate's thread affinity and single writer.
- **Error model.** The existing `AccessDenied`, `ContractError`, `SchemaViolation` and refusal outcomes map to typed HTTP errors, never to empty data. `pending_revision`, `stale`, `superseded` and `unknown` pass through unchanged.

### C. Sessions, authorisation, privacy, concurrency and isolation
- **Session.** One isolated synthetic store per session, built from a release-pinned fixture journal (in-memory Relate), with an opaque token, an expiry and a reset (discard and rebuild). No session can see another's store.
- **Authorisation.** A session holds a synthetic actor set (caregiver, clinician, researcher, offline scorer) and selects one explicitly. Gateway grants are issued by the service, never by the client. The label partition is reachable only as the offline scorer. Synthetic identity is labelled as unauthenticated in every response.
- **What-if.** Runs through `whatif.engine` in its own branch store. It never writes to the session store (origin `WHAT_IF` is refused by actual stores). Reports carry `hypothetical_records` with their `whatif_basis`.
- **Concurrency.** Per-session serialisation, a bounded worker pool across sessions, and the revision worker run synchronously after each command so a read never sees a half-revised chain.
- **Privacy.** Synthetic only. No real data path. Erasure and withdrawal commands remain available and act on the session store.

### D. Full integration of every approved capability
See the §4 mapping. No capability is dropped or stubbed. Each row needs a live endpoint, a UI, and an end-to-end test (§7).

### E. Graph-native interactive investigation
- **Graph queries as typed endpoints, not raw Cypher.** Operations: lineage from a version, expansion by typed role edge, shared ancestry, dependants (reverse impact), version history, and revision compare (two versions' lineage diff). All are scoped by the session grant.
- **Revision compare** is computed server-side from stored versions. The UI only renders the diff.

### F. Human-centred product and interaction quality
- Keep the existing visual system, typography, the graph visualisation and the uncertainty language.
- **Three densities on one design system:** caregiver (decisions, cases, plain language), investigator (hypotheses, NBE, TRACE), researcher (registry, replay, what-if, audits).
- Every value shows its freshness. Withheld values stay visibly withheld. Fixture or snapshot sources are labelled; production views never fall back to them.

### G. Reproducible deployment engineering
- **Container image** built from a pinned commit and the release bundle (journals and science release, with `RELEASE-SHA256SUMS`). Health and version endpoints report commit, contract and graph schema.
- **Hosting:** a long-running container (Relate needs a process; static hosting cannot work), with a minimum of one instance. The static site points at the bridge base URL by configuration. GitHub Pages remains documentation and history only.
- **Local reproducibility:** one command starts the bridge and the site with the same release bundle, for judges and reviewers.

### H. End-to-end product verification
- **Layers:**
  - engine tests (existing);
  - service tests (session isolation, command-to-journal, revision completion);
  - HTTP contract tests (schema-validated responses for every endpoint and error);
  - UI end-to-end tests (browser) over a live bridge, for every row of §7;
  - adversarial tests: cross-session and cross-household access, stale or pending rendering, what-if leakage, refusal disclosure.
- Targeted mutants for the service and bridge rules (isolation, grant issuance, error mapping).

### I. Independent integrated-product acceptance
A separate reviewer (not the implementer) runs the §7 matrix on a frozen integrated commit and its deployed instance, with release screening and V1 integrity.

## 4. Capability-to-interface mapping

"UI now" refers to the deployed `9afbf90`. "Contract" is the Phase 7 interface the bridge must expose; "API" means an engine-level method must exist first (A).

| Capability | UI now | Contract (engine) | Missing | Interaction | Authorisation | E2E acceptance |
|---|---|---|---|---|---|---|
| Household observability | Overview (0.1 snapshot) | `ReadAPI.observation_assessment/coverage/monitoring_summary` | bridge, 0.3 | room and channel coverage, segments, reasons | engine or caregiver grant, household scope | live values equal the engine call; withheld shown as withheld |
| Living memory and baselines | Memory (snapshot) | `memory_objects`, approvals via journalled request | bridge; approval command UI | construct switch; day drill-down; reference vs candidate vs approved | approval needs the `approve_baseline` grant | approval refused without a grant; revised candidate shows its approval inactive |
| Competing hypotheses | Fixture cards | `hypotheses`, `hypothesis_history` (`science_context`, `relationship_scope`) | replace the fixture | H1–H6 with support, contradiction and independence state | investigator grant | no static labels; independence shown as known or unknown, never assumed |
| Next Best Evidence | Disabled | `hypotheses().recommendation` | wire it up | one recommendation with rationale and cost | investigator | recommendation equals the engine's; `no_useful_authorized_evidence` rendered |
| Evidence acquisition and qualification | Disabled | `evidence_requests`; request and outcome as journalled commands | command endpoints | create, track and qualify requests (`UNOBTAINABLE` etc.) | actor grant per operation | command journalled; lifecycle state equals the engine's; refusal not silent |
| TRACE and provenance | Graph (snapshot) | `lineage`, `receipt`, `shared_ancestry` | bridge; graph query endpoints | node select, role filter, receipt panel | scoped grant | exact versions; erased and unavailable shown; no cross-household node |
| Care decisions and lifecycle | "Not implemented" text | `care_view`, `care_case_history`, `care_policy`; care events as commands | UI and commands | case timeline; notification lifecycle kept separate | grants per operation | urgent case not closable by acknowledgement; refusals recorded |
| Selective belief revision | Superseded receipt snapshot | stored versions plus a revision compare endpoint (E) | compare endpoint | before and after, with the trigger | scoped | late evidence revises only dependants; historical version stays readable |
| Scientific Knowledge Graph | Absent | `science.registry.*` (to be in the API) | API promotion, UI | browse claims, sources, reviews, conflicts | researcher | release-pinned; unreviewed items labelled; conflicts visible |
| Scientific reasoning and TRACE | Absent | `scenario_applicability`, `inference_check`, receipt `scientific_context` | API, UI | applicability and boundaries next to the hypothesis | researcher, investigator | `contributes: false` respected; no clinical claim |
| What-if (all 10/11 families) | Fixture, transport off | `whatif.engine.what_if(Operation)` | API, session branch store | choose an operation; actual vs hypothetical side by side | requester grant; refusal and validation shown | branch never alters actual stores; each family exercised |
| Observability self-audit | Coverage snapshot | `audit.selfaudit.self_audit` | API, UI | technical and epistemic gaps; unsupported claims | engine or researcher | equals the engine call |
| Sensor capability planning | Absent | `capability.planning.plan` | API, UI | Pareto frontier with unknown dimensions | researcher | unknowns not hidden |
| Historical and comparable episodes | Superseded snapshot | `as_of` reads; `memory.episodes.comparable_episodes` | API, UI | as-of slider; comparable list | same-subject, authorised | other households never retrieved |
| Label provenance audit | Absent | `audit.labels.label_audit` (offline scorer) | API, UI | lineage of labels | offline scorer only | refused for every other role |
| Researcher workflows | Text only | the above, plus replay | researcher shell | — | researcher purpose | — |
| V2 Home Replay | V1 static replay | `whatif` `horizon_replay` (`reconstructed_replay`) | API, UI | journal-position scrubber | researcher | replay labelled as reconstructed, never as actual history |
| Interactive graph queries and revision compare | Static graph; compare disabled | typed graph endpoints (E) | endpoints, UI | expand, filter, compare | scoped | every edge from the engine; no client-made edges |

## 5. API contract requirements (summary)

- Envelopes stay as they are. The HTTP layer adds only `session`, `request_id` and typed `error`.
- Every list endpoint is paginated. Every read takes an optional `as_of`; reads return freshness per object.
- Commands are POSTs carrying an ingest-record body, and return the journal outcome (`accepted`, `refused`, `quarantined`) plus the resulting revision log.
- What-if is a POST returning a report (`result_kind`); there is no receipt for branch objects (contract 0.1).
- Version endpoint: commit, `read` contract, `api` contract, graph schema, science release id.

## 6. Session and deployment architecture

```
browser (static site, existing design)  ──HTTPS──>  unspoken.http (routing, schema, errors)
                                                      └─ unspoken.service (sessions, grants, command dispatch)
                                                           ├─ session store (in-memory Relate, journal-built, release-pinned)
                                                           ├─ revision worker (synchronous after commands)
                                                           └─ what-if branch stores (discarded per report)
container image: pinned commit + release bundle (SHA256SUMS); /health, /version
```

## 7. End-to-end acceptance matrix

Each §4 row needs three things:
- (1) a schema-valid live response equal to a direct engine call on the same session store;
- (2) a correct UI rendering of its states (`current`, `pending_revision`, `stale`, `superseded`, `unknown`, refused);
- (3) an adversarial check: cross-session, cross-household, withdrawn consent, erased data, a what-if branch leaking into actual history.

Plus product-level checks: a full guided path (caregiver, investigator, researcher), session reset, expiry, and deployment from the pinned image.

## 8. Dependency and ownership matrix

| Work | Owner | Depends on |
|---|---|---|
| Frozen Phase 7 release candidate on `origin` | Claude Code | — |
| Gate 3 independent backend review (incl. R28–R33) | Devin | frozen RC |
| Engine-level API for science, What-if, audits, planning, episodes; graph query and compare methods | Claude Code (backend) | frozen RC; contract agreed with Codex |
| `unspoken.service` and `unspoken.http`, sessions, container | Claude Code (backend/application service) | engine API |
| Frontend integration (0.3+ contract, live client, all §4 UIs, densities) | Codex, in its own branch and worktree | HTTP contract, plus a mock-free dev bridge |
| Snapshot regeneration with provenance (history and documentation only) | Claude Code | frozen RC |
| Phase 8 integrated acceptance | independent reviewer (Devin, for modules Devin did not implement) | frozen integrated commit plus deployment |

## 9. Recommended sequence

1. Push and freeze the Phase 7 RC; run Gate 3 independently.
2. Agree `unspoken.api/1`: engine-level methods, HTTP routes, errors and session semantics.
3. Backend: engine API promotion, then the service, the bridge and the container, each with service and contract tests.
4. Frontend (parallel, after step 2): contract 0.3+, a live client, then capability UIs in §4 order (observability and memory, then TRACE and graph, then care, hypotheses and NBE, then science, What-if, audits and planning, then replay).
5. End-to-end tests over the live bridge; deployment.
6. Independent Phase 8 acceptance.

## 10. Confirmed blockers

- **The Phase 7 RC is not on `origin` and not frozen.** Every contract above is provisional.
- **Science and What-if are not exposed through `ReadAPI`** (`FUTURE`). A bridge cannot invoke them through the engine's read surface without the engine-level API first. Calling module functions from the bridge would put orchestration in the transport layer.
- **Native Relate needs a running process.** Static hosting cannot serve the product. A container host is required; there is no Pages-only alternative.
- **Operation-family count** (10 authorised vs 11 implemented): to be reconciled in Gate 3, not reduced.

No scope reduction is proposed.
