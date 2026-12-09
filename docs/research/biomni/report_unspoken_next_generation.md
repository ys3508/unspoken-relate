# Unspoken — Data Inventory, Biomedical Evidence Discovery, and Research Gap Analysis

*Investigation date: 2026-12-09. Scope: independent evidence synthesis for the next generation of Unspoken (Relate-based). The locked holdout results of the original study were not accessed or re-analyzed.*

## 1. Executive Research Summary (Deliverable 1)

**Headline.** The central limitation of the original Unspoken studies is most likely **ground truth and observability, not modeling capacity**. The strongest single piece of evidence for this is that the simplest possible model (task identity + elapsed time) matched or beat every sensor-based model on the locked holdout, while an untrained LLM was significantly *worse* than the same simple baseline (AUROC differences −0.131 to −0.183, all CIs exclude 0; `CANONICAL_REPORTING.md` L1-A..L1-C). Adding model complexity, sensors, or a knowledge graph does not help when the labels themselves only partially reflect the phenomenon of interest.

**What the repository audit established (all verified from public files this session).**

- The public release is verifiable and internally consistent: five CC-BY-4.0 CASAS Zenodo records (10.5281/zenodo.15712834, 15716889, 15717153, 15708568, 16343844), a preregistered protocol with six logged amendments, participant-clustered bootstrap CIs, and a machine-readable canonical reporting table checked by a public verification script (`CANONICAL_REPORTING.md`, `PROVENANCE.md`, `public_verify/`).
- Independent re-profiling of the public records confirmed the annotation gaps reported in `docs/open-questions.md`: **1,301 of 2,624 activity-cuts (49.6%) carry no folder-based label at all**; **111 of 844 error marks (13.2%) sit on experimenter events**; **190 distinct error codes exist with no released codebook**; the curated error-type file (212 rows) is inconsistent with the raw counts for every activity.
- Labels were produced by experimenters **watching live video** with clinical judgment (documented via the underlying studies in `docs/open-questions.md` Q7). Any "error" label therefore encodes information the deployed sensors do not have. This is a structural observability gap, not a data-volume problem.
- During active task engagement the event stream is dense (median 1 s between events, p95 8.4 s in the cognitive-error sessions), so the binding constraint is **what** the sensors can see (object identity, correctness, person identity, physiological state), not sampling rate or data volume.
- Study B's endpoint (first experimenter prompt) is only weakly valid: no prompt events exist within tasks 1–8, and prompt timing was deliberately delayed until a participant failed to self-correct — the label measures experimenter patience as much as resident struggle (`docs/open-questions.md` Q7–Q8).

**What the dataset discovery established.** 66 unique resources were catalogued (three CSV inventories: research datasets, sensor hardware, prospective data). 36 are openly downloadable. The top verified finds, stable across three weighting schemes:

1. **TIHM** (Zenodo 7622128, CC-BY-4.0): the only fully open real-home dataset linking ambient PIR/door sensors, sleep-mat data, and vitals to clinician-verified health events in dementia (56 people, median 53 monitored days).
2. **ORCATECH** (DUA-gated): the longitudinal gold standard — years of per-home sensor data linked to neuropsychological assessments.
3. **MAISON-LLF v4** (Zenodo 17943110, CC0): 18 older adults × 56 daily feature rows after lower-limb fracture, with biweekly TUG/OHS/SIS assessments and open raw v1 sensor files.
4. **RESILIENT** (Zenodo): 73 multimorbid older adults, up to 6 months of in-home sleep-mat/wearable data with ACE-III/GDS/PHQ-9 assessments.
5. **NHATS / NSOC** (free registration/application): nationally representative ADL/IADL, falls, cognition and caregiving ground truth.

**What the exploratory analyses established.**

- **TIHM** (Analysis B): sleep-mat data exists for only **17 of 56** patients (though ~59 days each for those); tri-modal (activity+sleep+vitals) coverage on ≥10 days exists for only **15 patients**; and the label set is dominated by **physiology-defined events** (305 of 608 are blood-pressure events, 95 pulse) — a direct leakage risk if vitals streams are used as features to predict them. The 135 agitation labels are the most interesting behavioral endpoint.
- **MAISON-LLF** (Analysis C): the released v4 table is daily (56 rows × 18 participants) with clinical scores **carried** from 3–4 unique assessment visits (median behavioral-to-assessment lag 6.5 days, p95 0 days). Within-person TUG improves in 14 of 18 participants — a clean recovery cohort, but only 3–4 assessment anchors per person.
- **CASAS** (Analysis A): see audit findings above; full observability matrix in `observability_matrix.csv`.

**Main scientific conclusion for the next generation.** Unspoken's null result is best explained by an **observability–validity gap**: the evaluation endpoints (annotated task errors, experimenter prompts) are weak proxies for real caregiving needs, and the sensor suite under-observes the phenomena that matter (sleep, medication, eating, physiology, social context). The highest-value next steps are (1) link behavioral streams to clinical anchors (TIHM/MAISON-LLF pattern), (2) build personalized longitudinal baselines on genuinely longitudinal data (the existing 28-home result already shows personal baselines beat other-home norms, −0.513 interval-score difference), and (3) treat the knowledge graph primarily as an **evidence-accounting and context-integration substrate**, not a predictive upgrade. A graph database changes representation and provenance, not information content; information must come from new modalities or new labels. Negative findings and observability boundaries are stated explicitly in §8 and §10.

## 2. Repository Audit (Objective A)

### 2.1 What was audited

