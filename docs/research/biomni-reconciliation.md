# Reconciliation of the Biomni report with the file-level audit

Date: 2026-12-09. Subject: the ten files in `docs/research/biomni/`, produced by a separate investigation. Compared against the open data files, the Zenodo records, this repository's own audit documents, and `data-inventory.md`.

**Method.** Every file in the folder was read. Statements that could be tested against files were tested; the script is `tools/biomni_checks.py`, its output `audit-output/biomni_checks.txt`. The 32 references were looked up by DOI. The CASAS script was read and **not run**. No model was trained. Nothing in `biomni/` was edited.

**Marks.** **F** recomputed from files. **R** read from a record or a repository document. **J** judgement.

## 1. Verdict

| Part of the Biomni report | Standing |
|---|---|
| Choice of the four priority datasets | Agrees with the independent audit |
| Leakage rule for TIHM physiology labels | Agrees; the audit adds numbers |
| "Graph changes representation, not information" | Agrees with the draft protocol |
| Observability matrix, relationship inventory, prospective inventory | Useful additions; adopt after the fixes in §6 |
| References | All 32 DOIs resolve to the cited authors and titles |
| Headline diagnosis of the earlier null result | **Not supported as a causal ranking.** See §2 |
| MAISON-LLF "open raw v1" | **Wrong.** Versions 1–3 are embargoed. See §3 |
| TIHM labels as "clinician-verified events" and as an outcome for alert ranking | **Overstated; one experiment is not feasible as written.** See §3, §5 |
| "No locked holdout accessed" | **Inaccurate.** The CASAS script parses every session, including the holdout persons' files. See §4 |
| "66 unique resources" | 60 after merging six names listed twice |

## 2. The headline claim

Biomni: the earlier study's null result is "best explained by" ground truth and observability, with ground truth the "dominant cause" and modelling a "minor contributor" (report §1, §2.4).

What the evidence supports:

| Evidence offered | What it shows | What it does not show |
|---|---|---|
| An untrained language model scored below the task-and-time baseline | That configuration did not extract more | That no extra information exists in the sensor stream. Two models failing is absence of evidence |
| Sensor models differed from the baseline by −0.018, interval spanning zero | The comparison was inconclusive | That the baseline "matched or beat every sensor-based model". The secondary timeliness result was +0.023, also spanning zero (**R**) |
| Many activity instances have no usable label; no codebook | Label quality is poor | That label quality caused the result. No experiment varied label quality while holding sensors and models fixed |
| Labels were made by experimenters watching live video | The labels may contain information the sensors lack | That they do. This is a hypothesis about observability, not a measurement |

The table in §2.4 of the report assigns "dominant", "strong" and "minor" to causes. Those are judgements (**J**). No ablation or control separates the candidates, and none can be run on the old holdout.

Biomni's own restatement at the end of §2.4 is the defensible form: on those labels and sensors, information beyond task and elapsed time was **not demonstrably present**. That sentence should replace the headline. It matches the rule in `research-gap-analysis.md` §5: results on new datasets do not explain the old result, and the four components (information, model, graph, label quality) stay separate.

## 3. Statements that the files contradict

| # | Biomni statement | Finding | Mark | Consequence |
|---|---|---|---|---|
| 1 | MAISON-LLF "v1 open with raw per-participant sensor CSVs" (inventory, report §1, §4.2; experiment E1) | Zenodo records 14597613, 14803293 and 14911563 all return `access_right: embargoed`, embargo date 2026-12-31, zero visible files; the file endpoint returns HTTP 403. Re-checked today | R | E1 cannot use raw MAISON-LLF data now. The accessibility score of 10 is too high |
| 2 | MAISON-LLF fracture types "hip 8, replacement 6, femur 3, pelvis 3" (sums to 20) | Demographics file: hip replacement 8, hip fracture 4, femur 3, pelvis 3 (sums to 18) | F | Descriptive error |
| 3 | MAISON-LLF "3–4 unique assessment dates" per participant | Exactly 4 distinct clinical dates for each of 18 participants | F | Minor. 72 assessments in total |
| 4 | MAISON-LLF "TUG improves in 14/18" | Last assessment against first: 13 faster, 2 equal, 3 slower | F | Depends on definition; state it |
| 5 | TIHM "banded ages 60–90+" | Bands in the file are 70–80, 80–90, 90+. No band below 70 | F | Descriptive error |
| 6 | TIHM "608 clinician-verified events" | The paper describes a monitoring team confirming software alerts by contact. The file holds 608 confirmed alerts; 473 are named for a vital sign; rejected alerts are not released | F, R | See §5 on E5 |
| 7 | TIHM inventory row: labels "true/false per health event (… UTI, chest infection, social isolation …)" | The public file has six types and positives only. No infection or isolation label | F | Those labels are in the paper's description of the study, not in the release |
| 8 | Pasted summary: "500 of its 608 labels are defined by the same vitals channels" | 473. The report itself gives the correct type counts | F | Error in the summary only |
| 9 | Smart-home set: "62 homes", "359 days" (ranked 8th as the "largest real unsupervised elderly-home corpus") | The motion and door event file holds 46 home identifiers in 3 countries, 2023-05-30 to 2024-01-25, median 113 days per home. Biomni's inventory does note that Switzerland has no event data | F | The headline figures describe the environmental file or the trial, not the behavioural events |
| 10 | CASAS: "1,301 of 2,624 activity-cuts (49.6%) carry no label at all" | 2,624 is 328 × 8, assumed by the script. The repository counts 2,608 instances, 2,538 bounded. Of the bounded ones: 564 error-positive by code, 1,107 eligible error-free, **867 (34.2%) with no code and not in a `normal/` folder** | R | An instance with an error code is labelled even when it is not in a folder. The ambiguous share is about a third, not a half |
| 11 | CASAS: "1,323 classified (normal 1,244, abnormal 189)" | 1,244 + 189 = 1,433 | R | Internal inconsistency; needs Biomni's definition |
| 12 | "Five CC-BY-4.0 CASAS Zenodo records" | Six: the earlier longitudinal study also used record 17180309 | R | Minor |
| 13 | Glasgow radar: "99 subjects incl. care-home older adults", "5 care-home rooms", "31 aged 50+" | A separate reading of the same readme found seven sub-collections recorded at a university, a housing association and an Age UK centre, with 22 people aged 65 or over. **Neither reading was checked against the readme in this reconciliation** | — | Open. "Care home" should not be used until the readme is re-read |

