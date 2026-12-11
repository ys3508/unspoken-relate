# Independent frontend and deployment readiness audit

Date: 2026-12-09. Auditor: Devin. Read-only: no frontend or backend code was changed. This report is the only file added (branch `v2/frontend-audit`). Formal Gate 3 acceptance waits for the frozen integrated backend.

## 1. Inspected targets

| Item | Value |
|---|---|
| Source | `v2/product-experience` at `9afbf90e628689804fcb075db839552aad9c21ac` |
| Deployment | `gh-pages` at `693b336e472f0fbb3497bcdc547565bf529bb1aa`, served at https://ys3508.github.io/unspoken-relate/ |
| Equivalence | `diff -r` between the `gh-pages` tree and `frontend/` at `9afbf90`: **identical** (78 files) |
| Backend reference | `v2/care-decision` `7c6bbd3` plus the review fixes in `v2/gate2-review` `c7ee031`. The Phase 6 and 7 backends were not yet frozen |

## 2. What actually runs online

Method: source inspection, plus scripted interaction with the live page (all six routes, the investigation tabs, a graph node click), after JavaScript initialisation.

| Category | Evidence |
|---|---|
| **Live engine execution** | **None.** There is no HTTP bridge in any branch: no server, ASGI/WSGI or Flask/FastAPI file anywhere; `trace/api.py` is a Python class. `?source=api` calls `/api/v1/capabilities` and then **throws by design** (`workspace.js:137`: "Live session-scoped routes are not configured"); `v2.js:115` does the same. GitHub Pages serves static files only |
| **Authentic engine-generated snapshots** | `data/v2-trace/*.json` (capabilities, memory objects current and pending, receipts current, superseded and revised, day-summary lineage, monitoring summary). They are checked at load against contract `unspoken.read/0.1-provisional` and the `synthetic` flag (`workspace.js` `valid()`). The overview, Living Memory, the investigation "story" and the evidence graph render from these |
| **Contract drift** | The frontend pins **`read/0.1-provisional`**; the backend publishes **`read/0.2-provisional`** (care, care_case_history, care_policy). The snapshots predate Phase 5. No snapshot contains a care decision, case, notification, policy, hypothesis, Next Best Evidence, scientific or what-if output |
| **Preview / development fixtures (visible after JS)** | Investigation shows a "PREVIEW FIXTURE" badge. The history tab says "This layout is a development UI fixture". Care decision and What-if show "DEVELOPMENT UI FIXTURE" |
| **Hard-coded presentation** | Hypothesis cards "Routine or household change", "Environmental change" and "Sensing limitation" are static HTML ("Prototype labels above demonstrate hierarchy only. They are not probabilities"). They are honestly labelled, but they are not engine output |
| **Unconnected or disabled (visible)** | "Engine-generated hypotheses: Phase 6 interface not available on this branch" (disabled); "Add evidence when command interface is ready" (disabled); "Revision compare · unavailable" (disabled); care decision "No decision returned · PENDING CONTRACT · The current ReadAPI explicitly lists care_decision as not implemented"; "Add evidence · command API unavailable"; What-if "Simulation transport not connected", run button disabled |
| **Interactive graph** | Real: the lineage snapshot renders 48 graph elements. Selecting a node shows its id, depth, roles and recorded time, with an "Open evidence receipt" link. The graph is a static snapshot of one lineage; there are no live graph operations or queries |

All fixtures and unavailable features are **labelled honestly**; I found no fabricated engine output presented as real. The "care_decision not implemented" text is **out of date**: Phase 5 implements it in the Python engine.

## 3. Capability matrix (deployed site)

| Capability | Backend (Python) | Deployed |
|---|---|---|
| Household overview, observability | Implemented | **Snapshot** (monitoring summary) |
| Living memory, baseline history | Implemented | **Snapshot** (current and pending memory objects; four construct selectors) |
| Investigation, competing hypotheses | Phase 6 (not frozen) | **Fixture**, labelled |
| Next Best Evidence | Phase 6 | **Unavailable**, labelled |
| Evidence acquisition and request lifecycle | Journalled requests implemented; no command transport | **Disabled** |
| Native graph lineage and TRACE | Implemented | **Snapshot** graph and receipts; interactive inspection only |
| Care decisions and lifecycle | Implemented (Phase 5) | **Not shown**: the frontend still says "not implemented" |
| Belief revision | Implemented | **Partial**: superseded and revised receipt snapshots; revision compare disabled |
| Scientific Knowledge Graph, applicability, scientific TRACE | Phase 7 (pending) | **Absent** (Research page has text only) |
| What-if (10 operation families) | Phase 7 (pending) | **Fixture**; transport not connected |
| Self-audit, capability planning | Monitoring summary implemented | Snapshot coverage only |
| Historical retrieval | `as_of` reads implemented | Superseded-receipt snapshot only |
| Researcher experience, Home Replay | V1 replay pages | V1 static replay (`replay.html`), not V2 engine |
| Guided demonstrations | — | Tour popover (`startTour`), over snapshots |

