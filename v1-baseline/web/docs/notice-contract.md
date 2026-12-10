# Notice data contract (0.2-provisional)

Written 2026-12-03 by the website session, following the owner's final Notice addendum. Replaces 0.1 (a day-by-day metric history), which no producer used. **Provisional** until the first sanitized artifact is delivered: if the producer needs a different shape, change the validator and renderer in `public/assets/notice.js` and this file, not the page.

## What Notice is

A contextual daily view of one household day: every annotated activity of that day, in its original order, each with its recorded duration beside a reference range. It is not an alert queue, ranks nothing, and feeds nothing into Prioritize. It is household data and is never combined with the laboratory demonstrations.

## When Notice shows a day

**Current (final technical integration decision, 2026-12-03):** the real-day slot holds the approved v3 public demonstration, `public/data/longitudinal-demo-v3.json`, a verbatim copy of `public/demo.json` from `external/casas_longitudinal/longitudinal-website-public-v3.zip` (with `public/ATTRIBUTION.txt` → `longitudinal-attribution.txt`), copied by `scripts/export_longitudinal.py`. `research-status.json` sets `notice_demo_day` to approved and `notice.file` to that path. Its shape is the v3 shape, checked by `validateV3Demo()` in `notice.js`: `focus_category`, `notice`, `display_note`, and 22 `episodes` with `order`, `local_start_approx` (15-minute steps), `category`, `observed_approx` ("N.N min") and `m0`/`m1` = `{reference_approx: [lo, hi], position: inside|low|high, boundary_note?}`. Every string and position is shown as supplied and never recomputed; numbers are parsed only to place the marks on the bar. The page shows the rounding note (`display_note`), the risk disclosure, the owner decision, `notice` and the attribution. Each row lists, as separate kinds of the shared evidence format (`evidence-format.js`): *Recorded* (annotated duration), *Compared* (one line per reference, with any boundary note beside it) and *Not known* (why a duration differs; personal reference not yet available). The 0.2 `notice-day.json` shape below is kept for reference only.

Earlier owner decision (superseded for the demo day): the 22 real episodes stayed restricted pending privacy clearance and Notice used the labelled synthetic scenario, which remains as the fallback.

| Real day (`notice_demo_day`, `notice-day.json`, `data_kind: longitudinal_household_day`) | Synthetic (`notice_synthetic_scenario`, `notice-synthetic.json`, `data_kind: synthetic_illustration`) | Notice shows |
|---|---|---|
| approved and valid | any | The real day |
| not approved, missing or invalid | approved and valid | The synthetic scenario, under the fixed banner "Illustrative synthetic scenario. Research findings are based on real CASAS data." |
| not approved, missing or invalid | not approved, missing or invalid | A status message only |

A file is accepted only in its own slot (its `data_kind` must match). The banner text is set in `notice.js`, not by the file. The synthetic file is written by `web/scripts/make_notice_synthetic.py` from hand-written values (not derived from any household record) and is never read by `figures.js` or any results code. Neither the handoff ZIP nor its `review_only/` folder is ever copied, served or committed; `tests/test_site.py` checks that.

Statuses live in `public/data/research-status.json` (`notice_demo_day`, `notice_switching_rule`, `longitudinal_results`). Only the owner changes them. `tests/test_site.py` fails if the day file is present while `notice_demo_day` is not approved.

**Do not use `external/casas_longitudinal/formal/demo.json`.** It carries a household identifier, a calendar date and microsecond timestamps. `tests/test_site.py` fails if those appear anywhere under `public/`.

## File: `public/data/notice-day.json`

```json
{
  "contract_version": "0.2-provisional",
  "data_kind": "longitudinal_household_day",
  "label": "One household, one day",
  "provenance": "Longitudinal household study, tag longitudinal-protocol-v1; sanitized by …",
  "focus_category": "SLEEP",
  "reference_coverage": 0.8,
  "episodes": [
    {"order": 1, "category": "SLEEP", "time_of_day": "night", "recorded_min": 138,
     "personal": {"lo": 4.4, "hi": 411.6}, "population": {"lo": 41.2, "hi": 383.5}}
  ]
}
```

(Values above illustrate the shape only.)

| Field | Rule |
|---|---|
| top level | exactly the seven keys above; unknown keys are errors |
| `label`, `provenance`, `focus_category` | text; rejected if they contain a `YYYY-MM-DD` date, a clock time, `hh<digits>` or a participant-style ID |
| `reference_coverage` | target coverage of the references (0.8 in the study); drives "about 8 in 10" |
| `episodes` | all episodes of the day in original order; `order` must be 1, 2, 3 … with no gaps |
| `category` | upper-case code (e.g. `SLEEP`, `PERSONAL_HYGIENE`) |
| `time_of_day` | one of `night`, `morning`, `afternoon`, `evening`. No clock times. Producer decides the bin edges and states them in `provenance` |
| `recorded_min` | minutes, > 0, at most one decimal (the page shows whole minutes) |
| `personal` | `{lo, hi}` in minutes, at most one decimal, or `null` when fewer than 20 earlier same-category activities exist (cold start) |
| `population` | `{lo, hi}` or `null` if the population reference abstained |

## Display rules (in `notice.js`, tested in `tests/notice.test.mjs`)

- Default reference: personal where available, otherwise population, labelled "Personal reference not yet available (fewer than 20 earlier activities of this kind)". The page discloses that this switching rule was not evaluated end to end.
- The person can switch to population only, or compare both.
- Comparison words are neutral: within, longer than, shorter than. No colours that signal danger, no warning words.
- The SLEEP note: sleep may be annotated as several episodes in one night.
- Uncertainty: "a range expected to contain about 8 in 10 durations", so some fall outside on ordinary days.
- The page computes nothing but the within/longer/shorter comparison.

## Delivery checklist (for the producer)

1. Write the file with a script, not by hand, from the frozen formal run; no household ID, no date, coarse time of day, rounded minutes.
2. `node --test web/tests/*.mjs` and `.venv/bin/python -m unittest web/tests/test_site.py` pass.
3. The owner sets `notice_demo_day` to `approved_for_integration`.

## Aggregate results

Separate from any day file: `public/data/longitudinal-results.json`, written by `web/scripts/export_longitudinal.py` from the approved `public/aggregate.json` member of the handoff ZIP (read in memory; no other member is opened). Aggregates only, at the approved precision; cross-checked against `formal/results.json` when present. In a clean clone (no ZIP) the reproducibility test skips.
