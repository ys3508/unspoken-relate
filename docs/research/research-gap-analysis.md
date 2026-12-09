# Research Gap Analysis

Date: 2026-12-09. Based on `data-inventory.md`, `label-provenance-audit.md` and the audit outputs. Source numbers refer to `references.md`.

**Scope note.** This analysis was requested after an earlier discussion that proposed three corrections: make TIHM the core dataset; keep research data, hardware and future user data apart; do not use radar datasets as evidence for home monitoring of older adults. That discussion is not part of this working session. The findings below were built from the files and sources checked on this date, and they support the second and third corrections and qualify the first.

## 1. The question the data has to answer

Can passive in-home sensing say something true and useful about an older adult's health or daily functioning, earlier or better than simple information already available?

To test that honestly, a dataset needs all of the following at once:

| # | Requirement | Why |
|---|---|---|
| Q1 | Real older adults in their own homes | Scripted sessions in a lab apartment cannot show real-home validity |
| Q2 | Months of continuous sensing per person | A personal baseline needs weeks; change needs months |
| Q3 | Outcomes recorded independently of the sensors | Otherwise the model is scored against a function of its own inputs |
| Q4 | Outcomes repeated or dated | One baseline score supports only cross-sectional association |
| Q5 | Negatives that are known negatives | Unlabelled is not the same as healthy |
| Q6 | Known household composition | Ambient sensors cannot tell residents apart |
| Q7 | Enough people | Between-person claims need tens to hundreds of participants |
| Q8 | Lawful access with clear terms for the planned processing | Including commercial use and third-party AI services |

## 2. What exists, against those requirements

| Dataset | Q1 real home | Q2 duration | Q3 independent outcome | Q4 repeated or dated | Q5 true negatives | Q6 household known | Q7 n | Q8 access |
|---|---|---|---|---|---|---|---|---|
| TIHM (open) | Yes | Median 53 days | **No** for 78% of labels; partly for agitation | Dated, but dates are processing times | **No**: only confirmed alerts released | Not in the file | 56 | Open; commercial use disputed |
| MAISON-LLF v4 (open) | Yes | 56 days | **Yes** | 4 per person | Yes (scores) | Yes: all live alone | 18 | Open, CC0 |
| RESILIENT (open) | Yes | Up to 185 days | **Yes** | 2 for cognition at most | Yes (scores) | Not stated | 73 (48 with both cognitive scores) | Open, CC BY |
| CASAS free-living (open) | Yes | Months to years | **None** | — | — | Resident count only | 189 homes | Open, CC BY |
| Smart Home, four countries (open) | Yes | Median 113 days | **None** | — | — | Not given | 46 homes in the event file | Open, CC BY |
| CASAS scripted (open) | **No** | Minutes | Yes (diagnosis, observer codes) | — | Yes | — | Hundreds | Open; holdout spent |
| CART (application) | Yes | Median 615 days | Yes: annual clinical battery; self-reported events | Annual; weekly | Yes | Yes | 301 | Agreement required; terms not public |
| ORCATECH Life Lab (application) | Yes | Years | Yes | Annual; weekly | Yes | Yes | Hundreds | Agreement required; summarised data only |
| Minder full (request) | Yes | Up to 3 years | Yes: clinical scales, urine-sample infection labels | 3- to 12-monthly | Partly | Reported in papers | 82–141 in published analyses | No published process |

**No open dataset meets Q1–Q5 together.** The three open real-home datasets each fail a different requirement: TIHM on Q3 and Q5, RESILIENT on Q4 and on ambient sensing, MAISON-LLF on Q7 and on raw signals.

## 3. Gaps

### G1. Sensor-rich open data has circular labels; independent labels come with thin sensing

TIHM has motion, door, sleep and physiology streams from 56 homes. Its labels are mostly threshold alerts on the physiology stream. On blood-pressure label days the day's maximum systolic reading exceeds 160 in 64% of cases, against 1.5% of other days (`audit-output/tihm_label_days.txt`). A model given physiology can recover these labels without learning anything about health.

RESILIENT and MAISON-LLF have clinician- or assessor-administered outcomes. RESILIENT has no ambient sensors. MAISON-LLF has one motion sensor and is released as daily summaries.

**Consequence.** TIHM can be the core dataset for studying *behaviour and baselines*, and for demonstrating label-leakage controls. It cannot be the core dataset for *validating health inference*. This qualifies the first of the three corrections.

### G2. No open dataset records real adverse events with dates

Falls, infections, hospital attendances, medication changes and care transitions appear in no open file inspected. The TIHM paper says the study combined GP and hospital records; they were not released. CART and Life Lab record such events weekly by self-report. Minder has clinician-assessed infection labels. All three are behind a request.

