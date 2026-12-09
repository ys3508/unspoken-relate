# Research Data Inventory

Date: 2026-12-09. This is the first of three separate inventories. It lists real research data and public data that can be accessed lawfully. Future hardware is in `sensor-hardware-inventory.md`. Data that must be collected from people is in `prospective-data-inventory.md`.

## How to read this file

Every fact carries one of three marks:

| Mark | Meaning |
|---|---|
| **F** | Computed from the downloaded files on 2026-12-09 by a script in `docs/research/tools/`; output saved in `docs/research/audit-output/` |
| **R** | Read from the repository record, its API metadata, or the dataset's own README or data dictionary |
| **P** | Reported in the cited paper or programme page; not checked against files |

A machine-readable version is in `data-inventory.csv`. File names, sizes and checksums are in `data-source-manifest.json`. Sources are numbered in `references.md`.

Priority: **P0** core for the next study; **P1** useful with stated limits; **P2** context only; **X** excluded.

Sections: **A** open datasets whose files were inspected; **B** programmes that require an application; **C** radar and radio sensing; **D** other candidates; **E** summary.

---

## Section A. Open datasets whose files were inspected

### A1. TIHM — P0

| Item | Value | Mark |
|---|---|---|
| Record | Zenodo 10.5281/zenodo.7622128, version 1.0, published 2023-02-10; only version | R |
| File | `TIHM_Dataset.zip`, 6,978,042 bytes, MD5 matches the record; 61 MB unzipped; five CSV tables, a README, example notebooks | F |
| Participants | 56 people living with dementia or mild cognitive impairment, each with a study partner | P |
| Age | Three bands in the file: 70–80 (17), 80–90 (26), 90+ (13). Sex 28 female, 28 male | F |
| Not in the file | Ethnicity, living situation, dementia type. The paper reports 14 living alone, 41 with a partner; 40 Alzheimer's disease | P |
| Setting | Participants' own homes, England, recruited through Surrey and Borders Partnership NHS Trust. Ethics reference 19/LO/0102 | P |
| Period | 2019-04-01 to 2019-06-30. Enrolment was staggered: 4 participants have data in the first week, 54 in the last | F |
| Duration | 2,722 patient-days with activity data; median 53 days per participant (range 3–89). 2,800 patient-days with any record. The paper reports 2,803 | F, P |
| Activity table | 1,030,559 rows; columns `patient_id`, `location_name`, `date`. Eight locations: Kitchen, Hallway, Lounge, Bedroom, Fridge Door, Bathroom, Front Door, Back Door. 46 homes have all eight. One-second timestamps. Median 383 events per patient-day | F |
| Sleep table | 461,423 rows from 17 participants only; one row per minute in bed; state (AWAKE, LIGHT, DEEP, REM), heart rate, respiratory rate, snoring. No empty cells | F |
| Physiology table | 17,679 rows, 55 participants. Body temperature (5,617), systolic and diastolic pressure and heart rate (2,305 each), body weight (1,874), muscle mass and body water (1,264 each), skin temperature (745, 13 participants). Typically one reading per device per day; 69% of all readings fall between 07:00 and 12:00 | F |
| Labels table | 608 rows, 49 participants, six alert types. See `label-provenance-audit.md` | F |
| Synchronisation | All tables share `patient_id` and a local timestamp to the second. No time-zone marker. No table shares exact timestamps with another | F |
| Missingness | Within each participant's first-to-last day, activity data is present on a median 98% of days. 77% of activity patient-days also have a physiology reading. Sleep covers 30% of participants. The activity stream is nearly empty on 2019-06-15 and absent on 2019-06-16 across all homes; the paper describes a server failure and dates it 14 June | F, P |
| Household confound | Movement data covers everyone in the home, including carers and visitors | P |
| Label mechanism | Software alerts (thresholds on physiology; an analytical model for agitation) confirmed by a monitoring team by phone. Only confirmed alerts are released | P, F |
| Independent clinical evidence | None in the release. No cognitive scores, diagnoses per person, falls, infections, admissions or medication data | F |
| Access | Open download, no registration | R |
| Licence | Record licence field CC BY 4.0. Record notes: research only, "cannot be used for commercial purposes". The two conflict. Treat as research-only pending clarification. Acknowledgement of the NHS trust is requested | R |
| AI processing | No AI-specific statement found in the record, README or paper. The paper invites machine-learning use | R, P |
| Overlap with CASAS | None. Different country, institution, period and sensor platform | R |
| Can support | Real-home ambient, sleep and physiology patterns in dementia over about seven weeks; within-person baselines; label-leakage controls |  |
| Cannot support | Any claim about clinical events, decline, falls or cognition; false-alert rates; lead time; single-occupant inference |  |

