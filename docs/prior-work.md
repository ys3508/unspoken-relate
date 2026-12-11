# Prior work and hackathon additions

This file separates what existed before this repository was created from what is added for the Relate by Neo4j Hackathon. It is updated as work is done. Nothing is listed as added until it exists in this repository.

Last updated: 2026-12-09 (repository initialization).

## 1. Where this repository came from

| Item | Value |
|---|---|
| Source repository | https://github.com/ys3508/Unspoken, branch `main` (the Unspoken public research release) |
| Baseline commit | `3a57d4d9e5d4895862b9c485d4becc6b28389d17`, "README: banner, film, website screenshots and project media", committed 2026-12-06 19:17:57 -0500 |
| Baseline tree | `f17c23b7242769aa2c8bd0c03bfadcbb5c75cc19` |
| Parent of baseline | `9687971f29df8d094d762ad4bd117e3ee7550bee`, "Unspoken public research release", committed 2026-12-05 20:23:57 -0500 |
| Baseline tag in this repository | `unspoken-baseline` |
| How it was brought over | `git clone` of the source repository's `main` branch on 2026-12-09. Both commits are kept with their original hashes, authors and dates. No history was rewritten |
| Remotes in the working copy | `origin` is this repository; `upstream` is the source repository, fetch only |

The source repository is itself a screened release. It was built from a private research archive by an allowlist builder, and that archive's Git history is not published. `PROVENANCE.md` cites the archive's commit hashes for provenance, and `RELEASE_EXCLUSIONS.md` lists what was withheld and why. This repository starts from the public release for that reason: the archive contains participant-level and linkage files that the owner withdrew from public view on 5 December 2026 (`PRIVACY_DISCLOSURE.md` §1.6–1.7).

