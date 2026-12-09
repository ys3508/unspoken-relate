# Label provenance audit

Date: 2026-12-09. Scope: the labels in the datasets we can open today (TIHM, MAISON-LLF v4, CASAS as already audited in this repository). For each label we ask four things: who or what produced it, when it was produced relative to the sensor data, whether it depends on the same data a model would use as input, and whether any independent clinical evidence comes with it.

Nothing in this audit trains or fits a model. All numbers marked *file* were computed from the downloaded files by the scripts in `docs/research/tools/`; their outputs are saved in `docs/research/audit-output/`. Numbers marked *paper* are quoted from the cited data descriptor.

## 1. TIHM (Zenodo 10.5281/zenodo.7622128)

### 1.1 What the authors say about how labels were made

From the data descriptor (Palermo et al., *Scientific Data* 10, 606, 2023, Methods → Dataset collection and Data Records):

- Alerts were raised first by software. Rules and thresholds were applied to the physiological measurements, and an analytical model was applied to in-home activity and physiology data.
- A monitoring team then contacted participants to decide whether a health-related event had happened. An alert was labelled true if the team validated an event and false otherwise.
- The authors state that the analytical model "was only intended to guide the monitoring team in identifying episodes of agitation".
- The Labels table holds six alert types "that have been verified by the monitoring team".
- Table 5 of the paper gives the thresholds:

| Alert | Published threshold | Published timing |
|---|---|---|
| Blood pressure | systolic < 80 or > 190; diastolic < 50 or > 110 mmHg | measured daily |
| Pulse | < 55 or > 100 bpm | measured daily |
| Body temperature | < 35 or > 37.6 °C | measured daily |
| Body water | < 40 or > 70 % | measured daily |
| Body weight | 5% loss against the average of a week, month, two or three months | measured daily |
| Agitation | episodes of agitation in a 6-hour period | alert generated every 6 hours by an analytical model |

A second published reading of the same dataset is blunter. The MAISON-LLF data descriptor (Abedi et al., *Scientific Data* 12, 733, 2025, Literature review) describes TIHM events as detected by thresholding and machine learning "without human-annotated ground truth".

### 1.2 What the public file contains

*File:* `Labels.csv` has 608 rows, three columns (`patient_id`, `date`, `type`), 49 of 56 participants.

| Type | Rows | Participants | Patient-days |
|---|---:|---:|---:|
| Blood pressure | 305 | 42 | 251 |
| Agitation | 135 | 27 | 115 |
| Pulse | 95 | 16 | 76 |
| Body water | 68 | 6 | 63 |
| Weight | 4 | 3 | 4 |
| Body temperature | 1 | 1 | 1 |

Observations from the file:

1. **Only positives are released.** The paper says alerts were labelled true or false. The file has no true/false column and no record of alerts that were raised and rejected. A day without a label can mean "no alert was raised", "an alert was raised and rejected", or "nobody was reached". These cannot be told apart.
2. **473 of 608 labels (78%) are named after a physiological measurement.** They are verified threshold alerts on a device reading, not independent clinical events.
3. **There are no labels for falls, infections, hospital admissions, GP contacts, medication changes or cognitive scores.** The paper says the study combined sensor data with information from GP records and hospital visits. None of that is in the public release.
4. **Labels are concentrated.** The five participants with the most labels hold 35% of all rows. One participant holds 33 of the 135 agitation labels. One participant holds 54 of the 68 body-water labels.
5. **Label timestamps are working-hours timestamps.** Every label falls between 08:00 and 19:59. Agitation labels fall only at hours 08, 09, 12 and 18 (10, 1, 79 and 45 rows). That matches an alert produced on a 6-hour schedule and stamped when it was generated or handled. It is not the time the person was agitated.

### 1.3 Do the published thresholds reproduce the public labels?

*File* (`tihm_label_thresholds.txt`, `tihm_label_days.txt`). For each label we looked for a reading of the matching device, in the same participant, that breaks the Table 5 threshold.

