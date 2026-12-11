# Phase 8 frontend product completion

Branch `v2/frontend-product-completion`, cut from Codex's `cc0441b` (`codex/phase8-live-frontend`), which already contains `v2/frontend-integration` (`2f7e134`) and `v2/product-experience` (`9afbf90`).
**Integration target: backend `v2/phase8-backend` at `9637e3e36182555488adc217307038dade1ce889`** (a clean detached checkout; the engine reports exactly this commit, with no `+uncommitted`).
The browser evidence below names the exact frontend commit it ran on. This is developer verification; the acceptance handoff is in §10. Gate 4 is not declared here.

## 1. What changed from cc0441b

Codex's live binding (discovery, session, actor selection, server-published routes, idempotent commands) is kept unchanged. On top of it:

- **Product views replace the generic endpoint cards** in every route. They use the inherited design system: floorplan, change panel, memory chart, hypothesis list, evidence cards, graph canvas, revision timeline, decision workspace and What-if shell. The generic per-endpoint workbench moved to an optional `#diagnostics` route (link in the footer banner).
- **Seven routes plus a guided route:** Household, Living Memory, Investigation (Understand / Trace evidence / See revisions), Evidence Graph, Care & Revision, What-if, Research (seven tools) and **Guided investigation** (`#guided`; the top-bar "Guided investigation" button).
- **Authorisation epochs.** Every actor change, reset and session end starts a new epoch, aborts the previous epoch's requests and withholds every live value. Views write only through an epoch-checked `paint`.
  - The stale-response defect was reproduced on `cc0441b` first: a `science_registry` response requested as `researcher-1` rendered after switching to `carer-1`.
  - It is now verified withheld (§6, `session.stale-response-withheld`).
- **Human-readable TRACE.** Every "why" or "receipt" link opens one explanation of the judgement:
  - observations, supporting and contradicting evidence, historical reasoning (baseline), coverage relied on, sensors, uncertainty and limits;
  - what depends on it, revision history and scientific references, with the exact receipt only under "Technical details";
  - a button opens the interactive graph on the same id.
- **Interactive graph.** It renders the engine's own nodes and edges, with these interactions:
  - pan, zoom and fit; role filters;
  - node and edge selection; keyboard selection (Tab, then Enter);
  - grouped columns that expand on demand (a labelled presentation choice);
  - expand by relation, dependants, version history, scientific context, observability path, shared ancestry (two-node selection), revision compare, historical compare, and a hypothetical-difference overlay from What-if.
- **Entry points without guessing.** No household index read is published (D-02).
  - `frontend/tools/entry-points.mjs` derives the starting request ids from the release bundle's own request records and verifies `SHA256SUMS`.
  - Its output, `frontend/data/phase8-entry-points.json`, is pinned to the fixture hash, and the workspace uses it only when the live session reports that exact fixture.
  - Everything after that is navigated from engine responses.

## 2. Corrected backend contract (9637e3e) as presented

| Engine output | Presentation |
|---|---|
| `inputs_not_available_to_caller` (receipts, lineage, every graph result) | One count, in plain words: "N inputs are not available to you, so this record is incomplete". It is never split, never explained, and no node is drawn for it |
| `complete` / `truncated` | "Complete" appears only when the engine says `complete: true`. Otherwise: "Incomplete evidence trail: …; missing parts are not drawn or guessed" |
| `lineage_access: incomplete`, `reproducibility: not_reproducible:inputs_not_available` | "Evidence trail incomplete for you" and "Cannot be reproduced by you". Other reproducibility values have their own wording |
| `overlap_status` (`independence_unknown`, `known_shared_evidence`, `known_shared_source`, `shared_coverage_basis`, `no_known_overlap`) | Plain sentences. Incomplete trails say independence is unknown. Absence of shared ancestry is never called independence |
| 404 `not_found_in_scope` | "Not found in this household (the answer is the same for another household's id and a missing id)" |
| 403 (now always a real refusal) | Shown as a refusal with its code; values are withheld |
| Boundary `retracted` / `enforced` / `applicability` | One standing per boundary: "Enforced now for this household's sensing", "Retracted · historical reference only, not an active restriction", "Not applicable…" or "Context · cited, not enforced". Boundaries are browsed against the household's modality as the engine reports it (D-11) |
| `retracted_boundaries` in recorded science context | Listed as historical references under the hypothesis, never as restrictions. **No boundary is retracted in this release, and the service has no governed retraction command.** So this display is covered by unit tests only (`product.test.mjs`) |
| Current fitness vs historical validity | Freshness pills and status strips keep source, mode, freshness, knowledge and outcome separate. `as_of` views are labelled historical; receipts show "Fitness now" next to the historical conclusion |

