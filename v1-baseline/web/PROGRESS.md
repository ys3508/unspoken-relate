# Website progress

Updated 2026-12-03. Owner: the website session. Scope: `web/` only. Nothing has been deployed or pushed.

## Final product and release-readiness pass (2026-12-03)

Presentation-only quality pass for judges and tomorrow's comprehension study; full record in `RELEASE-CHECKLIST.md`. Hero states who/problem/sensing limits with a **Try the demo** button. There is a numbered Notice → Prioritize → Explain route with Next/Back links on each product page. Notice status tags are moved into a collapsed panel, and the duration and the annotated activity name are now told apart. Prioritize states retrospective review and separates Ranked on / Compared / Context rows. Explain's replay copy states the video-vs-sensor distinction and that observer annotations were never model inputs. The evidence audit against `release-prep/final-research/claims.json` found no incorrect figure. Tests 27/27, 2/2, 33/33; no console errors; no overflow at 320/375 px. Screenshots: `review/release/`.

## Final technical integration decision: shared evidence format (2026-12-03)

- **Shared format** (`public/assets/evidence-format.js`, new): Notice, Prioritize and Explain show four kinds of information, always labelled and never blended: *Ranking inputs* (only task and duration, the actual ranking inputs), *Recorded* (observed or annotated), *Compared* (computed comparison with a reference), *Not known* (unknown or unconfirmed). Every statement is one block holding its text, its citations and its qualifiers in full. Under "Ranking inputs", the line "Recorded context below was not an input to the ranking." appears whenever recorded context follows.
- **TRACE:** verifier and renderer frozen and untouched. `traceToItems()` takes the frozen `trace-display/1` output, refuses it if anything is unexpected (changed qualification, unknown evidence citation, sentences on a failed output), and maps sentence types to kinds without changing a word. Missing-sensor sentences keep the frozen "This does not show that the step was skipped." The site never writes a CANNOT_CONFIRM_STEP statement of its own (tested). No TRACE output is shown on public pages (explanation state stays 1); the review harness `review/presentation/` uses `tests/fixtures/trace-display-synthetic.json`, the frozen code's output on TRACE's own synthetic fixture.
- **Notice:** now shows the approved v3 public demonstration (`data/longitudinal-demo-v3.json`, all 22 activities, strings and positions verbatim, nothing recomputed), with the rounding note (`display_note`), risk disclosure, owner decision, `notice` text and attribution (`data/longitudinal-attribution.txt`, verbatim). Each row separates the annotated duration, the computed reference comparison(s) and "Why this duration differs is not known from the record." Insufficient personal history is stated, never filled in. The synthetic scenario remains as the labelled fallback. Only `public/demo.json` and `public/ATTRIBUTION.txt` of the v3 ZIP are copied; `review_only/`, the ZIP and its README are never served (tested).
- **Final message** on the homepage limits band, the limits page and the Evidence Lab TRACE section: "Unspoken defines not only what it can infer, but what it is not allowed to infer."
- **Tests** (synthetic presentation regression tests; not clinical or human-subject validation): `tests/presentation.test.mjs` (qualifier preservation, missing evidence and insufficient history, ranking/context separation, no site-generated cannot-confirm statements), `tests/test_presentation.py` (no CSS truncation or hiding on qualifier selectors). Rendered check at 1280, 375 and 320 px: no qualifier hidden, clipped or overflowing. Node 33/33, Python 29/29.
- Screenshots: `review/presentation-format/` (12).

## Final longitudinal integration decision (2026-12-03)

- **Aggregates:** now exported from the handoff's approved `public/aggregate.json` (read in memory from the ZIP; `review_only/` never opened). Approved precision on every page: interval score 4.035 vs 3.522, difference −0.513 [−0.672, −0.373]; calibration deviation 5.29 vs 1.63 pp, difference −3.65 [−4.95, −2.35]; pooled (6.83%) and per-household mean (11.67%) abstention both labelled. `longitudinal_results` is frozen and approved. CASAS longitudinal attribution added (Evidence Lab, Notice footer, homepage footer).
- **Notice:** real 22-episode day stays restricted (`notice_demo_day` unavailable). New `notice_synthetic_scenario` (approved): 14 hand-written episodes (`scripts/make_notice_synthetic.py`) showing personal vs population, both disagreement directions, a wider personal range, cold start and segmented sleep, under the fixed banner "Illustrative synthetic scenario. Research findings are based on real CASAS data." The real-day slot still works and takes precedence once approved.
- Tests: `test_site.py` 25/25, node 26/26. Screenshots: `review/notice-synthetic/` (the earlier `review/notice-integration/` shots show the superseded precision and a throwaway fixture).

