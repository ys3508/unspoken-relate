# Unspoken — Graph ontology and data contracts v0.1
Date: 2026-12-09 | Proposed logical contract, not executable DDL

Companion to `unspoken-intelligence-spec-v0.2.md` and `research-evidence-reconciliation.md`. No Relate API, transaction or Cypher compatibility has been tested here. Pin the runtime and run a capability spike before schema migration. Core logic is independently designed, not copied from competition repositories.

## 1. Namespaces and identity
Every ID is stable and scoped to dataset + release + entity type + source key. A dataset participant ID is a study identifier, not proof that household sensor events came from that person. `Household`, `Resident`, `StudyParticipant`, and `OccupancyAssertion` are distinct. TIHM ambient observations attach to household; sleep/vitals attach to the recorded participant or device subject as documented, with identity limitations. MAISON daily features attach to participant and day; no synthetic second-level events. Never join datasets by demographics or dates; forbid MAISON/GEOFRAIL linkage. Synthetic namespaces cannot write into real evidence stores. No sensitive identifiers in public fixtures or reports.

## 2. Node registry
All facts have source reference, release, scope, valid time/precision, known-at or declared replay availability, quality, and access policy where applicable. All derived objects include method/policy version and input references.

| Node | Required specific fields |
|---|---|
| DatasetRelease | dataset_id, release, source URI, manifest checksum, licence status, access class, study setting |
| SourceRecord | stable local pointer/row key, release, original units, source checksum or permitted hash |
| StudyParticipant / Resident | scoped ID, linkage basis, identity scope, permission reference |
| Household / Room | scoped ID, location type, composition status, placement validity |
| OccupancyAssertion | subject scope, state, start/end, source, verification status |
| Platform / Channel / Sensor | source-defined ID, modality, placement, shared infrastructure basis, configuration validity |
| Capability | detectable property, spatial scope, limitations, validation basis |
| CoverageWindow | interval, status, evidence basis, reason, observed vs assumed |
| Observation | quantity/event type, value, unit, subject scope, event interval, precision, source availability, validity |
| Feature | aggregation window, transform, coverage, imputation status (including unknown), temporal eligibility |
| Episode | scope, type, interval, construction version, uncertainty |
| RoutineVersion | feature, reference windows, method, support, uncertainty, cutoff |
| ContextFact | predicate, value, scope, source, valid interval, verification and authority scope |
| LabelRecord | original type/time, time semantic, selection mechanism, independence, outcome eligibility |
| LabelProcess / VerificationRecord | rule/model provenance, selection scope, reviewer role, review vs onset time, confirmation scope |
| Hypothesis | proposition, alternatives, scope, status; no inferred diagnosis as resident fact |
| AssessmentVersion | rule, cutoff, uncertainty reason, evidence states, revision chain |
| DecisionVersion / Watch | action class, policy, logical episode, cutoff, scope and trigger categories, version |
| EvidenceReceipt / Claim | exact used IDs, claim type, cutoff, proof scope, limitations, verifier result |
| Notification / CareAction / Outcome | action lifecycle, actor role, verification scope, time, idempotency key |
| ConsentGrant / PolicyVersion | permitted purposes and actors, effective time, revocation, policy version |
| Study / ScientificClaim / EvidenceReview | source DOI, population, measure, association direction, effect/CI if verified, confounders, applicability, review state |

## 3. Directed edge contract
| Edge | Domain → range | Guard |
|---|---|---|
| IN_RELEASE | SourceRecord → DatasetRelease | one source release per record |
| CONTAINS / LOCATED_IN | Household → Room / Sensor → Room | documented time-scoped placement |
| OBSERVED_IN | Observation → Household | household scope, not identity |
| RECORDED_FOR | Observation → StudyParticipant | source-defined attribution only; not independent identity verification |
| INVOLVES | Episode → Resident | only supported identity; otherwise use household scope |
| HAS_EPISODE | Household → Episode | source household and time agreement |
| USES_PLATFORM | Channel → Platform | verified shared infrastructure or explicitly modeled common source; not speculative topology |
| HAS_CAPABILITY / HAS_COVERAGE | Sensor or Channel → Capability / CoverageWindow | no assertion of valid coverage without basis |
| PRODUCED | Channel → Observation | documented mapping |
| DERIVED_FROM | Feature/Episode/Observation → upstream records | acyclic, no online ancestry through labels or future inputs |
| GENERATED_BY | LabelRecord → LabelProcess | source-documented mechanism, unknown permitted |
| INPUT_CHANNEL | LabelProcess → Channel | provenance from paper/code, not guessed |
| CONFIRMED_BY | LabelRecord → VerificationRecord | only reported review, no invented individual reviewer or clinical ground truth |
| COMPARED_WITH | Episode → RoutineVersion | strictly earlier windows, same compatible scope |
| SIMILAR_TO | Episode → Episode | metric version, overlap, score, differences, authorized same subject by default |
| APPLIES_TO | ContextFact → Household/Resident/Episode | validity, source, identity and consent checks |
| SUPPORTS / CONTRADICTS | AssessmentVersion → Hypothesis | specific rule and exact contributing evidence |
| DEPENDS_ON | Assessment/Decision/Feature → input facts | immutable provenance, no cycles |
| WATCHES | DecisionVersion → Watch | also triggers on previously absent relevant evidence |
| SUPERSEDES | Version → prior Version | same logical object, ordered revision, no cycles |
| USED | EvidenceReceipt → exact used node | not entire retrieved subgraph |
| FOR_DECISION / ADDRESSES | Notification → DecisionVersion / Outcome or CareAction → Episode | delivery is not resolution |
| REVIEWS / INFORMED_BY | EvidenceReview → ScientificClaim / PolicyVersion → EvidenceReview | human reviewed; no automatic clinical rule |

