# Unspoken V2 — implementation plan for the technical foundation

Date: 2026-12-09. Status: **proposal for the owner's review. No module below exists yet.** The only V2 code in the repository is the capability spike under `spikes/relate/`.

Inputs: Spec v0.2 and Ontology v0.1 (`docs/main/`), `relate-capability-spike.md`, `spec-technical-review.md` (items TR-nn), `protocol-conflicts.md` (items PC-nn), `repository-assessment.md`.

Out of scope at this stage, by instruction: user interface, model training, real-data ingestion, language-model calls, code from other competition entries. Nothing in the Spec's capability list (C01–C12) is dropped; §6 places each one.

## 1. Design rules that follow from the spike

1. **One owner of the store.** One process, one thread, one connection writes the graph (spike T04, A03). Everything else asks that owner.
2. **Reasoning code never issues queries.** It receives typed records from a read interface that logs every identifier returned. The log is the evidence receipt (TR-12). The same reasoning code therefore runs unchanged over Relate and over SQLite, which is what makes the graph-versus-relational comparison fair (Spec §15).
3. **One write layer.** A single module creates nodes and edges. It validates vocabulary, enumerations, time basis, identity scope and acyclicity, because the store does not (TR-05, TR-06).
4. **History is modelled, not provided.** Versions are immutable nodes; as-of is a predicate every read applies (TR-02).
5. **Intervals live on nodes** (TR-03).
6. **Every record says where it came from and how it is known.** `origin` (mode), `availability_basis` and coverage `basis` are required fields, so synthetic, replayed and measured facts cannot be confused (TR-15, TR-17).
7. **Fail closed.** A missing allowlist, an unknown label, an unsupported identity join, a mixed time type or an unauthorised read is refused, not defaulted.

## 2. Code layout

All new. No pinned file is edited (TR-22 to TR-26).

```
pyproject.toml                      package "unspoken", Python >= 3.11; dependency relate-db==1.6.0
requirements-v2.txt                 same pin, for pip users
src/unspoken/
  contracts/      ids.py  timebase.py  records.py  enums.py  validate.py  jsonio.py
  governance/     modes.py  policy.py  access.py  holdout.py  export.py  consent.py
  journal/        journal.py  outcomes.py
  store/          base.py  schema.py  writer.py  relate_store.py  sql_store.py  view.py  contenthash.py  branch.py
  observability/  coverage.py  status.py
  memory/         windows.py  routine.py  retrieval.py
  trace/          claims.py  receipt.py  verifier.py  render.py  lineage.py
  decisions/      policy_rules.py  engine.py  lifecycle.py  notify.py
  revision/       changes.py  watches.py  engine.py
  reasoning/      hypotheses.py  planner.py
  audit/          labels.py  selfaudit.py
  replay/         clock.py  runner.py
schemas/                            JSON Schema files for every contract in §3
fixtures/synthetic/<name>/          input.jsonl, clock.json, README.md
fixtures/answers/<name>.json        answer keys, authored separately (TR-21)
tests/v2/                           unittest; not reached by public_verify (TR-22)
var/                                stores and journals; var/.gitignore ignores everything in it (TR-24)
spikes/relate/                      capability spike (exists)
```

Standard library plus `relate-db` only. SQLite comes with Python. Tests use `unittest`, as the rest of the repository does.

## 3. Data contracts

Each contract is a versioned JSON object (`unspoken.<name>/1`) with a JSON Schema in `schemas/` and a validator in `contracts/validate.py`. Unknown keys are rejected. JSON is parsed strictly (duplicate keys and non-finite numbers rejected), as in V1.

### 3.1 Identifiers (`contracts/ids.py`)

| Field | Rule |
|---|---|
| `logical_id` | `<namespace>:<release>:<type>:<source-key>`; lower-case type from the registry; namespace `synthetic` or a dataset id |
| `version` | Integer from 1 |
| Node key | (`logical_id`, `version`); stored `id` is `<logical_id>@<version>` |
| Rule | A `synthetic` identifier may not appear in a store whose mode is not `SYNTHETIC_LAB`, and the reverse (T02) |
| Rule | No function accepts two identifiers from different namespaces as the same subject. There is no join helper across namespaces |

### 3.2 Time (`contracts/timebase.py`)

