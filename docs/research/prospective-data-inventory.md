# Prospective Data Inventory

Date: 2026-12-09. This is the third of three separate inventories:

- `data-inventory.md`: research data that exists and can be accessed lawfully today.
- `sensor-hardware-inventory.md`: sensors and devices that could be deployed, and what each can measure.
- **This file**: data that does not exist in any dataset we can obtain, and that can only come from real users, caregivers, research partners or a prospective study.

Nothing listed here has been collected. Nothing here is a commitment to collect it. Each row says why existing data cannot supply it, citing what the audit found.

## 1. Data that only people can give

| # | Data | From whom | Why existing data cannot supply it | Needed for |
|---|---|---|---|---|
| P1 | Verified **negatives**: windows where someone confirms nothing happened | Caregiver or participant, on a sampled schedule | TIHM releases only confirmed alerts. Unlabelled windows are unverified (`label-provenance-audit.md` §1.2) | Any honest sensitivity or false-alert estimate |
| P2 | Events the system did **not** flag | Caregiver diary; clinician record review | TIHM agitation was only checked where a model raised an alert, so misses are invisible | Removing verification bias |
| P3 | Event time as experienced, not as processed | Caregiver, close to the event | TIHM label times are processing times at 08, 12 and 18 h | Any lead-time or early-warning claim |
| P4 | What the caregiver **did** after seeing information, and whether it helped | Caregiver, clinician | No open dataset records decisions or their consequences | Decision quality (protocol §4.3) |
| P5 | Whether an explanation was understood, trusted and correct | Caregiver, clinician, in a reader study | Requires readers | Graph and traceability value |
| P6 | Who was in the home: occupancy, visitors, pets, paid carers | Household | TIHM movement data covers the whole household; the public file does not say who lives there | Attributing ambient signals to a person |
| P7 | Context for change: illness, medication change, bereavement, travel, heating failure, new furniture, sensor moved | Caregiver, participant | Not in TIHM, MAISON-LLF or CASAS free-living | Separating health change from life change and from sensor change |
| P8 | The person's own account: goals, what they want noticed, what they want left alone | Older adult | Not recorded anywhere | Deciding what is worth detecting at all |
| P9 | Burden and acceptability: false alerts tolerated, privacy comfort, device charging, removal | Older adult, caregiver | MAISON-LLF notes charging limits; no dataset measures acceptability | Whether a deployment survives |

## 2. Data that only a research partnership can give

| # | Data | From whom | Why existing data cannot supply it | Needed for |
|---|---|---|---|---|
| R1 | Repeated cognitive assessment over years, alongside home sensing | A cohort programme (see ORCATECH, CART, Minder in `data-inventory.md`) | TIHM has no cognitive scores in public; MAISON-LLF screened for intact cognition; CASAS free-living has no outcomes | Any claim about cognitive decline |
| R2 | Repeated physical-function assessment over more than eight weeks | Same | MAISON-LLF has four assessments per person over eight weeks | Functional decline, not just post-fracture recovery |
| R3 | Verified health events: falls, infections, hospital admissions, care transitions, death | Cohort programme; health-record linkage | Not in any open dataset we opened. The TIHM paper mentions GP and hospital information that was not released | The outcomes families actually care about |
| R4 | Rejected alerts and the reviewer's reason | TIHM / Minder maintainers | Not in the public file | Label quality; training on true negatives |
| R5 | Unimputed, flagged sensor data | MAISON-LLF maintainers | v4 is imputed and unflagged; v1–v3 are under embargo | Knowing what was measured versus filled in |
| R6 | Device metadata: install date, placement, firmware, battery, outage log | Any deploying partner | TIHM documents one server outage; no per-device log | Separating sensor failure from behaviour change |
| R7 | Ethics approval and consent that explicitly covers the planned analysis, including any AI processing | Institutional review board; participants | Open licences do not settle consent scope. This repository's own attribution file already says so | Lawful and defensible use |

## 3. Data that only a prospective study can give

| # | Data | Design it needs | Why |
|---|---|---|---|
| S1 | Outcomes **defined before** data collection, measured independently of the sensors | Pre-registered protocol; assessors blind to sensor output | Every open label we audited was either produced from the sensor data or collected on too few occasions |
| S2 | A personal baseline that starts **before** any decline | Enrolment while well; follow-up of a year or more | TIHM averages about 50 days per person; MAISON-LLF is 56 days starting after an injury |
| S3 | Synchronised multimodal records from the **same person** | One clock, one participant, documented offsets | Different open datasets hold different people. They must never be joined into a composite person |
| S4 | The effect of showing information to a caregiver | Randomised or stepped comparison | Retrospective data cannot show benefit |
| S5 | Performance in homes unlike the research homes | Deliberate sampling across living situations, home sizes, incomes, languages | Open cohorts are small and local: 56 homes recruited through one NHS trust in England, 18 in the Greater Toronto Area |
| S6 | Radar or other new sensors on real older adults at home, with independent outcomes | New deployment | See the radar section of `research-gap-analysis.md` |

## 4. Order of work

1. Ask before collecting. R4 and R5 are requests to existing maintainers and cost an email each.
2. Apply for access to an existing cohort (R1–R3) before designing a new one. A request-only cohort with ten years of follow-up cannot be reproduced by a new project.
3. Run the reader study on synthetic and open data first (P5). It needs ethics review and volunteers, not a deployment.
4. Only then consider a prospective deployment (S1–S6), with an institutional partner, ethics approval and a data-management plan in place first.

## 5. What this inventory rules out

- Treating any open dataset as if it contained these items.
- Simulating these items and reporting the simulation as evidence. Synthetic data may be used to build and test software and must be labelled synthetic.
- Combining participants from different datasets to imitate S3.
