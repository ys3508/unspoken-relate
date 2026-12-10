# Release checklist — final product and website quality pass

> **Experience round v3 (2026-12-05, branch `website-ux-v3`).** The navigation is now Replay · Demo · Limits · Evidence Lab · Code, the Home Replay moved to `replay.html`, and the product pages share a demo bar. Rows below that mention "Try the demo", the Home Replay on Explain, or the old Notice / Prioritize / Explain layout describe the earlier pass and are superseded; see `web/README.md` for the current structure. The clean-clone timing sentence (plan v3 step 9) is not on the site: no saved run log was found.

2026-12-03. Scope: `web/public/` presentation only. Nothing pushed or deployed. No research code, frozen TRACE component, study output, protocol or data file was changed.

## What changed in this pass

| Area | Change | Files |
|---|---|---|
| First visit | Hero now states who it is for and the problem ("Not everyone can, or will, ask for help…"), with a **Try the demo** button (→ Notice) and **Know the limits**. A two-column strip under the hero says what passive, non-camera sensors record and what they cannot observe. | `index.html`, `assets/site.css` |
| Demo route | "Three questions" is now a numbered route 1 Notice → 2 Prioritize → 3 Explain, with a data-kind tag on each (Real data / Laboratory demo). Each product page ends with a "Demo route" breadcrumb and Back / Next buttons; Explain ends at Know the limits. Navigation only, no new feature. | `index.html`, `notice.html`, `prioritize.html`, `explain.html` |
| Notice | Internal status tags ("Approved for integration", "Implemented but not evaluated") moved from the top of the page into a collapsed "Research status" panel at the bottom (same IDs, same values). The key now separates the duration (between annotated start and end) from the activity name, which is also a human annotation. The privacy disclosure and attribution now sit directly under the 22 rows, word for word. Rounding and "outside ≠ error" stay above the chart. All 22 activities, the SLEEP focus, strings and positions are unchanged. | `notice.html`, `assets/notice.js` |
| Prioritize | The intro now says this is a retrospective review, that durations are already known, that nothing is predicted, and that Notice is not an input. "Most likely to contain an error" became "where, in the study, observers most often recorded an error". Each list entry now has separate rows: **Ranked on** (task, duration), **Compared** (typical range) and **Context · not used to rank** (sensor event count). | `prioritize.html`, `assets/care-review.js` |
| Explain | The picker no longer says Notice is unavailable. The replay is labelled a development recording. The intro says playback shows sensor events and the review score, and that the observer record stays hidden until revealed. It also says the observer watched on video, the sensors did not, and the observer record was never a model input. The same point is added to the caveats after reveal. E0 stays provisional; no TRACE output is shown. | `explain.html`, `assets/explain-page.js` |

## Evidence audit (every visible number)

All figures are rendered from `data/evidence.json` / `data/longitudinal-results.json` through `[data-fig]` or page scripts; `test_site.py` rejects hard-coded result numbers. They were compared with the canonical handoff `release-prep/final-research/claims.json` and `REPORTING.md`:

| Check | Result |
|---|---|
| 46 participants vs 46 top-decile activities | The site shows only the 46 **activities** (top tenth of 460). The 46-person post-hoc table is not shown. |
| 30/46 stable sort vs 31/46 seeded | The site uses **30/46 (65.2%) [50.0, 78.3]**, matching `prespecified_stable_bands` exactly. 31/46 does not appear. |
| Remaining 90%: 103/414 = 24.9%, not 20% | No "20% in the rest" anywhere. The only 20% is the **bottom 70%** band (63/322 = 19.6%), and it is labelled that way. 103/414 is not displayed; the challenge compares the top tenth with the whole cohort (133/460 = 28.9%), the canonical comparator. |
| 3.25-fold | Absent. No fold or ratio claim on any page. |
| Clinical accuracy / caregiver workload | Absent. The only "workload" mention is the Evidence Lab disclaimer "no reduction of caregiver workload". |
| Equivalence from inconclusive results | Absent. The S2 and longitudinal weekly-flags wording says "inconclusive, not evidence that they are equivalent". |
| TRACE false acceptance < 2% | No TRACE performance number is on the site. |
| Missing CIs | None fabricated. Post-hoc complement / ratio CIs are `null` in the handoff and not shown. |
| Source labels | Notice rows: Recorded (annotated) / Compared (computed) / Not known. Prioritize and Explain: Ranking inputs / Recorded / Compared / Not known. The replay separates the Sensors, Model and Observer lanes. |