The published website (https://ys3508.github.io/Unspoken/) is served from the source repository's `gh-pages` branch. That branch and the website source are not in this repository.

## 2. What is prior work

Everything reachable from `unspoken-baseline` is prior work. In summary:

| Area | Prior work at the baseline | Where |
|---|---|---|
| Research protocol | Preregistered protocol, amendments 1–6, freeze log, errata, timeline | `docs/`, `docs/trace/` |
| Pipeline and evaluation code | Data loading, development cross-validation, final training and one-time holdout evaluation, holdout lock, LLM comparison scripts | `scripts/`, `tests/` |
| Results | Aggregate result files for Study A, Study B, the LLM comparison and post-hoc Prioritize intervals; canonical reporting table | `data/`, `results/`, `CANONICAL_REPORTING.md` |
| TRACE | Frozen explanation engine (ledger, references, schema, verifier, renderer), synthetic suite scorer, S2 aggregate | `scripts/trace_engine/`, `scripts/trace_suite/`, `results/trace/` |
| TRACE-Synthetic | Synthetic pilot protocol, code, invented scenarios, both pilots' requests, responses and reports | `trace-synthetic/` |
| Longitudinal study | Protocol, code, tests, rounded public demo, aggregate results | `longitudinal/` |
| Release tooling and records | Public verifier, release screen, manifest, provenance, privacy disclosure, exclusions | `public_verify/`, `RELEASE_MANIFEST.json`, `PROVENANCE.md`, `PRIVACY_DISCLOSURE.md`, `RELEASE_EXCLUSIONS.md` |
| Media | Banner, film card, silent film preview, film stills, website screenshots | `media/` |
| Website and film | A static research demo and a two-minute film, published from the source repository | not in this repository |

Dates, as recorded in `docs/timeline.md` and the commit history: the first commit of the Unspoken project is dated 2 December 2026, the one-time holdout evaluation ran on 3 December 2026, and the public release was committed on 5 December 2026.

The prior work does not use Relate, Neo4j, Cypher or any graph database.

**Unrecorded here:** Devpost draft texts for Unspoken exist in the private archive, which indicates the prior work was prepared for another event. Which event, and whether it was submitted there, is not recorded in this repository and should be added by the owner before submission.

## 3. What this hackathon adds

Updated 2026-12-10 (Phase 7 branch `v2/science-whatif-intelligence`). Every row names the commit
that adds it. All of it is new code on synthetic data. No original research result, holdout or V1
file was changed (the 236 locked V1 files are checked in every final verification).

| Commit(s) | What | Functional change |
|---|---|---|
| repository initialization | New `README.md` in the hackathon template; this file; the research README renamed (see §4) | None |
| `a17268f` | V2 foundation assessment, Relate capability spike and plan | Docs |
| `499a22e`, `6e27f7c` | V2 foundation: contracts, governance gateway, journal, Relate and SQLite stores; independent audit fixes | New |
| `a1cbaad` … `a46db94` | Observability engine (C02, Phase 2) and its audit | New |
| `91125f1` … `b21503d` | Household temporal memory (C03, Phase 3); Gate 1 audit and closure | New |
| `1153aaf`, `4e610d9` | TRACE: exact lineage, computed receipts, read contract (Phase 4) | New |
| `eb296ac`, `7c6bbd3` | Care decisions, care lifecycle, belief revision (Phase 5) | New |
| `ac1577a` … `6ba48a0` | Gate 2 independent review (Devin) and closure | Fixes |
| `0928ce7` … `2a86aac` | Competing hypotheses, evidence independence, next best evidence (Phase 6) | New |
| `dccf0b8` | Phase 7G: semantic completion of Phase 6 | Fixes and new rules |
| `6314ae0` | Phase 7A/7C: scientific knowledge registry (separate Relate store), importer, governance | New |
| `3fb9541` and later | Phase 7B science in the engines, 7D What-if, 7E self-audit, 7F capability planning, 7H evaluation, judge artifact and contracts | New |

**Not done (see `docs/v2/phase7/gate3-review-boundary.md`):** an HTTP bridge, a deployed product,
any real-data study. Real-data research is blocked by governance and data availability, not by
missing features.

To see exactly what was added after the baseline:

```bash
git log --stat unspoken-baseline..HEAD
git diff --stat unspoken-baseline..HEAD
```

## 4. Changes made to prior files during setup

Two, both recorded here so the baseline stays checkable:

1. `README.md` (the research release README) was renamed to `UNSPOKEN_RESEARCH_README.md`. Its bytes are unchanged (SHA-256 `9df71c89b094fc82769384967cd8994153059920594a2ebda907b080ca957eaa`).
2. `RELEASE_MANIFEST.json`: the `path` of that one entry was updated to the new name and a dated sentence was appended to its `note`, so that `public_verify/verify_public.py` keeps checking the same bytes. No hash in the manifest changed.

No result file, protocol, report, model output or holdout record was edited. `LICENSE` and `.gitignore` are unchanged.

## 5. Checks run on 2026-12-09 before the first push

| Check | Result |
|---|---|
| Credential patterns (provider keys, GitHub and cloud tokens, private-key headers, provider batch and request IDs) across every commit | 0 matches |
| Environment files, salt files, pickles, NPZ arrays, archives in any commit | none |
| Project release screen, `public_verify/screen_release.py` with `public_verify/screen_allow.json` | 24 findings, all on the documented allowlist (public dataset file-name ranges, public household archive names used as configuration, synthetic test values); 0 unexplained |
| Largest file in history | `media/unspoken-film-teaser.gif`, 2.9 MB; nothing else above 1 MB |
| `public_verify/verify_public.py` at the baseline | ends `PUBLIC LEVEL-1 CHECKS PASSED`; 21 checks passed, the rest reported by the script as not run (need public data) or unavailable (withheld artefacts) |

These checks cover this repository only. They say nothing about the private archive, which was not pushed anywhere.

## 6. Licences and third-party material

| Material | Licence or status | Note |
|---|---|---|
| Code in this repository | MIT (`LICENSE`) | Unchanged from the source repository |
| CASAS datasets | CC BY 4.0, Diane Cook, CASAS, Washington State University; Zenodo 15716889, 15717153, 15712834, 15708568, 16343844, 17180309 | Raw data is not redistributed; `scripts/fetch_data.py` and `longitudinal/fetch.py` download it from Zenodo. Derived aggregate files under `data/` carry the same licence and the attribution in `UNSPOKEN_RESEARCH_README.md` and `longitudinal/public/ATTRIBUTION.txt` |
| Film opening scene and film stills in `media/` | AI-generated dramatization, not study participants | As stated in the research README |
| Homepage photographs visible in website screenshots | Unsplash License, credited on the website | As stated in the research README |
| Python dependencies | Each under its own licence; pinned in `requirements-lock.txt` | Installed from PyPI, not vendored. Individual licences were not audited in this setup step |
| Relate | Apache License 2.0 (per the contest rules) | Not yet a dependency |

## 7. AI tools

- **Prior work:** developed with substantial help from AI coding assistants. The release commit carries a `Co-Authored-By: Claude` trailer, and the handover documents under `docs/trace/` describe work passed between agents. The historical LLM comparison and the two synthetic pilots sent requests to the Anthropic API (`PRIVACY_DISCLOSURE.md`).
- **This repository's setup:** done with Claude Code on 2026-12-09 (clone, audit, this file, the README).
- **Hackathon work (2026-12-09 to 2026-12-11):** written with AI assistants in separate roles.
  The owner directed every phase and decided every gate.
  - Claude Code (Anthropic) implemented the engine code, tests and reports. Commits carry a
    `Co-Authored-By: Claude` trailer.
  - Devin (Cognition) performed independent reviews (`docs/v2/review/`).
  - ChatGPT (OpenAI) drafted specifications and evaluation designs.
  - Biomni produced the scientific evidence reports, whose structure the registry imports. Their
    cell text stays local and is not redistributed.
  - Claude (chat) designs the independent hidden benchmark (UIB); the engine work never read it.
  - Codex builds the frontend from the versioned contracts.
- No model was trained. The engine work used synthetic data only. One external computation over
  the public CASAS files (pooled aggregates that include the original holdout persons) is
  disclosed in `docs/v2/holdout-exposure-disclosure-2026-12-09.md`.

## 8. Open questions

1. **Eligibility.** The contest's Official Rules (§3) say projects must be started on or after 11 November 2026, that pre-existing projects are not accepted, and that a participant's own earlier code may be reused if disclosed, with only work done during the Contest Period judged. The contest overview page says a project "can be new or extend something you already have". The prior work's first commit is dated 2 December 2026. Whether this entry qualifies is for the organizers to say; this file makes no claim either way.
2. **Other event.** See the unrecorded item in §2.
3. **Data for the graph.** The contest rules (§9) say not to use Relate with sensitive or regulated data. The graph must be limited to already-public aggregate, provenance or synthetic material.
4. **Open items inherited from the prior work.** The remediation steps 2–6 in `PRIVACY_DISCLOSURE.md` §2 are still marked proposed.
5. **Submission requirements not yet met:** the GitHub topic `relate` on this repository, a persistent Relate store, working code with Relate running, and a 1–2 minute demo video.