## 3. Eighteen capabilities

Column key:
- **Bound**: the interface is bound to the service.
- **Product**: a designed product interaction is implemented.
- **Executed**: executed successfully against the live service.
- **Refusal**: an expected refusal was verified.
- **Discrepancy**: blocked by a genuine backend discrepancy.
- **Independent**: independently verified. Every row is "No": no independent review has happened yet.

Test ids refer to `frontend/tests/e2e/live.e2e.mjs`.

| # | Capability | Bound | Product | Executed (test) | Refusal | Discrepancy | Independent |
|---|---|---|---|---|---|---|---|
| 1 | Household observability | ✓ | floorplan from channel records, change panel, known/unknown, observability cards | partly: household view from memory and self-audit (`observability.household-view`) | — | **D-01**: `observation_assessment`, `coverage`, `monitoring_summary`, `assessment_history` all return 400 `ambiguous_time:*` (`observability.time-window-reads` = BLOCKED) | No |
| 2 | Living memory and baselines | ✓ | chart, departure days, reference band, day detail, baseline stack, approval, `as_of` | `memory.chart`, `memory.day-detail` | — | — | No |
| 3 | Competing hypotheses | ✓ | six families, per-part status, gaps, requirements, independence, scientific limits | `hypotheses.six-families`, `hypotheses.detail` | — | — | No |
| 4 | Next Best Evidence | ✓ | recommended, grouped by eligibility, exclusions and deferrals, outcome meanings, operational order | `nbe.candidates` | ineligible candidates not requestable | — | No |
| 5 | Evidence acquisition and execution | ✓ | request → accept → evidence → fulfil; qualification table; addressee tasks; execute for investigations | `acquisition.*` (request, installer task, accept, fulfilled and qualified) | installer read refusal | **D-04**: all four investigations show `requires_external_availability` in this bundle, so execute is not exercisable. **D-03**: a refused first request is invisible | No |
| 6 | TRACE and provenance | ✓ | explainer; receipt standing | `trace.receipt`, `trace.human-readable` | — | — | No |
| 7 | Care decisions and lifecycle | ✓ | decision, cases, care events, case history, notifications, policy | `care.decision-and-case`, `care.policy`, `care.acknowledge`, `care.case-history` | — | — | No |
| 8 | Selective belief revision | ✓ | revision timelines, engine compare, historical compare, session command log | `revision.hypothesis-revised`, `revision.compare-previous-current`, `revision.historical-compare` | — | — | No |
| 9 | Scientific knowledge graph | ✓ | claims, boundaries, explanations, evidence candidates, standing, explain | `science_graph.registry`, `science_graph.boundary-standing` | — | — | No |
| 10 | Scientific reasoning | ✓ | applicability, inference check, adoption command | `science_reasoning.applicability-and-inference` | — | — | No |
| 11 | What-if (11) | ✓ | §4 | `whatif.*` | substitution with a rejected substitute is refused | — | No |
| 12 | Self-audit | ✓ | gap counts, gaps, sensing questions, unsupported claims | `self_audit.gaps` | — | — | No |
| 13 | Sensor capability planning | ✓ | candidate designer, Pareto table, unknown dimensions | `capability_planning.frontier` | — | — | No |
| 14 | Historical and comparable episodes | ✓ | comparable episodes, `as_of` hypotheses and care versus now | `episodes.comparable-and-historical` | — | — | No |
| 15 | Label provenance audit | ✓ | scorer-only view | `label_audit.offline-scorer` | `label_audit.refused-for-analyst` (`label_partition`) | — | No |
| 16 | Researcher workflows | ✓ | seven research tools plus the original research record | `research.workflows` | — | — | No |
| 17 | V2 Home Replay | ✓ | journal scrubber; labelled reconstructed; link to the V1 replay | `replay.reconstructed` | — | — | No |
| 18 | Interactive graph queries and revision compare | ✓ | §1 | `graph.*` | — | — | No |