### A2. MAISON-LLF — P1

| Item | Value | Mark |
|---|---|---|
| Record | Concept DOI 10.5281/zenodo.14597612. Four versions | R |
| Versions | v1 10.5281/zenodo.14597613, v2 …14803293, v3 …14911563: 10 participants, 560 days (v3 description says 574), raw sensor CSVs plus features. All three are **embargoed until 2026-12-31** and their file lists are hidden. v4 10.5281/zenodo.17943110, published 2025-12-15: **open**, 18 participants, 1,008 days, daily features only | R |
| v4 files | `maison-llf-features.csv` (331,199 bytes), `maison-llf-demographics.csv` (1,415), `maison-llf-feature-descriptions.xlsx` (10,101). MD5 values match the record | F |
| Raw sensor data | **Not in v4.** Second-level acceleration, heart-rate samples, motion events, GPS positions and sleep records exist only in the embargoed versions | R |
| Participant overlap between versions | Cannot be verified from files, because v1–v3 are closed. Indirect check on v4 dates: 11 of 18 participants finished monitoring on or before 2025-01-03, the publication date of v1; 5 started after it. The paper says collection continued toward 20 participants and that new data would be added to the same record. So v4 is very probably a superset of the earlier ten, but participant numbering across versions is unconfirmed | F, P |
| Participants | 18 adults aged 60–94 (median 75.5); 14 female, 4 male; living alone; recovering from hip fracture (4), hip replacement (8), pelvis fracture (3), femur fracture (3). Screened for MMSE ≥ 24 | F, P |
| Setting | Own homes, Greater Toronto Area, Canada. Recruited at Toronto Rehabilitation Institute. Ethics: University Health Network study 20-5113 | P |
| Period | 2022-03-31 to 2025-10-29. Exactly 56 consecutive days per participant | F |
| Fields | 84 columns: participant, date, clinical date, 35 clinical variables, 46 daily sensor features across acceleration (16), heart rate (6), motion (5), position (3), sleep (11), steps (5). A data dictionary is supplied | F |
| Devices | Android phone, Wear OS watch, under-mattress sleep mat, one motion sensor in the living room | P |
| Time resolution | Daily in v4. Underlying rates per the paper: acceleration every second, heart rate every 30 minutes, steps and motion event-based | F, P |
| Synchronisation | Daily rows; calendar dates are real, not shifted | F |
| Missingness | No empty cells: v4 is post-imputation and imputed cells are not flagged. The paper reports 6.7% missing at daily-feature level for the first ten participants. Coverage indicators survive: median 15 hours a day with acceleration data, median 10 hours with any heart-rate sample; 674 of 1,008 days have no position samples; 42 days have zero motion events | F, P |
| Label mechanism | Research assistant by video call every two weeks: Social Isolation Scale, Oxford Hip Score, Oxford Knee Score, Timed Up and Go, 30-second chair stand. Four assessments per participant, 72 in total | P, F |
| Data-quality flags | 10 rows inconsistent within their period (acknowledged by the maintainers); `chairstand` = 0 in 266 rows and `tug` = 0 in 14 rows with no documented meaning | F |
| Access | v4 open download | R |
| Licence | CC0 1.0. Citation of the data descriptor requested | R |
| AI processing | No restriction stated. The paper is written for machine-learning use | R, P |
| Re-identification note | The open files give exact age, sex, fracture type, ethnicity, education, work status and real calendar dates for 18 people from one hospital. CC0 removes copyright limits, not the duty of care | F |
| Sibling dataset: GEOFRAIL | Zenodo 10.5281/zenodo.18307745 (same three authors, published 2026-01-20, CC0, **embargoed**). Its description gives 18 participants × 56 days × 46 daily sensor features with the same per-modality counts and the same demographic variables as MAISON-LLF v4, plus coded home and visited locations and neighbourhood indicators. It is almost certainly the same 18 people. Not confirmed, because its files are closed | R |
| Linkage hazard | GEOFRAIL states that its dates were perturbed and locations coded to limit re-identification. MAISON-LLF v4 carries calendar dates and exact ages for what appears to be the same cohort. **The two releases must not be joined.** Doing so could undo the protection the maintainers applied | R, F |
| Overlap with CASAS | None | R |
| Can support | Within-person recovery trajectories against independent functional and social measures; personal versus group reference frames at small n |  |
| Cannot support | Model comparison; dementia or cognitive decline; anything requiring raw signals until the embargo lifts |  |

