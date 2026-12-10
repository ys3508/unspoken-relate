# Unspoken V2 — Product preflight and visual direction

Date: 2026-12-10  
Prototype branch: `v2/product-experience`  
Prototype worktree: `/Users/sissi/Desktop/unspoken-product-experience`  
Base commit: `8609493` (current committed Gate 1 integration head at the time of branching)

## Executive recommendation

Preserve V1's emotional and editorial identity, but change the product structure from a sequence of research-demo pages into one evidence-centered care-understanding loop:

`Home → Living Memory → Investigation → Learn next → Revision`

The minimum credible hackathon product is not every proposed page. It is one stable synthetic household scenario that connects real Observability, Memory and TRACE reads, shows one persistent household-level change, accepts one constrained evidence command when the backend exists, and displays the resulting revision without inventing any conclusion in the browser.

The visual prototype is intentionally zero-build and disposable. For the integrated frontend, use React + TypeScript + Vite: V1's static stack was appropriate for a mostly read-only research narrative, while V2 needs shared workspace state, typed versioned envelopes, freshness-aware rendering, an evidence drawer, graph selection, revision comparison and command lifecycle handling. React is justified here by product complexity, not by a desire to rewrite V1.

## 1. Repository and environment preflight

### V1

- Public site: <https://ys3508.github.io/Unspoken/>
- Source branch inspected: `upstream/gh-pages`, commit `6adb3db`.
- Stack: native HTML, CSS and JavaScript; no framework, package manager or build step.
- Fonts: self-hosted Inter and Instrument Serif under the SIL Open Font License.
- Original template lineage is declared in `index.html`: 8B Linea/app landing page template, MIT code license.
- Site structure includes `index.html`, `notice.html`, `prioritize.html`, `explain.html`, `replay.html`, `care-review.html`, `evidence.html`, `limits.html`, shared CSS/JS, JSON display data, logo assets, domestic photography, film and a published apartment plan.
- Actual screenshots and the live source were inspected; the analysis is not based on the README alone.

### V2

- Repository and remote are correct: `origin = https://github.com/ys3508/unspoken-relate.git`.
- Original V1 push is disabled locally: `upstream` push URL is `DISABLED_do_not_push_to_original`.
- The original worktree was `v2/gate1-integration`, ahead of its origin and dirty with Claude Code review/test work. It was not edited.
- A separate worktree and branch were created for product work, as listed above.
- No existing frontend, browser app, HTTP API or JavaScript package manifest exists in V2.
- Current project runtime is Python 3.11+ with `relate-db==1.6.0` as its only project dependency.
- Existing README reports macOS verification; Linux is not yet tried and Windows is unsupported. That is a deployment blocker, not a frontend detail.
- No long backend suite, mutation run, data copy or dependency installation was performed.

## 2. V1 product and visual analysis

### What should carry forward

1. **Brand promise.** “Hear what they don't say” is distinctive, humane and still describes the long-term product.
2. **Editorial typography.** Instrument Serif creates emotional warmth and high-recognition narrative moments; Inter keeps evidence and controls legible.
3. **Palette.** Deep forest (`#1E2420` / `#24372B`), warm cream (`#F6F1E7`), sand (`#E6DCC8`) and sage (`#A9BF98`) are unusually coherent for a care product: calm without becoming clinical or generic wellness.
4. **Domestic imagery.** Warm natural light, interiors and everyday detail make the system feel situated in a home rather than a control room.
5. **Plain-language boundaries.** V1's “What we know / what we don't know,” observed/computed/unknown labels, and research-status callouts are more valuable than decorative dashboards.
6. **Notice → Prioritize → Explain → Replay.** The sequence remains a useful mental model, but should become a connected loop rather than four isolated demo steps.
7. **Replay floor plan.** Reuse the interaction principle—sensor events anchored in space—while removing any implication that the product tracks a resident in real time.
8. **Evidence Lab.** Retain the editorial research presentation and progressive disclosure into exact evidence.
9. **Interaction details.** Pill navigation, restrained rounded panels, wave motif, underline links, light/dark rhythm and reduced-motion support.