## 4. Eleven What-if operations

Every operation is built from household data, validated against the published schema in the browser, and validated authoritatively by the service. Results show:
- actual versus hypothetical, with judgement changes first;
- an engine comparison by object type, with field-level diffs;
- rejected inputs, branch records and parity;
- four isolation flags: store, journal, queue and notifications.

| Operation | Purpose-built control | Live result (latest run) |
|---|---|---|
| baseline | run unchanged | reported · parity: equals the actual record · isolation intact |
| additive | extra detections on a chosen day for a chosen channel, a context report, or a coverage verification | reported · counterfactual · judgement changes |
| scoped_removal | multi-select of actual records from the change's lineage | reported · counterfactual |
| substitution | record → field → value (enum suggestions; free value allowed) | reported; with an invalid value: **refused** (`branch_record_not_accepted…:bad_enum`) |
| source_ablation | sensor or reporter picker | reported · counterfactual |
| modality_ablation | modality toggles from the household's channels | reported · counterfactual |
| horizon_replay | journal scrubber, 1 to the latest reported knowledge position | reported · `reconstructed_replay` |
| coverage_variation | channel, impaired / confirmed / device failure, date window | reported · counterfactual |
| context_variation | add a context fact or remove an actual one | reported · counterfactual |
| request_outcome | executable NBE candidate × engine-described outcome | reported · counterfactual |
| capability | hypothetical sensor designer (space, modality, property) | reported or refused, exactly as returned (`registry_known_at_required` was fixed by sending `available_at`) |

See `frontend/tests/e2e/results/live-latest.json` for the exact per-operation detail of the recorded run.

## 5. Guided investigation (judge experience)

`#guided` follows one judgement through seven steps, each a live engine call:
1. **Observe the change:** memory, the reference baseline, coverage, and what is unknown.
2. **Compare explanations:** six families and the evidence each is missing.
3. **Choose missing evidence:** NBE candidates that the session's actors can complete. The others are listed with the engine's reason. The user picks the synthetic finding.
4. **Acquire it:** request, accept, verification and fulfil. These are four journalled commands, with visible actor switches to the authorised synthetic people.
5. **See the revision:** an engine revision compare of the affected hypothesis, version 1 against version 2.
6. **Trace why:** the human-readable explainer and the graph.
7. **Explore a What-if:**
   - comparisons: remove the new evidence; remove the sensor (evidence ancestry and coverage); historical memory via replay;
   - each comparison gives a one-line headline taken from the engine's comparison, then the full report.

Recorded run: `guided.1` to `guided.7` passed. Step 7 reported: "In this branch, Sensing limitation would be unresolved instead of independently verified" (scoped removal of the new coverage verification), with isolation intact.

## 6. Browser verification

Commands:
```sh
cd frontend && npm ci && npx playwright install chromium
npm test                                   # 42 unit tests (platform layer + product rules)
npm run test:e2e                           # unbound and explicit-snapshot modes, desktop and mobile
UNSPOKEN_API=http://127.0.0.1:8775 npm run test:live    # live suite (serves frontend/ itself on :4185)
```

The live suite writes `frontend/tests/e2e/results/live-latest.json`, which records:
- the frontend commit, and `frontend_dirty` (whether the frontend tree had uncommitted changes);
- the backend engine commit, the bundle commit, the fixture hash and the contracts;
- every result.