### A3. RESILIENT — P1

Found during this audit through the TIHM paper's related-articles list, then verified from the record and files. Same research group and NHS trust as TIHM.

| Item | Value | Mark |
|---|---|---|
| Record | Concept DOI 10.5281/zenodo.15045662. Three versions, all open: 15045663 (v1.0), 15877645, **16755408 (latest, files dated 2025-08-06)** | R |
| Files | `Sleepmat_Watch_Data.zip` (19,677,853 bytes; 154 MB unzipped; 292 CSVs in 73 participant folders), `Demographics.csv` (56,975), `summary_stats_per_participant.csv` (18,787), `Resilient_metadata.zip` (two data dictionaries). MD5 values match the record | F |
| Version differences | `Demographics.csv` changed size in every version (37,512 → 24,829 → 56,975 bytes). The record notes that 6-month ACE-III scores are under a second quality check and may be revised | R |
| Participants | 73 adults aged 65 or over with at least two long-term conditions that raise dementia risk; recruited through frailty hubs, hospitals and GP surgeries in south-east England | P |
| Age and sex | Age bands in the file: 72–75 (11), 76–87 (45), 88–99 (14), missing (3). Female 42, male 30, missing 1 | F |
| Setting | Own homes. Ethics: London-Surrey Borders REC, IRAS 321104 | P |
| Period | 2023-08-25 to 2025-05-19. Up to 185 days per participant; median 148 days with heart-rate data, 152 with sleep-state data | F |
| Sensors | Withings ScanWatch (steps per hour; heart rate about every 10 minutes) and Withings sleep mat (sleep state intervals; per-minute heart rate, respiration rate, snoring, one-minute SDNN). **No ambient motion or door sensors** | F, P |
| Synchronisation | UTC timestamps with explicit offset in every device table. Assessment dates in the demographics file use day/month/year, and the 6-month ACE date uses ISO format: mixed formats in one file | F |
| Assessments | PHQ-9, GAD-7 and GDS-15 at baseline for all 73. ACE-III at baseline for 56 of 73 and at 6 months for 48. Both ACE-III scores present for 48 participants; 12 of them fell by 3 points or more. Item-level scores included. Two comorbidity flags (hypertension, osteoarthritis), each missing for 18 | F |
| Label mechanism | Assessments administered by a monitoring team contacting participants. Independent of the sensor data. One baseline and at most one follow-up per person | P |
| Not released | Medications, GP and hospital contacts, self-reported symptoms and admissions, which the paper says the platform collects | P |
| Access | Open download | R |
| Licence | CC BY 4.0 | R |
| AI processing | No restriction stated; the paper invites predictive modelling | R, P |
| Overlap with TIHM | Same group and trust; different study, period (2023–2025 versus 2019) and identifiers. Whether any individual took part in both is not stated and cannot be checked | R |
| Overlap with CASAS | None | R |
| Can support | Whether sleep and wearable summaries relate to a cognitive screening score and to its 6-month change, in older adults at home, at small n |  |
| Cannot support | Ambient-sensor questions; event detection (no events released); anything needing more than two cognitive time points |  |

### A4. CASAS (already used in this repository) — reference only

Facts below come from this repository's own audits (`docs/data-manifest.md`, `docs/data-audit.md`, `longitudinal/PROTOCOL.md`) and from the current Zenodo records, re-read on 2026-12-09. All six records are open, CC BY 4.0, creator Diane Cook, Washington State University.

