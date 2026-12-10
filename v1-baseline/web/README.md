# Unspoken website (`web/`)

**unspoken.** Help, even when you cannot ask.

A daily monitoring assistant for one older adult and their caregivers, built on passive, non-camera household sensing. **Mission:** care should not depend on the ability to ask for it. **Principle:** AI should make uncertainty visible, not hide it. It is a research prototype, not a fall detector, an emergency system, a diagnostic tool or a clinically validated system. The demonstrations use documented tasks recorded in a research apartment.

Navigation on every page: **Replay · Demo · Limits · Evidence Lab · Code** (Demo opens step 1). The three product pages share a demo bar: the tag "Research demo · not available as a product", the steps 1 How was the day? · 2 What should I look at first? · 3 Why this one?, the step's data source and a Next button.

| Layer | Page | File | Role |
|---|---|---|---|
| Homepage | **Home** | `public/index.html` | Six sections: hero; click-to-reveal "What the home sees is not the whole story." (same data as Replay); three product previews drawn from the real demo data; three research-to-product cards; "We let the evidence decide."; closing with the five limits |
| Replay | **Replay** | `public/replay.html` | One laboratory recording: floor plan, sensor captions in the layout's own words, Sensors / Model / Observer lanes, 4× autoplay when opened (not under reduced motion), and the observer reveal "Two records. One activity." `?activity=rNN[&ev=N]` shows a review-list activity's record without a reveal |
| Product | **Notice** (step 1) | `public/notice.html` | "How was the day?" A 24-hour timeline of the rounded household day, live within/outside counts in neutral colours, one line per activity (all 22, each expandable); everything else in "About this data" |
| Product | **Prioritize** (step 2) | `public/prioritize.html` | "What should I look at first?" Review share and the list first; "Why this review order?" with the three held-out bands at one decimal and the choice question; reading notes folded |
| Product | **Explain** (step 3) | `public/explain.html` | "Why this one?" Four evidence cards for the activity passed from Prioritize (`?activity=rNN`), the task's development-set share of activities with an observer-recorded error (`data/task-proportions.json`), what you can do next; mechanism status folded |
| Boundary | **Limits** | `public/limits.html` | Can show / cannot establish, the 7 of 53 squares, the Study A detection split, one line per limit (details folded), who could be affected |
| Evidence | **Evidence Lab** | `public/evidence.html` | 01 at a glance (findings table, From research to product) · 02 five findings, each title, chart, finding, product meaning · 03 how we built it · 04 full evidence, folded, Expand all · 05 Verify our published results |

Old addresses redirect: `explain.html#intro-title`, `#replay` (and `?…&ev=N`) → `replay.html`; `index.html?activity=…` → `replay.html?activity=…`; `care-review.html` → `prioritize.html`.

More documentation:
- [`docs/architecture.md`](docs/architecture.md): frontend architecture, design system, component and data inventory;
- [`docs/explanation-contract.md`](docs/explanation-contract.md): the provisional contract for E0/TRACE explanations;
- [`docs/notice-contract.md`](docs/notice-contract.md): the provisional contract for longitudinal household data (Notice);
- [`PROGRESS.md`](PROGRESS.md): status, research-dependent checklist, test report, open decisions.

## Run it locally

From the repository root:

```bash
.venv/bin/python -m http.server 4317 --bind 127.0.0.1 --directory web/public
```

Then open http://127.0.0.1:4317/. Any static server works; no build step is needed. The pages use ES modules, so they must be served over HTTP: opening the files directly does not work.

To regenerate the data files from the committed research outputs (read-only on the research side; the output is deterministic):

```bash
.venv/bin/python web/scripts/export_replay.py
```

```bash
.venv/bin/python web/scripts/export_site_data.py
```

```bash
.venv/bin/python web/scripts/export_task_proportions.py
```

The last one writes `data/task-proportions.json` (per-task development counts from `data/phase2/results.json`; `test_site.py` checks every row against `docs/phase2-report.md` §3.2).

## Figures and links written into the pages

Every `data-fig` number, chart position and repository/video address is written into the HTML by one script, from the same data files and formatters the pages use at run time (`public/assets/figures.js`). Run it after any change to a page or a data file:

```bash
node web/scripts/bake_figures.mjs
```

`--check` exits 1 if a page is out of date (the tests run the same check). The repository address, the branch for file links and the video address are kept in one place, `scripts/links.mjs`; pages carry `data-repo="<path>"`, `data-repo-clone` and `data-video` instead of typed addresses.

## Tests

```bash
.venv/bin/python web/tests/test_site.py
```

```bash
node --test web/tests/*.test.mjs
```

