# Consolidated search log — Unspoken next-generation investigation (2026-12-09)

## Literature searches (LiteratureSearch: Consensus + Exa, session date 2026-12-09)
1. "passive infrared smart-home sensing predicts older adults functional decline independence" (10 papers)
2. "personalized behavioral baselines versus population norms in smart home monitoring older adults anomaly detection" (6)
3. "false alarm burden alert fatigue remote monitoring older adults caregivers smart home" (8)
4. "nighttime activity sleep disruption predicts cognitive decline dementia progression older adults" (7)
5. "gait speed decline and task sequencing errors as early markers of mild cognitive impairment in older adults" (7)
6. "activity recognition accuracy gap between laboratory scripted and real-world free-living smart home datasets" (7)
7. "radar and Wi-Fi sensing contactless monitoring older adults falls sleep at home privacy preserving validation" (8)
8. "caregiver human feedback loop improving smart home health alert validation acceptance older adults" (8)
9. "Technology Integrated Health Management TIHM dementia remote monitoring trial outcomes alerts" (6)
10. "smart home sensing distinguish activity completion from need for assistance prompting older adults cognitive impairment" (6)

## Dataset discovery pass 1 (ambient/multimodal/safety)
# Search Log — Unspoken: privacy-preserving ambient home sensing dataset discovery
Date of all searches: **2026-12-09**

All searches were performed with web search (WebSearch) from this session; repository pages
followed and read via direct page fetch. Verification depth per dataset is recorded in
`discovery_datasets_ambient.csv` (column `verification_depth`).

## Queries executed (in order)