| Record | Content | Setting | Outcome labels | Used in prior Unspoken work |
|---|---|---|---|---|
| 15712834 | 20 participants, five scripted activities with and without errors | Lab apartment | File-level error or no error | Audited |
| 15716889 | 328 scripted sessions with event-level error annotations | Lab apartment | Observer and annotator error codes | Yes: Study A and B, with a locked holdout |
| 15717153 | Scripted 24-task sessions, task scores, diagnosis codes; description says 179 participants, files hold 400 IDs of which 350 have data | Lab apartment | Task scores; diagnosis code | Yes |
| 15708568 | 189 community homes, 2007–2024, motion and door events; 81 homes with activity labels | Real homes | Activity labels by external annotators. **No health or clinical outcome** | Yes: longitudinal study, 28 homes |
| 16343844 | Raw streams for 49 homes | Real homes | None | Inventory only |
| 17180309 | Four homes with temperature and activity labels | Real homes | Activity labels | Yes |

Points that matter for new work:

- The free-living record lists, per site, how many residents a home has and whether they are older adults living independently in a retirement community or community-dwelling. It gives no ages and no health information (**R**).
- The scripted records and the free-living records are different people in different settings. The scripted data has diagnosis but no free-living behaviour; the free-living data has years of behaviour and no outcome.
- The scripted holdout has been evaluated once and stays closed.
- The record descriptions carry no AI-specific statement (**R**). This repository's attribution file already notes that the licence does not settle ethics clearance or third-party API processing.

**Overlap between CASAS and every other dataset in this inventory:** none identified. CASAS participants were recorded by Washington State University in the United States. No other dataset here re-uses CASAS recordings. Where a dataset in Sections C or D is derived from CASAS, its row says so.

---
## Section B. Programmes with no open download (application required)

No file from these programmes was inspected, because none is public. Facts come from programme pages, public data dictionaries, registries and papers, read on 2026-12-09 (mark **P**). The two OHSU data pages were re-read directly to confirm the access route. Anything not found on a page is written as "not stated"; it is not assumed.

### B1. Access route shared by all OHSU programmes (ORCATECH, Life Lab, CART)

| Item | Finding |
|---|---|
| Open download | None |
| Route | Online request form (REDCap), consultation if needed, then a signed agreement. For ORCATECH this is a repository agreement tailored to the request. For CART it is a Data Use Agreement, approved by institutional review boards before data is shared |
| Named shareable sets | "CART V1": in-home sensor data, 2017–2020. "ACTIVITY": summarised and processed sensor data, 2015–2018, Oregon Life Lab |
| Requestable sensor data | Motion sensors, bed mat, watch (daily summaries and raw), scale, electronic pillbox, driving, computer use, mouse movement |
| Requestable clinical data | NACC Uniform Data Set, weekly online health reports, sleep, loneliness, social isolation, physical activity, comorbidities, medications, laboratory tests, MRI volumes, genotypes, neuropathology |
| Requestable cognitive tests | MMSE, MoCA, digit span, digit symbol, naming tests, story recall, word-list learning, Trail Making A and B, Stroop, fluency, figure copy and recall |
| Conditions stated | CART: research use only; acknowledge CART. ORCATECH: acknowledge named grants; send the accepted manuscript; deposit in PubMed Central |
| Not stated on any page | Fees; turnaround time; who may apply (independent researchers, non-US, commercial); whether data is downloaded or analysed in an enclave; file formats; redistribution or re-identification terms; any statement about AI, machine learning, language models or third-party cloud processing |
| Not read | The request form itself (it starts only after a consent tick-box) and the agreement texts (not public) |
| Public before applying | CART annual clinical dictionary (181 pages), weekly response dictionary (22 pages), sensor activity dictionary (3 pages), protocol template, consent form; the ORCATECH weekly Health Update Form |

The CART consent form says data may be used for commercial purposes, while the CART data page says research use only. The agreement text decides which applies to a requester.

### B2. OHSU cohorts