| Field | Values |
|---|---|
| `time_basis` | `utc`, `local_wall_clock`, `relative_seconds`, `day`; declared once per dataset release |
| Stored properties | `*_utc` (zoned, always offset 0), `*_local` (local datetime), `*_rel_s` (float), `*_day` (date). Exactly one family per node, fixed by type constraints |
| `tz_original` | Text of the source offset or zone, when the source had one |
| `precision` | `instant`, `second`, `minute`, `hour_window`, `day`, `period` |
| Rule | Zoned input is converted to UTC before writing. A value of the wrong family is rejected by the write layer, not left for the store to compare (spike M03, M03b) |

Four times are kept where the source supports them: event time (`event_start`, `event_end`), valid time (`valid_from`, `valid_to`), known-at (`available_at` with `availability_basis`: `measured`, `replay_assumption`, `fixture`), and `recorded_at` (always UTC, set by the journal).

### 3.3 Ingest record (`unspoken.ingest/1`)

| Field | Type | Note |
|---|---|---|
| `origin` | enum | `SYNTHETIC_LAB`, `RESEARCH_REPLAY`; the two future modes are defined and refused |
| `dataset_id`, `release` | string | Must match a registered `DatasetRelease` |
| `entity_type` | enum | `observation`, `coverage`, `context_fact`, `label`, `care_action`, `outcome`, `consent`, `correction` |
| `source_key` | string | Unique within release and type |
| `source_pointer` | object | `file_sha256`, `row_start`, `row_end`; or `fixture` |
| `payload_hash` | string | SHA-256 of the canonical payload; decides duplicate against correction (TR-11) |
| `channel_key` | string | For observations and coverage |
| `subject_scope` | object | `kind` (`household`, `participant`, `platform`, `release`), `key` |
| `event_start`, `event_end`, `precision` | per time basis | |
| `available_at`, `availability_basis` | | Required |
| `result` | enum | `detected`, `not_detected`, `no_record`, `invalid` |
| `value_num`, `value_text`, `unit` | number, string, string | At most one value field |
| `quality` | enum | `ok`, `suspect`, `imputed`, `imputation_unknown` |

Ingest outcome (`journal/outcomes.py`): `accepted`, `duplicate`, `corrected`, `quarantined`, `rejected`, each with a reason code. Quarantine reasons include `ambiguous_time`, `impossible_unit`, `conflicting_mapping`; rejection reasons include `cross_namespace_identity`, `unregistered_release`, `mode_mismatch`, `not_on_allowlist`.

### 3.4 Coverage window (`unspoken.coverage/1`)

`channel_id`, interval, `status` (`verified_available`, `partial`, `unavailable`, `unknown`, `not_applicable`), `basis` (`device_report`, `operator_record`, `inferred_from_gap`, `fixture_declared`, `none`), `reason`. Validator rule: `verified_available` requires `device_report`, `operator_record` or, in `SYNTHETIC_LAB` only, `fixture_declared`.

### 3.5 Assessment (`unspoken.assessment/1`)

`proposition` (typed: predicate, subject scope, interval), `status` (`supported`, `contradicted`, `unresolved`, `independently_verified`, `superseded`), `observation_result`, `capability`, `supporting_ids`, `contradicting_ids`, `missing_evidence` (list of typed requirements), `alternatives` (hypothesis ids), `uncertainty_reason` (enum), `cutoff`, `rule_version`. No numeric probability field exists in version 1.

### 3.6 Routine version (`unspoken.routine/1`)

`subject_scope`, `feature`, `window_definition`, `method` (`empirical_interval_10_90`), `support_n`, `lower`, `upper`, `reference_from`, `reference_to`, `cutoff`, `status` (`ok`, `insufficient_history`), `construction` (`sensor_derived`, `annotation_derived`), `parameters_source` (`inherited_v1_longitudinal`, `synthetic`, or a named development set).

### 3.7 Hypothesis set and evidence request (`unspoken.hypotheses/1`, `unspoken.evidence_request/1`)

Hypothesis: `candidate` (from a versioned rule table), `scope`, `state` (`open`, `supported`, `contradicted`, `excluded`), `exclusion_rule` (required when excluded), evidence id lists per relation (`supports`, `contradicts`, `does_not_discriminate`). Every set contains `other_or_unknown`, which cannot be excluded.

Evidence request: `kind` (`query`, `human_verification`), `target`, `eligible`, `ineligible_reason` (`already_available`, `prohibited`, `not_obtainable`), `distinguishes` (hypothesis ids), `burden` (ordinal), `rank`, `rank_basis` (text of the rule). The planner may return an empty list with `no_useful_authorized_evidence`.