Both public repositories (`ys3508/Unspoken`, `ys3508/unspoken-relate`) were cloned and inspected. All files requested in the brief were accessible: `README.md`, `CANONICAL_REPORTING.md`/`.json`, `PROVENANCE.md`, `REPRODUCIBILITY.md`, `RELEASE_EXCLUSIONS.md`, `PRIVACY_DISCLOSURE.md`, `docs/data-manifest.md`, `docs/data-audit.md`, `docs/final-results.md`, `docs/open-questions.md`, `docs/errata.md`, `longitudinal/` (protocol, mapping, freeze, code, tests). No inaccessible-file limitation applies, other than that the public release intentionally withholds participant-level derivatives (`RELEASE_EXCLUSIONS.md`: 3,300 raw-data files and 204 participant-level derived files excluded by design) and the private research archive's git history.

### 2.2 Data actually used by the original study

| Record | Content | Scale | Role |
|---|---|---|---|
| Zenodo 15712834 | Scripted ADLs with/without errors (adl_error/adl_noerror, per-participant CSVs) | 220 files | Study A auxiliary |
| Zenodo 15716889 | Cognitive-error sessions (CE): 8 tasks × 328 sessions, raw event streams + error annotations | 2,608 activity instances, 820 error instances | Study A primary labels |
| Zenodo 15717153 | Cognitive assessment (CA): 24 tasks, diagnosis codes, activity scores, Day-Out-Task | 400 files (350 with events) | Study B labels (tasks 9–16 prompts) |
| Zenodo 15708568 | Free-living, 189 homes, PIR+door, 14.7 GB | 189 homes | Longitudinal study (28 eligible homes after mapping) |
| Zenodo 16343844 | Free-living raw, 49 homes | 7.25 GB | Raw complement |

### 2.3 Observability findings from this session's independent profiling

Re-computed from the downloaded public archives (notebook in the reproducible package):

- **Sensor mix (CE, 328 sessions, ~2.2M events):** motion (M) dominates with ~1.12M events; power (P) ~110k; analog (MA) ~67k; audio/prompt channels (LS) ~45k; experimenter markers (E) ~36k; doors (D) ~23k; temperature (T) ~16k; item sensors (I) ~5.8k. Median 9 distinct sensor IDs per session (min 4, max 18).
- **Annotation coverage:** 1,323 of 2,624 per-activity cuts are folder-classified (normal 1,244, abnormal 189 across the eight tasks); 1,301 (49.6%) are unclassified. Younger adults (diagnosis codes 8–9) never appear in `normal/` folders, so no eligible negatives exist for them.
- **Error-label structure:** 844 error-marked events; 111 (13.2%) marked on experimenter (E*) events; 190 distinct codes; 194 of 328 sessions carry ≥1 mark; no codebook released; the ErrorTypes file (212 rows) does not match raw counts for any activity (verified from `docs/open-questions.md` Q4 and consistent with the raw data).
- **Temporal density:** within-session inter-event gaps: median 1.0 s, p95 8.4 s, p99 24 s; gaps >60 s are 0.1% of within-4h gaps. Sensor-blind *windows* are rare during activity; blindness is categorical (no sensors for objects, correctness, identity, physiology), not temporal.
- **Endpoint validity:** Study B's prompt-based endpoint exists only for CA tasks 9–16 (~350 prompt episodes); 0 prompt events fall inside any of 1,773 dev instances of tasks 1–8 (`docs/open-questions.md` Q7–Q8).

### 2.4 Diagnosis of the original null result

| Candidate cause | Evidence | Assessment |
|---|---|---|
| Insufficient sensor observability | Object identity, correctness, person identity, physiology unobservable; 9 sensors/session median | **Contributing strongly** |
| Inadequate context | No sleep, medication, schedule, social, or health context in inputs | **Contributing strongly** |
| Modeling approach | Untrained LLM worse than task+time baseline; sensor ML ≈ baseline (−0.018 AUROC, CI spans 0) | **Minor contributor** — even a strong learner has little to learn from |
| Ground-truth limitations | 49.6% unlabeled cuts; video-informed labels; "normal" may contain unannotated errors; no codebook | **Dominant cause** |
| Participant characteristics | Younger adults lack negatives; holdout dementia has 4 positives/0 negatives | Contributing to generalizability, not the null per se |
| Evaluation endpoints | Errors/prompts are weak proxies for caregiving needs; 75.2% of positives undetectable post-onset | **Structural** |

The original conclusion — no conclusive evidence of benefit beyond simple task-and-time baselines — should therefore be read as: *on these labels with these sensors, information beyond task identity and elapsed time was not demonstrably present in the sensor stream.* That is a statement about observability and labels first, and about models only second.

## 3. Dataset Inventory and Prioritization (Deliverable 2)

Full inventory: `inventory_datasets.csv` (66 rows after deduplication, merged from the two discovery passes; per-dataset metadata fields as specified in the brief; UNKNOWN marked where unverifiable). Three inventories are kept separate as requested: research datasets (`inventory_datasets.csv`), sensor hardware (`inventory_hardware.csv`, 12 modalities), and prospective user-generated data (`inventory_prospective.csv`, 12 data classes). Search strategies and dates: `search_log.md` (consolidated; all searches 2026-12-09).

### 3.1 Access landscape

| Access class | Count (of 66) | Examples |
|---|---|---|
| Openly downloadable | 36 | TIHM, MAISON-LLF, CASAS records, mm-ADL, Glasgow radar, SPHERE house v2.0, E-care@home, iHomeLab, HAR70+, SisFall |
| Registration / free account | 8 | NHATS public files, SHHS via NSRR (signed DUA), UK Data Service items |
| Formal application / DUA | 6 | NSOC sensitive files, ORCATECH, DementiaBank license, UK Biobank, HRS |
| Controlled / unclear / not released | 5 | HydroSense (described-but-not-released), TigerPlace, TIHM 1.5/DRI (dcarte, UKDRI-CRT) |
| Synthetic / self-generated | 2 | Synthea, virtual smart-home simulators |