| Cohort | Participants and setting | Duration | Sensors | Repeated cognitive assessment | Physical function | Real health events | Shareable? |
|---|---|---|---|---|---|---|---|
| **CART** | 301 participants in 232 homes, four US sites: low-income housing in Portland (77), rural veterans (125), Miami (31), Chicago (68). Age 62+, no dementia, living independently | Installed from 2017; median 615 days of sensor data at publication | Room motion sensors and a ceiling walking line, door sensors, watch, under-mattress mat, scale, pillbox, driving sensor, computer-use software | Annual, in-home, by clinical staff: MoCA, story recall, figure copy and recall, number span, fluency, Trail Making, naming; Clinical Dementia Rating and clinician diagnosis forms | Annual timed 15-foot walk, daily-living scales, activity questionnaire. No grip strength, chair stand or Timed Up and Go in the dictionary | Weekly self-report: falls, injuries, hospital or emergency visits, medication change, illness, new need for help, visitors, nights away, mood, loneliness, pain. Not clinician-verified. Health-record linkage was built but not used | Yes: "CART V1" by request and agreement |
| **Life Lab** (Digital Technology Core) | "Hundreds" of volunteers aged 62+, Portland area; healthy, mild cognitive impairment and Alzheimer's disease. Exact number not stated | Platform running since 2004; shareable set covers 2015–2018 | Same platform family | Yearly memory testing; published analyses use MMSE, Clinical Dementia Rating, depression and function scales annually | Annual timed walk | Weekly online self-report, same form as CART | Yes: "ACTIVITY" (summarised, not raw) by request |
| **ISAAC** | 265 enrolled, 233 with full platform; age 80+ (mean 83); cognitively healthy at entry; 52% living alone; Portland | Enrolled 2007–2009; mean follow-up about 33 months at the 2011 report | Motion sensors, walking line, door sensors, computer use | Annual full neuropsychological battery at home; six-monthly telephone Clinical Dementia Rating | Annual gait and balance, chair stands, timed walk, grip strength | Weekly online self-report; deaths and moves tracked | Not named on the data pages. Unknown |
| **AIMS** | 95 residents living alone in retirement communities, mean age 86 | Three years, 2014–2017 | Motion, door, walking line, scale, pillbox, phone and computer use | Baseline scales reported; repeat schedule not found | Not found | Weekly self-report; 6 permanent moves to higher care, 30 reports of new or increased care | Registry says individual data will **not** be shared |
| **EVALUATE-AD** | 30 people with mild cognitive impairment or Alzheimer's disease and 30 co-resident partners | Up to 24 months | Motion, door, walking line, watch, pillbox, scale, driving, computer use | Baseline, 12 and 24 months: MMSE, ADAS-Cog, Clinical Dementia Rating and others | Gait and balance scale | Weekly online form | Not stated |

Sources: [B1]–[B9] in `references.md`.

**Open question on CART events.** The weekly-response dictionary describes the form as sent twice a month; the paper and protocol say weekly. This changes event-date precision and must be asked.

**Why this matters.** CART is the only programme found that combines (a) years of real-home ambient sensing, (b) annual clinician-administered cognitive testing, (c) a regular record of falls and hospital contacts, and (d) a published route to obtain the data. Its outcomes are still limited: cognition once a year, events by self-report, participants without dementia at entry.

### B3. Minder (UK Dementia Research Institute, Imperial College London, Surrey and Borders Partnership NHS Trust)

| Item | Finding |
|---|---|
| Open download | Only the TIHM subset (A1). RESILIENT (A3) is a separate study by the same group |
| Access route for the full dataset | No data-access page. Papers say "reasonable request" to the authors or the centre. No form, committee, fee, timeline or eligibility rule is published |
| Scale | Published analyses use 82, 117 and 141 participants. A 2026 news item says nearly 1,000 participants to date across studies |
| Participants | People with dementia or mild cognitive impairment, age 50+, living at home, most with a study partner. One analysis reports 45 of 117 living alone |
| Duration | Ongoing since 2018; one paper covers three years (2020–2023) and 27,828 person-days in another |
| Sensors | Room motion sensors, door sensors including fridge, under-mattress sleep mat, smart plugs on kettle and similar appliances, scale; daily self-measured blood pressure, oxygen saturation, weight and temperature in some cohorts |
| Repeated cognitive assessment | ADAS-Cog every 6 months and Standardised MMSE every 12 months (Walsh 2025) |
| Function and behaviour | Bristol Activities of Daily Living Scale and Neuropsychiatric Inventory every 3 months |
| Physical performance tests | None found |
| Real health events | Urinary tract infection labels from 258 clinician-assessed urine samples in 64 participants; monitoring-team-verified alerts; GP and health-record checks of diagnoses; fortnightly calls for behaviour change and healthcare contacts |
| Planned deposit | Papers and the MinderCare registry entry mention Dementias Platform UK. No Minder or TIHM entry was found on that platform's cohort list on 2026-12-09 |
| If deposited there | That platform requires a recognised research affiliation, a cost-recovery fee, a data-owner decision, and analysis inside a remote environment with no download |
| AI processing | No statement found |
| Record inconsistency | The registry entry for the Minder study lists a Scottish ethics reference; the papers cite London-Surrey Borders 19/LO/0102 |