| # | Query | Sites surfaced / used | Notes |
|---|-------|-----------------------|-------|
| 1 | `CASAS smart home dataset download Washington State University PIR motion sensor` | casas.wsu.edu/datasets, zenodo.org (records 15708568, 16343844, 17180309, 15712834, 15713378) | CASAS has moved to an open Zenodo community (CC BY 4.0); 189 free-living homes 2007–2024; scripted + cognitive-assessment releases |
| 2 | `REFIT Smart Home dataset Loughborough download appliance power 20 households` | repository.lboro.ac.uk (figshare), github.com/building-energy/REFIT_Smart_Home_dataset, pureportal.strath.ac.uk, Scientific Data paper | Two REFIT releases: Loughborough building-survey/contact/temp sensors; Strathclyde electrical loads (raw + cleaned, CC BY 4.0, 8 s) |
| 3 | `SPHERE challenge dataset University of Bristol home sensors infrared accelerometer download` | data.bristol.ac.uk (records 2h0wyctxrd69j2oqccsi45hy1p, 8gccwpx47rav19vk8x4xapcog, zs8naru512g01gn93wy76kp6q) | SPHERE scripted v2.0 (CC BY, 586.6 MiB), Challenge 2016, and restricted SPHERE_H130 |
| 4 | `mm-ADL millimeter wave radar activities daily living dataset download` | zenodo.org (22405011, 22405010, 23456177/23456178), github.com/OwenHan10/mm-ADL, github.com/OwenHan10/mm-ADL-Home, arxiv.org (2609.08818, 2611.19640) | mm-ADL + mm-ADL-Home (Univ. of Ottawa, CC BY 4.0, camera video withheld for privacy) |
| 5 | `MM-Fi multimodal mmWave WiFi LiDAR dataset human activity recognition ETRI` | ntu-aiot-lab.github.io/mm-fi, github.com/ybhbingo/mmfi_dataset, NeurIPS 2023 D&B paper, zenodo.org/records/7983467 | MM-Fi: 40 subjects, 5 synchronized non-intrusive modalities, CC BY-NC 4.0 |
| 6 | `radar dataset older adults in-home monitoring fall detection millimeter wave public dataset` | researchdata.gla.ac.uk/848 (Univ. Glasgow), data.mendeley.com (RADHOME 8dgmsnp9ph), ieee-dataport.org (bathroom radar+vibration 10.21227/xx7n-v439), huggingface.co (mmwave fall mirror) | Glasgow INSHEP: 99 subjects incl. care-home older adults, CC BY 4.0, 2 GB |
| 7 | `FallAllD multimodal fall detection dataset mocap wearable public download` | ieee-dataport.org (10.21227/bnya-mn34), IEEE Sensors J. paper, github.com/jonnor/embeddedml fall list | FallAllD verified: 15 participants, 26,420 files, CC BY, login required |
| 8 | `SisFall dataset accelerometer elderly fall download open` | mdpi.com (Sensors 17(1):198), sistemic.udea.edu.co, huggingface.co mirrors, bitbucket (temporally annotated) | SisFall: 38 subjects incl. 15 elderly; license ambiguity documented |
| 9 | `HydroSense water flow dataset Washington State University single home water usage download` | ubicomplab.cs.washington.edu, makeabilitylab.cs.washington.edu, stillwell.cee.illinois.edu (UIUC water data) | HydroSense data not publicly located; UIUC labeled 1 s residential water end-use data found instead |
| 10 | `WiFi CSI dataset human activity recognition UT-HAR Widar3.0 download GitHub` | tns.thss.tsinghua.edu.cn/widar3.0, ieee-dataport.org (Widar 3.0, 10.21227/7znf-qp86), github.com/Guoxuan-Chi/RF-based-Activity-Recognition-Datasets, github.com/xyanchen/WiFi-CSI-Sensing-Benchmark | Widar 3.0 (CC BY, IEEE DataPort) and UT-HAR/NTU-Fi benchmark hub |
| 11 | `e-care@home health smart home dataset binary sensors GitHub download` | mdpi.com (Sensors 20(3):879), data.mendeley.com (t9n68ykfk3), gitsvn-nt.oru.se, ecaredb.oru.se, archive.ics.uci.edu (dataset 799 single elder gas+position), ARAS paper | E-care@home 6-month 1 Hz release on Mendeley; UCI single-elder gas/PIR dataset |
| 12 | `UCI HAR70+ wearable sensor dataset older adults 70+ activities daily living` | archive.ics.uci.edu (dataset 780), github.com/ntnu-ai-lab/harth-ml-experiments, mdpi.com (Sensors 23(5):2368) | HAR70+: 18 older adults 70–95, CC BY 4.0 |
| 13 | `Glasgow radar dataset older adults homes INSHEP researchdata activities daily living netRAD` | researchdata.gla.ac.uk/848 + ReadMe PDF, Springer NCA paper (data portability radar micro-Doppler) | Full subject tables incl. ages; 9 locations; falls in lab only |
| 14 | `Sleep Heart Health Study polysomnography dataset access older adults dbGaP` | sleepdata.org (NSRR SHHS), biolincc.nhlbi.nih.gov/studies/shhs, dbGaP phs000137/phs003637, EGA | SHHS: 5,839 adults 40+, in-home PSG, free after DUA |
| 15 | `UWB radar respiration sleep dataset public download OR "pressure mat" bed occupancy sensor dataset open` | dataverse.nl (10.34894/UBDHLZ sitting behaviors: pressure mat + bioradar, CC0), github.com/nesl/mobivital-public, zenodo.org/records/7703322 (APNIWAVE), github.com/IoBT-VISTEC/SleepPoseNet, figshare (Schellenberger 24 GHz radar + ECG/ICG/BP, Sci Data 2020) | UWB + pressure-mat + synchronized radar-physiology datasets |
| 16 | `smart home sensor dataset clinical cognitive assessment older adults longitudinal multimodal open data` | zenodo.org/records/15713579 (CASAS cognitive assessment), demcare.eu/datasets, nature.com (RESILIENT s41597-025-05958-x; TIHM s41597-023-02519-y), ieee-dataport.org (SINEW 15 2023, 10.21227/4haa-8t24) | Four smart-home + clinical multimodal resources found |
| 17 | `acoustic event dataset activities daily living home microphone open Zenodo DCASE fall` | github.com/KULeuvenADVISE/SINS_database, dcase-repo.github.io/dcase_datalist, dcase.community (2018 Task 5), zenodo.org/records/7937591 (Dortmund multimodal audio/vibration/environment) | SINS (563 GB, academic-only) and Dortmund 25-activity multimodal set |
| 18 | `UP-Fall detection multimodal dataset download 17 subjects cameras wearable depth` | sites.google.com/up.edu.mx/har-up, pmc.ncbi.nlm.nih.gov (PMC6539235), ieee-dataport.org (10.21227/dtzv-3b82), jove.com | UP-Fall verified open, CC BY 4.0 |
| 19 | `van Kasteren house A B C dataset Ordonez smart home binary sensor dataset download ARAS` | odysseus.informatik.uni-oldenburg.de (direct tar.gz mirrors), archive.ics.uci.edu (dataset 271 Ordonez), cmpe.boun.edu.tr/aras, github.com/aitoralmeida/c4a_activity_recognition issue thread | Kasteren A/B/C direct downloads; Ordonez on UCI (CC BY 4.0); ARAS contact-form download |
| 20 | `UK-DALE dataset appliance power download Jack Kelly Zenodo CC-BY` | jack-kelly.com/data, ukerc.rl.ac.uk (EDC), data.ceda.ac.uk, nature.com (Sci Data 150007), gitlab.lrz.de | UK-DALE: 5 homes, up to 4.3 years, CC BY 4.0 |

