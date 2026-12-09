# Unspoken V2 — Research evidence reconciliation

Date: 2026-12-09 | Status: owner-review draft

## Authority and method
This decision register reconciles the supplied Biomni report and Claude Code file-level audit/reconciliation. It preserves both originals. File-level claims are attributed to their authors; this document does not independently download participant data, run CASAS profiling, verify every DOI or fit models. The previous specification is preserved as v0.1. For numerical disputes prefer an explicit file-derived definition over a repository headline, while documenting remaining discrepancies. A resolving DOI is not validation of an effect size or applicability.

Sources (proposed repository locations): `docs/research/biomni/report_unspoken_next_generation.md`, `docs/research/biomni/reproduce_casas_profile.py`, `docs/research/biomni-reconciliation.md`, `docs/research/data-inventory.md`, `docs/research/label-provenance-audit.md`, `docs/research/research-gap-analysis.md`, `docs/research/proposed-evaluation-protocol.md`, and the supplied observability/relationship inventories.

## Adopted decisions
| ID | Decision | Basis / limitation |
|---|---|---|
| R01 | V1 remains inconclusive beyond task/time; causes not identified | Reconciliation §2; Biomni's model and label observations motivate hypotheses, not a causal ranking |
| R02 | CASAS holdout-file exposure disclosed | Biomni script loops all CE files; reconciliation §4 reports 97 holdout persons in original split. Aggregate label/timestamp exposure, not reported model fitting or re-evaluation. Keep canonical results unchanged; no rerun or tuning |
| R03 | CASAS annotation gap 867/2,538 bounded instances (34.2%) | Reconciliation §3: no code and no normal-folder membership. 2,608 actual instances, not assumed 328×8. Do not call all 49.6% unlabeled. Distinct code numbers 190 vs task/code pairs 194 are different definitions |
| R04 | TIHM has 608 confirmed software alerts, not independent clinical outcomes | 473 vital-sign-named, 135 agitation in 27 people, one has 33; negatives and onset absent. Reconciliation §§3,5; label audit §1 |
| R05 | TIHM sleep availability is limited | 17/56 sleep; 15 tri-modal ≥10 days (Biomni); 6 agitation-positive participants with sleep, 36 labels (Claude). Not necessarily all six in the tri-modal subset |
| R06 | TIHM license conflict unresolved | CC BY field vs noncommercial note; research-only locally until clarification; no assumption that competition/public distribution is permitted |
| R07 | MAISON v4 daily features only | 18 people ×56 days, 72 assessment timestamps, four/person; 8 replacement, 4 hip fracture, 3 femur, 3 pelvis. Raw v1–3 embargoed to Dec 31; check then. Unflagged imputation, zero-coded tests and within-period inconsistencies block uncritical modeling. 13/18 faster TUG first-to-last under Claude definition, not adopted recovery claim until zero semantics resolved |
| R08 | RESILIENT v3 exploratory cognitive association | 73 participants, 48 paired ACE-III, no ambient motion, two assessments at most, follow-up revision risk |
| R09 | European event file 46 home IDs in 3 countries, median 113 days | 62/359 trial-level description not event-file scope; no outcomes |
| R10 | Deduplicate inventory and re-score | 66 rows, six repeated names, 60 distinct by Claude's name-based reconciliation; open count to recompute; not independently deduplicated here |
| R11 | Radar evidence remains hardware-only | Glasgow description unresolved; no public real-home older-adult radar falls found in searched sources; not universal claim of nonexistence |
| R12 | Population surveys for definitions and separate analyses | No individual joins with ambient data; controlled access and AI restrictions honored |
| R13 | CART/ORCATECH/Minder request-only | Valuable future resources, not an available or flawless clinical gold standard; weekly self-report is not verified event onset |
| R14 | Scientific relations reviewed, not executable by default | Adopt Biomni's matrix structure and candidate relations after resolving citation keys, reading full texts, downgrading agitation-vitals claim and checking effect estimates |

## Experiment disposition (not a frozen protocol)
| Experiment | Current disposition |
|---|---|
| E1 incremental information | Now: matched-window availability and evidence discrimination, no clinical claim. Raw MAISON blocked; TIHM sleep-positive n too small for strong outcome comparison. No CASAS-to-MAISON endpoint transfer |
| E2 personal memory | Proceed with longitudinal household behavior reference and strictly past-only coverage; imputed MAISON descriptive trajectories only; no inference of decline |
| E3 context | TIHM exploratory agreement with selected reviewed agitation alerts only if separately justified, 27 positive participants, unlabelled unknown; no true-negative metrics or lead time. Prefer engineering case replay now |
| E4 graph | Proceed with information-equivalent normalized SQL and Relate, same rules, fixtures, as-of cutoff, independent answer key. No old holdout. Measure trace completeness, invalidation correctness, query/maintenance effort, latency; prediction parity expected |
| E5 alert decision utility | Prospective only for clinical utility and alert burden; synthetic workflow tests permissible; retrospective retrieval of released confirmed alerts only a proxy, not precision/false alarms |
| E6 observability boundaries | Proceed with development-only CASAS or separate external data and fixed synthetic adversarial cases. Correct 34.2% historical description; do not assume exact onset or validated absence |

Protocol amendments needed before freeze: remove near-perfect C1 expectation (published thresholds do not reconstruct most labels); C2 above floor can reflect real association or leakage, investigate rather than declare leak; C5 unknown negatives cannot yield conventional AUPRC without assumptions; do not gate all complex models on simple model success; define separate endpoints and metrics for each label and study type. MAISON use 14-day periods and participant grouping; forward analysis blocked if imputation imports future information. Resolve exposure and freeze data manifests, eligibility, splits, thresholds and independent answer keys. No modeling authorized by this register.

## Unresolved actions
- Verify 23-home figshare candidate by source ID, license, file schema, participant/household scope and actual endpoints; do not assign priority from title alone.
- Re-read Glasgow README and record counts with clear age and setting definitions.
- Merge three inventories without overwriting raw Biomni deliverables; resolve citation keys and deduplicate; recompute scores per use (engineering vs independent outcome).
- Ask TIHM maintainers about rejected alerts, event vs review times, household scope, license; ask MAISON maintainers about zero codes, imputation flags, embargo and overlap; request CART/Minder access terms.
- Record exposure in V1 provenance/errata as appropriate through owner-approved change, without rewriting frozen findings.

## Approved claim language for design
The previous study found no conclusive evidence of benefit beyond simple task-and-time baselines. The audits identify substantial observability, provenance, missingness and outcome-label limitations; their relative contribution remains unknown. V2 investigates whether explicit connected context improves evidence accounting, uncertainty handling and revision. Clinical effectiveness and caregiver benefit remain unvalidated.