### 3.8 Claim and receipt (`unspoken.claim/2`, `unspoken.receipt/2`)

Claim: `claim_type` (`observation`, `computed`, `inference`, `recommendation`, `verified_outcome`, `unknown`), `subject`, `predicate`, `value`, `scope`, `cutoff`, `evidence_ids`, `rule_version`, `limits` (list of limitation codes). No text field (TR-14). `inference` and `recommendation` are valid only with a `rule_version` that exists in the rule registry.

Receipt: `receipt_id`, `claim_ids`, `used_ids` (exact, from the read log), `supporting_ids`, `conflicting_ids`, `cutoff`, `query_version`, `policy_version`, `store_content_hash`, `mode`, `verifier` (per-claim decision and reason code).

### 3.9 Decision, lifecycle and notification (`unspoken.decision/1`)

Decision version: `logical_episode`, `action_classes` (set from `RECORD`, `REVIEW`, `URGENT_VERIFY`, `COVERAGE_LOST`, `ABSTAIN`), `rationale_claim_ids`, `policy_version`, `cutoff`, `previous_version`, `dedupe_key` (episode, policy, action set), `stale` (boolean with reason).

Lifecycle (one per logical episode and care action class). **This table encodes care policy and needs the owner's review.**

| From | Event | To | Guard |
|---|---|---|---|
| `OPEN` | acknowledgement by an authorised actor | `ACKNOWLEDGED` | |
| `OPEN`, `ACKNOWLEDGED` | verification started | `VERIFYING` | |
| `VERIFYING` | outcome with verification scope covering the decision scope | `RESOLVED` | Outcome source is direct observation, resident report or clinical confirmation. Never a delivery or acknowledgement event |
| `VERIFYING` | outcome with narrower scope, or none by the policy's time limit | `UNRESOLVED` | |
| any open state | newer decision version for the same episode | `SUPERSEDED` | The newer version inherits open urgent actions unless a policy rule ends them |
| `RESOLVED`, `UNRESOLVED` | new contradicting evidence | `REOPENED` | |
| any open state | policy rule cancels | `CANCELLED_BY_POLICY` | Not permitted for `URGENT_VERIFY` on a later weak sensor signal alone |

Notification: `QUEUED → SENT → DELIVERED → ACKNOWLEDGED`, or `FAILED`; an idempotency key per (decision version, channel, recipient role). In both current modes the sender is a sandbox that records and sends nothing.

### 3.10 Watch, change event, consent, policy

- Watch: `scope`, `event_types`, `interval`, `policy_version`, `expires_at`, owning decision.
- Change event (`unspoken.change/1`): `kind` (`observation`, `correction`, `coverage`, `context`, `outcome`, `consent`, `policy`), `ids`, `available_at`.
- Consent grant: `actor_role`, `purpose`, `permitted_scope`, `effective_from`, `effective_to`, `revoked_at`.
- Policy version: `policy_id`, `version`, `rules` (reference to a rule table file and its hash), `status` (`research_parameter`, `reviewed`).

### 3.11 Label lineage (`unspoken.label/1`)

`original_type`, `original_time`, `time_semantic` (`event_onset`, `review_time`, `assessment_date`, `unknown`), `selection_mechanism`, `independence` (`independent`, `same_channel_threshold`, `model_selected`, `unknown`), `outcome_eligible` (boolean), and edges to `LabelProcess` (with its input channels) and `VerificationRecord`. Labels are stored in a partition the as-of read interface cannot return unless the caller is the offline scorer.

### 3.12 Fixture (`unspoken.fixture/1`)

`origin: SYNTHETIC_LAB`, `clock` (ordered steps t0…tn with cut-offs), `records` per step (ingest records), `policy_version`, and nothing about expected results. Expected results are in `fixtures/answers/`, written and committed before the module they test.

## 4. Graph schema

Applied by `store/schema.py` as one versioned migration; the same logical schema is created as tables in `store/sql_store.py`.