### G3. Released labels are positive-only

TIHM releases alerts that a monitoring team confirmed. Rejected alerts and never-flagged days are indistinguishable from each other. False-alert rate, specificity and precision cannot be estimated from this file. Any evaluation that treats unlabelled days as negatives measures agreement with the alerting system's own selection.

### G4. Long behaviour without outcomes; outcomes without long behaviour

CASAS free-living data runs for years with no health information. RESILIENT has a cognitive score at baseline and six months with no room-level behaviour. Joining them is not possible: they are different people. **No analysis may construct a composite person from two datasets.**

### G5. Repeated measures are few

| Dataset | Independent outcome time points per person |
|---|---|
| MAISON-LLF | 4 (72 in total) |
| RESILIENT | 2 for cognition (48 people), 1 for mood |
| TIHM | 0 |

A daily row is not an independent sample. Analyses that treat 1,008 MAISON-LLF rows or 2,800 TIHM patient-days as independent overstate evidence by more than an order of magnitude.

### G6. Household composition and identity

TIHM movement data covers everyone in the home. The paper reports 41 of 56 participants living with a partner; the public file does not say which. A change in kitchen activity may be the carer's. Only MAISON-LLF guarantees a single occupant.

### G7. Populations are narrow and different

| Dataset | Who | Where |
|---|---|---|
| TIHM | Dementia or mild cognitive impairment, with a study partner | England, one NHS trust |
| RESILIENT | Two or more long-term conditions, no severe mental illness | South-east England |
| MAISON-LLF | Cognitively intact, living alone, after hip or leg fracture | Toronto |
| CART | No dementia at entry, computer users | Four US sites |

None is a general sample of older adults. Findings do not transfer between these groups by default. Ethnic diversity is low in the UK and Toronto sets (the TIHM paper reports 48 of 56 White; MAISON-LLF has 15 of 18).

### G8. Access terms are unsettled exactly where it matters

- TIHM: licence field says CC BY 4.0; record notes say no commercial use.
- OHSU programmes: fees, eligibility, enclave or download, redistribution and AI-processing terms are not published. The CART consent form allows commercial use; the CART data page says research only.
- Minder: no published process at all.
- No source inspected says anything about sending participant-level data to a third-party AI service. Absence of a prohibition is not permission. Until a data owner answers in writing, participant-level rows from any of these datasets should stay on local machines.

### G9. Released data is processed in ways that hide missingness

MAISON-LLF v4 is imputed with no flag on imputed cells. RESILIENT's demographics file changed size in each of three versions and its follow-up scores are under re-check. TIHM has a platform outage on 2019-06-15 and 16 that looks like inactivity unless it is masked. Each of these produces false behavioural change if ignored.

## 4. Radar and other non-contact sensing datasets

Details and sources are in `data-inventory.md` Section C. Thirteen public radar datasets were checked. No radar file was opened.

| Question | Answer from the datasets checked |
|---|---|
| Is there open radar data from older adults living at home, over days or longer? | No |
| Is there open radar data containing real falls by older adults? | No. Every fall is simulated |
| Is there any raw radar from people aged 65 or over? | One dataset (Glasgow): 22 people by count from its readme, scripted movements in community-facility rooms |
| Is there any real-home radar dataset of older adults? | One is described in a paper (28 homes, 24 hours each). No download route was found |
| Do dataset titles reflect who was recorded? | Often not. Sets named for elder care or assisted living include a single 32-year-old and three volunteers of mean age 26 |

**G10. Radar has engineering evidence and no validity evidence for this use.** Public radar data shows that the sensor can separate scripted movements and can track breathing and heart rate in people who are lying or sitting still under supervision. It does not show detection of real falls, tracking of functional decline, or unattended operation in the cluttered, shared homes of older adults. Published older-adult radar studies are mostly supervised sleep recordings and do not deposit data.

Consequences:

1. Radar stays in `sensor-hardware-inventory.md` as a candidate, at evidence level E1 (E2 for the one undeposited real-home study).
2. No protocol arm uses radar data as outcome evidence.
3. A claim about radar in older adults' homes needs prospective collection, with a reference for falls that is not acted.

Wearable data is different in kind: real falls of older adults exist in one gated repository, and several open wearable sets include frail or very old participants (Section D of the inventory). They are outside an ambient, nothing-worn design, and are listed for completeness.

**A second real-home ambient dataset was found and opened** (Smart Home, four European countries; inventory D1). Its record describes 62 homes and 359 days. Its motion and door event file holds 46 home identifiers in three countries over about eight months, median 113 days per home. It has no outcome labels. It joins CASAS free-living on the "long behaviour, no outcome" side of gap G4, and is a reminder that record descriptions and files can disagree.