### Reusable source/assets, with boundaries

| Source | Potential V2 use | Boundary |
|---|---|---|
| `assets/logo-unspoken*.png`, logo icons | Brand mark/header | Copy only with source record; do not redraw into a new identity without approval |
| Inter and Instrument Serif font files | V2 typography | Preserve OFL license files |
| `assets/theme-linea.css`, token values | Color/type/spacing reference | Selectively port tokens, not the whole page stylesheet |
| `assets/chinook-floorplan.jpg`, `replay.js` | Replay interaction reference | V1 lab plan is not the V2 synthetic household; use only in the V1 archive or label it explicitly |
| `assets/evidence-format.js`, Evidence Lab patterns | Formatting and progressive disclosure reference | V2 roles and semantics must come from TRACE, not V1 formatting logic |
| `assets/status-labels.js`, demo shell patterns | Status vocabulary reference | Map only after verifying the V2 contract |
| Home photography and film assets | Brand/story continuity | Preserve existing Unsplash/AI-dramatization credits; do not imply real participants |
| V1 screenshots in `media/site/` | Review record and design reference | Not product data and not a V2 interface asset |

The current visual prototype references V1's public self-hosted fonts and otherwise uses new HTML/CSS. It does not import V1 research records.

### What must not be reused as V2 product truth

- V1's real household day, participant activities, holdout-derived records or person-level comparisons.
- Frozen research outputs as if they were live engine output.
- The scripted laboratory apartment as if it were the V2 synthetic household.
- V1 ranking statistics as individual probabilities or health risk.
- Older copy implying a sensor can establish sleep, medication, eating, identity, safety or a care need.
- Research labels/observer video as deployment-time evidence.
- V1's page-by-page demo shell as the final V2 application architecture.
- Any unpublished web snapshot, withheld data, hidden benchmark, answer key or independent evaluation material.

## 3. What V2 can actually support today

### On the selected Gate 1 base

Implemented in Python on synthetic fixtures:

- Versioned stores, journal, governance grants, household isolation, consent withdrawal/erasure behavior and as-of reads.
- Observability: scoped `ObservationAssessment`, technical coverage, `result`, `capability`, communication/completeness, proposition status, uncertainty and evidence-role ids.
- Observability history and late-evidence selective revision.
- Temporal Memory: household-level day `Feature` summaries, `detection_count`, `room_transitions`, `time_of_day`, `room_share`, reference/candidate/approved `RoutineVersion`, eligibility/exclusion, verified zero, missing/unusable intervals and `ChangeRecord`.
- Synthetic Observability and Memory walkthroughs driven by the real engines.

Not present on this base:

- Browser transport or frontend API service.
- Competing hypotheses, care decisions, next-best-evidence planning, scientific evidence integration or what-if branches.
- A safe Add Evidence or Reset Scenario command boundary.

### On `v2/trace-provisional`

A well-shaped read facade exists as `ReadAPI`, contract `unspoken.read/0.1-provisional`, but it is provisional and not merged into the selected branch. It exposes:

- `capabilities()`
- `observation_assessment()` and `assessment_history()`
- `explain()`
- `coverage()` and `monitoring_summary()`
- `memory_objects(..., as_of=None)`
- `lineage()` and `shared_ancestry()`
- `receipt()`

It also defines the UI-critical states `current`, `pending_revision`, `stale`, `superseded`, and `not_fit_for_current_use`, and explicitly refuses to serve the future intelligence modules. This should become the foundation of the frontend adapter after Gate 1/TRACE acceptance, not be duplicated in JavaScript.

## 4. Proposed information architecture

```text
Public landing
├── Experience Unspoken
│   ├── Home / Household understanding
│   ├── Living Memory
│   └── Investigation workspace
│       ├── Understand the change
│       ├── Evidence receipt (drawer)
│       ├── Evidence graph (embedded)
│       ├── Revision history (embedded)
│       └── Add evidence (when command contract exists)
└── Research & transparency
    ├── V1 research archive (external, unchanged)
    ├── Sensing boundaries
    ├── V2 graph architecture
    └── Verification / privacy / limitations
```