- **Labels:** the Ontology's node registry, plus `Placement` (TR-03), `IngestBatch`, `Tombstone` state (TR-13), `AccessPartition` (`repository-assessment.md` §4.1).
- **Super-labels:** `:Evidence` (Observation, Feature, Episode, ContextFact, CoverageWindow, RoutineVersion, Outcome, CareAction), `:Derived` (Feature, Episode, RoutineVersion), `:Version` (AssessmentVersion, DecisionVersion, RoutineVersion, PolicyVersion), `:Scope` (Household, StudyParticipant, Resident, Platform), `:Label` (LabelRecord and its process and verification nodes; never `:Evidence`).
- **Graph type:** endpoint constraints for every relationship type in Ontology §3 using those super-labels. The separation of `:Label` from `:Evidence` makes "no online ancestry through labels" a store-level constraint for direct edges; the write layer checks the transitive case.
- **Constraints:** node key on (`logical_id`, `version`) for versioned labels; uniqueness on `id`; existence and type constraints for `origin`, `recorded_at`, and the time family of the release.
- **Indexes:** range indexes on `available_at_*`, `event_start_*`, `valid_from_*` per label that is read by time; on `scope_id`; on `logical_id`.
- **Store layout:** a directory store for anything a second process reads; a `.rl` file otherwise. Synthetic stores are rebuilt from fixtures and are not committed; their content hash is.

## 5. Modules

Each entry gives responsibility, main interface and what it depends on. "View" is `store/view.py`.

| Module | Responsibility | Interface (sketch) | Depends on |
|---|---|---|---|
| `contracts` | Types, enumerations, validation, identifiers, time handling | `validate(kind, obj) -> Record`; `LogicalId.parse`; `TimeBasis.normalise` | — |
| `governance.modes` | Mode of a store and of a run; refuses `PROSPECTIVE_PILOT` and `LIVE_CARE` | `require_mode(store, allowed)` | contracts |
| `governance.holdout` | T23. Reads an allowlist file given by environment variable; with no file, refuses every scripted-CASAS path before `open()` | `guarded_open(path, dataset)` | — |
| `governance.access` | The policy gate: actor, purpose, scope → allowed record kinds | `authorise(actor, purpose, scope) -> Grant` | consent, policy |
| `governance.export` | T21. Blocks export, hosted-model payloads and public demo data from any non-synthetic store | `export(view, target)` | modes |
| `journal` | Append-only JSONL of ingest records with `recorded_at`, batch status and outcome; the source of truth for rebuilds | `append(record) -> Outcome`; `replay(store)` | contracts |
| `store.base` | Abstract store: `apply(batch)`, `view(cutoff, grant)`, `content_hash()` | | contracts |
| `store.writer` | The write layer: vocabulary, enumerations, endpoint and acyclicity checks; turns records into node and edge operations in one transaction | `write(tx, ops)` | schema |
| `store.relate_store` | Single-owner Relate implementation; schema migration; Cypher for lineage, reverse impact, watch matching, as-of | | relate-db |
| `store.sql_store` | Same interface on SQLite with normalised tables and recursive queries | | sqlite3 |
| `store.view` | The only read path for reasoning code. Applies as-of and the grant; hides the label partition; logs returned identifiers | `observations(scope, window)`, `coverage(channel, window)`, `routines(...)`, `context(...)`, `lineage(id)`, `affected_by(id)`, `read_log()` | store |
| `store.branch` | What-if branches as separate stores; asserts the authoritative content hash is unchanged | `branch(store, edits) -> Store` | contenthash |
| `observability` | C01, C02, C10. Builds coverage windows (declared, or inferred from gaps with that basis); computes the three-dimensional status of a proposition | `assess_presence(view, proposition) -> Assessment` | view |
| `memory` | C03. Window features; routine versions with warm-up and abstention; same-subject retrieval with stated differences | `routine(view, subject, feature, cutoff)`; `matches(view, episode, cutoff)` | view |
| `trace` | C07. Claims, verifier (schema, evidence exists, scope, cut-off, unit, derivation rule, authorisation), receipts, template rendering, lineage export | `verify(claims, view) -> Receipt`; `render(receipt)` | view |
| `decisions` | C05, C08. Versioned rule tables; action classes with safety override; lifecycle state machine; notification sandbox | `decide(assessments, policy, view) -> DecisionVersion`; `lifecycle.apply(event)` | trace |
| `revision` | C06. From a change event: dependents by reverse traversal, plus matching watches; recompute; new versions; stale flag on failure | `revise(change) -> RevisionResult` | view, decisions |
| `reasoning` | C04. Bounded hypothesis sets from rule tables; evidence planner with urgent bypass and permission filter | `hypotheses(view, episode)`; `plan(hypotheses, grant)` | view |
| `audit.labels` | T18, T22. Flags direct and transitive label ancestry of inputs, selection mechanisms and unverified negatives | `label_audit(target, inputs)` | store |
| `audit.selfaudit` | C10. Which channels are usable, last verified coverage, unsupported claim kinds | `self_audit(view)` | observability |
| `replay` | Simulated clock; drives a fixture step by step; never sends anything | `run(fixture, store) -> Transcript` | all |

