# Proposed evaluation protocol (draft v0.1)

**Status: draft for the owner's review. Not frozen. Nothing in it has been run.** Date: 2026-12-09.

This is a new, independent protocol. It does not reopen, extend or reinterpret the original Unspoken evaluation. The original holdout stays closed and is not used here for any purpose, including model selection, threshold choice or sanity checks.

## 1. Why a new protocol

The original study asked one question on one kind of data: scripted tasks in a research apartment, with observer-annotated errors. Its result was *no conclusive evidence of benefit beyond simple task-and-time baselines*. That result does not tell us why. Four different things could each limit what a monitoring system can show, and the original design could not separate them:

| Component | Question | What would change if this were the limit |
|---|---|---|
| **Information value** | Do the sensors carry any signal about the outcome? | Adding a modality helps even with a trivial model |
| **Model value** | Given the same inputs, does a more complex model extract more? | A complex model beats a simple one on identical inputs |
| **Graph value** | Given the same information, does a graph representation change what users can find, trust or decide? | Predictive scores stay the same; traceability, error-catching and decisions improve |
| **Label quality** | Is the outcome itself independent, well-timed and complete? | Apparent performance moves when the label mechanism is controlled, not when the model changes |

This protocol is built to estimate these separately. It makes one rule about interpretation up front:

> A result on TIHM or MAISON-LLF is a result about that population, task and outcome. It is **not** an explanation of the original Unspoken result. People with dementia living at home, adults recovering from a fracture, and volunteers performing scripted tasks in a lab apartment are different populations with different outcomes. Findings transfer between them only as hypotheses.

## 2. Datasets and their roles

Roles follow from `data-inventory.md` and `label-provenance-audit.md`.

| Dataset | Role | Unit of analysis | Outcome | Why this role |
|---|---|---|---|---|
| TIHM (P0) | Primary retrospective dataset | participant (56); 6-hour window or day within participant | verified agitation alert | Only open dataset with real-home ambient, sleep and physiology data from people with dementia. Labels need the controls in §5 |
| TIHM, threshold labels | Positive and negative **controls only** | patient-day | blood-pressure and pulse alerts | Their mechanism is known and circular, which makes them a calibration target for leakage checks, not a clinical endpoint |
| MAISON-LLF v4 | Secondary, within-person trajectories | 14-day period (72); participant (18) | TUG, chair stand, OHS, SIS | Independent labels; too few for model comparison, enough for personal-baseline questions |
| RESILIENT v3 | Secondary, independent cognitive outcome | participant (73; 48 with two ACE-III scores) | ACE-III at baseline and its 6-month change; PHQ-9, GAD-7, GDS-15 at baseline | Independent labels in older adults at home. Sleep mat and watch only, so it informs data tiers without ambient sensing. Two time points: association, not prediction of decline. Follow-up scores are still under the maintainers' quality check |
| CASAS free-living | Not used for outcome claims | n/a | none exists | Has no clinical outcome. May be used for schema and pipeline tests only |
| CASAS scripted | **Excluded** | n/a | n/a | Already evaluated once under a locked holdout. Not reused |
| ORCATECH, CART, Minder | Planned confirmatory stage, after access is granted | to be set with the data owner | independent clinical assessments and health events | The only programmes with long real-home sensing *and* repeated independent outcomes. Request-only |
| Radar datasets | Not used as outcome evidence | n/a | n/a | See `research-gap-analysis.md`. May inform the hardware inventory only |

**Hard rule: no cross-dataset individuals.** Each analysis runs inside one dataset. Records from different participants or different datasets are never combined to form one "multimodal person". Datasets share code and definitions, not rows. Any synthetic record is labelled synthetic wherever it appears.

## 3. Factors

Each run is one cell of the design below. Factors are crossed only where the crossing answers a question in §1.

### 3.1 Data tier (information value)

| Tier | TIHM inputs | MAISON-LLF inputs |
|---|---|---|
| D0 | calendar only: day of week, days since enrolment, hour block, per-channel data-present flags | days since discharge, data-present indicators |
| D1 | D0 + ambient activity (PIR and door events by location) | D0 + living-room motion |
| D2 | D1 + sleep mat (17 participants only) | D1 + sleep mat |
| D3 | D1 + physiology readings | D1 + wearable (steps, acceleration, heart rate), position |