Statements that looked wrong and are not:

- **"190 distinct error codes"** against this repository's 194. Biomni counts distinct code numbers across all tasks. The repository counts (task, code) pairs: 194 under one rule, 200 under another (`docs/open-questions.md`). Different definitions.
- **TIHM licence.** The pasted summary gives only CC BY 4.0. The report (§10) and the inventory row do record the non-commercial note.

## 4. Holdout exposure

The report says the locked holdout was not accessed (title note, §4.3, script docstring).

`reproduce_casas_profile.py` downloads `cognitive_errors.zip` and loops over every `RawData/P*.txt` file: 328 files. The earlier study's holdout is defined by person: 97 of 326 persons (**R**, `docs/open-questions.md` Q1). So the error-mark count (844), the share on experimenter events (13.2%), the code count (190) and the inter-event gaps were computed over holdout sessions as well as development sessions.

Assessment:

- This is an aggregate parse of labels and timestamps. No model, threshold or feature was fitted. It is the same kind of access the earlier study disclosed in its amendment 4.
- It is still access, and the statement "not accessed" is inaccurate. The earlier study's *results* were not re-analysed; its holdout *files* were read.
- Required: record it as a disclosed exposure. Any future analysis that touches the scripted CASAS data must restrict itself to development persons, or state that it is exploratory on an exposed set.
- Related: experiment E4 lists "CASAS public + TIHM … all sessions with ≥1 evaluated endpoint". Read literally, that fits and evaluates on the old holdout. It conflicts with the rule that the holdout is closed.

The script was not run for this reconciliation, for the same reason.

## 5. Feasibility of the six experiments

| Experiment | Problem found | Mark |
|---|---|---|
| **E1** incremental sensor information | (a) Raw MAISON-LLF is embargoed. (b) On TIHM, the outcome is agitation and the added modality is sleep. Only **6** of the 27 participants with agitation labels have sleep data, holding **36** of 135 labels. The "tri-modal subset of 15" has at most 6 people with a positive. (c) "Externally checked on MAISON-LLF where endpoints overlap": the endpoints do not overlap (agitation alerts against mobility and hip scores) | F |
| **E2** personal baselines | Sound in outline. MAISON-LLF v4 is imputed with no mask; calibration results on imputed features are optimistic. Listed datasets include RESILIENT, which has no ambient stream | F |
| **E3** context for agitation | Limitation says "n = 49 labelled patients". 49 have any label; **27** have agitation labels, and one of them holds 33 of the 135. Agitation alerts were raised by an analytical model on a six-hour cycle and then confirmed; timestamps fall only at 08, 09, 12 and 18 h. A day without a label is not a verified negative | F, R |
| **E4** graph against flat models | Design agrees with the draft protocol. Must exclude holdout persons (§4) | R |
| **E5** alert ranking against "clinician-verified events" | **Not feasible on TIHM as written.** Ranking quality needs both confirmed and rejected alerts. Only confirmed ones are released. Sensitivity, specificity and false alerts per day cannot be estimated | F |
| **E6** observability boundaries | Conceptually useful. Uses the CASAS annotation-gap figure, which should be corrected to the 34% ambiguous share (§3 row 10), and development persons only | R |