**Do not count re-releases of the same recordings as independent validation.** Overlaps with existing Unspoken data are flagged in the inventory (e.g., the CASAS free-living and cognitive records are the same underlying releases already used; CASAS-CA pairs with CE by session linkage in the original repo). TIHM, MAISON-LLF, RESILIENT, iHomeLab, Glasgow radar, and the radar/HAR sets involve no CASAS recordings and are genuine external resources.

### 3.2 Ranked shortlist (weighted scores in `scores_shortlist.csv`)

Weights as specified: incremental information value 25%, scientific relevance 20%, ground-truth quality 15%, longitudinal/multimodal value 15%, accessibility/licensing 10%, privacy compatibility 10%, generalizability 5%. Each criterion scored 0–10 from session-verified evidence; scores are reasoned judgments with stated uncertainty, not measurements.

| Rank | Dataset | Score | Key justification | Access |
|---|---|---|---|---|
| 1 | TIHM (Zenodo 7622128) | 8.65 | Ambient+sleep+vitals linked to clinician-verified events in dementia; closest match to Unspoken's needs; verified by direct download this session | Open, CC-BY-4.0 |
| 2 | ORCATECH (Life Lab + CART) | 8.40 | Years-long per-home sensor + neuropsych linkage; the model for personalized baselines | DUA/formal application |
| 3 | MAISON-LLF v4 (+v1 raw) | 8.30 | Open longitudinal multimodal with biweekly clinical anchors; verified by direct download | Open, CC0 |
| 4 | RESILIENT | 8.00 | 73 older adults, 6-month in-home multimodal + cognitive/mood assessments | Open (Zenodo) |
| 5 | NHATS | 7.75 | Nationally representative outcome definitions (ADL/IADL, falls, cognition); Round 15 adds accelerometry | Free registration; sensitive files by application |
| 6 | NSOC | 7.40 | The caregiving layer (strain, hours, responses); unique for the caregiver-context objective | Formal application |
| 7 | CASAS cognitive assessment (15717153) | 7.25 | Ambient streams + cognitive diagnoses + task-quality scores; extends the existing pipeline | Open, CC-BY-4.0 |
| 8 | iHomeLab 4-country 62 homes | 7.15 | Largest real unsupervised elderly-home corpus (359 days); baseline/anomaly pretraining | Open, CC-BY |
| 9 | UK Biobank 100k accelerometry | 7.15 | Daily-life gait biomarkers with incident dementia/falls follow-up | Application, institutional approval, fee |
| 10 | DementiaBank | 7.15 | Longitudinal speech + MMSE; privacy-compatible cognitive modality | Free license agreement |
| 11 | Glasgow radar signatures | 7.05 | Radar micro-Doppler incl. care-home older adults with fall class | Open, CC-BY-4.0 |
| 12 | CASAS free-living 189 homes | 7.00 | Same sensor family; pretraining and longitudinal extension | Open, CC-BY-4.0 |
| 13–22 | SMART BEAR, SPHERE house v2.0, HAR70+, SHHS/NSRR, mm-ADL(+Home), CASAS-CE, E-care@home 6-month, SINS, SisFall, Synthea | 4.15–6.90 | See inventory rows | mixed |

**Weighting sensitivity.** Under a deployment-oriented weighting (access 25%, privacy 20%), the top five become TIHM, MAISON-LLF, RESILIENT, CASAS-CA, Glasgow radar — i.e., the open datasets rise, NHATS falls from 5th to 13th. Under a clinical-evidence weighting (ground truth 25%, longitudinal 25%), the top five become ORCATECH, TIHM, MAISON-LLF, NHATS, RESILIENT. **The top four (TIHM, ORCATECH, MAISON-LLF, RESILIENT) are stable under all three schemes**; recommendations below do not depend on the exact weights. The largest single sensitivity is access: anything requiring a DUA or fee (ORCATECH, UK Biobank, NHATS sensitive files) is high-value but should not gate early work.

## 4. Exploratory Analyses of the Three Priority Sources (Deliverable 7 excerpt)

All numbers below were computed this session from downloaded files (notebook and scripts in the package).

### 4.1 TIHM (Zenodo 7622128; Palermo et al., *Scientific Data* 2023, doi:10.1038/s41597-023-02519-y [1])

- 56 people with dementia (banded ages 60–90+); monitoring April–June 2019; per-patient span median 53 days (IQR 37.75–68; min 2, max 90); 2,803 person-days.
- **Modalities:** `Activity.csv` 1.03M room-level PIR/door/fridge events across 8 location types (Kitchen 22%, Hallway 19%, Lounge 18%, Bedroom 13%, Fridge 11%, Bathroom 8%, Front/Back Door 10%); `Sleep.csv` 461k one-minute sleep-mat rows (LIGHT/DEEP/REM/AWAKE with HR/RR, 0% missing on present rows); `Physiology.csv` 17.7k spot-check measurements (8 device types).
- **Synchronization limitation (measured):** sleep-mat data exists for only **17/56 patients**; days with both activity and sleep data per patient: median 0; patients with all three modalities on ≥10 days: **15/56**. Multimodal-fusion experiments must be planned around this subset, not the full cohort.
- **Label provenance:** 608 clinician-verified events; type mix: blood pressure 305, agitation 135, pulse 95, body water 68, weight 4, temperature 1. **Leakage risk:** BP/pulse/body-water events are *defined by* the same physiology channels a model would see as features; agitation is the principal non-circular behavioral label.
- **Feasibility verdict:** suitable for (a) sensor-plus-context event prediction with agitation labels, (b) sleep/nighttime behavioral modeling, (c) alert-prioritization simulation with clinician-verified events as outcomes; not suitable as the sole basis for claims about functional decline (no repeated clinical assessments in the open release).