## Repositories browsed directly (page content read)
Zenodo (records 15708568, 16343844, 17180309, 15712834, 15713378, 15713579, 22405011, 23456178, 7703322, 7937591, 7983467, 15022885); data.bris.ac.uk (3 records); repository.lboro.ac.uk; pureportal.strath.ac.uk (2 records); data.mendeley.com (t9n68ykfk3, 8dgmsnp9ph); archive.ics.uci.edu (780, 271, 799); ieee-dataport.org (FallAllD, Widar 3.0, bathroom radar+vibration, UP-Fall, SINEW); researchdata.gla.ac.uk/848 (+ ReadMe PDF); github.com (mm-ADL, mm-ADL-Home, mmfi_dataset, SINS_database, SleepPoseNet, mobivital-public, TIHM-Dataset, harth-ml-experiments, REFIT); sleepdata.org/datasets/shhs; biolincc.nhlbi.nih.gov; ncbi dbGaP phs000137; demcare.eu; dataverse.nl (UBDHLZ); jack-kelly.com; ukerc.rl.ac.uk; stillwell.cee.illinois.edu; sites.google.com/up.edu.mx/har-up; casas.wsu.edu/datasets; tns.thss.tsinghua.edu.cn/widar3.0; ntu-aiot-lab.github.io/mm-fi; mdpi.com, nature.com, pmc.ncbi.nlm.nih.gov (papers); ubicomplab.cs.washington.edu.

## Search strategy notes
- Started from the named candidates (CASAS, REFIT, SPHERE, E-care@home, mm-ADL, radar monitoring, multimodal falls), then followed citation/link chains: RF-dataset lists (Guoxuan-Chi), embedded-ML fall dataset lists, DCASE datalist, UCI donations, Zenodo communities.
- Deliberately excluded camera-primary datasets except where camera content is withheld or non-essential (SPHERE releases ship features, not raw video; mm-ADL withholds video).
- License is marked UNKNOWN where the record did not state it; no license was guessed.
- Datasets described but with no located public download (HydroSense) are marked `described-but-not-released`.
- Caveat: verification was by reading repository/paper pages in full; no dataset files were downloaded and byte-inspected. CASAS companion records whose license text was not captured are flagged as such in the CSV.