What-if remains an optional panel reusing Investigation components. It is omitted from the public experience until a real isolated simulation contract exists.

## 5. Core user flow

1. **Orient.** The caregiver sees a plain-language household understanding and the synthetic/research status.
2. **See capability.** The plan explains verified, partial, unavailable and unknown coverage without drawing a resident or implying exact location.
3. **Notice change.** A descriptive household-level change links directly into its investigation.
4. **Understand the record.** The workspace separates supported facts, limitations and unknowns.
5. **Consider explanations.** Engine-generated hypotheses appear as competing, revisable explanations with evidence roles and shared-source warnings.
6. **Choose what to learn.** The planner returns one recommendation with authorization, privacy/operational cost, discriminating value and explicit limits.
7. **Add constrained evidence.** A user submits only an allowed synthetic command; the UI shows pending revision and withholds stale values.
8. **Watch revision.** The app refreshes the assessment bundle, graph and receipt, then explains what changed and what did not.
9. **Inspect history.** The old version remains historical, linked to the current version and exact evidence horizon.

The three-minute guided demo is this same flow with a progress cue and one synthetic scenario; it is not a separate app or a scripted slide deck.

## 6. Page design decisions

### Landing

- Keep “Hear what they don't say.” as the brand line.
- Introduce the evolution with “Noticing was only the beginning” or “From noticing changes to understanding them.”
- Use one editorial domestic image and one compact “sensor record vs Unspoken understanding” comparison.
- Two actions only: Experience Unspoken and Explore the Research.
- Keep scientific status in a persistent, readable line rather than a long disclaimer wall.

### Household Overview

- Lead with a narrative understanding, not a safety claim or KPI row.
- Pair a coverage-aware illustrative plan with one meaningful change.
- Show capability states on rooms/sensors; never animate a resident avatar.
- End with a strong supported/unknown split.

### Living Memory

- Use one primary temporal view rather than a chart gallery.
- Keep the preserved reference range visible behind current values.
- Encode missing as a vertical gap/hatched absence and ineligible as a separate hatched bar; neither is zero.
- Expose why a selected day was eligible or excluded.
- Show reference, candidate and approved baseline versions together, with candidate clearly non-authoritative.

### Investigation

- Use three adjacent questions: What changed? What could explain it? What should we learn next?
- Give the most visual weight to the supported/limited/unknown distinction and the next evidence rationale.
- Keep probabilities out unless the backend someday returns a reviewed field.
- Disable and label future modules rather than filling them with plausible copy.

### Graph and revision history

- Graph defaults to a directed, local evidence path around the selected version, not the whole database.
- Suggested visual order is observation/coverage → memory/change → hypothesis → decision/next evidence, but the renderer must use actual backend direction and relationship names.
- Clicking a conclusion or node opens the same reusable evidence receipt drawer.
- History is a version timeline with current/historical standing and compact diffs. `pending_revision` and `stale` withhold current values.

## 7. Frontend architecture

Recommended production structure:

```text
frontend/
├── src/app/                 routing, shell, guided-demo orchestration
├── src/features/home/       household understanding and capability plan
├── src/features/memory/     temporal chart and baseline versions
├── src/features/investigation/
├── src/features/trace/      receipt, lineage graph, version standing
├── src/components/          design-system primitives
├── src/contracts/           generated/read-only TypeScript schemas
├── src/data/
│   ├── adapter.ts           one frontend domain adapter
│   ├── http.ts              transport only
│   └── preview.ts           explicit preview mode only
└── src/styles/              V1-derived tokens and layout system
```

Principles:

- TypeScript discriminated unions for `engine`, `preview_fixture`, `unavailable`, `pending_revision`, `stale`, and `error`.
- Validate every network envelope at the boundary; components never consume raw Python/graph internals.
- No silent engine-to-fixture fallback. Preview mode is selected explicitly at startup and visibly labelled.
- Server owns authorization, household scope, reasoning, freshness and commands.
- The browser only renders returned semantics and submits constrained commands.
- Start with SVG/CSS for the small evidence graph. Add a graph library only if real layouts exceed what a deterministic layered renderer can handle.
- Accessibility: semantic controls, full keyboard path, readable graph labels, color plus shape/text encoding, WCAG contrast, reduced motion, no nested scrolling in the primary workspace.

## 8. Minimum backend interface needed from Claude Code

### Read transport (P0)

Expose the accepted `ReadAPI` over a versioned local/HTTP service without weakening its grant and scope rules:

```text
GET  /api/v1/capabilities
GET  /api/v1/households/{scope}/overview
GET  /api/v1/memory/{request_id}?as_of=
GET  /api/v1/versions/{version_id}/receipt
GET  /api/v1/versions/{version_id}/lineage
POST /api/v1/shared-ancestry        { version_ids[] }
GET  /api/v1/assessments/{id}/history
```

Every envelope needs contract id, backend commit, graph/schema version, scenario/session id, `synthetic`, generated time, exact household scope and a typed error. The overview can be an aggregator, not new reasoning.

### Scenario/command transport (P0 for the end-to-end demo)

```text
POST /api/v1/demo/sessions
     input:  { scenario_id, contract }
     output: { session_id, scope_id, scenario_version, expires_at, reset_token }

POST /api/v1/demo/sessions/{session_id}/commands
     input:  a closed tagged union from the engine (no arbitrary graph write)
     output: { command_id, accepted_at, affected_version_ids, revision_status }

GET  /api/v1/demo/sessions/{session_id}/revisions/{command_id}
     output: { pending|complete|failed, error?, current_version_ids, previous_version_ids }

POST /api/v1/demo/sessions/{session_id}/reset
     output: a fresh isolated scenario version or new session id
```

Required command semantics:

- exact command schema/version;
- allowed evidence kinds and closed fields;
- authorization and household scope;
- idempotency key;
- validation errors that reveal no protected content;
- pending/failed/stale behavior;
- revision version ids and receipt availability;
- maximum payload/rate and session expiry.

### Intelligence extension envelopes (when implemented)

- `competing_hypotheses`: exact version/state/category, rationale, supporting/contradicting/missing evidence roles, shared ancestry flags, uncertainty, receipt id.
- `next_best_evidence`: recommendation version, alternatives distinguished, authorization, privacy/operational cost, can/cannot establish, receipt id.
- `care_decision`: version/state, policy version, action/abstention, limitations, receipt id.
- `scientific_evidence`: reviewed source/version, claim, population/scope, applicability limits, relationship to the household claim.
- `what_if`: isolated branch id, authoritative parent horizon, simulation input/version, hypothetical output versions, expiry, and a guarantee of no authoritative writes/notifications.

### Errors/states that must be first-class

`access_denied`, `not_found`, `consent_withdrawn`, `erased`, `unavailable`, `pending_revision`, `stale`, `superseded`, `not_fit_for_current_use`, `validation_error`, `conflict`, `rate_limited`, `revision_failed`, and `contract_mismatch`.

## 9. Deployment recommendation

### Competition path

1. Build the React app to static assets.
2. Add a small Python service layer around the accepted read/command facade; serve the static build and `/api/v1` from the same origin.
3. On session creation, copy/replay the small synthetic scenario into a unique temporary Relate store. Never share one mutable authoritative demo store across judges.
4. Serialize writes per session, restrict commands to a closed schema, expire sessions and delete temporary stores after a defined TTL.
5. Reset by creating a new session from the immutable synthetic seed, not by attempting an unsafe in-place rollback.

### Hosting decision