**MinderCare** (registry ISRCTN14997677): target 100, recruiting March 2025 to July 2027, at least 12 months of monitoring, people living alone explicitly included. Assessments every 6 months (ACE-III, Bristol scale, Neuropsychiatric Inventory, PHQ-9, GAD-7). Outcomes from linked health records: GP consultations, emergency attendances, admissions, care transitions, mortality. This is the design the open TIHM file lacks. No data is available yet.

Sources: [C1]–[C9] in `references.md`.

**Reading across B and A.** The open files (A1–A3) hold either sensor data with circular labels (TIHM), or independent labels with few time points and no ambient sensing (RESILIENT), or independent labels at small n with daily summaries only (MAISON-LLF). The data that would answer the research question sits in B, behind agreements whose terms are not public.

---

## Section C. Radar and other radio-sensing datasets

Thirteen public radar datasets and four Wi-Fi sensing datasets were checked on 2026-12-09 by a delegated search of repository records, readme files and papers (mark **P**; seven Zenodo records were re-read directly and matched). **No radar file was downloaded or opened.** The question asked of each: are the participants older adults, recorded in their own homes, behaving naturally?

### C1. Result

| Finding | Evidence |
|---|---|
| No public radar dataset records older adults living at home over days or longer, with a download route | All rows below |
| No public radar dataset contains real falls by older adults | Every fall in the datasets below is simulated. A 2023 survey of radar fall detection says the same of the field [D15] |
| One dataset has raw radar from a meaningful number of people aged 65 or over | Glasgow: 22 by count from its readme, scripted movements in community-facility rooms |
| One real-home dataset of older adults exists on paper | Chirp, 28 single-occupant homes, 24 hours each. No repository link or licence found |
| Titles mislead | A Wi-Fi set named for elder care has three volunteers of mean age 26. A breathing set for "ambient assisted living" has one 32-year-old |

### C2. Radar datasets

| # | Dataset | Older adults? | Setting and behaviour | Falls | Access and licence | Evidence level |
|---|---|---|---|---|---|---|
| C2.1 | Glasgow "Radar signatures of human activities" [D1] | Partly. Two of seven sub-collections were recorded at a housing association and an Age UK centre, ages 24–88 and 25–98, 11 aged 65+ in each. University collections are ages 21–44 | Rooms in a university and community facilities, UK. Six scripted actions. 5.8 GHz FMCW | Simulated, lab only, some subjects | Open, CC BY 4.0. 2 GB | E1 |
| C2.2 | Chirp real-home action dataset [D2] | Yes: 28 older adults, one per home; ages not given | Real homes, natural behaviour, one 24-hour period per home. 60 GHz point cloud at 10 frames a second. Labels from thermal video: 458 sit-downs, 454 stand-ups | None annotated | **No download route found.** No dataset licence stated | E2 |
| C2.3 | Chirp walking-speed validation [D3] | Yes: 35, mean age 75.5, living alone, frailty-screened | One supervised clinic visit on a pressure walkway, Canada | n/a | Open, CC BY 4.0. One 85 KB spreadsheet: derived values, not radar signals | E1 |
| C2.4 | Erlangen clinical radar vital signs [D4] | No: 30 healthy adults, mean age 30.7 | Hospital tilt-table protocol, Germany. 24 GHz | n/a | Open. Dataset licence field empty | E1 |
| C2.5 | Erlangen radar heart sounds [D5] | No: 11 subjects | Lab | n/a | Open. Licence field empty | E1 |
| C2.6 | Extremadura age-balanced vital signs [D6] | Partly: 110 people aged 22–76; 15 with heart conditions | Test room, four short scripted tests each, Spain. Two 60 GHz radars with ECG reference | n/a | Open, CC BY 4.0. 0.25 GB | E1 |
| C2.7 | TU Delft UWB radar network, two datasets [D7] | Ages not stated | Lab. One has 14 participants, 12 scripted classes | Acted | Open, CC BY 4.0. 237 GB and 3 GB | E1 |
| C2.8 | mm-ADL, Ottawa [D8] | Ages not stated; 11 people | Controlled 4 m × 8 m room | Simulated | Open. Record says CC BY 4.0; its readme says the licence is still to be specified | E1 |
| C2.9 | Bathroom activities and falls, Sun Yat-sen [D9] | Ages not stated; 3 people | One bathroom, ceiling radar, shower on and off | 750 simulated | Open, CC BY 4.0. 14 GB | E1 |
| C2.10 | RadarMoCap-Posture, Ostrava [D10] | No: 13 adults aged 21–65 | Lab mock-up of a nursing-home room | Sibling set has 40 simulated | Restricted; no files listed | E1 |
| C2.11 | Radar breathing for ambient assisted living, Istanbul [D11] | No: one person aged 32 | Lying on a lab floor | n/a | Open, GPLv3 | E1 |
| C2.12 | OPERAnet; UWB channel response "residential", Bristol [D12] | Ages not recorded | University rooms; one residence | n/a | Not verified | E1 |
| C2.13 | APNIWAVE sleep apnoea [D13] | 11 patients, ages not stated | Location not stated. 1,011 ten-second samples | n/a | Open, CC BY-NC-SA 4.0 (non-commercial) | E1 |