### 4.2 MAISON-LLF (v4 features Zenodo 17943110, CC0; raw v1 Zenodo 14597613; Abedi et al., *Scientific Data* 2025)

- 18 adults aged 60–94 living alone after lower-limb fracture (hip 8, replacement 6, femur 3, pelvis 3 per demographics file); MMSE ≥ 24 at enrollment; 1,008 daily rows × 84 columns over ~8 weeks each.
- **Coverage measured:** every participant has 56 daily rows with 100% presence for motion, sleep, and step features; accelerometer minutes/day range 414–1,331 (participant 18 lowest — relevant for wear-adherence analysis).
- **Assessment alignment measured:** each participant has 3–4 unique assessment dates; scores are carried onto daily rows; median behavioral-day-to-assessment lag 6.5 days (p5 −13, p95 0). Any "prediction" of a clinical score from daily features must respect this coarseness (e.g., predict assessment-week values, not daily values).
- **Recovery signal:** within-person TUG improves in 14/18 participants across visits — a genuine post-acute trajectory, ideal for Experiment 2/3 development (personal baselines during recovery) but small-n; hypothesis-generating only.
- **Feasibility verdict:** best public testbed for personalized longitudinal baselines with clinical anchors; v1 raw per-second sensor files enable sensor-level fusion development.

### 4.3 CASAS (public records; no locked holdout accessed)

Results in §2.3. Incremental-information read: the existing modalities saturate quickly; the largest observed gaps are object-level correctness, person identity, physiology, sleep, and medication state — exactly the categories TIHM (sleep, vitals, clinical labels) and object-sensing hardware address.

## 5. Observability and Research Gap Matrix (Deliverable 3)

Full matrix: `observability_matrix.csv` (14 event classes × 9 fields: direct observation, indirect evidence, required context, alternative explanations, remaining uncertainty, ground truth required, new modalities, evidence). Summary of the most consequential rows:

| Event | Direct signal today | Verdict |
|---|---|---|
| Fall with long lie | None (PIR absence only) | Not reliably observable; radar/pressure/sleep-mat needed; elderly free-living fall evidence weak |
| Prolonged immobility | Partial (PIR absence) | High ambiguity (sleep, TV, bath); radar presence solves the still-person blind spot |
| Medication deviation | Only with dispenser | Weak-proxy inference unsafe; needs smart dispenser ground truth |
| Nighttime wandering | Partial (door+PIR sequence) | Pattern observable; clinical meaning needs NPI-style labels |
| Sleep disruption | No | Needs sleep mat (validated in elders) or actigraphy ground truth |
| Eating change | Partial (kitchen/fridge/appliance) | Intake quantity never observable |
| Cooking safety | Partial (appliance power) | Depends on appliance instrumentation |
| Task sequencing error | Partial (event order) | Best holdout detection 24.8% post-onset; structural ambiguity |
| IADL decline (months) | Indirect (delta features) | Cohort-supported, individual alerts unproven |
| Post-hospitalization recovery | Partial | MAISON-LLF pattern shows measurable trajectories |
| UTI/frequency change | Partial (bathroom counts) | Infection inference NOT defensible |
| Sensor malfunction vs behavior change | Cross-sensor consistency only | No public dataset has sensor-health ground truth |
| Social visit / isolation | Coarse (front door + PIR) | Identity unobservable |
| Two identical inactive periods | Impossible from sensors alone | Resolvable only probabilistically with context — the core observability boundary |

## 6. Evidence-Based Relationship Inventory (Deliverable 4)

Full inventory: `relationship_inventory.csv` (12 relationships with source/target, description, cited evidence, strength, population, temporality, confounders, interpretation, and restrictions on automated inference). The three strongest evidence lines:

1. **Sleep/rest-activity rhythm → cognitive decline** (strong cohort evidence): sleep fragmentation predicts incident Alzheimer's disease from actigraphy in older persons [2]; rest-activity profiles predict 12-year dementia risk in 3,973 older adults [3]; meta-analytic support for sleep disorders as dementia risk [4]; rhythm fragmentation as preclinical marker [5]; nighttime behaviors predict faster deterioration in preclinical AD [6].
2. **Gait decline → MCI** (strong cohort evidence): motor decline precedes MCI by up to 12 years [7]; dual-task gait as screening tool [8]; gait parameters distinguish MCI/dementia [9]; TUG predicts incident MCI/dementia [10]. Caveat: PIR sensors cannot measure gait; this line requires radar or wearables.
3. **Ambient sensor features → functional health change** (moderate, cohort-level): smart-home activity features predict functional decline [11]; delta features predict change in functional health [12]; frailty detectable from unobtrusive sensors [13]; IADL-decline pipelines from in-home sensors [14]; in-home cognitive-decline modeling cohort [15].

Documented negative or unsupported lines (kept in the inventory deliberately): medication effects on bathroom patterns (plausibility only, no ambient validation); agitation–vitals co-occurrence (real, but labels partly defined by the vitals channels — leakage); activity completion → assistance need (documented weak proxy; Unspoken Studies A/B); sensor-health ground truth (no dataset provides it).