`presentation.test.mjs` and `test_presentation.py` are synthetic presentation regression tests for the shared evidence format (qualifiers kept whole and together, missing evidence and insufficient history, ranking inputs kept apart from context, no qualifier hidden by CSS); they are not clinical or human-subject validation. `notice.test.mjs` checks the Notice contract 0.2, the v3 demonstration file, gating, the switching rule and neutral wording. `test_site.py` checks provenance (every transcribed number against `docs/final-results.md`, and that exports are reproducible), privacy (no identifiers, diagnosis, paths or secrets in served files), research-status gating, links, page markup, and that no result-style number is typed into a page. `explain.test.mjs` checks the explanation contract, state gating, the shared helpers and any shipped explanation file. `figures.test.mjs` checks that every in-prose figure renders from the data files and that the pages are baked. `ux.test.mjs` checks that no observer content is in the homepage or Replay markup before Reveal and that only the Reveal handlers write it, that old Replay anchors redirect, that the activity ID travels from Prioritize to Explain, that the three explanation status labels are the same everywhere, and the demo bar.

## Research status

`public/data/research-status.json` decides what may be presented. Statuses: frozen and approved; implemented but not evaluated; evaluation pending; approved for integration; not supported; unavailable. Change a status there, not in page code. Currently:
- **Frozen and approved:** held-out results, the LLM comparison (302 primary, 460 extension) and the review bands.
- **Evaluation pending:** the attention per-ten yield comparison, which waits for confirmed denominators, so the page shows no per-ten numbers or ratio. Also pending: scientific audit corrections.
- **Approved for integration:** public use of the curated review sample and the replay example (owner approved option B on 2026-12-03).
- **Implemented but not evaluated:** E0 (the selected explanation mechanism; its outputs are not shown) and TRACE explanations. Prioritize and Explain show state 1, existing evidence.
- **Longitudinal results:** aggregates frozen and approved (homepage, Evidence Lab), from `scripts/export_longitudinal.py`. **Notice:** the approved v3 public demonstration day (22 activities, rounded, verbatim, with its disclosures and attribution); labelled synthetic scenario as fallback. **Switching rule:** implemented, not evaluated end to end.
- **Unavailable or not supported:** external validation, human decision experiment, caregiver interviews, usability observations, clinical effectiveness.

## Privacy

- The site holds holdout **aggregates** only, plus development records: **one** Study B recording (`replay-example.json`) and a **curated sample of 16** Study A activities (`review-sample.json`, chosen by a fixed rule that never looks at a score, band or outcome). It holds no holdout record, no participant or session identifier, no hashed activity ID and no diagnosis.
- **The owner approved publishing the curated review sample and the replay example on 2026-12-03** (option B of `docs/redistribution-review.md`). Their timelines can still be linked to the public CASAS records, and they carry model-generated priorities; keep the sample small and keep the limitation statements on every view. Deployment itself has not been authorised.
- The complete participant-level interface exports (`data/interface/*_activities.json`) are **not** copied into `web/` and must not be published.
- **Removing or hashing identifiers is not anonymisation.** The source data is public, and every exported timeline is unique on its first 10 events. Anyone can match the replay recording to its CASAS source record, and from there to that participant's published diagnosis code. See `docs/redistribution-review.md`.
- The pages never state or imply anything about a participant's health.

### Exported fields (`data/replay-example.json`)

| Field | Content |
|---|---|
| `task`, `task_title` | Study B task number and name (14, Cook oatmeal) |
| `duration_s` | Full task duration in seconds (667.0) |
| `observer_first_prompt_s` | Time of the experimenter's first prompt (89.0) |
| `timeline_ends_at` | `"first prompt"`: events after the prompt are removed |
| `alert_s_at_10_per_100` | Time of the model's first alert at the frozen 10-per-100 threshold (`null`: no alert) |
| `ticks` | 8 × `[time_s, score]`: the model's score every 10 s up to the prompt |
| `timeline` | 33 × `[time_s, sensor_id, message]`, times relative to task start |
| `model` | `name`, `scale`, `alert_rule` (text) |
| `selection` | `rule` (text), `task_documented_share` per task, `n_candidates`, `candidate_rank` |
| `provenance` | Source, licence and the changes made |

The script drops the hashed `id` and the `location` field from the source record.

## How the replay example was chosen

The rule is fixed in `scripts/export_replay.py` and does not use model scores or alerts:

1. **Task:** the Study B task with the highest share of events from the 16 sensors whose location the floor plan documents. That is task 14, with a share of 0.187.
2. **Recording:** among that task's 25 development recordings with a first prompt, sort by first-prompt time, then by duration, then by event count. Take the lower median, which is number 13 of 25.

The model happened not to alert in this recording. Because the rule ignores the model, that was not chosen either way.

## Where sensors are drawn (decisions for review)