Evidence levels are defined in `sensor-hardware-inventory.md`.

### C3. Older-adult radar studies whose data is not deposited

| Study | Who and where | Data statement |
|---|---|---|
| Surrey sleep study [D14] | 35 adults aged 65–83; bedside radar used in the sleep laboratory only | On reasonable request |
| Imperial overnight UWB study [D14] | 47 older adults, 18 with early Alzheimer's disease; sleep laboratory | None found |
| Bergen nursing-home study [D14] | 11 residents with dementia, six nights of bedside radar | From the authors |
| Alcalá senior-residence study [D14] | mmWave radar in bedrooms and bathrooms of a care residence, Spain | On request |

These show that radar has been used with older adults, mostly for sleep, mostly under supervision. None gives this project data.

### C4. Wi-Fi sensing

Two sets on a subscription repository carry older-adult titles: one has 3 volunteers of mean age 26 in an unfurnished room; the other has a single subject in a university living-lab bedroom [D16]. Neither is evidence about older adults.

### C5. What Section C permits

- Radar may stay on the hardware roadmap as a candidate sensor.
- Public radar data may be used to learn file formats and signal processing.
- It may not be cited as evidence that radar detects falls, tracks decline, or works unattended in the homes of older adults.
- The Glasgow set is the only one where an age comparison is possible at all, and only for scripted movements.
- Overlap with CASAS: none.

---

## Section D. Other candidate datasets

Checked by the same delegated search, except D1, whose event file was downloaded and profiled.

### D1. Smart Home environment data across four European countries — P1 (file inspected)

| Item | Value | Mark |
|---|---|---|
| Record | Zenodo 10.5281/zenodo.14243471, published 2024-11-29, open, CC BY 4.0. Descriptor in *Data in Brief* [D17] | R |
| Record description | 62 users aged 65+ in Denmark, Portugal, Romania and Switzerland; 359 days from 2023-05-16 to 2024-05-08; environmental sensors plus motion and front-door events | R |
| Files | `event_data.zip` (6,750,384 bytes; MD5 matches) inspected. `periodic_data_monthly_csv.zip` (509,774,902 bytes; temperature, humidity, light, CO2, VOC, sound level) **not downloaded** | F, R |
| **What the event file actually holds** | 1,055,584 rows; columns `datetime_utc`, `id`, `country`, `room`, `sensor`, `value`. **46 home identifiers in 3 countries** (Romania, Denmark, Portugal; no Swiss rows). Events run from **2023-05-30 to 2024-01-25**, about eight months | F |
| Sensors in the event file | Movement events (970,593) in living room, kitchen, bedroom; door open and close events (84,991) | F |
| Duration per home | Median 113 days with any event (range 2–222). Three homes have 180 days or more; none has 300 | F |
| Coverage | Within a home's first-to-last day, a median 90% of days have events; a quarter of homes have 70% or less | F |
| Time resolution | Event timestamps in UTC to sub-second precision | F |
| Participants | Per-person age, sex, health and household size are not provided | R |
| Labels | **None.** The descriptor names the lack of ground truth as the dataset's weakness | P |
| AI processing | No statement found | R |
| Overlap with CASAS | None | R |
| Can support | A second real-home routine dataset from older adults' homes, outside the US, for baseline and missingness methods |  |
| Cannot support | Any health claim. The record's headline figures (62 homes, 359 days) describe the environmental file or the trial as a whole, not the motion and door events |  |