## Release checks run

| Check | Result |
|---|---|
| `test_site.py` | 27/27 pass |
| `test_presentation.py` | 2/2 pass |
| `node --test tests/*.test.mjs` | 33/33 pass |
| Local links and assets (27 references from every HTML/JS/CSS file, fetched over HTTP) | All 200 |
| Console errors and unhandled rejections (11 page states, including `?activity=r05&ev=10`, `?activity=r99` and the legacy redirects) | None |
| Figure slots | 162 across all pages, all filled |
| Horizontal overflow at 375 and 320 px (all pages, every `<details>` and evidence panel open) | None |
| Clipped text (ellipsis, line clamp, hidden overflow) at 320 px | None, apart from intentional screen-reader-only labels |
| Keyboard | Tab order skip link → logo → nav → **Try the demo**; 3 px focus outline on the new buttons |
| Replay gating | Observer lane veiled and contrast hidden during playback; shown only after Reveal (`aria-expanded` toggles) |
| Secrets (`sk-`, `AKIA`, api key, bearer, token, password, `.env`) | None (the only hits are the Evidence Lab's AI-assistance disclosure text) |
| Tracking / storage / remote fetch | None (no analytics, cookies, localStorage, beacons or remote fetch) |
| Restricted data | No ZIP, no `review_only/`, no participant or session IDs (`P001` is a sensor ID). `web/review/` sits outside `public/` and is never served |
| Public bundle | 34 files, 0.7 MB in total |

Screenshots: `web/review/release/` (10 desktop at 1280 px, 6 mobile at 375 px).

## Usability study route (tomorrow)

1. Serve: `.venv/bin/python -m http.server 4317 --bind 127.0.0.1 --directory web/public`
2. Open http://127.0.0.1:4317/ in a **fresh private window** (see issue 1), then let the participant click **Try the demo**.
3. They follow Notice → Prioritize → Explain with the Next buttons, then finish at Know the limits. No scientific documentation is needed first.
4. The site collects nothing. Do not add analytics for the study. Record observations by hand.

## Unresolved issues and blockers

| # | Issue | Owner | Status |
|---|---|---|---|
| 1 | **Stale cache.** `http.server` sends no cache headers, and a browser that saw the old CSS kept it until a hard reload. Use a fresh private window for every session. Before any deployment, add versioned asset URLs or cache headers. | Website | Open; workaround documented |
| 2 | **Post-hoc 46-person table** (REPORTING §2, H_TD − H_T −2.17 pp [−10.87, +4.35]) and **103/414 (24.9%, post hoc)** are not on the site. REPORTING says to post them only if Research approves. | Research | Waiting for approval; site keeps the verified values |
| 3 | Per-ten challenge comparison is still gated (`attention_yield_comparison: evaluation_pending`). Errata E1 now settles the 30/46 vs 31/46 question in favour of 30/46, so Research could approve it. | Research | Waiting for a status change |
| 4 | TRACE engineering result ("0 of 80 boundary claims accepted, Wilson upper 4.6%") is not shown. If it is added, it must carry "does not establish a false-acceptance rate below 2%" and "not a real-LLM evaluation". | Research / owner | Not integrated, by design |
| 5 | The v3 Notice strings `display_note` and `notice` are Chinese, shown verbatim (required) after their English translations. Judges may find the mixed language unexpected. | Owner | Decide whether to keep as is |
| 6 | `data/research-status.json` is public and contains internal governance notes (names, decision wording). It is not sensitive, but the owner may want to trim the notes before deployment; the page code reads only `status` and `explanation`/`notice`. | Owner | Optional |
| 7 | Logo: the owner's logo from `docs/logo/` is in place (header, homepage footer, favicon); the earlier SVG variants were removed from `public/assets/`. | Website | Done 2026-12-05 |
| 8 | Footers cite `docs/final-results.md` as a repository path, not a link a judge can open. | Website | Minor; would need a public repository URL |
| 9 | No VoiceOver/NVDA pass and no automated axe audit. Reduced-motion was checked by code inspection only. | Website | Open |
| 10 | Everything in this pass sits on top of uncommitted work from earlier website sessions (the restructure, Notice v3 integration, the shared evidence format). Nothing is committed. | Owner | Review the diff, then commit |