Results are **PASS**, **FAIL** or **BLOCKED**. BLOCKED means a reproducible backend discrepancy and is never counted as a pass.

Exit codes: 0 all pass · 1 any FAIL · 2 not run · 3 BLOCKED only. A missing Playwright install now exits 2 ("NOT RUN … not a pass") in both browser suites; the earlier suite exited 0 in that case.

Coverage of the live suite:
- discovery, all 18 capabilities, all 11 operations and a rejected-substitute refusal;
- the full evidence lifecycle, revision compares, historical compare, the care lifecycle and the guided journey;
- graph interaction, keyboard and tab navigation;
- session isolation (two contexts), stale-response withholding, installer and other-household refusals;
- command retry after a dropped response (the same id returns the stored outcome), 409 command conflict;
- withdrawal and erasure, network interruption and recovery;
- 390 px overflow on every route; names, labels and alt text; the skip link.

**Recorded runs (backend `9637e3e`, fixture `df0e73a5c10e`):**

| Frontend commit | Scope | Result | File |
|---|---|---|---|
| `021acaf` (frontend tree clean) | full suite | **89 pass · 0 fail · 1 blocked (D-01)** · exit 3 | `frontend/tests/e2e/results/live-latest.json` |
| `5e4f629` (collapsible candidate groups; docs) | capabilities + lifecycle sections | 41 pass · 0 fail · 1 blocked (D-01) | `frontend/tests/e2e/results/live-recheck-capabilities-lifecycle.json` |

Unit tests: 42/42. Unbound and snapshot browser suite: all pass. The full suite was not re-run after the two `5e4f629` changes; only the affected sections were.

Screenshots: `docs/v2/frontend/screenshots/phase8-complete/` (desktop, mobile, guided steps, TRACE explainer, What-if).

## 7. Backend contract discrepancy ledger (for Claude Code)

| ID | Severity | Discrepancy (reproducible on 9637e3e) | Frontend handling |
|---|---|---|---|
| D-01 | **Blocking** | `GET /api/1/read/coverage?scope=synthetic:mem1:household:home-a&property=presence&space=kitchen&start=2026-03-11T00:00:00Z&end=2026-03-17T00:00:00Z&cutoff=2026-03-17T00:00:00Z` returns 400 `ambiguous_time:start`. The same happens for `observation_assessment`, `assessment_history` and `monitoring_summary` (the latter reports `ambiguous_time:as_of`). `service/app.py` `parse_time` hands `datetime` objects to ReadAPI, while `contracts/timebase.py:44` requires ISO strings. The engine itself returns valid results for the same string arguments | The typed error is shown with its code. No values are invented. Tests report BLOCKED |
| D-02 | Contract gap | There is no household index read (requests, change records, cases) | Entry points are derived from the bundle and pinned to the fixture hash; a mismatch disables household views |
| D-03 | **Fixed** (backend `2cfd6e6`; UI on `v2/phase8-product-integration`) — was: contract gap. A first `request` event the engine refuses (for example, an ineligible investigation) returns `outcome: accepted`, `revision: completed`. No request version is created and no read exposes the refusal reason | Now: `revision_detail.request_effect` reports what the engine did; the UI shows a refused or unopened request as refused, with the engine's code and its source, never as acquisition |
| D-04 | **Resolved** (integration branch) — was: data. The bundle has 10 baseline days, no same-season history, no device-status records for the channels behind the change, and one channel per space. All four research-derived investigations are therefore `requires_external_availability`, so `execute` and findings cannot be exercised live | Now: the bundle's `investigations` scenario (household selector, or `?scenario=investigations`); all four investigations run live: requested, accepted by a responder, executed by the candidate actor, findings shown (live section `investigations`, 8/8) |
| D-05 | Contract gap | Candidate-specific fulfilment records (`hypothesis/requests.py` `FULFILMENT`) are not published | The frontend mirrors them for form construction only. The engine qualifies the evidence |
| D-06 | Clarity | `graph_historical_compare` uses the journal `known_by` clock, while read `as_of` uses availability time | The UI offers compare points taken from each version's own `known_by` and labels the basis |
| D-07 | Contract question | Installers hold `respond_evidence_request` but cannot read `evidence_requests` (403 `device_admin_scope`) | Requests sent in this session are offered to their addressee as tasks, clearly labelled |
| D-08 | Data | `hypothesis_history` rows carry no `known_by` | Horizons are joined from `graph_version_history` |
| D-09 | Info | What-if takes about 20–40 s locally; session build takes about 10–25 s | Per-request limit of 180 s; pending states are explicit |
| D-10 | **Resolved** (integration branch) — was: data. No hypothesis or recommendation in this bundle records a `science_context`, no boundary is retracted, and the service has no governed retraction command | Now: the `retraction` scenario carries a release with a governed retraction. Live section `retraction` 4/4: the registry shows the S9 constraint retracted; sci-1 adopts the release in the product; the recommendation's scientific context lists it as history only |
| D-12 | **Fixed** (integration branch) | `science_adoption` and `baseline_approval` sent their record as `request`; the service reads `record`, so both always failed (400 `record_required`) | Both now send `record`. Adoption verified live (`retraction.adopted`); baseline approval has no live check yet |
| D-11 | Clarity | A `boundaries` query without `modality` reports product constraints as not enforced (applicability `undetermined`) | The frontend passes the household modality reported by `science_applicability` |