No general `CAUSES` relation from observational time ordering. Preserve contradictory evidence. Cross-home outage inference uses research aggregates and authorized platform-level scope; do not expose one household's records to another. No store-wide identity queries for ordinary caregivers.

## 4. Temporal and epistemic rules
Event time is source time/interval; known-at is actual ingestion time if measured, else explicit replay assumption; valid time describes applicability; recorded-at is audit processing time. Keep all four distinct when available. TIHM timestamps lack timezone and alert timestamps are workflow times, not event onset. MAISON dates have day precision and assessment labels attach to periods; do not leak future assessment values or imputed future data into online replay. RESILIENT mixed dates must be parsed with field-specific rules; version pin and record quality status.

Observation result (detected/not_detected/no_record/invalid), coverage (verified_available/partial/unavailable/unknown), proposition status (supported/contradicted/unresolved/verified/superseded) are orthogonal. Missing rows never imply negative label or safe resident. Outage patterns may support a shared interruption hypothesis; source paper is later corroboration only. Source-reported sleep stages are vendor outputs, not independent PSG truth. Device opening is not ingestion. Coverage cannot prove absence of a property that the device cannot sense.

## 5. Example normalized record (synthetic only)
```json
{"id":"synthetic:v1:observation:001","origin":"SYNTHETIC_LAB","scope":{"kind":"household","id":"synthetic:v1:home:001"},"channel":"synthetic:v1:channel:kitchen-motion","event_start":"2026-01-01T09:00:00Z","event_end":"2026-01-01T10:00:00Z","precision":"hour_window","available_at":"2026-01-01T10:00:00Z","availability_basis":"fixture","result":"no_record","coverage":"unknown","source_record":"synthetic:v1:source:001","value":null,"unit":null}
```
The only immediate claim is no records received in the specified source window; not that the kitchen was empty.

## 6. Core query and transaction contracts
- `as_of(scope, cutoff)`: only authorized, applicable, temporally eligible facts; exclude hidden outcome labels and future sources.
- `explain(decision_version)`: exact receipt and source lineage; expose missing and contradicting evidence; valid path is not clinical truth.
- `affected_by(new_record)`: reverse existing dependencies plus scope/time/domain watches; unrelated updates unchanged.
- `historical_matches(episode, cutoff)`: past-only, compatible features and coverage, differences and missingness returned.
- `missing_evidence(hypotheses)`: eligible low-burden checks ranked by declared discrimination heuristic; urgent safety bypass and permission constraints.
- `label_audit(target, inputs)`: flag direct/indirect label ancestry, selection and unverified negatives; never treats confirmation as independent automatically.
- `branch_what_if()`: isolated store or overlay; authoritative graph hash/state unchanged.
- Write source and decision versions atomically where supported; otherwise use durable idempotent journal and recovery, stale status on failure. Revocation and legal deletion override permanent raw-data retention.

## 7. Implementation and acceptance gates
Build synthetic fixtures first. Add T01–T23 from intelligence spec. Verify persistence across restart, namespace uniqueness, bounded traversal, temporal range queries, transactions/recovery, exact source pointers, blocked public exports, independent answer keys. Use normalized SQL implementation with equivalent evidence and logic for the graph comparison. If Relate lacks a needed primitive, implement explicitly in application code and document it rather than inventing API support. Raw files outside graph; derived tables and graph contain only minimal permissible information. No model training or deployment by this schema alone.