**Graph-design implication.** The relationships with the strongest evidence are aggregate and longitudinal (rhythms, gait trajectories, drift), not event-level. A knowledge graph earns its keep by (a) accounting for evidence and provenance per alert (the TRACE direction, which passed its engineering checks: 0/80 boundary false-accepts, 0/372 true-claim rejections), (b) joining cross-entity context (medications, schedules, caregivers, sensor health), and (c) supporting abstention — not by being a better sequence model.

## 7. Dataset Integration Strategy (Deliverable 5)

| Role | Datasets | Why |
|---|---|---|
| Initial development (baselines, schema, graph prototyping) | CASAS CE+CA public records (already ingested), TIHM | Continuity with existing pipeline; TIHM adds clinical labels and time-of-day behavioral context |
| Sensor-specific model development | mm-ADL + mm-ADL-Home, Glasgow radar, SINS (acoustic), HAR70+ | Single-modality depth with usable labels; radar for presence-without-motion modules |
| Independent external validation | TIHM (for CASAS-trained models), iHomeLab 4-country, E-care@home 6-month, CASAS free-living 189 homes (only for models trained on scripted data — different protocol, same lab family; treat as *quasi*-external) | Never train and validate on the same recordings; CASAS-CE/CA ↔ Unspoken holdouts are the same study — excluded from external validation |
| Longitudinal analysis | MAISON-LLF (open), ORCATECH (if access granted), CASAS free-living | Personal baselines, drift, recovery trajectories |
| Multimodal fusion | TIHM (activity+sleep+vitals, 15-patient tri-modal subset), MAISON-LLF v1 raw, RESILIENT, SPHERE house v2.0 | Synchronized same-person modalities; measured coverage constraints respected |
| Contextual reasoning (health/social) | TIHM labels + NHATS/NSOC instruments (as schema/definitions), SMART BEAR | Context comes from labels and registers, not from merging unrelated individuals |
| Clinical hypothesis generation | NHATS (outcomes), UK Biobank accelerometry (if access), SHHS/NSRR (sleep ground truth) | Population-level validation of which behavioral features matter |
| Caregiver workflow evaluation | NSOC instruments + prospective collection (below) | No public dataset contains real alert-response outcomes with provenance |
| Synthetic demonstration only | Synthea, virtual smart-home simulators, clearly labeled invented scenarios (existing TRACE-synthetic pattern) | Never presented as participant evidence |

**Cross-dataset rule (from the brief, honored here):** no fictional individuals; participant-level fusion only within TIHM, MAISON-LLF, RESILIENT, or SPHERE, where modalities genuinely share participants and time.

## 8. Clinical and Research Gap Analysis (the 14 questions)