## 8. Startup

```sh
# backend (exact published commit; never the owner's working tree)
git worktree add --detach ../unspoken-p8-runtarget 9637e3e && cd ../unspoken-p8-runtarget
python tests/v2/make_phase8_bundle.py /tmp/unspoken-p8-bundle      # relate-db 1.6.0, jsonschema 4.26.0, Python 3.11+
PYTHONPATH=src python -m unspoken.http.server --bundle /tmp/unspoken-p8-bundle --port 8775 --allow-origin http://127.0.0.1:4185
# frontend
cd frontend && node tools/entry-points.mjs /tmp/unspoken-p8-bundle > data/phase8-entry-points.json   # only if the bundle changes
python3 -m http.server 4185 --bind 127.0.0.1
# open http://127.0.0.1:4185/workspace.html?api=http://127.0.0.1:8775#guided
```

`?actor=<id>` preselects an actor. `?source=example` loads the explicit static snapshot; it never loads as a fallback. `#diagnostics` opens the raw interface view.

## 9. Known limitations

- D-01 blocks the four time-window observability reads. D-04 blocks live execution of the four investigations.
- Only `completed` and `retryable` revision states occur in browser runs. `accepted`, `pending`, `failed` and `superseded` are rendered from the service's six-state vocabulary and are produced by the backend crash drills, not by the browser.
- **Guided acquisition:** it offers only verification candidates that a session actor can complete. Report-based candidates (`clarify_*`) are available in the Investigation workspace. Their candidate actor `carer-1` holds `report_context` but not `respond_evidence_request`, so the engine refuses the accept step. That is the engine's rule, shown as returned.
- The household knowledge clock for new records starts 18 h after the bundle's first cut-off and advances 10 minutes per command. Every time field is editable.
- Synthetic, unauthenticated and research-only. Linux and container verification is owned by the backend.

## 10. Independent acceptance handoff

- **Reviewer:** someone other than Devin (owner decision, `backend-contract.md`). This session also wrote the first Gate 3 review updates (`v2/gate3-review` up to `8fdcae2`) before reassignment, so it is not independent of either Gate 3 or this frontend.
- **Target:** the frontend commit named in `live-latest.json`, against backend `9637e3e`, using the startup in §8.
- **Re-run:** `npm test`, `npm run test:e2e`, `npm run test:live`.
- **Inspect:** the screenshots, the stale-response reproduction (§1), the D-ledger reproductions, and the privacy presentation (§2) with an incomplete lineage, if the reviewer can construct one.
- **Open items:** D-01, D-03 and D-04 need backend changes; retraction display needs a release with a retracted boundary.