None of the six states how many independent outcome units it has. `proposed-evaluation-protocol.md` does, and the two should be merged rather than run side by side.

## 6. What to adopt from Biomni

| Item | Why | Before adopting |
|---|---|---|
| `observability_matrix.csv` | States, per event class, what a sensor can and cannot show, the alternative explanations, and the ground truth required. This is the right backbone for a graph schema that records uncertainty | Resolve the internal citation keys (`[@371]` and similar) to real references |
| `relationship_inventory.csv` | Each relationship carries strength, population, confounders and a restriction on automated inference | Drop or downgrade "AgitationEpisode co-occurs with VitalsDeviation": its only data source is TIHM, where the labels and the vitals are not independent. "ML detection of agitation up to 80%" was not verified |
| `inventory_prospective.csv` | Adds a sensor-health log, a household context register and caregiver feedback events, which `prospective-data-inventory.md` should also carry | Merge, keeping consent and governance columns from the existing file |
| Literature synthesis (report §6, §8) | 32 references, all resolving. Sleep and rest-activity rhythm, gait, and ambient-feature lines of evidence are correctly separated into cohort-level association and individual inference | Effect sizes were taken from abstracts; re-read before quoting |
| Datasets not in `data-inventory.md` | A figshare set described as raw sensor data from 23 homes of older citizens (CC BY 4.0); a derived-feature set for mild cognitive impairment on a subscription repository; TigerPlace (not released); population surveys (NHATS, NSOC, HRS, ELSA, SHARE, CLSA) as sources of outcome definitions | The 23-home set is a real-home candidate and should be opened and profiled. The surveys contain no home sensing and should be labelled as definitions, not data |

## 7. What Biomni does not cover

| Topic | In `data-inventory.md` |
|---|---|
| MAISON-LLF embargo; v4 is post-imputation; GEOFRAIL is very probably the same cohort and must not be joined | A2 |
| TIHM positive-only labels; published thresholds explain 23% of blood-pressure label days; platform outage on 2019-06-15/16 | A1, label audit |
| RESILIENT: 48 people with two cognitive scores; follow-up scores under re-check | A3 |
| CART and Life Lab specifics: cohort sizes, annual battery, weekly self-reported events, unpublished terms | B |
| Minder as a programme, and MinderCare | B3 |
| Radar: no open set records older adults at home; all falls simulated | C |
| Wearable sets with real outcomes (FARSEEING, Mobilise-D, a dementia-unit agitation set) | D2 |

## 8. Scoring

The ranking is a weighted sum of seven 0–10 judgements. Its stability under three weightings shows the judgements are not sensitive to weights; it is not independent evidence. Specific scores that the findings above contradict:

| Dataset | Criterion | Biomni | Issue |
|---|---|---|---|
| TIHM | Ground-truth quality | 8 | Labels are mostly threshold alerts, positives only |
| MAISON-LLF | Accessibility | 10 | Raw data embargoed; v4 is derived features |
| Smart-home, four countries | Longitudinal value | 9 | Median 113 days of events per home, not 359 |
| CASAS cognitive errors | Listed for further use | — | Contains the spent holdout |
| ORCATECH | "Gold standard" | — | Events are weekly self-report; cognition is annual; terms unpublished |

The top four survive these corrections. Their *roles* change: TIHM for behaviour and leakage controls, not for outcome validation.

## 9. Inventory hygiene

- 66 rows; six names appear twice (TIHM, SPHERE house, HAR70+, SisFall, ARAS, van Kasteren): 60 distinct. The "36 openly downloadable" count needs recomputing.
- 19 rows have licence "UNKNOWN". 4 rows record a download in their verification note. The rest were checked at page level, as the report says.
- The two TIHM rows disagree with each other on licence and label description.

## 10. Corrections to earlier statements made in this audit

An earlier reading of the pasted summary alone, before these files were available, said that Biomni omitted the TIHM licence conflict and that its code count of 190 was a discrepancy. With the full files: the licence note is present in the report, and 190 follows from a different, valid definition. The figure of 500 physiology-defined labels appears only in the summary; the report's own counts are right.

## 11. Actions

1. Replace the headline diagnosis with the "not demonstrably present" wording and remove the causal ranking.
2. Correct the MAISON-LLF access statement and re-plan E1 without raw MAISON-LLF data.
3. Record the holdout-file exposure; restrict any CASAS scripted analysis to development persons.
4. Rewrite E5 as prospective only; restate E3 with n = 27 and the label-timing limits.
5. Merge the experiment specifications with `proposed-evaluation-protocol.md` into one protocol before anything is frozen.
6. Deduplicate the inventory; resolve the Glasgow participant description from the readme; open the 23-home set.
7. Adopt the observability matrix, relationship inventory and prospective additions after the fixes in §6.