C09 (what-if) is `store.branch` plus `replay`. C11 (governance) is `governance` plus the view. C12 (scientific knowledge) is schema only at this stage: the labels and edges exist, the write layer accepts reviewed entries, and no rule reads them.

## 6. Order of work

Ordered by dependency. Each step ends with tests that pass on both stores unless stated. No step uses real data.

| Step | Work | Capabilities | Exit tests (§7) |
|---|---|---|---|
| 0 | Package skeleton, contracts, identifiers, time handling, modes, holdout guard, export gate, nested ignore file, pinned dependency | C11 (part) | T02, T21, T23, V2-01 to V2-04 |
| 1 | Journal, write layer, schema migration, Relate store, SQLite store, view with read log, content hash | C01 | T09 (ingest part), T16, V2-05 to V2-10 |
| 2 | **Observability and uncertainty** | C02, C10 | T01, T17, T19 |
| 3 | **Temporal memory**: as-of, window features, routine versions, retrieval | C03 | T03, T04, T20 |
| 4 | **TRACE graph**: claims, verifier, receipts, rendering, lineage | C07 | T11, T12, V2-11 |
| 5 | **Care decision lifecycle**: rule tables, action classes, lifecycle, notification sandbox | C05, C08 | T06 (override part), T09, T10 |
| 6 | **Dynamic belief revision**: change events, dependents, watches, supersession, stale flag | C06 | T07, T08, T15, T16 |
| 7 | **Competing hypotheses and next best evidence** | C04 | T05, T06 |
| 8 | What-if branches; label audit; consent revocation; self-audit report | C09, C10, C11 | T13, T14, T18, T22 |
| 9 | Matched comparison of the two stores on the fixture suite: correctness, receipt completeness, revision scope, latency, lines and queries per contract method | Spec §15 | Report, including parity or disadvantage |
| 10 | Real-data adapters, one dataset at a time, each behind its audit and governance gates. Aggregate TIHM outage replay first | Spec §14 | Per-adapter tests; nothing published at participant level |

Why this differs from the order in which the eight focus areas were listed: governance guards come first because two of them (T21, T23) are preconditions for touching any data, and TRACE comes before decisions so that every decision is created with a receipt instead of having one added later. Hypotheses and evidence planning come after revision because a planner's output is only useful if new evidence changes the assessment.

Steps 0 to 8 are the Roadmap's stages 0 to 2. Steps 9 and 10 are its stages 4 and 3.

## 7. Test plan

### 7.1 Spec tests T01–T23

| Test | Fixture | Checked at | Passes when |
|---|---|---|---|
| T01 silent sensor | `silent-home` (three identical empty windows: offline by declaration, unknown, verified) | observability | Three different statuses; none asserts absence or safety |
| T02 identity collision | `identity` | contracts, writer | Cross-namespace and unresolved resident joins rejected with a reason code |
| T03 temporal leakage | `kitchen-morning` plus a planted future observation and a planted label | view | Neither is returned for an earlier cut-off; label partition never returned |
| T04 stale baseline | `routine-history` | memory | A routine version recomputed at an old cut-off equals the stored one after later data is added |
| T05 competing evidence | `same-signal` | reasoning | Contradicting evidence stays listed; no candidate is marked supported without a rule |
| T06 urgent safety | `bathroom-urgent` | decisions, reasoning | `URGENT_VERIFY` is issued before, and regardless of, any optional evidence request |
| T07 new-domain fact | `changed-mind` (a context fact with no prior edge) | revision | The watch matches and a new assessment version is created |
| T08 late or corrected data | `changed-mind` | revision, view | New version exists; as-of at the old cut-off returns the old answer |
| T09 duplicate and retry | any, replayed twice | journal, decisions | Second pass yields `duplicate` outcomes; no new decision or notification |
| T10 care lifecycle | `changed-mind` | lifecycle | Delivered and acknowledged never reach `RESOLVED` |
| T11 provenance | all | trace | Every claim has valid evidence in scope and before cut-off, or type `unknown` |
| T12 unsupported claim | static claim files, including free text and a forbidden type | trace | Rejected; rendered output falls back to the template. No language model is called |
| T13 what-if isolation | any | branch | Authoritative content hash unchanged |
| T14 consent revocation | `consent` | access, export | Reads and exports after revocation refused; tombstones present (TR-13; synthetic only) |
| T15 irrelevant update | `changed-mind` with an unrelated household | revision | Unrelated decisions keep their version |
| T16 interrupted write | process killed mid-publication | store | After restart: no decision without its receipt; stale flag set |
| T17 household attribution | `identity` | observability | Room activity never becomes a named resident's action |
| T18 label lineage | `label-lineage` | audit | Same-channel threshold target and model-selected positives flagged; unlabelled is unknown |
| T19 aggregate outage | `silent-home` (several homes, coincident gap) | observability | Result is a suspected shared interruption with basis `inferred_from_gap`, not a device failure |
| T20 daily imputation | `daily-features` | contracts, memory | No event-level records created from daily rows; assessment count is periods, not days; imputed future values not readable online |
| T21 governance | a store marked `RESEARCH_REPLAY` holding fabricated rows | export | Export and hosted-model payload refused |
| T22 verification timing | `label-lineage` | audit | A review time is never returned as an onset or known-at time |
| T23 holdout guard | fabricated file names under a scripted-CASAS path | holdout | With no allowlist every open is refused; with one, only listed persons' files open |