D0 is a deliberate floor. It contains no behaviour. If a model does well on D0, the label is predictable from when and how often data was collected, which is a label-quality finding, not a sensing result. D2 on TIHM is reported separately because it covers 17 of 56 participants; it is never compared with D1 or D3 on different people.

### 3.2 Model tier (model value)

| Tier | Definition |
|---|---|
| M0 | No learning: participant-independent base rate; and, where time order allows, "same as the previous window" |
| M1 | Simple and fixed in advance: a robust personal reference (median and MAD or quantile interval of the person's own earlier windows), and a regularised logistic regression on at most ten named features |
| M2 | Complex: gradient-boosted trees on the full feature table, and one sequence model |

M1 and M2 always receive the same information within a data tier. M2 is only run if M1 beats M0 by the margin set in §7; otherwise the complex model has nothing to improve on and running it adds only multiplicity.

### 3.3 Reference frame (group threshold versus personal baseline)

| Frame | Definition |
|---|---|
| G | One threshold or reference interval for everyone, estimated from *other* participants |
| P | A reference built from the same person's strictly earlier data, after a fixed warm-up |
| GP | G until the warm-up is complete, then P |

The comparison is scored with the interval score and with empirical coverage against a stated nominal level, as in the prior longitudinal work, so that a narrower interval is rewarded only if it still covers.

### 3.4 Representation (graph value)

| Arm | Definition |
|---|---|
| R0 | Flat tables: one row per window, features as columns, labels as a column |
| R1 | The **same information** loaded into a Relate graph: participants, homes, devices, channels, readings or window summaries, rules, alerts, verification steps, and the edges between them (`MEASURED_BY`, `DERIVED_FROM`, `TRIGGERED`, `VERIFIED_BY`, `PRECEDES`) |

R0 and R1 are information-equivalent by construction. We therefore state in advance that **we expect no difference in predictive scores between R0 and R1**, and a predictive difference would be treated first as a sign of a pipeline error. Graph value is tested on the outcomes in §4.2 and §4.3 instead.

## 4. Outcomes

### 4.1 Predictive performance

- Discrimination: area under the precision-recall curve (primary, because positives are rare) and AUROC.
- Operating point: alerts per participant-week at a fixed sensitivity, and sensitivity at a fixed alert budget.
- Calibration: reliability curve and Brier score.
- Uncertainty: participant-level bootstrap. Windows within a person are never resampled independently.

### 4.2 Evidence traceability

Measured on a fixed set of questions written before any system output is seen. Examples: *Which readings, from which device, under which rule, led to this alert? Who or what verified it, and when? Is any input to this prediction an ancestor of the label it predicts? Which claims in this explanation are supported by a record?*

| Measure | Definition |
|---|---|
| Provenance completeness | Share of alerts for which every contributing record can be returned with device, time and rule |
| Circularity detection | Share of deliberately planted circular configurations (an input channel that the label is derived from) that the system flags before training. The TIHM threshold labels supply real instances |
| Answer correctness | Share of the fixed questions answered correctly, scored against the source tables by a script |
| Effort | Number of queries or lines needed per question; wall time |
| Explanation faithfulness | Share of generated claims that a deterministic verifier can match to a record. Unverifiable claims count against the system |

R0 and R1 are both asked every question. R0 is given a fair implementation (SQL or dataframe joins written by the same author under the same time limit), not a strawman.

### 4.3 Decision quality

This cannot be measured retrospectively without people. Two stages:

- **Retrospective proxy (can be done now):** review burden, meaning how many windows a reviewer must open to find a fixed share of confirmed events, under each arm.
- **Prospective reader study (needs participants and ethics review):** caregivers or clinicians review the same cases with R0-style and R1-style evidence, in randomised order. Outcomes are decision accuracy against the verified label, time to decision, confidence calibration, and how often the reader catches a planted error. This belongs to the prospective inventory and is not claimed until it is run.

## 5. Label-quality controls

These run before any substantive comparison. A failure stops the work on that outcome.

| Control | Design | Expected | If not |
|---|---|---|---|
| C1 positive control for circularity | Predict the TIHM blood-pressure alert from same-day blood-pressure readings | Near-perfect | The pipeline is broken |
| C2 negative control | Predict the same alert with all physiology removed (D1 only) | Near the D0 floor | A residual leak exists, for example measurement time acting as a proxy |
| C3 schedule control | Predict agitation from D0 only | Near base rate | The label encodes scheduling or monitoring intensity; report this and treat every higher tier as an increment over D0 |
| C4 concentration control | Repeat the primary analysis without the single participant who holds a quarter of agitation labels | Same direction | The finding is one person |
| C5 negative-class sensitivity | Re-score with unlabelled windows treated as unknown rather than negative, within one day either side of a positive | Stable ranking of arms | Conclusions depend on unverified negatives |
| C6 household control | Not possible with the public file: the paper reports 14 participants living alone and 41 with a partner, but `Demographics.csv` carries only age band and sex | n/a | Ask the maintainers for the household field. Until then every ambient-channel result carries the multi-occupancy caveat |

C1 and C2 are also the real test cases for circularity detection in §4.2.

## 6. Splits and exposure

1. **Exposure already incurred.** The 2026-12-09 provenance audit computed label counts, label timing and reading distributions over all TIHM participants and all MAISON-LLF rows. No model was fitted and no feature-outcome association beyond the fixed cut-offs in the audit was examined. This is disclosed here and will be repeated in any report.
2. **Participant-level split, fixed before modelling.** TIHM participants are assigned to development or test by a keyed hash of the participant identifier with a published seed, stratified on whether the participant has any agitation label. Proposed ratio 60/40. The test portion is opened once, after the analysis code and every threshold are frozen and tagged.
3. **Within a participant, time moves forward only.** Personal baselines use strictly earlier data. No normalisation, imputation or feature selection sees later data or other participants' test data.
4. **MAISON-LLF** has too few participants for a held-out set. It is analysed by leave-one-participant-out with every choice frozen in advance, and reported as descriptive.
5. **Pipeline development on synthetic data first.** Code is written and debugged against synthetic tables with the same schema, so that development does not consume real outcomes.
6. **The earlier Unspoken holdout is not touched.**

Open choice for the owner: with 27 participants carrying agitation labels, a 40% test portion holds about 11 of them. Intervals will be wide. The alternative is a single pre-registered leave-one-participant-out run on all 56 with no separate test set. The split is more conventional; the single run uses the data better. Recommendation: the single frozen run, because a test set of 11 positive participants cannot confirm anything on its own.

## 7. Decision rules and what counts as a finding

- The smallest effect of interest is set before the run, per outcome, and written into the freeze. Proposed starting point for discussion: a difference in AUPRC whose participant-bootstrap 95% interval excludes zero *and* a reduction of at least 20% in alerts per participant-week at matched sensitivity.
- Results are reported as supported, not supported, or **inconclusive**. A wide interval that includes zero is inconclusive, not evidence of no effect.
- Each comparison speaks to one component only:

| Comparison | Speaks to | Does not speak to |
|---|---|---|
| D1, D2, D3 versus D0 at fixed M1 | Information value | Whether a better model would find more |
| M2 versus M1 at fixed data tier | Model value | Whether the sensors are informative |
| P versus G at fixed data and model | Value of a personal baseline | Clinical benefit |
| R1 versus R0 on §4.2 and §4.3 | Graph value | Predictive performance |
| C1–C6 | Label quality | Anything about sensors or models |

- No result from this protocol is used to describe the original Unspoken study, in either direction.

## 8. Data handling

- All processing is local. Participant-level rows are not sent to any third-party API or hosted model. TIHM is provided for research and its record carries a non-commercial statement; see the licence note in `label-provenance-audit.md`.
- If a language model is used for explanation generation, it receives synthetic or aggregate inputs only, with ordinal request identifiers, following the rule adopted after the disclosure recorded in `PRIVACY_DISCLOSURE.md`.
- Raw downloads live under `data/raw/`, which is git-ignored. Only aggregate outputs and code are committed. `data-source-manifest.json` records the source, version and checksum of every file used.
- The Relate store built for R1 from real participant data is not committed. A store built from synthetic data may be.

## 9. What must be decided before freezing

1. Split design (§6).
2. Smallest effects of interest (§7).
3. The exact feature list for M1 and the window length for agitation (6 hours, matching the alert schedule, or one day).
4. Whether to ask the TIHM maintainers for the rejected alerts and for the licence clarification before running anything.
5. Whether to wait for the unimputed MAISON-LLF files (embargo date 2026-12-31) before using that dataset.
6. Who writes the fixed traceability questions, given that the same author must not write both the questions and the system.
