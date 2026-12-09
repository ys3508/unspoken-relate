# Unspoken V2 — Product Intelligence Specification

**Version:** 0.2 (post-audit design proposal, not frozen)  
**Date:** 2026-12-09  
**Status:** Proposed after reconciliation of the two December 9 audits; pending owner review, executable Relate tests, and research protocol freeze.  
**Project:** [Unspoken](https://github.com/ys3508/Unspoken) → [Unspoken Relate](https://github.com/ys3508/unspoken-relate)  
**Tagline:** Hear what they don't say.

## 0. Executive decision

Unspoken is a privacy-first ambient care intelligence research system for aging in place. Its purpose is to help an older adult and authorized caregivers understand changes in everyday life without continuous camera surveillance or mandatory wearable devices. It must distinguish what it observed, what it inferred, what it cannot know, and what was independently verified.

**Core product thesis:** a home should know the limits of its observations, remember relevant history, seek the next useful evidence, revise its assessments when evidence changes, and explain every consequential decision.

The central technical contribution proposed here is an **observability-aware, temporally versioned evidence and decision graph**. Relate is the persistent connected-context layer, not a sensor classifier, clinical risk model or substitute for statistical validation. Raw streams remain outside the graph; the graph stores normalized observations, derived features, evidence references, context, assessments and decision dependencies.

This specification is not a claim of novelty over all prior work, a clinically validated monitoring protocol, or a commitment to ship every feature before a competition deadline.

## 1. Research continuity and boundaries

The V1 public research release used CASAS motion, door, item and power events, with human activity/error/prompt annotations kept separate from real-time inputs. Study A's locked holdout included 460 activities from 74 participants; the selected timer baseline detected 24.8% of error-positive activities after onset at 8.0 unmatched alerts per 100 activities. Study B included 266 activities from 49 participants, with 9/54 prompted activities anticipated by the selected method. More complex approaches did not show conclusive benefit beyond simple task-and-time baselines. A separate 28-home study found an advantage for personalized prediction intervals under its interval-score metric; clinical utility was not established. TRACE investigated evidence verification; deterministic E0 remains the V1 default.

Sources: [public README](https://github.com/ys3508/Unspoken), [final results](https://github.com/ys3508/Unspoken/blob/main/docs/final-results.md), [canonical reporting](https://github.com/ys3508/Unspoken/blob/main/CANONICAL_REPORTING.md). Preserve original results and provenance; no threshold tuning or model selection on the old holdout. The original public release excludes raw data and the web snapshot; do not assume these are present in the migrated repository.

**Audit update (2026-12-09).** The Biomni aggregate CASAS re-profile traversed all 328 CE session files, including the original person-level holdout. The supplied reconciliation records this exposure; it reports no model fitting or re-evaluation of the original results. Preserve the original canonical results and append a dated disclosure; do not describe the files as untouched. All new scripted CASAS development must use an explicit development-person allowlist, checked before file parsing. Prefer new external data for new tests. Do not rerun Biomni's unrestricted profiling script. The repository audit reports 867/2,538 bounded instances (34.2%) have neither an error code nor normal-folder membership, not 49.6% with no label. This aggregate is historical audit context, not a feature-selection target. Neither annotation gaps nor an unsuccessful untrained LLM establish why V1 was inconclusive.

V2 asks whether additional legitimate information can improve observability, interpretation, decision quality or auditability. A positive result on another cohort does not identify the cause of V1's limitations. A negative result does not establish equivalence or prove that extra information is useless.

### Non-goals

- Diagnosing dementia, infection, dehydration, falls, medication adherence or other clinical conditions from weak proxies.
- Certifying safety from silence, motion, a device heartbeat or a caregiver acknowledgement.
- Replacing emergency services, professional care, or the resident's judgment.
- Joining unrelated participants into a purported real multimodal person.
- Treating LLM output, repeated speculation, or temporal association as independent evidence.
- Creating an invasive surveillance or family-control system.

## 2. Users and operating modes

| Actor | Primary need | Boundary |
|---|---|---|
| Resident | Independence, control, understandable sharing | Consent and revocation; access to own records and corrections |
| Authorized caregiver | Know what warrants attention and what is already handled | Only authorized summaries and actions; no default access to intimate raw events |
| Researcher | Reproducible replay, source audit, ablation, baseline comparisons | Research datasets and labels isolated from deployment inputs |
| Device administrator | Identify outages, coverage gaps and ingestion errors | Device diagnostics do not imply health status |

Modes: `RESEARCH_REPLAY` (historical data, simulated clock, no external notifications), `SYNTHETIC_LAB` (explicitly fabricated fixtures), `PROSPECTIVE_PILOT` (future, separately authorized and validated), `LIVE_CARE` (future, blocked until safety, consent and operational requirements are met). Every UI and export carries the mode and data origin. Research labels become visible only in an explicit reveal or offline scoring step.

## 3. Architecture and responsibility boundaries

```mermaid
flowchart TD
  S[Source adapters: ambient / sleep / physiology / authorized context] --> R[Raw source store and manifests]
  R --> N[Normalize and validate events]
  N --> F[Features and episode construction]
  F --> G[Relate: temporal evidence and context graph]
  G --> O[Observability and competing hypotheses]
  G --> M[Personal memory and historical retrieval]
  O --> I[Next best evidence planner]
  M --> I
  I --> D[Policy-based care assessment]
  D --> V[Versioned decision and dependency index]
  V --> T[TRACE evidence verifier]
  T --> U[Resident / caregiver / research interfaces]
  U --> C[Authorized feedback and outcomes]
  C --> G
  N --> V
```

- Source adapters preserve original values, units, timestamp uncertainty and identifiers; raw storage is append-only where lawful, subject to retention and deletion policy.
- Feature and episode computation uses explicit, versioned code (Python/R or equivalent). Relate stores feature summaries and reproducible pointers rather than every radar sample.
- Relate is the authoritative application store for connected assessments, evidence paths, scoped watches and decisions; relational or columnar stores may remain authoritative for raw records.
- Deterministic application code enforces identity, time, consent, policy and state transitions. LLMs may translate verified structured outputs into plain language; no LLM directly issues, resolves or suppresses a safety alert.
- Read-only, bounded graph retrieval for external agents is a future interface, not blanket access. Verify exact Relate APIs, transaction semantics, indexing, query support and local deployment behavior against the installed version before implementation. Provide application-level fallbacks if unsupported.

## 4. Capability requirements

Priority denotes dependency and long-term importance, not deadline: P0 = foundation; P1 = dependent core; P2 = expansion. `MUST` is a design acceptance requirement, not a statement that code exists.

| ID | Capability | Priority | Required behavior |
|---|---|---|---|
| C01 | Sense | P0 | Normalize observations without turning sensor activation into a human behavior fact |
| C02 | Know | P0 | Represent observation scope, missingness, uncertainty and coverage separately |
| C03 | Remember | P0 | Build personal, time-bounded baselines and retrieve comparable historical episodes |
| C04 | Investigate | P1 | Maintain competing hypotheses and recommend useful next evidence |
| C05 | Decide | P0 | Apply versioned, context-aware review policies with safety overrides |
| C06 | Revise | P0 | Reassess affected decisions as late, corrected or new evidence arrives |
| C07 | Explain | P0 | Produce evidence receipts and verify every consequential claim |
| C08 | Care | P1 | Track notification, acknowledgement, verification and follow-up separately |
| C09 | What-if | P1 | Replay evidence removal/addition in isolated branches without changing history |
| C10 | Self-audit | P1 | Report monitoring capability and unresolved evidence gaps |
| C11 | Governance | P0 | Enforce consent, authorization, source licensing and data lineage |
| C12 | Scientific knowledge | P2 | Maintain reviewed population-level evidence separate from personal observations |

## 5. Graph ontology (logical schema)

The following names are proposed logical labels, not a guaranteed executable Relate schema. IDs are stable, namespace-qualified and pseudonymous where possible. An observation from one dataset must never link to another dataset's participant without a documented legitimate identity mapping.

| Node | Essential properties |
|---|---|
| Dataset / SourceRecord | dataset_id, release, source_uri or restricted local pointer, record_key, checksum where permitted, license_ref, access_class |
| Resident / Household | scoped_id, dataset_id, consent_ref; no unnecessary identifiers |
| Room / Sensor / Capability | location scope, modality, coverage geometry or unknown, detectable property, validity interval, configuration version |
| Observation | id, modality, value, unit, event_start/end, available_at, source_record_id, quality, identity confidence |
| CoverageWindow | sensor_id, interval, status, basis, known limitations |
| Feature / Episode | method_version, window, value or event type, source references, quality, computed_at |
| RoutineVersion | resident_id, feature, reference interval, sample count, method, uncertainty, effective interval |
| ContextFact | predicate, value, scope, source, valid_from/to, available_at, verification state |
| Hypothesis / AssessmentVersion | proposition, scope, evidence state, uncertainty reason, version, assessed_at, rule/model version |
| DecisionVersion | action class, rationale, policy version, as_of, evidence cutoff, previous version, status |
| Watch | resident/sensor/domain scope, event types, interval, policy version, expiry |
| Notification / CareAction / Outcome | channel/status, actor role, time, confirmation scope, source; outcome may be unknown |
| EvidenceReceipt | claim IDs, used IDs, query version, policy version, cutoff, graph snapshot/reference |
| ConsentGrant / PolicyVersion | actor, purpose, permitted scope, effective dates, revocation, rule configuration |
| ScientificClaim / Study / EvidenceReview | population, outcome, effect estimate, uncertainty, limitations, citation, review status, applicability |

### Relationship contracts

| Edge (direction) | Meaning / guard |
|---|---|
| Household → CONTAINS → Room | valid spatial configuration |
| Sensor → LOCATED_IN → Room | time-scoped installation, not inferred by LLM |
| Sensor → HAS_CAPABILITY → Capability | explicitly configured/tested, not assumed |
| Sensor → HAS_COVERAGE → CoverageWindow | evidence for observed interval or unknown status |
| Sensor → PRODUCED → Observation | source mapping |
| Observation → DERIVED_FROM → SourceRecord | exact source pointer |
| Feature/Episode → DERIVED_FROM → Observation/Feature | versioned transform; no outcome labels in online features |
| Episode → INVOLVES → Resident | independently supported identity mapping; omit if unresolved; household scope is not person identity |
| Episode → COMPARED_WITH → RoutineVersion | baseline available before decision cutoff |
| Episode → SIMILAR_TO → Episode | recorded metric, feature set, overlap, score, retrieval version |
| ContextFact → APPLIES_TO → Resident/Household/Episode | verified scope and validity |
| AssessmentVersion → SUPPORTS/CONTRADICTS → Hypothesis | explicit reasoning rule and evidence basis |
| AssessmentVersion → DEPENDS_ON → Observation/Feature/ContextFact/RoutineVersion/CoverageWindow | complete input dependencies |
| DecisionVersion → DEPENDS_ON → AssessmentVersion/PolicyVersion | includes required safety/consent checks |
| DecisionVersion → WATCHES → Watch | also catches evidence that did not exist at original decision time |
| NewVersion → SUPERSEDES → OldVersion | same logical object, immutable history, no cycles |
| EvidenceReceipt → USED → evidence/assessment/decision nodes | exact input set, not merely retrieval candidates |
| Notification → FOR_DECISION → DecisionVersion | delivery does not establish resolution |
| CareAction/Outcome → ADDRESSES → Episode/DecisionVersion | authorized source and bounded verification scope |
| PolicyVersion → INFORMED_BY → EvidenceReview | human-reviewed applicability, not automatic clinical rule creation |
| EvidenceReview → REVIEWS → ScientificClaim/Study | population-level evidence with limitations |

Avoid `CAUSES` edges for observational co-occurrence. Record explicit temporal relations or candidate explanations instead. Use interval relationships computed on demand if materializing every pair would be excessive. Add `Household → HAS_EPISODE → Episode`, `Observation → OBSERVED_IN → Household`, `Channel → USES_PLATFORM → Platform`, `LabelRecord → GENERATED_BY → LabelProcess`, and `LabelRecord → CONFIRMED_BY → VerificationRecord` where supported. A shared platform relationship denotes documented data infrastructure, not verified live network topology. Keep label-generation dependencies separate from online inputs. See `graph-ontology-v0.1.md` for the proposed expanded contract. Keep source-scoped facts and assessments distinct; never store an unqualified inferred health state on a Resident node.

## 6. Data and time contracts

Every ingest record MUST contain dataset namespace, source key, modality, event time or interval, time precision/timezone information, available-at time or a documented replay assumption, value/unit, quality/missingness and provenance. Duplicate source keys are idempotent; corrections create versions rather than silently overwriting. If a source lacks real arrival timestamps, replay availability is a declared simulation assumption, not measured latency.

Use at least two time axes: event/valid time (when the thing occurred or applied), and knowledge/transaction time (when the system could know it). In an as-of replay, evidence must be both relevant to the event window and available by the decision cutoff. Backfilled information may change the present assessment but never silently alter the historic as-of answer. Timezone uncertainty, clock drift, interval labels and day-level records must be preserved rather than fabricated as precise seconds.

Ingestion outcome: accepted, duplicate, quarantined, rejected or corrected. Reject unsupported identity joins; quarantine impossible units, ambiguous timestamps and conflicting mappings. Missing data is not zero. Track source outage, late arrival, unknown coverage, non-wear, and not-collected separately where documented.

## 7. Observability and uncertainty (C02)

Separate three dimensions; do not collapse them into a single confidence score.

| Dimension | States |
|---|---|
| Observation result | detected; not_detected; no_record; invalid |
| Observation capability | verified_available; partial; unavailable; unknown; not_applicable |
| Proposition status | supported; contradicted; unresolved; independently_verified; superseded |

`not_detected` requires a documented observation window and valid source coverage for the detectable property. A missing record with unknown coverage remains `no_record/unknown`. Absence of a real-world event is a stronger proposition than absence of a sensor detection; use only when a validated observation model or independent confirmation supports that specific scope. A PIR motion sensor does not establish occupancy or identity; a door event does not establish that a particular resident exited; a medication container opening does not establish ingestion.

Each assessment carries proposition, spatial/temporal scope, supporting IDs, contradicting IDs, missing required evidence, alternative explanations, uncertainty reason and as-of cutoff. Numeric probabilities are optional and allowed only with calibration evidence; no invented percentages.

**Acceptance:** identical empty event windows with known offline, unknown, and verified coverage produce distinguishable statuses. No output asserts safety solely from missing records. If coverage information is unavailable in a research dataset, preserve unknown rather than invent device status.

## 8. Temporal memory (C03)

Memory classes: episodic observations; routine versions; source-scoped contextual facts; incident/decision history; verified care feedback. Derived memory remains dependent on its sources. Repeated AI-generated hypotheses do not become independent facts. Corrected or revoked sources invalidate affected memories as appropriate.

Baseline protocol: define comparable time windows (e.g. time-of-day/day-of-week), exclude future observations, require minimum historical support defined on development data, quantify uncertainty and coverage, and return insufficient-history when needed. Robust summaries or statistical prediction intervals precede complex embeddings. Separate gradual drift from one-off departures; never auto-normalize potentially meaningful changes without review of baseline update policy.

Retrieval protocol: same resident by default, comparable episode type, feature availability and time context; rank using documented distance and missingness handling; return similarities, differences, time gap and whether prior outcome was independently verified. Similarity is not causation. Cross-person retrieval only for a specifically authorized research purpose and never as personal memory.

**Acceptance:** future records cannot change a historical baseline; insufficient history yields abstention; retrieval exposes exact feature match/difference and does not promote a previous guess into a fact.

## 9. Competing hypotheses and next best evidence (C04)

For each episode, generate a bounded candidate set from versioned domain rules, with an explicit `other_or_unknown` option. Hypotheses are not diagnoses. Maintain evidence that supports, contradicts or fails to discriminate each candidate. A lack of support is not contradiction. Hypothesis pruning requires an explicit, valid exclusion rule and adequate observation capability.

Evidence planner chooses an eligible query or human verification request using documented expected discriminatory value, reliability, latency, cost, privacy and resident preferences. Start with a deterministic coverage-based ranking; use entropy/information gain only if candidate probabilities and evidence likelihoods have an appropriate empirical basis. Do not present heuristic ranks as calibrated risk. Avoid requesting data already available, prohibited data or measurements the household cannot obtain.

Safety gate: credible urgent safety signals bypass optional evidence gathering and recommend timely human verification per approved protocol. Never delay urgent action to optimize information gain. The planner must be able to return `no useful authorized evidence available`.

**Acceptance:** a new relevant observation changes the candidate/evidence list reproducibly; a prohibited evidence request is never issued; an urgent fixture bypasses further optional queries.

## 10. Care decision engine (C05)

Keep severity, evidence sufficiency, personal deviation, persistence, observability, contextual alternatives, and care preference as separate inputs. Avoid arbitrary additive medical risk scores. All thresholds and trigger rules are versioned research parameters until validated. Clinical thresholds require approved evidence and domain review; do not infer them from demo cases.

| Action class | Meaning |
|---|---|
| RECORD | Document observation; no affirmative safety conclusion |
| REVIEW | Human review suggested due to an unresolved meaningful deviation |
| URGENT_VERIFY | Timely human safety verification suggested under an approved safety rule |
| COVERAGE_LOST | Monitoring capability impaired or unknown; separate technical workflow |
| ABSTAIN | Insufficient or contradictory evidence to support a substantive assessment |

Decision outputs may include concurrent coverage and care actions; coverage failure must not suppress an existing credible safety concern. Context may reduce an ordinary review priority only under a documented rule; a planned appointment does not establish attendance, a delivery plan does not establish eating, and a new movement event does not prove safety. Urgent escalation and contact preferences need a reviewed conflict policy. In replay/lab mode no real messages are sent.

Lifecycle is separate from action class:

`OPEN → ACKNOWLEDGED → VERIFYING → RESOLVED` (scope-specific verified outcome), with `SUPERSEDED`, `REOPENED`, `UNRESOLVED` and `CANCELLED_BY_POLICY` explicitly recorded where applicable. A notification has its own delivery lifecycle (`QUEUED`, `SENT`, `DELIVERED`, `FAILED`, `ACKNOWLEDGED`). Never infer resolution from delivery or acknowledgement. Deduplicate by logical episode and policy; retries have idempotency keys. Avoid suppressing worsening evidence or an unresolved urgent event merely because a prior message was sent.

## 11. Dynamic revision (C06)

When an observation, correction, coverage change, context update, outcome, consent update or policy revision arrives:

1. Validate and persist source event or correction with available-at time.
2. Identify direct/transitive dependencies and relevant scoped watches, including assessments that lacked the new evidence originally.
3. Determine affected time windows and recompute only necessary derived features and assessments using current authorized evidence.
4. Create new assessment/decision versions; link to prior versions and record why the result changed or remained unchanged.
5. Reconcile care workflow state without deleting sent notifications or prior decisions. Escalation/downgrade requires explicit policy; never auto-resolve a credible urgent event solely from a later weak sensor signal.
6. Persist evidence receipt and update affected report references. If recomputation fails, flag stale/unavailable; do not silently present a stale assessment as current.

Use transactional or idempotent writes, bounded traversal and retry/reconciliation. Prevent cyclic dependencies. Maintain historical as-of queries and current queries separately. Revocation/deletion obligations override indefinite retention; preserve only lawful minimal audit metadata and mark inaccessible evidence accordingly.

**Acceptance:** a late event changes current interpretation without changing the historical as-of answer; a newly created context fact triggers a watch even without a prior dependency edge; replay of duplicate input does not duplicate an alert; irrelevant updates leave unrelated decisions unchanged.

## 12. TRACE Graph and evidence receipts (C07)

Extend V1 TRACE concepts, do not replace its frozen experimental results. Each structured claim has claim type (`observation`, `computed`, `inference`, `recommendation`, `verified_outcome`, `unknown`), subject, predicate/value, scope, cutoff, evidence IDs, transform/rule version and limits. The verifier checks source identity, timestamp, units, scope, permitted claim type, valid derivation and authorization. A valid path proves recorded provenance, not medical truth or causation.

For the current research stage, external LLMs receive synthetic fixtures or approved aggregate outputs only; participant-level records and real graph stores stay local. The LLM receives only authorized, validated structured claims and bounded context; any added unsupported claim is rejected or replaced with a deterministic template. Output receipts record exact evidence used and distinguish supporting from conflicting evidence. Reverse traversal finds reports affected by corrected or revoked facts. Preserve unknowns and negative findings. E0-style deterministic rendering is the default until alternative generation is independently tested.

Example logical receipt (synthetic):

```json
{"mode":"SYNTHETIC_LAB","claim_id":"c1","type":"computed","text":"No kitchen motion events were received in the selected window.","source_ids":["fixture:window:1"],"as_of":"2026-12-09T10:00:00Z","coverage":"unknown","limitations":["Does not establish absence or missed meal"],"rule_version":"demo-v1"}
```

## 13. Research lab and user experience (C08–C10)

Resident/caregiver default view: plain-language daily summary, relevant changes, explicit unknowns, outstanding follow-ups and authorized sharing controls. Avoid overwhelming users with raw graphs or intimate timelines. Researcher view: source explorer, evidence paths, replay clock, historical comparison, observability matrix, modality toggle, decision history and benchmark results. Keep research tools separate from caregiver controls.

What-if branches must be isolated from the authoritative store and clearly marked simulated. Removing a modality changes available evidence, not the real past; adding fabricated evidence does not establish clinical truth. Keep outcome labels hidden until reveal. Select real replay examples by a preregistered/fixed rule, not by impressive model performance. Report unchanged and failed cases too.

Self-audit answers: which sensors are usable, which properties are observable, when coverage was last verified, where gaps exist, and what claims cannot be supported. Rank prospective hardware by expected unresolved-question coverage, feasibility, privacy, cost and evidence quality; no invented coverage percentages. Caregiver feedback distinguishes acknowledgement, direct observation, resident report, clinical confirmation and unresolved status.

## 14. Data feasibility and research tracks (post-audit)

| Source | Allowed current use | Prohibited or blocked claim/use |
|---|---|---|
| CASAS scripted | Prior results and development-only fixtures, after allowlist check | Reopening the spent holdout, new tuning from its aggregate exposure, clinical inference |
| CASAS free-living | Household-level routines and baseline engineering | No health outcomes; verify overlap with prior 28-home analysis |
| TIHM (56 participants) | Household ambient replay, sleep/vitals availability, label lineage, outage handling | 608 confirmed software alerts, not independent clinical outcomes; 473 vital-sign-related labels; 135 agitation labels in 27 people, selection-biased; negatives unknown. Research-only pending contradictory licence clarification |
| TIHM sleep | Mat output and activity alignment, evidence availability | 17/56 with sleep; 15 with at least 10 days tri-modal coverage per Biomni; only 6 agitation-positive participants have sleep (36 labels), and tri-modal positive subset at most 6; no efficacy claim |
| MAISON-LLF v4 | Daily-feature descriptive recovery, 18 people, 56 days each, 4 assessment dates/person (72 repeated measures) | Not raw event replay; unflagged imputation; zero-coded tests unresolved; no daily label inflation, no linkage to GEOFRAIL. v1–3 embargoed to 2026-12-31; verify access after date |
| RESILIENT v3 | Sleep/watch associations with independent assessments, 48 paired ACE-III scores; version-pinned exploratory only | No ambient stream, no acute outcome labels, follow-up scores under re-check; optional wearables not required product modality |
| European smart-home event file | Independent household behavior reference; 46 home IDs, three countries, median 113 days | No clinical outcome; do not use trial-wide 62/359 figures for event file |
| CART / ORCATECH / Minder | Request access for future studies | No access yet; self-report and measurement cadence limits; agreement and ethics required |
| Radar | Separate hardware and signal-processing research | No validated real-home fall or decline performance established by inspected inventory |
| Calendar, device-health, care feedback | Clearly synthetic fixtures now; prospective consented data later | No invented historical real-user context or outcomes |
| Scientific evidence | Candidate cohort-level associations after full-text review | No automatic personal diagnoses or clinical policy creation |

Sources: supplied `data-inventory.md` §§A–D, `label-provenance-audit.md`, `research-gap-analysis.md`, `biomni-reconciliation.md` §§2–6; Biomni report §4.1 for tri-modal coverage. See `research-evidence-reconciliation.md` for corrections. These are audit-reported file checks, not a fresh raw-data replication by the author of this spec.

Real datasets remain separate. Keep raw records local and git-ignored. Do not redistribute real participant stores or send participant rows to hosted AI. Open licensing does not settle consent or commercial scope. TIHM individual-level public demos require separate governance review; default public demo uses permitted aggregates or synthetic replay. Do not link MAISON and GEOFRAIL. No new clinical inference or model training is authorized by this design.

## 15. Why graph: testable architectural claim

SQL can implement every essential function with sufficient schema and application logic; an LLM can be paired with either store. The claim is not that graphs are logically necessary. The hypothesis is that explicit graph relationships provide a clearer and more maintainable representation for multi-hop provenance, scoped dependencies, temporal context, impact analysis and bounded evidence retrieval.

Representative logical query: `DecisionVersion → DEPENDS_ON → AssessmentVersion → DEPENDS_ON → Feature → DERIVED_FROM → Observation → DERIVED_FROM → SourceRecord`. Reverse traversal identifies downstream assessments affected by a corrected record. Scoped watches address newly arriving facts absent from prior paths. Validate executable Cypher against the pinned Relate release; do not claim query syntax or performance before testing.

Compare matched graph and relational implementations on same inputs, rules, time cutoff, indexes where appropriate, output contract and test cases. An LLM-only or flat retrieval arm measures a different reasoning approach; it does not isolate storage representation. Measure correctness, evidence completeness, stale dependency handling, latency, maintenance/change effort and reproducibility. Report SQL parity or superiority honestly. Prediction gains from added information must not be attributed to graph storage.

## 16. Evaluation plan and acceptance tests

Three independent tracks: (A) engineering correctness using synthetic deterministic fixtures, (B) retrospective feasibility on real development/external data with legitimate labels, (C) future prospective clinical/caregiver utility after governance and validation. Never pool these as one efficacy score.

| Test | Expected invariant |
|---|---|
| T01 silent sensor | missing/unknown differs from valid no detection |
| T02 identity collision | cross-dataset or unresolved resident joins blocked |
| T03 temporal leakage | future observations and outcome labels excluded from as-of inputs |
| T04 stale baseline | prior baseline version reproducible; no future history used |
| T05 competing evidence | contradictions remain visible; unsupported cause not asserted |
| T06 urgent safety | optional evidence planning cannot delay urgent verification |
| T07 new-domain fact | scoped watch triggers reassessment without preexisting evidence edge |
| T08 late/corrected data | new version created; historic decision unchanged |
| T09 duplicate/retry | no duplicate notification or decision side effects |
| T10 care lifecycle | delivered/acknowledged is not resolved |
| T11 provenance | every consequential claim has valid scoped evidence or explicit unknown |
| T12 unsupported LLM claim | rejected; deterministic fallback |
| T13 what-if isolation | authoritative state unchanged |
| T14 consent revocation | subsequent access/export blocked; retention policy applied |
| T15 irrelevant update | unrelated assessments remain unchanged |
| T16 interrupted write | recovery avoids half-published decisions; stale status visible |
| T17 household attribution | TIHM room activity cannot become a named resident action without identity evidence |
| T18 label lineage | same-channel threshold target and model-selected positives flagged; unlabelled not negative |
| T19 aggregate outage | multi-home coincident missingness supports suspected shared interruption, not confirmed device failure |
| T20 daily imputation | no manufactured raw events, no 1,008 independent assessments; future-derived features blocked in online replay |
| T21 governance | real participant graph export and hosted LLM payload blocked under current research policy |
| T22 verification timing | reviewed alert time never substituted for clinical onset or known-at time |
| T23 holdout guard | scripted CASAS files outside explicit development-person allowlist never parsed |

Proposed engineering gate: all safety/identity/temporal/consent invariants pass on the published fixture suite; report counts and failure cases, not clinical accuracy. Independent answer keys and adversarial fixtures should be authored/reviewed separately from implementation where possible.

Retrospective study: predefine endpoints after label audit, participant-aware and time-aware splits, missingness strategy, comparable available information, simple task/time or personal baseline, uncertainty intervals and alert burden. Compare basic vs enriched data within same cohort; matched SQL vs graph for representation; do not equate alert-label replication with care utility. Clinical sensitivity, specificity, precision, false alerts/person-day, and event-onset lead time are blocked for TIHM: no verified negatives, complete independent event reference, or onset times. Label retrieval/positive coverage and candidate review counts may be descriptive workflow proxies only, not clinical performance. Use provenance correctness, update latency, abstention correctness against fixtures, and baseline interval scores where appropriate. MAISON outcomes use assessment periods and participant clustering, not daily copied labels. No real-data outcome comparison is confirmatory until a unified protocol is frozen. Thresholds and sample size requirements must be preregistered for confirmatory claims. Prospective work requires appropriate ethics/privacy review, consent, safety protocol and independent outcomes.

## 17. Demonstration scenarios and implementation milestones

**Canonical synthetic fixture A:** morning kitchen inactivity. At t0, absence of motion records with unknown coverage → unresolved. At t1, a verified coverage record supports bounded non-detection. At t2, a planned meal delivery offers a candidate explanation but does not prove eating. At t3, authorized caregiver confirms delivery only. At t4, resident confirms meal consumption within a stated window. Show exact evidence paths and separate outcome scope. A graph query should expose why additional context changed review reasoning, not manufacture certainty.

**Fixture B:** prolonged bathroom occupancy candidate, new concerning posture signal, then movement. Urgent verification remains open until approved resolution criteria; movement alone cannot prove safety. No real alert sent.

**Fixture C:** sleep/physiology data arrive late; prior report is marked superseded, current assessment recomputed; historical cutoff replay unchanged. Include an irrelevant event and duplicate for negative controls.

**Fixture D:** two independent households with comparable activity signal but different personal baselines, coverage and context. Show same-input vs richer-input comparison and matched SQL/graph outputs. No participant merging.

### Real-data demonstration candidates

- Silent Home: TIHM June 15–16 interruption. Use local aggregate activity completeness and a documented shared dataset infrastructure node. Detect coincident gaps without reading the paper as prior evidence; show paper's later outage account in a separate reveal and preserve its date discrepancy. Cross-home operational reasoning requires authorized service-level metadata, not household-to-household access.
- Same Signal, Different Context: predefine an outcome-blind matching rule on eligible TIHM household activity windows, comparing available vs unavailable sleep context; use same household where feasible and report if no qualifying pair. Do not infer resident identity, normal sleep or safety from the mat. Include no-change cases. Synthetic fallback must be labeled.
- Alert That Changed Its Mind: real source-window replay locally, with explicitly synthetic late-arrival and human feedback branches isolated from the real graph. No invented historical arrival times, confirmed care outcomes or clinical benefit. Public fallback uses permitted aggregates or all-synthetic fixtures.

Dependency order (not a competition scope cut):

1. Foundation: source manifest, event schema, consent/access policy, clock, deterministic fixtures, Relate capability spike.
2. Core: graph persistence, observation/coverage contract, baseline versioning, evidence receipts, as-of queries, state machine and dependency/watch revision.
3. Investigation: candidate hypotheses, next evidence planner, retrieval, isolated what-if, researcher replay and matched baselines.
4. Real-data adapters: implement only after audits; use CASAS development, TIHM and MAISON-LLF separately if approved; document actual data support.
5. Care experience: resident/caregiver views, feedback and coordination, privacy self-audit, notification sandbox.
6. Prospective validation and reviewed scientific graph; deployment readiness and hardware studies.

Suggested repository layout (adapt after migration): `docs/spec/`, `schemas/`, `src/ingest/`, `src/graph/`, `src/observability/`, `src/memory/`, `src/reasoning/`, `src/decisions/`, `src/trace/`, `src/governance/`, `fixtures/synthetic/`, `tests/`, `evaluation/`, `web/`. Do not overwrite original research artifacts.

## 18. Inspiration and reuse register

The following are design references from the competition survey, not claims that Unspoken already implements them or that their systems are clinically validated. Repository descriptions and top-level license metadata were reviewed for several projects; full code execution and file-level reuse review remain outstanding.

| Reference | Borrowed design principle | Unspoken adaptation |
|---|---|---|
| [FixPath](https://github.com/ahmadkashif-1/fixpath-relate-hackathon) | discriminating next check, isolated what-if | authorized evidence planning with urgent bypass; no code copying without permission |
| [Recall Drill](https://github.com/akind27/recall-drill) | unresolved vs no link, missing-record ranking | observability gaps and prospective sensor planning |
| [Streaming Alert Case](https://github.com/orhaugh/streaming-alert-case) | same trigger/different context, out-of-order events, checker | event/knowledge time, contextual care review |
| [Supersede](https://github.com/sergiunicoara/supersede) / [Precedent](https://github.com/SanjeeV-15/precedent) | time validity, authority and supersession | source-scoped current and historical care context |
| [LMNL Memory](https://github.com/cyne-labs/lmnl-memory) | repeated guesses do not become facts | evidence state contract, independently implemented; AGPL considerations |
| [MedContext](https://github.com/lakshya-dharwal/medcontext) | scoped watches and invalidation | reassess when new evidence appears outside old dependency paths |
| [Hive](https://github.com/VesperQuartz/hive4j) | exact used-node receipt and reverse impact | TRACE evidence receipts for reports and decisions |
| [PainFree CareGraph](https://github.com/Lainholic/painfree-caregraph) | longitudinal memory and temporal queries | personal episodes and explicit similarity differences |
| [PII Trail](https://github.com/nightmoose/piitrail) | privacy lineage | authorized source-to-export data paths |
| [Load-Bearing](https://github.com/Rebell-Leader/load-bearing) | indirect scientific evidence dependency | separate reviewed scientific graph and policy provenance |
| [AIOA Work Order Trace](https://devpost.com/software/aioa-work-order-trace) | action dispatch vs verified completion | separate care notification and outcome lifecycle |
| [KidneyLoop](https://devpost.com/software/kidneyloop) | explanation of rejected alternatives | decision autopsy and missed-review analysis |

Reuse policy: independently implement core logic; if copying permitted code, record upstream URL, exact commit, file paths, license, notices, changes and competition disclosure. Public repository visibility alone is not a reuse license. Prior survey identified MIT for Recall Drill, Supersede, PII Trail, Hive, MedContext and PainFree CareGraph; Apache-2.0 for Streaming Alert Case; AGPL-3.0 for LMNL; no explicit license found for FixPath. Recheck before any reuse. No third-party code copied in this specification.

## 19. Open decisions and freeze gates

- Two audits and reconciliation are available. Remaining gates: unresolved TIHM licence and labels, actual adapter validation, source-level timestamps, MAISON zero/imputation semantics and embargo, independent evaluation protocol, Glasgow and 23-home candidate. Do not block fixture implementation on unresolved clinical data access.
- Graph storage mode, supported Cypher subset, runtime version, persistence and transaction behavior await capability spike.
- Clinical escalation criteria, resident/caregiver permissions, data retention and prospective deployment require domain and governance review.
- Baseline windows, similarity features, evidence ranking, endpoint choices and thresholds are not frozen; select on development data and preregister before confirmation.
- Research replay and synthetic demonstration are not proof of clinical efficacy. Do not present an alert as diagnosis or claim safety certification.
- No GitHub modifications were made by this document creation. Freeze only after review, with changelog and signed-off acceptance tests.

## 20. Definition of success

Unspoken V2 should demonstrate that it can answer, with traceable evidence and appropriate uncertainty: **What did the home observe? What could it not observe? What changed relative to this person's history? What else might explain it? What would help us know more? Why was a review suggested or not suggested? What changed after new evidence? Has anyone actually verified the situation?**

Success at the engineering stage means correct, reproducible answers and safe abstention on bounded fixtures and appropriate real-data replays. Clinical effectiveness, caregiver benefit and independent living outcomes remain separate empirical questions.