## 4. Confirmed defects and missing integrations

| ID | Sev | Finding |
|---|---|---|
| FE-01 | P1 | No HTTP bridge exists, so the deployed product cannot execute the engine; "live" mode fails by design |
| FE-02 | P1 | Contract drift: the frontend validates `read/0.1-provisional`; the backend serves 0.2. Every 0.2 envelope would be rejected as a contract mismatch |
| FE-03 | P1 | Care UI states "care_decision … not implemented", contradicting Phase 5. No care snapshot or schema binding exists |
| FE-04 | P2 | Snapshots are pre-Phase-5 and pre-Gate-2. They must be regenerated from the frozen backend (`tests/v2/make_trace_examples.py`) with provenance (commit, generator, time) |
| FE-05 | P2 | No command contract binding; acquisition, revision compare and what-if are all disabled |
| FE-06 | P3 | Development wording ("Phase 6 interface not available on this branch", "development UI fixture") is visible to judges. It is honest, but it reads as unfinished |

## 5. Recommended integration architecture

1. **Thin HTTP bridge (Python, same process as the engine).** Exposes `ReadAPI` methods as GET `/api/v1/<kind>` returning the existing envelopes, and the documented care commands as POST endpoints that **journal ingest records** (never direct writes). Use a stdlib or ASGI server; Relate needs only a local process.
2. **Session isolation.** Each judge session gets a synthetic store built from the fixture journal (in-memory Relate is fast to build), keyed by a session token with an expiry. What-if branches are separate stores derived from a session store and never written back. Reset means discarding the store.
3. **Hosting.** Native Relate rules out static hosting. Options: a small container on a VM/PaaS (Fly.io, Render, Cloud Run with min-instances 1), or a local `make demo` for judges, falling back to the regenerated static snapshots. Keep GitHub Pages as the static fallback, labelled "engine-generated snapshot".
4. **States.** The bridge passes through `pending_revision`, `stale`, `superseded`, `unknown` and refusals unchanged; the browser computes nothing.
5. **Contract.** Bump the frontend to `read/0.2` (later 0.3 for Phases 6 and 7) and validate against `schemas/read-*.schema.json` in CI.

## 6. Prioritised sequence

1. Freeze the Phase 7 backend and the read and command contracts (Claude Code).
2. Regenerate all snapshots from the frozen commit, including care, hypotheses, NBE, scientific and what-if examples, with a provenance manifest. Update the frontend to 0.2+ and remove stale "not implemented" text.
3. Build the HTTP bridge with session-scoped synthetic stores and journalled commands; add tests for isolation and states.
4. Wire the disabled controls (add evidence, revision compare, what-if) to the bridge.
5. Hosting, plus a judge script (guided demo over the live bridge, static fallback).
6. Then Gate 3 acceptance on the frozen integrated target.

## 7. Dependencies on Claude Code's Phase 7 delivery

- Frozen `read` contract including hypotheses, NBE, scientific applicability and scientific TRACE, and the ten what-if families.
- Command contract for evidence requests and what-if, with session and expiry semantics.
- Example generator updated for all new kinds.
- The Gate 2 fixes (`v2/gate2-review`) integrated, since care receipt fitness through `ReadAPI` (G2-T09) changes what the UI receives.

## 8. Competition-readiness (independent)

**Strengths:**
- a coherent visual system and navigation;
- clear, honest separation of evidence, fixture and unavailable states;
- an inspectable lineage graph with receipts;
- a strong "keep what is unknown" message.

**Not ready:**
- No live engine, so the connected-context innovation cannot be demonstrated interactively.
- Care, hypotheses, NBE, scientific evidence and what-if are fixtures or absent on the site.
- Contract drift.

**Assessment:** credible as a static, honest preview; **not yet competition-ready** as the full product. The gap is integration (bridge, contract, snapshots), not visual quality.