1. **Credible early indicators of declining independence.** Gait-speed decline (up to 12 years before MCI) [7]; rest-activity rhythm fragmentation and sleep disruption [2–5]; reduced activity diversity and out-of-home time [12, 16]; frailty signatures from unobtrusive sensors [13].
2. **Measurable by passive non-visual sensing.** Room-transition patterns, activity diversity, out-of-home time, nighttime restlessness, kitchen/routine drift — yes (cohort-level). Gait speed — only via radar/wearables, not PIR. Dual-task gait — no.
3. **Requiring context.** Medication routines (dispenser/pharmacy), eating (weight/dietary anchors), social isolation (visit registers), post-hospital recovery (surgery/rehab details), sleep meaning (diagnosis, pain, medications).
4. **Not reliably measurable today.** Falls with long lie in free-living elders by non-visual means (evidence base is mostly young volunteers in labs [17, 18]); intake quantity; medication adherence without dispensers; UTI/infection from behavior; person identity without wearables.
5. **Most complementary modalities.** Sleep mat (validated in elders [19, 20]; converts sleep from unobservable to measured), radar presence (resolves the still-person blind spot), appliance-level power (cooking/medication-adjacent routines), dispenser logs (the only adherence ground truth).
6. **Personalized baselines vs population thresholds.** Direct evidence from this project: personal vs other-home normative intervals −0.513 [−0.672, −0.373] over 28 homes (locked longitudinal run) — personal baselines describe future behavior better. Literature supports personalization [21–24]. What is *not* established: whether better description reduces clinically meaningful misses or false alerts.
7. **Evidence that context reduces unnecessary alerts.** Thin but positive: TIHM's clinical-monitoring workflow triages alerts before action [25]; a dementia-care pilot found context-aware event selection increased caregiver engagement vs static thresholds [26]; caregiver studies show reliability scores and feedback willingness improve trust [27, 28]. No public dataset allows a controlled test of context's effect on alert burden — this is a genuine gap Unspoken could fill.
8. **Major false-positive/negative sources.** Positives: routine deviations (visitors, schedule changes, season), sensor malfunction, pets, multi-resident homes, PIR blind spots for still persons [23, 24]. Negatives: gradual drift (no single day crosses a threshold), behaviors invisible to sensors (eating quantity, adherence), annotation blind to non-sensor-visible errors (verified in the repo audit).
9. **Representing failure, uncertainty, incomplete evidence.** Requirements: sensor-health nodes with maintenance provenance; observation validity flags; explicit abstention (the repo's TRACE verifier and E0 template are the right direction; abstention rates must be reported, as the longitudinal protocol already does); uncertainty must propagate to the alert UI (caregivers value reliability displays [28]).
10. **Missing clinically meaningful outcomes.** Repeated functional assessments (Lawton IADL, TUG, MoCA/MMSE) linked to the same home; falls with verification; caregiver-burden outcomes; alert-response outcomes; medication adherence ground truth. TIHM has event labels but no repeated assessments; MAISON-LLF has assessments but no event labels; no public dataset has both.
11. **Activity recognition vs assistance needs.** Sufficient evidence to distinguish them? No. The evidence supports recognition accuracy claims and cohort-level risk association, not individual assistance-need inference. The original repo's own canonical reporting already refuses caregiver-benefit claims — correctly.
12. **Lab-to-real-world gaps.** Classifiers trained on lab data degrade sharply in free living [29, 30]; the CASAS scripted-protocol labels (video-informed, delayed onset) do not transfer; most sensing papers evaluate on scripted sessions with young participants. Datasets like CAPTURE-24 [31] quantify the scale gap (2–3 orders of magnitude more free-living coverage needed).
13. **Caregiver feedback in validation.** Caregivers are willing to provide alert feedback (59–64% in structured surveys [27]) and human-in-the-loop dashboards are recommended [32]; feedback should be treated as a label source with bias monitoring (fatigue, confirmation bias), and as a primary endpoint in prospective work (does feedback improve calibration over time?).
14. **Underexplored opportunities where Unspoken could be novel.** (a) *Abstention-aware alerting evaluated on caregiver burden* — no public benchmark exists; (b) *observability-boundary analysis* as a first-class research contribution (when is any sensor combination insufficient?); (c) *evidence-provenance graphs for alerts* (TRACE generalized, with the graph storing what was known when); (d) *post-acute recovery monitoring* on MAISON-LLF-style cohorts where outcome anchors exist within weeks, not years; (e) *negative-evaluation culture*: publishing null results and abstention quality — the original repo is already a model here.

## 9. Proposed Research Design (Deliverable 6, experiments)

Six experiments; full pre-registration-style specifications (hypothesis, datasets, criteria, unit, outcome, baselines, metrics, confounders, leakage risks, validation, limitations, positive/negative interpretation) are given in the inventory package (`research_experiments.csv`). The locked holdout is not reused for feature, threshold, or architecture selection in any of them.

- **E1 Incremental sensor information.** On synchronized multimodal subsets (TIHM tri-modal 15-patient subset; MAISON-LLF v1 raw; SPHERE house), test whether additional modalities beat PIR/door-only and task+time baselines. Primary metric: paired AUROC/interval-score deltas with participant bootstrap. Interpretation: negative results are informative (observability, not modality count, is binding).
- **E2 Personalized longitudinal memory.** MAISON-LLF + CASAS free-living: personal baselines (existing M1-style interval method) vs population norms vs adaptive drift models. Unit: person-day; outcomes: calibrated coverage and flag stability under natural missingness (measured accelerometer-minutes/day varies 3× across participants).
- **E3 Contextual interpretation.** TIHM: sensor-only vs sensor+context (demographics, time-of-day, vitals as *context only*) for agitation-event flagging; explicit leakage rule — physiology-defined labels (BP 305, pulse 95, body water 68) are excluded from vitals-based prediction or analyzed only as a sensitivity check.
- **E4 Graph-based reasoning.** Compare rule baselines, flat tabular representations with identical features, context-enriched ML, and temporal-graph reasoning on identical information. This separates *information* effects from *representation* effects; the null expectation (no gain from graph representation given identical features) must be reported either way.
- **E5 Alert decision quality.** Simulated + prospective: false alerts per person-day, review burden, calibration, abstention quality, evidence-grounding accuracy (TRACE-style), using TIHM clinician-verified events as outcome proxies and caregiver feedback as the prospective label source [26, 27, 32].
- **E6 Observability boundaries.** Using the measured annotation gaps (49.6% unlabeled; experimenter-video label provenance) and the observability matrix, characterize cases where no sensor combination discriminates plausible explanations; test whether uncertainty communication outperforms confident classification on review-efficiency metrics.

### Phased roadmap

| Phase | What | Uses | Gate to next |
|---|---|---|---|
| 0 (existing data, 0–3 mo) | Graph schema on Relate ingesting CASAS+TIHM; observability analytics; E1/E3/E4 on open data | Existing + open downloads | Schema covers evidence, provenance, sensor health; E3 leakage rules documented |
| 1 (new open data, 3–6 mo) | MAISON-LLF, RESILIENT, iHomeLab, radar/acoustic module development; E2 on MAISON-LLF | Open datasets | Personal baselines validated externally on ≥1 non-CASAS corpus |
| 2 (hardware, 4–8 mo) | Bench + single-home pilot: sleep mat, radar presence, appliance plugs, dispenser; sensor-health instrumentation | Hardware acquisition (est. <$2k/home) | Radar presence resolves still-person blind spot vs PIR in pilot |
| 3 (prospective, 6–18 mo) | Small prospective cohort (10–20 homes, 6–12 months) with biweekly assessments, caregiver feedback loop, DST/tz policy as in the longitudinal protocol | IRB, consent architecture, prospective inventory | ≥80% sensor uptime; feedback captured for ≥70% of alerts |
| 4 (clinical collaboration, 12–30 mo) | ORCATECH/NSOC-style partnership or UKDRI-CRT access (TIHM 1.5/DRI via dcarte); powered evaluation of alert burden and missed-event rates | Institutional collaboration | Pre-registered primary endpoint on caregiver-relevant outcome |
| Cannot currently be answered | Individual fall-with-lie detection without dedicated sensing; adherence inference without dispensers; causal claims about behavior→health; caregiver-benefit claims without prospective trials | — | Requires E6-class observability advances and Phase 3/4 data |

## 10. Privacy, Ethics, and Safety Assessment

- **Data governance for recommended datasets:** TIHM (CC-BY-4.0; Zenodo notes request non-commercial research use with acknowledgment of Surrey & Borders NHS Trust); MAISON-LLF (CC0); CASAS (CC-BY-4.0). NHATS/NSOC and ORCATECH require application/DUA — **no controlled-access data was ingested into any external system during this investigation**; only open-download datasets were fetched, into the local session workspace.
- **Design constraints carried forward:** non-visual modalities prioritized (PIR, door, power, sleep mat, radar); camera-derived annotations only as research ground truth; wearables optional; local-first processing with data minimization; multi-resident and guest privacy in consent architecture; caregiver permissions scoped per alert category; escalation policies must specify the cost of false reassurance, not just false alarms.
- **Inference restrictions (from the relationship inventory):** no diagnosis, adherence, fall, or care-need inference from weak proxies without stated uncertainty; cohort-level associations never surface as individual claims; abstention is a first-class output.
- **Equity/generalizability:** most open evidence is small-n, WEIRD-population, single-country; TIHM (n=56, Surrey) and MAISON-LLF (n=18) cannot support subgroup claims; NHATS anchors outcome definitions at population level. Bias monitoring across age bands, deprivation, and household composition is a Phase 3 requirement.

## 11. Limitations of This Investigation

- Scores are reasoned judgments from session-verified evidence, not measurements; individual criterion scores carry real uncertainty (recorded per dataset in the inventory).
- Deep file-level verification covered the top shortlist (TIHM, MAISON-LLF, CASAS) with direct downloads; the remaining 60+ resources were verified at repository/documentation level, not byte-inspection. Access mechanisms change; re-verify before ingestion.
- Cost figures for hardware are order-of-magnitude estimates (marked UNKNOWN where not verified).
- ORCATECH, NHATS sensitive files, UK Biobank, TIHM 1.5/DRI were not accessed; their value assessments rest on documentation and literature.
- The literature review is a focused evidence synthesis (10 searches, ~60 papers, citation-chained), not an exhaustive systematic review; effect sizes were taken from abstract-level records and should be re-verified from full texts before use in publications.
- Two candidate names in the brief (E-care@home, REFIT) were verified as real; two others (listed in the discovery log as unverifiable) could not be confirmed as datasets and were recorded as negative findings.

## 12. References

## References

1. Francesca Palermo, Yu Chen, Alexander Capstick, et al. TIHM: An open dataset for remote healthcare monitoring in dementia. Scientific Data. 2023. doi:10.1038/s41597-023-02519-y.
2. Lim ASP, Kowgier M, Yu L, Buchman AS, Bennett DA. Sleep Fragmentation and the Risk of Incident Alzheimer's Disease and Cognitive Decline in Older Persons. Sleep. 2013. doi:10.5665/sleep.2802.
3. Vidil S, Danilevicz IM, Dugravot A, Cavaillès C, Ocampo NG, Singh-Manoux A, et al. Sleep-Wake Cycle Profiles and Incident Dementia and Cognitive Decline in Older Adults. JAMA Network Open. 2026. doi:10.1001/jamanetworkopen.2026.44843.
4. Jinhuan Zhang, Juan Ou, Xiaoting Lu, et al. Sleep disorders and the risk of cognitive decline or dementia: an updated systematic review and meta-analysis of longitudinal studies. Journal of Neurology. 2025. doi:10.1007/s00415-025-13372-x.
5. Shahab Haghayegh, Chenlu Gao, Elizabeth Sugg, et al. Association of Rest-Activity Rhythm and Risk of Developing Dementia or Mild Cognitive Impairment in the Middle-Aged and Older Population: Prospective Cohort Study. JMIR Public Health and Surveillance. 2024. doi:10.2196/55211.
6. Atayde AL, Fischer CE, Schweizer TA, Munoz DG. Neuropsychiatric Inventory–Questionnaire Assessed Nighttime Behaviors in Cognitively Asymptomatic Patients with Pathologically Confirmed Alzheimer’s Disease Predict More Rapid Cognitive Deterioration. Journal of Alzheimer's Disease. 2022. doi:10.3233/jad-215276.
7. Teresa Buracchio, Hiroko Hayama Dodge, Diane B. Howieson, et al. The Trajectory of Gait Speed Preceding Mild Cognitive Impairment. Archives of Neurology. 2010. doi:10.1001/archneurol.2010.159.
8. Felipe Ramírez, Myriam Gutiérrez. Dual-Task Gait as a Predictive Tool for Cognitive Impairment in Older Adults: A Systematic Review. Frontiers in Aging Neuroscience. 2021. doi:10.3389/fnagi.2021.769462.
9. Swapno Aditya, Lucy Armitage, Adam R. Clarke, et al. Relationship Between Cognitive Abilities and Lower-Limb Movements: Can Analyzing Gait Parameters and Movements Help Detect Dementia? A Systematic Review. Sensors. 2025. doi:10.3390/s25030813.
10. Ng TP, Lee TS, Lim WS, Chong MS, Yap P, Cheong CY, et al. Functional mobility decline and incident mild cognitive impairment and early dementia in community-dwelling older adults: the Singapore Longitudinal Ageing Study. Age and Ageing. 2022. doi:10.1093/ageing/afac182.
11. Ane Alberdi, Alyssa Mae Weakley, Asier Aztiria, et al. Automatic assessment of functional health decline in older adults based on smart home data. Journal of Biomedical Informatics. 2018. doi:10.1016/j.jbi.2018.03.009.
12. Robben S, Englebienne G, Krose B. Delta Features From Ambient Sensor Data are Good Predictors of Change in Functional Health. IEEE Journal of Biomedical and Health Informatics. 2017. doi:10.1109/jbhi.2016.2593980.
13. Nadee Goonawardene, Hwee-Pink Tan, Tan Lee Buay. Unobtrusive Detection of Frailty in Older Adults. Lecture notes in computer science. 2018. doi:10.1007/978-3-319-92037-5_22.
14. Hiroki Morita, Satoshi Nakagawa, Yoshinori Fujiwara, et al. An Instrumental Activities of Daily Living Decline Detection Analysis Pipeline Using Temporal Changes in In-Home Sensor Data. IEEE Access. 2026. doi:10.1109/access.2026.3666141.
15. James Patrick Moon, Khalid Bin Abdul Jabbar, Tony Chin Ian Tay, et al. Development and Validation of Machine Learning Models for Predicting Early Cognitive Decline Using Home Sensor–Derived Behavioral Data: Sensors in-Home for Elder Wellbeing (SINEW) Cohort Study. JMIR Research Protocols. 2026. doi:10.2196/79490.
16. Au-Yeung WTM, Miller LM, Steele JS, Mattek N, Beattie ZT, Silbert LC, et al. Predicting Major Decline in Older Adults: The Role of Time Spent Out of Home. Alzheimer's & Dementia. 2022. doi:10.1002/alz.066860.
17. Nurellyana Izzati Binti Mohd Nazri, Nor Najwa Binti Ismail, Fazirulhisyam Hashim, et al. Contactless Fall Detection using Wi-Fi RSSI with Multi-Transform Feature Fusion (FFT-STFT-CWT) and LightGBM Classification. IEEE International Conference on Automatic Control and Intelligent Systems (I2CACIS). 2026. doi:10.1109/i2cacis69435.2026.11600135.
18. Regani SD, Wang B, Hu Y, Zhu G, Liu KJR. FallAware: An Explainable Learning Approach to Robust Fall Detection With WiFi. IEEE Journal of Selected Areas in Sensors. 2025. doi:10.1109/jsas.2024.3520517.
19. G Ravindran KK, della Monica C, Atzori G, Lambert D, Hassanin H, Revell V, et al. Reliable Contactless Monitoring of Heart Rate, Breathing Rate, and Breathing Disturbance During Sleep in Aging: Digital Health Technology Evaluation Study. JMIR mHealth and uHealth. 2024. doi:10.2196/53643.
20. Ravindran KKG, della Monica C, Atzori G, Lambert D, Hassanin H, Revell V, et al. Contactless and longitudinal monitoring of nocturnal sleep and daytime naps in older men and women: a digital health technology evaluation study. SLEEP. 2023. doi:10.1093/sleep/zsad194.
21. Raja Omman Zafar, Yves Philippe Rybarczyk. Bridging Data and Behavior in Homecare: Personalized Routine Modelling and Anomaly Interpretation. Studies in health technology and informatics. 2026. doi:10.3233/shti260724.
22. Abeer Aman, Rashmi Kumari, Raja Omman Zafar, et al. Routine-Deviation Detection in Smart-Home Sensor Networks Using GRU Prediction. Sensors. 2026. doi:10.3390/s26144463.
23. Zheng J, Papapanagiotou P. Predictive Behavioural Monitoring and Deviation Detection in Activities of Daily Living of Older Adults. Proceedings of the 15th International Joint Conference on Biomedical Engineering Systems and Technologies. 2022. doi:10.5220/0010974500003123.
24. Skubic M, Guevara RD, Rantz M. Automated Health Alerts Using In-Home Sensor Data for Embedded Health Assessment. IEEE Journal of Translational Engineering in Health and Medicine. 2015. doi:10.1109/jtehm.2015.2421499.
25. Nilforooshan R, Rostill H, Barnaghi P, Enshaeifar S, Markides A, Skillman S, et al. Transforming care for people with dementia using the Internet of Things. International Journal of Integrated Care. 2019. doi:10.5334/ijic.s3365.
26. Kleine Deters J, Güvenatam B, Lima Silva JA, Janus S, Wörtche H. Caregiver engagement with notifications based on resident-monitoring parameters in dementia care. Internet of Things. 2026. doi:10.1016/j.iot.2026.102133.
27. Sharma N, Braakman-Jansen LMA, Oinas-Kukkonen H, Croockewit JH, Gemert-Pijnen JV. Exploring the Needs and Requirements of Informal Caregivers of Older Adults With Cognitive Impairment From Sensor-Based Care Solutions: Multimethod Study. JMIR Aging. 2023. doi:10.2196/49319.
28. Sharma N, Grotenhuijs K, Gemert-Pijnen JEWCV, Oinas-Kukkonen H, Braakman-Jansen LMA. Low-Fidelity Prototype of a Sensor-Dependent Interaction Platform: Formative Evaluation With Informal Caregivers of Older Adults With Cognitive Impairment. JMIR Formative Research. 2024. doi:10.2196/53402.
29. Awais M, Palmerini L, Bourke A, Ihlen E, Helbostad J, Chiari L. Performance Evaluation of State of the Art Systems for Physical Activity Classification of Older Subjects Using Inertial Sensors in a Real Life Scenario: A Benchmark Study. Sensors. 2016. doi:10.3390/s16122105.
30. SASAKI JE, HICKEY AM, STAUDENMAYER JW, JOHN D, KENT JA, FREEDSON PS. Performance of Activity Classification Algorithms in Free-Living Older Adults. Medicine & Science in Sports & Exercise. 2016. doi:10.1249/mss.0000000000000844.
31. Shing Chan, Hang Yuan, Catherine Tong, et al. CAPTURE-24: A large dataset of wrist-worn activity tracker data collected in the wild for human activity recognition. Scientific Data. 2024. doi:10.1038/s41597-024-03960-3.
32. Vicini M, Beltagui A. Proactive Care Dashboards: Recommendations for Ageing-in-Place. Proceedings of the Extended Abstracts of the 2026 CHI Conference on Human Factors in Computing Systems. 2026. doi:10.1145/3772363.3798908.