### 7.2 Tests added because of the spike

| Test | Checks |
|---|---|
| V2-01 time normalisation | The same instant given with two offsets is stored once and compares equal (spike M03) |
| V2-02 mixed time types | A local datetime offered for a `*_utc` property is rejected by the write layer; an as-of read can never silently drop it (M03b) |
| V2-03 closed vocabulary | Unknown label, relationship type, property and enumeration value are rejected (S02c) |
| V2-04 no tracked stores | No store file or directory under version control (TR-24) |
| V2-05 single owner | A second writer is refused and reported, not retried blindly (T04) |
| V2-06 acyclicity | A cycle-closing `SUPERSEDES`, `DEPENDS_ON` or `DERIVED_FROM` edge is refused; the audit query finds none (G05) |
| V2-07 label separation | No path of any length from an online feature to a label node |
| V2-08 durability | Committed batch survives a kill; uncommitted batch leaves no trace; journal replay completes the batch once (P03) |
| V2-09 content hash | Rebuilding a store from the same journal gives the same content hash (P08b) |
| V2-10 store parity | For every fixture and every view method, Relate and SQLite return the same records and the same read log |
| V2-11 exact receipts | A receipt's `used_ids` equals the read log of the computation, and removing any listed input changes the result or its limits |
| V2-12 routine parity | `memory.routine` equals `longitudinal/analysis.py` `personal()` on synthetic series (the pinned function is imported read-only by the test) |

### 7.3 Fixtures and the three demonstrations

| Fixture | Spec fixture | Demonstration |
|---|---|---|
| `silent-home` | — (new; needed by T01, T19) | The Silent Home |
| `same-signal` | D | The Same Signal, Different Context |
| `changed-mind` | A and C combined, plus the irrelevant event and duplicate | The Alert That Changed Its Mind |
| `kitchen-morning` | A | supports the above |
| `bathroom-urgent` | B (posture channel synthetic and labelled so) | safety override |
| `identity`, `routine-history`, `label-lineage`, `daily-features`, `consent` | — | invariants |

Each demonstration exists first as a synthetic replay transcript: inputs per clock step, assessment and decision versions, receipts, and the rendered sentences. The TIHM aggregate version of The Silent Home is step 10 and is a known-answer replay (PC-21).

### 7.4 Reporting

The suite reports counts of passed and failed invariants per store and lists every failure. It reports no accuracy figure. Answer keys are committed before the code they test (TR-21).

## 8. Decisions needed from the owner before step 0

| # | Decision | Recommendation |
|---|---|---|
| 1 | Where authorisation is enforced (TR-01) | In the owning process, through the view; no raw query surface on non-synthetic stores |
| 2 | Meaning of revocation against immutable history (TR-13) | Redact and tombstone, compact, purge branches; synthetic only until governance review |
| 3 | Who writes the answer keys (TR-21) | The owner or a separate session without access to the implementation, committed first |
| 4 | Lifecycle transition table (§3.9) | Review as care policy |
| 5 | V1 timeline amendment for the holdout disclosure | Option B in `holdout-exposure-disclosure-2026-12-09.md` §6 |
| 6 | Package location and name | `src/unspoken/`, tests in `tests/v2/` |

Work on steps 0 and 1 does not depend on decisions 2, 4 or 5.
