# Disclosure 4 — aggregate parse of scripted-CASAS session files that include holdout persons

Date of event: 2026-12-09. Date written: 2026-12-09. Status: **recorded here as a dated addendum; not yet entered in the pinned V1 records (see §6).**

This file adds a disclosure. It changes no result, no protocol text and no hash-pinned file of the original release.

The original study numbered its disclosures 1 to 3 (`docs/timeline.md`). This is the fourth. It is the first that happened after the holdout evaluation and after the public release.

## 1. What happened

The project owner used an external research tool (Biomni Lab) for literature and dataset discovery. As part of its report, that tool wrote and ran `reproduce_casas_profile.py` (kept unchanged at `docs/research/biomni/reproduce_casas_profile.py`).

The script:

1. downloads the public `cognitive_errors.zip` archive of the scripted CASAS dataset from Zenodo;
2. loops over **every** `RawData/P*.txt` session file, 328 files;
3. prints six aggregates over all files together.

| Aggregate printed | Value in the Biomni report |
|---|---|
| Number of session files | 328 |
| Share of task segments "classified by folder" (denominator assumed to be 328 × 8) | reported as 49.6% unlabelled |
| Error-marked events, and the share of them on experimenter events | 844; 13.2% |
| Distinct error code numbers | 190 |
| Inter-event gap: median, 95th percentile, share above 60 s | reported in report §2.3 |
| Share of events by sensor type | reported in report §2.3 |

The original study's holdout is defined by person: 97 of 326 persons (`docs/open-questions.md`, Q1). The script has no access to the split, which was never published, so it could not have excluded those persons. Every aggregate above was therefore computed over development and holdout sessions together.

## 2. What was and was not exposed

| | |
|---|---|
| Read | Label marks, error codes and event timestamps in holdout persons' session files, as part of an all-file aggregate |
| Output | Six pooled aggregates. No per-person, per-file or per-split figure appears in the script's output or in the report |
| Not done | No model was fitted. No threshold, feature or rule was chosen. The holdout results of the original study were not recomputed, re-read from participant-level files, or re-analysed |
| Not assessed | Whether these pooled aggregates reveal anything about the holdout beyond what the original study already published. They are treated as exposed without that analysis |

Three statements in the Biomni deliverables say the holdout was not accessed: the note under the report title, the heading of report §4.3, and the script's docstring. They are accurate about the holdout *results* and inaccurate about the holdout *files*.

## 3. Why it matters

Protocol amendment 4 states: "From this amendment on, no holdout record is accessed in any form, including aggregate counts", with the single exception of `scripts/evaluate_final.py` at tag `evaluation-v1`. An all-file aggregate is access in that sense.

The effect on the original results is nil, for a reason of order, not of size:

- the holdout evaluation ran once on 3 December 2026 and its results were frozen and published before this event (`docs/timeline.md`);
- nothing computed on 9 December can have influenced them.

The effect is forward-looking. These aggregates now exist in the project's documents. They must not shape any new analysis on the scripted CASAS data, and the scripted-CASAS holdout cannot serve as an unexposed test set for anything that follows.

## 4. How it happened

The repository's guard, `check_holdout_access()` in `scripts/unspoken_data.py`, protects the repository's own loaders. It cannot protect a public archive downloaded outside the repository by a tool that does not use those loaders. The rule existed in the protocol; the tool was not given a mechanism that enforces it, and it was not given the list of development persons, which is withheld.

## 5. What was done, and the controls from here on

Done on 2026-12-09:

- The exposure was identified during the file-level reconciliation of the Biomni deliverables (`docs/research/biomni-reconciliation.md` §4).
- The script was **not** run again during that reconciliation or during the work that produced this file. The reconciliation's own check script (`docs/research/tools/biomni_checks.py`) reads no CASAS file.
- The Biomni deliverables are kept byte-for-byte as received, as the record of what was run.

Controls:

1. `reproduce_casas_profile.py` is a record. It is not to be run again.
2. Any new code that reads scripted-CASAS session files must check an explicit list of development persons **before opening a file**, and must refuse to run when the list is absent. The list stays in the private archive. This is acceptance test T23 in `docs/main/unspoken-intelligence-spec-v0.2.md` and is specified in `docs/v2/implementation-plan.md`.
3. Figures from the Biomni CASAS profile are cited only with the qualifier "all-file aggregate, includes holdout persons", and are not used to choose features, thresholds, hypotheses or fixtures.
4. Where the same quantity is available from the original study's own disclosed counts, that figure is used instead. Example: 867 of 2,538 bounded instances (34.2%) have neither an error code nor membership of the `normal/` folder; this replaces the 49.6% figure.
5. External tools are briefed in writing that the scripted CASAS archive contains a closed holdout and may be read only through a development-person list they do not hold; in practice, that they do not profile that archive.

## 6. What has not been changed, and one decision for the owner

Not changed: `CANONICAL_REPORTING.*`, `PROVENANCE.md`, `docs/final-results.md`, `docs/protocol-changes.md`, `docs/timeline.md`, `docs/errata.md`, every file under `data/final/`, and the private archive.

All of those files are listed with their SHA-256 in `RELEASE_MANIFEST.json`. Adding a row to any of them changes its hash and makes `public_verify/verify_public.py` report a mismatch until the manifest is re-issued. That is a change to the published release and is the owner's decision. The two options:

| Option | Effect |
|---|---|
| A. Keep this addendum as the record (current state) | The release verifies as published. The disclosure is discoverable from the repository README and from `docs/v2/`, but not from the V1 timeline itself |
| B. Also append a dated row to `docs/timeline.md`, `docs/protocol-changes.md` and `PROVENANCE.md`, then re-issue the manifest | The V1 record becomes self-contained. Three pinned hashes change; the manifest, and the same rows in the private archive, have to be updated by the owner |

Recommendation: B, done by the owner in one commit that touches only those rows and the manifest, because a reader of the V1 timeline should not have to find a V2 folder to learn that the files were read again. Until then this file is the record.

## 7. Related exposures already disclosed elsewhere

For completeness; none concerns the original holdout.

- The 2026-12-09 data audit computed label counts, label timing and reading distributions over all participants of TIHM, MAISON-LLF v4, RESILIENT v3 and the event file of the four-country smart-home set. No model was fitted. Recorded in `docs/research/proposed-evaluation-protocol.md` §6 and `docs/research/label-provenance-audit.md`.
- The Biomni report also profiled TIHM and MAISON-LLF v4 over all participants (report §4.1, §4.2).

Any future split of those datasets starts from that exposed state.