| Type | Labels | Out-of-threshold reading in prior 24 h | In prior 72 h |
|---|---:|---:|---:|
| Blood pressure | 305 | 43 (14%) | 66 (22%) |
| Pulse | 95 | 54 (57%) | 75 (79%) |
| Body water | 68 | 3 (4%) | 3 (4%) |
| Body temperature | 1 | 1 | 1 |

In the other direction, for patient-days that have an out-of-threshold reading:

| Type | Patient-days with a reading | Out of threshold | Of those, labelled the same day |
|---|---:|---:|---:|
| Blood pressure | 1,733 | 63 (3.6%) | 58 (92%) |
| Pulse | 1,733 | 142 (8.2%) | 70 (49%) |
| Body temperature | 2,082 | 39 (1.9%) | 1 (3%) |
| Body water | 1,143 | 15 (1.3%) | 13 (87%) |

What this shows:

- **Blood pressure.** A reading that breaks the published threshold almost always has a label that day (92%). But only 23% of labelled days (58 of 248 with a reading) satisfy the published rule. The labelled days are still clearly tied to the reading: the day's highest systolic value is above 160 mmHg on 64% of labelled days and on 1.5% of other days; the median is 163 against 136. So the blood-pressure label is largely a function of the same day's blood-pressure reading, at an operating threshold lower than the one printed in Table 5. We did not search for that threshold; 160 is one of five cut-offs fixed before looking (140, 150, 160, 180, 190).
- **Pulse.** 67% of labelled days have a maximum heart rate above 100 bpm, against 0.5% of other days. Again the label follows the input.
- **Body temperature.** 39 patient-days break the threshold and one is labelled. Verification removed nearly all of them, or the low readings (the minimum in the file is 32.1 °C, below the thermometer's stated range of 35–43.2 °C) were treated as measurement artefacts. Either way this label is unusable: n = 1.
- **Body water.** 55 of 68 labels fall on days with no body-water reading in the file, and 54 belong to a participant who has no body-water readings in the file at all. The input that would have triggered these alerts is not in the release. The paper notes that some participants asked for part of their information not to be shared, which may explain it, but the file does not say.
- **No label shares an exact timestamp with a reading.** For blood pressure the nearest reading is a median of 35 minutes away. Labels were stamped by the alerting or review process, not by the device.

### 1.4 Per-label verdict

| Label | Produced by | Human step | Depends on model inputs | Timing | Independent clinical evidence in release | Verdict |
|---|---|---|---|---|---|---|
| Blood pressure | threshold on BP reading | monitoring team phoned and confirmed | yes, directly | same day, minutes to hours after the reading | none | **Circular** if physiology is an input. Usable only as a check that a pipeline can re-derive a rule |
| Pulse | threshold on heart-rate reading | same | yes, directly | same day | none | **Circular**, same as above |
| Body temperature | threshold on thermometer reading | same | yes | n/a | none | **Unusable** (n = 1) |
| Body water | threshold on scale reading | same | yes, but the input is missing for 81% of labels | same day where present | none | **Unusable** as released |
| Weight | 5% loss rule on scale readings | same | yes | n/a | none | **Unusable** (n = 4) |
| Agitation | analytical model on activity and physiology, every 6 hours | monitoring team phoned and confirmed | yes, through selection: only model-flagged windows were ever checked | stamped at 08/12/18 h; the episode time within the window is unknown | none | **Partly independent, selection-biased.** The confirmation is human; the set of candidates is model-chosen |

### 1.5 What follows for study design

1. Predicting a blood-pressure or pulse label from same-day physiology is re-deriving a threshold. A high score there is evidence about the rule, not about the sensors or the model. If these labels are used at all, the matching device channel must be excluded from the inputs and the claim limited accordingly.
2. Agitation is the only label with a human judgement that is not a restatement of one input. Three limits remain. First, **verification bias**: episodes the original model did not flag were never checked, so a new model is rewarded for agreeing with the old one. Second, **negatives are unverified**: unlabelled windows are not confirmed non-events, and the authors' own example loader treats every unlabelled patient-day as a negative. Third, **household confound**: the paper states the movement data covers the whole household, including carers and visitors; 41 of 56 participants lived with a partner (*paper*, Table 3).
3. With 135 agitation rows in 27 participants and one participant contributing a quarter of them, participant-level resampling is required and intervals will be wide.
4. The label time is a processing time. Any "early warning" claim measured against it is measuring distance to a scheduled job, not to an event.
5. The descriptor's own baseline fills missing values with zero and min-max normalises each feature per participant (*paper*, Technical Validation, steps 3–4). Zero-filling encodes missingness as signal. If the per-participant minimum and maximum are taken over the whole recording, as the formula suggests, test-period values also shape the training features. We should not reuse either choice.
6. The independent evidence TIHM lacks in public (GP records, hospital visits, clinical scales) is what the successor study, Minder, collects. See `data-inventory.md` for its access conditions.

### 1.6 Licence note that affects label use

The Zenodo record's licence field is CC BY 4.0, and so is the GitHub repository's licence file. The same Zenodo record's notes field says the dataset "cannot be used for commercial purposes", and the description says it is provided for research and patient benefit. These two statements conflict: CC BY 4.0 permits commercial use. Until the maintainers clarify, treat TIHM as **research use only**, and do not build anything commercial on it.

## 2. MAISON-LLF v4 (Zenodo 10.5281/zenodo.17943110)

### 2.1 How labels were made

*Paper* (Abedi et al. 2025, Methods): every two weeks a trained research assistant administered assessments by video call with the participant at home: the Social Isolation Scale (6 items), Oxford Hip Score (12), Oxford Knee Score (12), the Timed Up and Go test and the 30-second chair stand test. Participants were screened to have MMSE ≥ 24, so there is no cognitive-impairment variation by design.

These labels are **independent of the sensor data**. No algorithm produced or selected them. Three are self-report questionnaires administered by a researcher; two are performance tests observed over video.

### 2.2 What the file shows

*File* (`maison_llf_v4_profile.txt`):

- 1,008 daily rows = 18 participants × 56 consecutive days; 84 columns; no empty cells.
- Each participant has exactly 4 distinct `clinical-timestamp` values, each attached to 14 daily rows. **There are 72 independent label measurements in the dataset, not 1,008.**
- Every daily row's clinical timestamp is on or after the row's own date (0 to 13 days later, median 7). The label is measured at the *end* of the 14-day window it is attached to.
- 10 rows carry clinical values that differ from the other rows of their 14-day period. This matches the count the maintainers report in the record description, together with their suggested correction.
- `chairstand` is 0 in 266 rows (26%) and `tug` is 0 in 14 rows. A zero-second Timed Up and Go is not a possible measurement. The open files do not say whether 0 means "unable", "not attempted" or "missing". This must be settled before either variable is used as an outcome.
- Both the hip score and the knee score are recorded for every participant and vary over time for 17 of 18. The demographics file lists hip fracture (4), hip replacement (8), pelvis fracture (3) and femur fracture (3); none is a knee procedure. Which instrument is the appropriate outcome for which participant is not documented in the open files.
- The file is post-imputation and the imputed cells are not flagged. The record description says missing sensor days were filled with that participant's mean over other days in the same week and the same biweekly period. The earlier paper reports 6.7% missing at the daily feature level for the first ten participants.

### 2.3 Risks

| Risk | Why | Consequence for design |
|---|---|---|
| Pseudo-replication | One label copied to 14 rows | Unit of analysis is the 14-day period (72) or the participant (18). Never report n = 1,008 |
| Within-participant leakage | The paper's 5-fold and leave-one-sample-out results split one person's days across train and test | Only leave-one-participant-out or forward-in-time within participant are valid |
| Imputation tied to label period | Imputed values are period means, and the label is constant over the period | Imputed cells carry period identity. Without the unimputed file (versions 1–3, under embargo until 2026-12-31) this cannot be removed, only bounded |
| Subjective outcomes | SIS, OHS, OKS are self-report | Report them as self-reported status, not as measured function. TUG and chair stand are the performance measures |
| Small, selected cohort | 18 people, living alone, Greater Toronto Area, cognitively intact, post-fracture | No generalisation to dementia, couples, or non-fracture ageing |

Verdict: **independent labels, very few of them.** Suitable for within-person trajectory questions (does a personal baseline track recovery?) with honest uncertainty. Not suitable for training anything complex.

## 2a. RESILIENT v3 (Zenodo 10.5281/zenodo.16755408)

Added after the first draft of this audit. Figures are in `audit-output/resilient_v3_profile.txt`.

| Label | Who produced it | When | Independent of sensors? | Count in the file |
|---|---|---|---|---|
| ACE-III total and items | Monitoring team, administered to the participant | Baseline and about 6 months | Yes | 56 of 73 at baseline; 48 at 6 months; 48 with both |
| PHQ-9, GAD-7, GDS-15 | Same | Baseline only | Yes | 73 each (72 dated for GAD-7) |
| Hypertension, osteoarthritis flags | Study records | Once | Yes | Missing for 18 of 73 |

Points to carry into any analysis:

1. These labels are produced by people, with validated instruments, without reference to the sensor streams. They are not circular.
2. There are at most two cognitive time points per person. Among the 48 with both, the median change is +3 points and 12 fell by 3 or more. A rise at retest is expected from practice effects, so "change" needs a reference such as a reliable-change threshold, set before analysis.
3. The record states that 6-month scores are under a second quality check. The demographics file changed in every version. Results must name the version used.
4. 17 participants have no baseline ACE-III. Whether they differ from the rest is not documented. Complete-case analysis may be biased.
5. Assessment dates are present, so sensor windows can be placed before or after each assessment. The data descriptor's own validation used the seven days *after* each assessment.
6. No adverse events are released, although the descriptor says the platform records appointments and admissions.

## 3. CASAS (already audited in this repository)

Source: `docs/data-audit.md`, `docs/data-manifest.md`, `longitudinal/PROTOCOL.md` (prior work; public derivatives).

| Dataset | Label | Produced by | Independence from sensors | Notes |
|---|---|---|---|---|
| Scripted activities with errors (15716889) | event-level error codes, tasks 1–8 | experimenters and an external annotator marking the sensor stream | Annotated by people watching the session, but *placed on* a sensor event as a proxy for onset | No public codebook for the 194 codes. Raw streams contain experimenter events, which are a leakage hazard |
| Scripted activities, scores, diagnosis (15717153) | task quality scores; diagnosis code | neuropsychology staff; clinical diagnosis | Independent of sensors | Scripted tasks in a lab apartment; no dates in the event rows; no age, sex or education released |
| Free-living homes (15708568, 17180309) | activity labels | external annotators from the sensor stream | Derived *from* the sensor stream | No health, cognitive or functional outcomes in the release |

The free-living CASAS data therefore has long real-home sensor histories and no clinical outcome. The scripted CASAS data has clinical diagnosis and no free-living behaviour. They are different people in different settings and must not be joined.

## 4. Summary across datasets

| Dataset | Has real-home sensing | Has a label independent of the inputs | Label count that is actually independent | Main defect |
|---|---|---|---|---|
| TIHM | yes, 56 homes, about 7 weeks each | only agitation, and only after model pre-selection | 135 rows, 27 people | Threshold labels are circular; negatives unverified; no clinical record |
| MAISON-LLF v4 | yes, 18 homes, 8 weeks each | yes | 72 assessments, 18 people | Tiny; imputed features only; zero-coded tests |
| RESILIENT v3 | no ambient sensing; sleep mat and watch, 73 people, up to 6 months | yes | 104 cognitive assessments, 56 people; 48 with two | Two time points; no ambient data; follow-up scores under re-check |
| CASAS scripted | no (lab apartment) | yes (diagnosis, scores) | hundreds of sessions | Not free-living |
| CASAS free-living | yes, years | no | 0 | No outcome at all |

No openly downloadable dataset we have opened so far combines long real-home ambient sensing with repeated, independent clinical outcomes. That combination exists in the request-only programmes (ORCATECH, CART, Minder); see `data-inventory.md` and `research-gap-analysis.md`.