- **Motion sensors** are drawn where the plan draws them. The plan labels them M01–M51; the data uses M001–M051, so the match is an **inference from naming**. The frozen sensor map in `results.json` lists motion sensors as undocumented. The page says so.
- **Burner and water** (A001–A003) are placed at the plan's AD1-A/B/C labels. That is also an inference from naming.
- **Fridge, freezer, microwave and lights** are placed beside their text labels on the plan.
- **Kitchen cupboard** sensors (D007, I001, I002, I004, I006, I007) appear only in the plan's legend. They are shown as chips in a legend box, not at a position.
- **Every other sensor** (here M052 and P001: 16 of the 33 events) is listed in the event log but never placed.

## Visual direction

Palette: Canvas `#F5F2EA`, Linen `#E8DFD0`, Sage `#82968A`, Amber `#BB916C`, Ink `#303832`. Sage and Amber are used for fills and marks; text uses darker variants that pass WCAG AA. The full token table is in [`docs/architecture.md`](docs/architecture.md).

| Role | Text colour | Contrast on Canvas |
|---|---|---|
| Body text | Ink `#303832` | 10.8:1 |
| Secondary text | `#5C5650` | 6.5:1 |
| Sensor record | Sage ink `#4F6457` | 5.7:1 |
| Observer record | Amber ink `#7E5634` | 5.7:1 |
| Model output | Slate `#45505A` | 7.4:1 |

No red or green signals danger or safety. Priority is shown by text and a three-bar glyph.

Fonts are system fonts only: a serif stack (Iowan Old Style, Palatino, Georgia) for headings and a system sans for text. No web fonts are loaded.

### Logo

The owner's logo, from `docs/logo/` (originals kept there, untouched): `logo.png` is the full logo (the U holding a person, with the wordmark "Unspoken"), `logo1.png` is the icon alone. The served copies in `public/assets/` are cropped and resized from them, in one colour (`#184631`) on a transparent background:

- `logo-unspoken.png` (360 × 96): header of every page and the homepage navigation;
- `logo-unspoken-large.png` (1125 × 300): homepage footer;
- `logo-icon-32.png` and `logo-icon-180.png`: favicon.

On the dark navigation and footer the same files are shown in cream with a CSS filter (`brightness(0) invert(95%)`); on light backgrounds they appear in the original green. The wordmark is an image, so no web font is loaded for it.

## Accessibility (tested)

- **Home Replay keyboard:** Tab order is skip link → restart → play → scrub → speed (one stop; arrows choose) → reveal. The arrow keys use the same 1 s / 10 s steps when the scrubber has focus.
  - Space plays and pauses. ← → move 1 s, Shift + arrow 10 s, Home and End jump to the ends.
  - Reveal sets `aria-expanded`, seeks to the prompt and moves focus to the contrast section.
- **Home Replay:** a Restart button replays from the start. Every sensor event is also listed as text in a table, and `?ev=N` highlights the cited event.
- **Care Review:** the challenge and budget controls are native radio groups with legends; results update in `aria-live="polite"` regions.
  - Each Evidence button sets `aria-expanded` and `aria-controls`.
  - Tested with the keyboard: arrow keys change the budget, then Tab and Enter open the first entry's evidence, with a visible focus outline.
- **Evidence Lab:** the reading depths follow the WAI-ARIA tabs pattern (arrow keys, Home, End; tested). The forest plot carries a full text label.
- **Evidence Lab:** the architecture SVG has a title, a description and a text alternative in a `<details>` element. On narrow screens the diagram scrolls inside its frame and the claims table stacks into labelled rows.
- **Motion:** `prefers-reduced-motion` turns off the sensor pulses.
- **Layout:** no page-level horizontal overflow at 375 px wide on any page.

## Usability evaluation (planned, not yet run)

No usability sessions have been run, so there are **no observations** to report. The checks below are planned. Each uses neutral, open-ended questions that do not suggest the answer.

| Misreading to check | Neutral questions |
|---|---|
| A low place in the order is read as "safe" | "What would you do with the activities near the bottom of this list?" · "What does a low position tell you?" |
| The model's order is confused with the observer's record | "Where do you think these numbers come from?" · "Who or what decided that an activity had an error?" |
| The product is taken for emergency detection | "When would you use this?" · "What would you expect it to do if something went wrong right now?" |

For each, record what the participant says in their own words, and whether they read it correctly without help. Report only what was observed.

## Attribution

- Data and floor plan: Cook, D. (2025). *CASAS Smart Home dataset – scripted complex activities, activity scores, and cognitive diagnosis* [Data set]. Zenodo. https://doi.org/10.5281/zenodo.15717153. Licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- Changes made: trimmed to the task window, times made relative to task start, events after the first prompt removed, and derived model scores added.
- Paper requested by the dataset README: B. Das, D. J. Cook, N. C. Krishnan, M. Schmitter-Edgecombe, "One-class classification-based real-time activity error detection in smart homes," *IEEE J. Sel. Topics Signal Process.*, 10(5):914–923, 2016. doi:10.1109/JSTSP.2016.2535972.