## 5. Four questions that must not be merged

The earlier Unspoken study reported no conclusive benefit of sensor models over task-and-duration baselines on scripted CASAS sessions. Several different things could produce a result like that. New experiments must be able to tell them apart, and must not be read as an explanation of the old result.

| Component | Question | What can inform it now | What cannot |
|---|---|---|---|
| **Information value** | Does adding a data stream change what can be known? | TIHM: activity alone versus activity plus sleep (17 homes) versus plus physiology. RESILIENT: sleep versus sleep plus wearable | Any comparison where the label is derived from the added stream |
| **Model value** | With information fixed, does a complex model beat a simple statistic? | All three open sets, with participant-level resampling | MAISON-LLF alone at n = 18 |
| **Graph value** | With information and model fixed, does a graph representation improve anything? | Evidence traceability and decision quality on any dataset. A graph that holds the same information is not expected to change predictive scores | Predictive metrics as the main outcome |
| **Label quality** | Are the labels a valid target at all? | The label audit; negative controls; threshold-reconstruction tests | Model performance, which inherits label defects |

Rules that follow:

1. A data ablation on TIHM, RESILIENT or MAISON-LLF says what those streams add **in that dataset, for that label**. It says nothing about why the earlier study on scripted CASAS sessions found what it found. Different people, setting, task, label and timescale.
2. The earlier result stays as reported. No new analysis re-opens its holdout or re-labels its outcome.
3. If a richer-data arm wins on TIHM physiology labels, the first explanation to exclude is label leakage, not information value.
4. A graph arm is judged on whether a reader can trace each statement to its evidence and whether decisions improve, with predictive performance reported only as a non-inferiority check.

The full design is in `proposed-evaluation-protocol.md`.

## 6. What can be done at each access level

| Level | Data | Honest scope |
|---|---|---|
| Now, open files | TIHM, RESILIENT, MAISON-LLF v4 | Data engineering; baseline construction; missingness and outage handling; label-leakage controls; within-person description; small-n association with independent scores. **No validated health claim** |
| After 2026-12-31, if the embargo lifts | MAISON-LLF v1–v3 raw streams | Event-level features for 10 people; check that v4's daily features can be reproduced |
| After application | CART V1; Life Lab ACTIVITY | First real test of Q1–Q7 together: long ambient sensing against annual cognition and reported events |
| After a direct request | Minder | Dementia population with clinical labels, if the owners agree |
| Prospective | Own collection | The only way to get verified event dates, known negatives and consent written for the intended processing. See `prospective-data-inventory.md` |

## 7. Questions to send to data owners

**TIHM maintainers**
1. Which licence governs: CC BY 4.0 or the non-commercial note?
2. What thresholds actually generated alerts? The published blood-pressure thresholds explain 23% of blood-pressure label days.
3. Can rejected alerts be released, so that negatives exist?
4. Is the label timestamp the alert time, the verification time, or the event time?
5. Can household composition be released per participant?

**MAISON-LLF maintainers**
1. Will versions 1–3 open on 2026-12-31?
2. Are participants 1–10 in version 4 the same people, in the same order, as in versions 1–3?
3. What does a value of 0 mean for chair stand and Timed Up and Go?
4. Can a mask of imputed cells be released?
5. Is GEOFRAIL the same cohort, and is joining it to MAISON-LLF prohibited?

**OHSU (CART, Life Lab)**
1. Who may apply, at what cost, and how long does it take?
2. Download or enclave?
3. Is processing by a third-party AI service allowed, and under what conditions?
4. Is the weekly form weekly or twice monthly?
5. Are ISAAC, AIMS and EVALUATE-AD data requestable?

**Minder**
1. Is there an application process for external researchers?
2. Will data be deposited with the national dementia data platform, and when?

## 8. Summary

- Open data is enough to build and stress-test the pipeline and to study label quality. It is not enough to validate health inference.
- TIHM stays the priority dataset for engineering and for the label-leakage demonstration, with its labels treated as alert-system outputs.
- RESILIENT is the best open source of independent cognitive outcomes, without ambient sensing.
- MAISON-LLF is the best open source of independent functional outcomes with known single occupancy, at n = 18.
- The first dataset that could support the actual research claim is CART, by application.
- No public radar dataset records older adults at home with a download route, and none contains real falls. Radar stays a hardware-roadmap item.
- A second open real-home ambient dataset (four European countries) exists, without outcomes, and its event file is smaller than its record describes.