### D2. Further candidates (not inspected)

| Dataset | Participants and setting | Sensing | Outcome labels | Access | Use for this project |
|---|---|---|---|---|---|
| AA@THE [D18] | 66 older adults, mean age 72.6, about 23 months | Watch, under-mattress sensor, scale, phone questionnaires. No ambient sensors | Clinician-administered cognitive, mood, sleep and physical tests at three time points | Data transfer agreement between institutions; research only; preprint | P2. Three time points over two years would beat RESILIENT, if obtainable |
| Long Term Movement Monitoring, PhysioNet [D19] | 71 community-living adults aged 65–87 | Lower-back accelerometer, 3 days | Self-reported fall history; balance, gait and cognitive tests | Open, ODC Attribution | P2. Wearable only, three days |
| HAR70+ [D20] | 18 adults aged 70–95, fit to frail | Two accelerometers, about 40 minutes | Video-annotated activity | Open, CC BY 4.0 | P2. Activity recognition in frail people; no outcomes |
| Mobilise-D clinical validation [D21] | 2,400 patients in four disease cohorts | Lower-back wearable, 7 days at 5 visits over 2 years | Clinical assessments | Open, **CC BY-NC-ND 4.0**; record forbids commercial use | P2. Repeated measures at scale; licence blocks derivatives |
| GSTRIDE [D22] | 163 patients aged 70–98 | Foot sensor, one walking test | Frailty, falls in the past year, functional tests | Open, CC BY 4.0 | P2. Cross-sectional |
| FARSEEING [D23] | 94 verified fallers, mean age 76 | Body-worn inertial sensors | **Real falls**, expert-confirmed | 20 events on request; the rest by collaboration; not for mainly commercial projects | P2. The reference for real falls; wearable, gated |
| Toronto dementia-unit agitation [D24] | 20 people with dementia in a care unit, up to 60 days each | Wrist wearable | Annotated agitation events | Release announced; route not verified | P2. Independent agitation labels, which TIHM lacks; wearable, institutional |
| SPHERE house; E-care@home [D25] | 10 young volunteers; one resident | Smart-home sensors | Scripted; none | Open, CC BY 4.0 | X. Not older-adult cohorts |
| GEOFRAIL [A9] | Same cohort as MAISON-LLF, very probably | See A2 | See A2 | Embargoed | X while embargoed; never join to MAISON-LLF |

Not publicly available, noted for completeness: a Chilean study of 40 older adults living alone with three months of motion data and quality-of-life scores; a single-person 146-day home dataset with psychologist reports. Two repository entries were excluded as synthetic or of unclear origin.

### D3. Searches that found nothing

Dryad and figshare keyword searches returned no further ambient-sensor, bed-sensor or care-home datasets. OSF and Synapse were not searched. The UK Data Service search surfaced nothing relevant.

---

## Section E. Summary table

| Dataset | Priority | Real home | Ambient sensing | Independent outcome | Open | Files inspected |
|---|---|---|---|---|---|---|
| TIHM | P0 | Yes | Yes | No (alerts) | Yes | Yes |
| RESILIENT | P1 | Yes | No | Yes, 2 time points | Yes | Yes |
| MAISON-LLF v4 | P1 | Yes | One motion sensor, daily counts | Yes, 4 time points | Yes | Yes |
| Smart Home, four countries | P1 | Yes | Yes | None | Yes | Event file |
| CASAS free-living | reference | Yes | Yes | None | Yes | In prior work |
| CART | P0 by application | Yes | Yes | Yes | No | No |
| Life Lab | P1 by application | Yes | Yes | Yes | No | No |
| Minder | P1 by request | Yes | Yes | Yes | No | No |
| Radar datasets | hardware only | No, or not obtainable | Radar | None | Mostly | No |

**What was not done.** No radar file, no CASAS file and none of the D2 candidates was opened in this audit. The 510 MB environmental file of D1 was not downloaded. Application forms and agreements were not opened or submitted. Section B, C and D2 facts rest on delegated reading with spot-checks and should be re-read before being quoted outside this repository.