- **Safest immediately:** reproducible local macOS demo, because that is the platform actually verified in the repository.
- **Preferred public interactive demo:** one container/service only after a targeted Linux smoke test confirms Relate and file-lock behavior. Do not promise hosted interactivity before this check.
- **Public fallback:** a read-only static preview can be deployed separately and must remain visibly labelled. It is not a substitute for the local real-engine judging path.
- Costs should be low for a single small service and temporary synthetic stores, but a specific provider/cost should be chosen only after Linux compatibility and expected concurrency are known.

GitHub Pages alone cannot run the Python/Relate engine and therefore cannot satisfy the end-to-end acceptance criteria.

## 10. Time and scope estimate

Assumptions: one frontend engineer, current prototype approved with limited revision, backend contracts arrive in the shapes above, one synthetic scenario, no auth/account system, and no large dependency/build problems.

| Work | Minimum credible time |
|---|---:|
| V1/V2 preflight, contract mapping, visual direction | 3–4 h (completed for first review) |
| Visual prototype and review corrections | 5–8 h (first version completed; allow 2–4 h feedback pass) |
| React/TypeScript shell + design system | 4–6 h |
| Home + coverage plan | 4–6 h |
| Living Memory + missing/eligibility states | 6–9 h |
| Investigation core + receipt drawer | 7–10 h |
| Evidence graph + revision history | 6–9 h |
| Read adapter + error/freshness states | 5–8 h after HTTP contract exists |
| Add Evidence + pending/revision/reset flow | 6–10 h after command contract exists |
| Guided three-minute path | 3–5 h |
| Responsive/accessibility/browser pass | 4–6 h |
| Deployment/reproducibility pass | 4–7 h, plus Linux blocker resolution |

**Minimum real MVP:** about 49–76 engineering hours after design approval, or roughly 6–9 focused working days. A polished competition build with interface churn is more realistically 70–100 hours. With the deadline less than a day away, the credible submission scope is the approved visual surface plus real read-only Observability/Memory/TRACE integration if transport is ready; a true Add Evidence revision loop is only feasible if the command contract already exists and is stable.

## 11. Immediate work, blockers, parallel work and deferrals

### Can start immediately after visual approval

- React/Vite/TypeScript shell and V1-derived design tokens.
- Explicit preview/engine mode boundary.
- Household, Memory and Investigation components against contract-shaped local fixtures.
- Receipt, lineage, history and freshness-state renderers using TRACE examples once that branch is accepted.
- Accessibility, responsive behavior and guided-demo shell.

### Blocked

- Real browser integration: no HTTP/service transport.
- TRACE integration on the selected branch: provisional branch not yet accepted/merged.
- Add Evidence and reset: no constrained command contract.
- Hypotheses, care decisions, NBE, scientific evidence and what-if: explicitly not implemented.
- Public interactive deployment: Linux support unverified.

### Useful parallel work

- Backend: finalize Gate 1/TRACE, expose read transport, define scenario sessions and constrained commands.
- Frontend: implement typed rendering and all explicit freshness/error states.
- Independent review: verify no UI label upgrades technical coverage into safety/health meaning.
- Deployment: perform one targeted Linux Relate smoke test, not a full backend campaign.

### Defer

- What-if Lab unless Phase 7 is real and isolated.
- Multiple scenarios, account/auth, household administration, settings, notifications and production device integration.
- A general-purpose free-roaming graph explorer.
- New illustration/animation production.
- Any migration of V1 research content into V2 data.

## 12. First prototype review checklist

Review these questions before implementation expands:

1. Does the editorial warmth feel continuous with V1 without looking like a research microsite?
2. Is the Home plan clearly about sensing capability, not resident tracking?
3. Is missing vs zero vs ineligible immediately understandable in Living Memory?
4. Does the three-column Investigation layout create the right hierarchy on desktop?
5. Should Evidence Graph remain a tab inside Investigation, as proposed?
6. Is the Evidence Receipt understandable before opening Technical Details?
7. Are “interface pending” states honest enough for the hackathon presentation?
8. Which one synthetic backend scenario should become the authoritative three-minute path?