## Dataset discovery pass 2 (longitudinal/clinical/caregiving)
# Unspoken — Dataset Discovery Search Log (clinical/aging categories B2, B4, B5, B6)
Date: 2026-12-09. All verification performed live this session; "downloaded" means files were fetched and schemas inspected.

## Web searches (WebSearch), in order
1. `TIHM Technology Integrated Health Management dementia dataset University of Surrey data access`
   - Found: TIHM Scientific Data 2023 paper (doi:10.1038/s41597-023-02519-y), Zenodo record 7622128, dcarte GitHub, HRA/CQC project pages. Date: 2026-12-09.
2. `MAISON-LLF dataset smart home longitudinal sensor dataset`
   - Found: MAISON-LLF Scientific Data 2025 paper (doi:10.1038/s41597-025-05069-7), arXiv 2501.13888, GitHub abedidev/maison-llf. Date: 2026-12-09.
3. `ORCATECH Oregon smart home longitudinal dataset data request access older adults`
   - Found: OHSU data-resources, CART data, Life Lab, technology pages (data request form + DUA model). Date: 2026-12-09.
4. `NHATS National Health and Aging Trends Study data access registration license download`
   - Found: nhats.org data-access, files list with per-round DOIs, conditions of use, sensitive-files page, R14 user guide, announcements (R15 beta accelerometry). Date: 2026-12-09.
5. `TigerPlace smart home sensor dataset older adults activity recognition Marling IEEE DataPort`
   - Found: TigerPlace papers (Missouri c2ship PDFs, J. Alzheimers abstract); NO public dataset release found. Date: 2026-12-09.
6. `ARAS dataset activity recognition real apartments human activity recognition dataset access`
   - Found: official site cmpe.boun.edu.tr/aras + download.php (contact-info form); PervasiveHealth 2013 paper (doi:10.4108/icst.pervasivehealth.2013.252120). Date: 2026-12-09.
7. `Synthea synthetic patient data generator license open source sample data download`
   - Found: GitHub synthetichealth/synthea (Apache-2.0), downloads page, terms page. Date: 2026-12-09.
8. `SPHERE challenge dataset smart home sensor wearable house B Bristol IEEE DataPort download`
   - Found: data.bris SPHERE Challenge record + SPHERE house scripted dataset v2.0 (doi:10.5523/bris.2h0wyctxrd69j2oqccsi45hy1p, CC-BY 4.0, 586.6 MiB) + READMEs + GitHub. Date: 2026-12-09.
9. `UCI HAR70+ activity recognition older adults 70-95 wearable dataset`
   - Found: UCI id 780 (doi:10.24432/C5CW3D, CC-BY 4.0), NTNU GitHub, Sensors paper (10.3390/s23010130). Date: 2026-12-09.
10. `"Activity recognition" "healthy older people" batteryless wearable sensor UCI dataset Shin`
    - Found: UCI id 427 (doi:10.24432/C5GG6B), Torres/Visvanathan/Ranasinghe papers. Date: 2026-12-09.
11. `Orange4Home dataset Zenodo activity recognition ambient sensors`
    - Found: Amiqual4Home page (email-request access), UCAmI 2017 paper; also ContextAct@A4H Mendeley (10.17632/fcj2hmz5kb.3). Date: 2026-12-09.
12. `NSOC caregiver burden Zarit Burden Inventory measure NHATS rounds`
    - Found: NHATS Technical Paper #54 (NSOC Caregiver Strain Scale vs ZBI-22/CSI), NSOC user guide, round DOIs. Date: 2026-12-09.
13. `SisFall dataset UCI license falls older adults 23-64 subjects download`
    - Found: SisFall Sensors 2017 paper (10.3390/s17010198), UDEA SISTEMIC download URL. Date: 2026-12-09.