## Notice integration and longitudinal results (2026-12-03, owner's final Notice addendum)

- **Aggregates:** `scripts/export_longitudinal.py` writes `public/data/longitudinal-results.json` from `external/casas_longitudinal/formal/` (tag `longitudinal-protocol-v1`) after checking SHA-256 against its `SHA256SUMS`. Aggregates only, rounded. `figures.js` fills `lg.*` slots from it.
- **Homepage:** evidence message "Personal reference ranges better fit an individual's daily activity patterns." with three points (28 households, all point estimates; primary −0.51 [−0.67, −0.37]; secondary calibration 5.3 vs 1.6 pp). 12.7% is not on the homepage.
- **Notice:** rebuilt for contract 0.2 (one household day, 22 ordered episodes, coarse time of day, personal/population/compare, cold-start fallback, SLEEP note, switching-rule disclosure, not an alert queue, nothing into Prioritize). No day file: shows the layout text and status. Layout reviewed with a temporary SYNTHETIC fixture, then deleted.
- **Evidence Lab:** longitudinal section with primary, secondary, derived 12.7% (no CI) and every required disclosure; 30-second overview item; map row.
- **Status:** `longitudinal_results` approved for integration; `notice_demo_day` unavailable; `notice_switching_rule` implemented, not evaluated. Old `longitudinal_history`/`longitudinal_reference_range` removed.
- Tests: `test_site.py` 21/21 (reproducibility skips without `formal/`), node 22/22. Screenshots: `review/notice-integration/`.

## Restructure around Notice / Prioritize / Explain (2026-12-03, after acceptance)

The owner locked the positioning (daily monitoring assistant for one older adult and their caregivers; tagline, mission and principle as on the homepage). The site was reorganised into three layers, keeping the visual identity and every working function:

- **Homepage** (`index.html`, new): mission, positioning, principle, a live product preview (first three review-list items, the first with its reasons), the three capabilities with honest status, a Know the limits summary, an Evidence Lab teaser with no forced numbers.
- **Product:** `notice.html` (new; integration point, shows no data), `prioritize.html` (Care Review renamed; caregiver wording; "Why am I seeing this?" / "See the record"), `explain.html` (the former Home Replay page, with the selected item's reasons and the E0/TRACE tiers added above the unchanged replay and observer reveal).
- **Know the limits** (`limits.html`, new): eight limits with frozen figures from `evidence.json`. Separate nav item in the observer colour.
- **Evidence Lab:** research-to-product map, longitudinal study status, architecture layer 5 now Notice / Prioritize / Explain, TRACE text points to Explain and names E0 as the provisional mechanism.
- **Integration points:** `research-status.json` gains `longitudinal_history` and `longitudinal_reference_range` (both evaluation pending) and `longitudinal.file`. `notice.js` validates and renders the file (`docs/notice-contract.md`). The explanation integration is unchanged (`explain.js`), with shared helpers now used by Prioritize, Explain and the homepage.
- **Unchanged:** replay behaviour, observer reveal (seek to prompt, focus to contrast), `?activity=&ev=` deep links, research gating, the explanation contract, every data file except `research-status.json`, all frozen figures.

Checked in the browser (port 4317): every page at 1280 px; 375 px and 320 px with no horizontal overflow; all 60 figure slots filled; no console errors; WCAG AA contrast on about 1,100 text elements; reasons panel, budget, replay links, observer reveal and both redirects. The Notice gating was tested end to end with a temporary SYNTHETIC file and temporary statuses, then restored and deleted (history-only and history-plus-range both render as specified). Tests: `test_site.py` 16/16, node 22/22. Screenshots: `review/restructure/`.


**Status: pre-integration acceptance complete. The website is ready for final integration. Development is stopped.** No new features were added in the acceptance pass; only frontend defects were fixed.

## Run it

```bash
.venv/bin/python -m http.server 4317 --bind 127.0.0.1 --directory web/public
```

Open http://127.0.0.1:4317/. The pages use ES modules, so they must be served over HTTP; `file://` does not work.

Tests:

```bash
.venv/bin/python web/tests/test_site.py
```

```bash
node --test web/tests/*.test.mjs
```

## Pages

| Page | What it does |
|---|---|
| **Home Replay** (`index.html`) | Mission, what the sensors can and cannot establish, a real Study B recording replayed on the floor plan, observer reveal. `?activity=rNN[&ev=N]` replays a Care Review activity and highlights a cited event |
| **Care Review** (`care-review.html`) | Attention challenge (frozen figures; per-ten comparison gated), review journal of 16 curated activities with a review budget, evidence panels and replay links, frozen held-out figures for each part of the order |
| **Evidence Lab** (`evidence.html`) | Three reading depths: 30 seconds, 2 minutes (architecture, LLM panel, the headline we kept, what we chose not to build), full detail |

## Acceptance test results (2026-12-03)

### Automated

| Suite | Result |
|---|---|
| `test_site.py`: provenance, reproducible exports, privacy scan, gating, links, markup, no hard-coded figures | 15 / 15 pass |
| `explain.test.mjs` + `figures.test.mjs`: contract, state gating, fallback reasons, helpers, every figure from data, shipped-file gate | 13 / 13 pass |

### Functional (in the browser, server on port 4317)

| Area | Checks | Result |
|---|---|---|
| Navigation | Nav links on all pages, `aria-current`, skip link, logo link name | Pass |
| Links and assets | Every local `href`/`src`, every data file, the floor plan; console errors on every page | Pass. No errors. The only 404s were the browser's own `/favicon.ico` lookups; the pages declare an SVG icon |
| Home Replay | Play, pause, 1×/2×/4× speed, restart, scrub, reveal (`aria-expanded`, focus moves to the contrast section), 33-row event table | Pass |
| Replay from Care Review | `?activity=r05&ev=10`: 122 events, event 10 highlighted, clock at 0:50, no reveal, focus on the title. `?activity=r99` shows a readable error | Pass |
| Care Review | Budget 10% / 30% / all → 2 / 5 / 16 entries with the "not confirmed error-free" note; both challenge choices; Evidence opens and closes (`aria-expanded`); replay links; band figures; required statement | Pass |
| Evidence Lab | Three tabs (click, arrows, direct link, back/forward); LLM panel for all four conditions; extension toggle; architecture text alternative; five detail tables; TRACE box | Pass |
| Figures | 41 figures on Evidence Lab, 4 on Home and 3 on Care Review, all filled from `evidence.json` | Pass |

### Responsive

No page-level horizontal overflow at 320, 375, 768 or 1280 px on any page or reading depth, with every evidence panel open and the LLM extension shown. The architecture diagram and forest plot scroll inside their own frames on phones.

### Accessibility

- **Keyboard:** real Tab presses through Care Review reach skip link → logo → nav → challenge → budget → Evidence → Replay → details, each with a 3 px solid focus outline. Evidence Lab tabs follow the WAI-ARIA tabs pattern. Replay keys: Space, ← → (1 s), Shift + arrows (10 s), Home, End.
- **Contrast:** computed for every visible text element on six page states (1,435 elements). All meet WCAG AA (4.5:1, or 3:1 for large text).
- **Target size:** controls are at least 24 px (WCAG 2.2).
- **Screen readers:** one h1 per page, unique IDs, alt text, labelled controls; live regions for the challenge, budget and LLM results; `role="img"` with full labels on meters, duration bars and the forest plot; the architecture diagram has a text alternative; every sensor event is also listed as text.
- **Reduced motion:** CSS turns off transitions and animations. `replay.js` reads `prefers-reduced-motion` and drops the sensor pulses and smooth scrolling. This was checked by inspection, because the browser pane cannot emulate the setting.
- **Not done:** a screen-reader pass with VoiceOver or NVDA, and an automated axe audit.

### Works without TRACE

The site ships no explanation file, and `explanation.state` is 1. I tested three cases end to end by temporarily editing the served status file, then restored it from git and deleted the test file:

| Case | Panel shows |
|---|---|
| TRACE requested, status "implemented but not evaluated" | Existing evidence, plus "E3 is not approved for integration (Implemented but not evaluated)." |
| TRACE approved, no file | Existing evidence, plus "No approved E3 file is available." |
| TRACE approved, file fails the contract | Existing evidence, plus "The E3 file failed the contract check (8 problems)." |

## Defects found and fixed in this pass

| # | Defect | Fix |
|---|---|---|
| 1 | Scientific figures typed into page prose: Evidence Lab headline cards, "not built" list and claims table; Care Review bands intro; Home model note | Moved to `[data-fig]` slots filled by the new `assets/figures.js` from `data/evidence.json`. The LLM spend (USD 7.55) was added to the export with a provenance test. A new test rejects result-style numbers typed into a page |
| 2 | Two rounding errors in typed figures. The Home note gave the Study B lower bound as 0.08 (data 0.0746). The claims table gave the baseline upper bound as 0.83 (data 0.8250) | Both now render from the data (Home: 16.7% [7.5%, 27.3%]; claims: 0.78 [0.72, 0.82]) |
| 3 | Home reveal said "almost all" prompt anticipations were in a single task; the frozen result is all 9 of 9 in task 9 | Changed to "all of them in a single task" |
| 4 | On phones, the Evidence Lab 2-minute view was 148 px wider than the screen (the single-column grid grew to the forest plot's minimum width) | Single-column grids use `minmax(0, 1fr)`; the plot scrolls in its frame |
| 5 | Care Review band figures: each priority glyph rendered as one tall bar on its own line | The band label rule no longer applies to the glyph |
| 6 | Arrow keys on the focused replay scrubber moved 0.1 s, not the documented 1 s / 10 s | The scrubber uses the documented steps |
| 7 | Evidence Lab ignored hash changes on an open page (back/forward between depths) | Added a `hashchange` listener |
| 8 | A fallback from a requested E0/E3 state looked the same as a deliberate state 1, although the contract says the panel explains why | The method line now gives the reason |
| 9 | Phone layout removed the evidence panel's inner padding, so text touched its border | Padding restored on narrow screens |
| 10 | Details summaries (23 px) and the LLM extension checkbox (13 px) were below the 24 px target size; the checkbox label gained stray spaces | Larger targets, and the label text wrapped in one span |

## Outstanding defects

None known. These are limitations, not defects:
- On phones the forest plot is wider than the screen and scrolls sideways inside its frame. The trained baseline sits at the right edge, so it is hidden until the reader scrolls.
- Two phrases in prose are verbal summaries, not data-bound: "about one error in four" and "about one first prompt in six". Both match the frozen figures (24.8%, 16.7%).

## Files modified in this pass

- **Pages:** `public/index.html`, `public/care-review.html`, `public/evidence.html`
- **Scripts and styles:** `public/assets/figures.js` (new), `public/assets/evidence.js`, `public/assets/explain.js`, `public/assets/replay.js`, `public/assets/site.css`
- **Data:** `public/data/evidence.json` (regenerated; adds `llm.spend_usd`), `scripts/export_site_data.py`
- **Tests:** `tests/figures.test.mjs` (new), `tests/explain.test.mjs`, `tests/test_site.py`
- **Docs:** `README.md`, `PROGRESS.md`, `docs/architecture.md`, `docs/explanation-contract.md`
- **Screenshots:** `review/final-*.jpg` (13, new)

No research script, data file, protocol, frozen output or root README was touched.

## Final screenshots

`web/review/`:
- **Desktop:**
  - `final-desktop-01-home-hero`
  - `-02-home-observer-reveal`
  - `-03-replay-review-activity`
  - `-04-care-challenge-journal`
  - `-05-care-evidence-panel`
  - `-06-care-band-figures`
  - `-07-evidence-30s`
  - `-08-evidence-llm-panel`
  - `-09-evidence-headline`
  - `-10-evidence-claims`
- **Mobile (375 px):**
  - `final-mobile-01-home`
  - `-02-care-evidence-panel`
  - `-03-evidence-llm`

Earlier `v2-*` rounds are kept for comparison. They show two defects fixed since: the band glyphs and the mobile overflow.

## Provisional statements and research-dependent components

| Item | Where | Current handling | Depends on |
|---|---|---|---|
| Per-ten yield comparison and ratio | Care Review challenge | Hidden; status "evaluation pending"; frozen §1.7 figures shown | Research confirming denominators (§1.6 reports 31 of 46 in the top tenth, §1.7 reports 30 of 46) |
| E0 explanations | Care Review evidence panel (state 2) | Not shown; status "implemented but not evaluated" | Owner approval and an approved file |
| TRACE (E3) explanations | Evidence panel (state 3); Evidence Lab TRACE box | Status label only, no numbers, no outputs | Devin's evaluation, owner approval, file. The box text must be edited by hand |
| Scientific audit corrections | Any figure | Frozen figures; all prose numbers come from `evidence.json` | Research team; re-run the export after corrections |
| 460-activity LLM extension | Evidence Lab | Labelled "logged extension", "not independent validation"; 302 governs | None (frozen) |
| Slower participants and unmatched alerts | Evidence Lab claims table | Tagged "development data only · not evaluated on held-out participants" | Would need a held-out evaluation |
| 7 of 53 task steps have a documented sensor | Evidence Lab, explanation panel | Tagged "development documentation" | None |
| Journal priorities and development error rates | Care Review | Development out-of-fold scores, stated on the page | None |
| Sensor positions | Home Replay floor plan | M01→M001 and AD1→A001–A003 are inferences from naming, stated on the page | Confirmation from the dataset owner |
| External validation, human decision experiment, caregiver interviews, usability observations | Nowhere | Status "unavailable" | Studies not run |
| Clinical or safety effectiveness | Nowhere | Status "not supported"; explicitly disclaimed on every page | — |

**Clinical-claim scan:** every mention of safety, falls, emergencies, diagnosis or clinical need is a disclaimer.

**Fabricated content scan:** no TRACE or E0 output exists or is shown. The only explanation-like fixture is the synthetic one in `tests/explain.test.mjs`, which is never served.

## Final integration checklist

- **Before integrating anything:**
  - [ ] The research owner marks the item `approved_for_integration` in `public/data/research-status.json`. Never change it on a session's or tool's word.
  - [ ] Any new or corrected figure goes through `scripts/export_site_data.py` into `data/evidence.json`, with a provenance check in `test_site.py`. Prose numbers use `[data-fig]` keys in `assets/figures.js`.
- **E0 or E3 explanations** (full steps in `docs/explanation-contract.md`, "Integration steps"):
  - [ ] File in contract `0.1-provisional` format, or the adapter updated to the producer's final contract.
  - [ ] `activity_ref` values in `r01`…`r16`; `event_index` within each activity's timeline.
  - [ ] File at `public/data/explanations-e0.json` or `public/data/explanations-e3.json`.
  - [ ] Status approved and `explanation.state` set to 2 or 3.
  - [ ] Both test suites pass (the shipped-file gate validates the file).
  - [ ] Browser check of several entries, event links and an activity without an entry.
  - [ ] Evidence Lab TRACE box text updated; TRACE figures only through the export.
- **Per-ten yield comparison:**
  - [ ] Research confirms the denominators and uncertainty.
  - [ ] Set `attention_yield_comparison` to approved. The page code already computes the per-ten values from `evidence.json`.
  - [ ] Remove or adjust `test_gated_numbers_not_hard_coded` only if wording requires it.
- **After any integration:**
  - [ ] Rerun both suites.
  - [ ] Check for horizontal overflow at 375 px.
  - [ ] Retake the affected `final-*` screenshots.
- **Before going public** (owner decisions; this session does not push or deploy):
  - [ ] Deployment authorised.
  - [ ] Logo A or B chosen.
  - [ ] AI-use wording confirmed.
  - [ ] Screen-reader pass and axe audit.

## Dependencies on other sessions

- **TRACE (Devin):** final integration contract, evaluation and approved outputs.
- **Research and audit:** the per-ten denominators, and any corrections to frozen figures.

## Data privacy

- **Served per-person data:** `review-sample.json` (16 development timelines) and `replay-example.json` (1 development recording).
  - The owner approved publishing both on 2026-12-03 (redistribution review, option B).
  - They carry no hashed or original ID and no diagnosis, but remain linkable to public CASAS records.
  - Adding examples needs a new approval.
- **Acceptance scan of every served file:** no participant or session identifiers, no hashed IDs, no diagnosis fields, no holdout records, no private paths, salts or keys, and no full interface export.
- **Repository:** the repository outside `web/` contains participant-level files that must not be pushed to the public GitHub repository as they are. That is a separate owner decision.

## Decisions requiring owner approval

1. **Logo:** variant A or B (`review/logo-variants.html`). B is in use, provisionally.
2. **AI-use wording** in Evidence Lab. Please confirm it is accurate.
3. **Deployment:** not authorised; nothing is hosted.
4. ~~**Privacy:** publish the curated review sample and the replay example (option B)~~. Approved 2026-12-03.