14. `Health and Retirement Study SHARE ELSA data access registration free ADL IADL caregiving module`
    - Found: share-eric.eu access/FAQ (module list incl. ADL/IADL, walking speed, Wave-8 accelerometry), HRS 2022 core data description, Gateway to Global Aging listing for ELSA. Date: 2026-12-09.
15. `"kasteren" dataset "activity recognition" house A house B house C download site`
    - Found: sites.google.com/site/tim0306/datasets references, thesis PDFs, GitHub CSV mirrors. Date: 2026-12-09.
16. `PhysioNet "Gait in Parkinson's Disease" dataset healthy control older adults download license`
    - Found: physionet.org/content/gaitpdb/1.0.0 (ODC-BY 1.0, 288.4 MB, direct zip + AWS). Date: 2026-12-09.
17. `UK Biobank data access application accelerometry 100k gait speed ADL`
    - Found: UK Biobank category 1008 pages, applications 9126/56109/15856 (7-day AX3 in ~100k; Watch Walk gait biomarkers). Date: 2026-12-09.
18. `Canadian Longitudinal Study on Aging CLSA data access application ADL caregiver cognition`
    - Found: CLSA data-access (Magnolia, fees, timeline), data-availability, CAG derived-variable doc. Date: 2026-12-09.
19. `"APART" EU project smart home elderly ambient assisted living dataset OR "HILJ" dataset`
    - Result: no dataset named APART or HILJ verifiable. BONUS finds: SMART BEAR clinical dataset (UNIMI Dataverse doi:10.13130/RD_UNIMI/HSMKPX, FHIR parquet, public) and "Smart Home environment data across 4 European countries" (Zenodo 14243471, CC-BY 4.0, 62 elderly users, 359 days). Date: 2026-12-09.

## Page fetches (WebFetch)
- https://zenodo.org/records/7622128 (TIHM: files, license, terms) — 2026-12-09
- https://dementia.talkbank.org/access/ (corpus index: Pitt, Baycrest, Delaware etc.; signed contribution/license forms) — 2026-12-09
- https://github.com/esoreq/dcarte (TIHM 1.5 / DRI legacy zips, durations) — 2026-12-09
- Zenodo API (notebook): records 7622128 (license cc-by-4.0) and 17943110 (license cc-zero) — 2026-12-09

## Direct downloads (Notebook, verified file schemas)
- TIHM_Dataset.zip (7.0 MB) from Zenodo 7622128 — extracted; inspected Activity.csv (patient_id, location_name, date), Sleep.csv (patient_id, date, state, heart_rate, respiratory_rate, snoring), Physiology.csv (patient_id, date, device_type, value, unit), Labels.csv (patient_id, date, type), Demographics.csv (patient_id, age band, sex). 2026-12-09.
- MAISON-LLF v4 (Zenodo 17943110): maison-llf-demographics.csv (18 rows: participant, sex, age, fracture-type, relationship, education, work, ethnicity) and maison-llf-features.csv (1008 rows x 84 cols: SIS/OHS/OKS items+scores, tug, chairstand, 45+ daily sensor features). 2026-12-09.

## Repositories covered
Zenodo, figshare, Mendeley Data, data.bris, UCI ML Repository, PhysioNet, UNIMI Dataverse, GitHub, NHATS/NSOC (Johns Hopkins/Westat), OHSU (ORCATECH), CLSA, SHARE-ERIC, HRS, UK Biobank, TalkBank/DementiaBank, official university project pages (Surrey, Missouri, Bogazici, Inria, NTNU, Toronto, Lucerne).

## Negative / unresolved searches
- TigerPlace/SHiB raw data: no public release found (papers-only).
- "APART" and "HILJ" as named datasets: not verifiable; no repository found.
- TIHM 1.5 / TIHM-DRI full archives: exist via dcarte (tihm15.zip, tihmdri.zip) but require UKDRI-CRT access; registration mechanism not fully documented publicly.
- ORCATECH, CLSA, UK Biobank, NHATS restricted tiers: application-gated; no direct download.
