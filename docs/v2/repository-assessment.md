# Repository assessment for V2

Date: 2026-12-09. Branch: `research/data-inventory-gap-analysis`. Read-only assessment: no existing file was modified to produce it.

Line references are to files at the current commit. The code survey was delegated to a read-only search agent and its findings were spot-checked against the files (test discovery in `public_verify/verify_public.py`, `.gitignore`, the manifest coverage).

## 1. What is in the repository

| Area | Content | Hash-pinned in `RELEASE_MANIFEST.json` |
|---|---|---|
| Top-level release documents | `CANONICAL_REPORTING.*`, `PROVENANCE.md`, `PRIVACY_DISCLOSURE.md`, `REPRODUCIBILITY.md`, `RELEASE_EXCLUSIONS.md`, `UNSPOKEN_RESEARCH_README.md`, `LICENSE`, `.gitignore`, both requirements files | Yes |
| `README.md` | Competition-facing status page | No |
| `scripts/` | 46 files: the V1 pipeline, `trace_engine/`, `trace_suite/` | Yes |
| `tests/` | 11 files, `unittest` | Yes |
| `longitudinal/` | 16 files: the 28-home personal-baseline study | Yes |
| `trace-synthetic/` | 72 files: closed synthetic TRACE experiment | Yes |
| `docs/` (V1) | 35 files: protocol, amendments, reports, timeline | Yes |
| `data/`, `results/`, `media/`, `public_verify/` | Aggregate results, interface data, verifier | Yes |
| `docs/research/` | Data audit, inventories, Biomni deliverables, reconciliation | No (added after the release) |
| `docs/main/` | V2 design documents (§2) | No |
| `docs/v2/`, `spikes/relate/` | This assessment and the Relate spike | No |

The manifest pins 236 files. `public_verify/verify_public.py` checks only listed files, so **adding files never breaks verification; editing a pinned file does**. One exception: it also runs every `tests/test_*.py` in the top-level `tests/` directory (non-recursive, line 153), so a new test file placed there becomes part of the public check.

There is no package definition (`pyproject.toml`, `setup.py`), no test runner configuration and no CI. Scripts find each other through `sys.path.insert`. The pinned interpreter is Python 3.14. `pytest` is not installed; all tests use `unittest`.

There is no graph code. A search of all Python files for `neo4j`, `cypher`, `relate`, `networkx` and `graph` finds nothing outside the new `spikes/relate/` script.

## 2. `docs/main/` — inventory, nothing overwritten

Five files were present, untracked, when this assessment started. The request named four; the fifth is identified by the fourth.

| File | Bytes | SHA-256 (first 16) | Note |
|---|---|---|---|
| `unspoken-intelligence-spec-v0.2.md` | 43,557 | `9897477365356fab` | Named in the request |
| `graph-ontology-v0.1.md` | 10,226 | `17ceec8109de0993` | Named in the request |
| `research-evidence-reconciliation.md` | 7,579 | `8f77af53eed70499` | Named in the request |
| `research-development-roadmap.md` | 5,452 | `31eaebbe62c1ab2d` | Named in the request |
| `unspoken-intelligence-spec-v0.1.md` | 37,574 | `e8c6864e06f84e32` | Not named. `research-evidence-reconciliation.md` says "The previous specification is preserved as v0.1", so it is the predecessor of v0.2, kept on purpose |

None of the five was edited, moved or renamed. Everything written for this assessment is under `docs/v2/` and `spikes/relate/`.

The release screen passes on `docs/main/`.

## 3. Reusable parts of the V1 code

"Reuse" below means reuse of a design or an algorithm in new code. The files themselves are pinned and stay untouched.

| V1 component | What it is | Use in V2 |
|---|---|---|
| `scripts/trace_engine/schema.py` | Closed vocabulary of typed claims: `{type, fields, cites}`, no free-text field; forbidden types always rejected | Pattern for the V2 claim schema. The vocabulary itself does not carry over (`protocol-conflicts.md` PC-16) |
| `scripts/trace_engine/verifier.py` | Deterministic checks in a fixed order: schema, cited evidence exists and is in scope, semantic requirements, cite exactness, values. Returns `ACCEPT`, `REJECT` or `ABSTAIN` with a reason code | Pattern for the V2 verifier, which adds time cut-off, unit, derivation and authorisation checks |
| `scripts/trace_engine/ledger.py` | Evidence ledger per activity. Each entry has an identifier, type, value, provenance and a **limitation sentence** | The limitation-per-evidence idea carries over. The identifiers do not: they are positional (`<scope>:<NN>`) and change when entry order changes |
| `scripts/trace_engine/e0.py`, `renderer.py` | Rule-based claim selection and fixed-template sentences | Pattern for deterministic rendering, the V2 default |
| `scripts/trace_engine/jsonio.py` | Strict JSON: rejects duplicate keys and non-finite numbers | Re-implemented as is; a dozen lines of standard library |
| `scripts/trace_engine/interface.py` | Strict validation of an input fixture; exact key sets, ordered events, bounded strings | Pattern for ingest contract validation |
| `trace-synthetic/` scenario and answer-key format | Scenarios and answers in separate files; answers list supported facts, required qualifications and prohibited inferences | Pattern for V2 fixtures with separately authored answer keys. The generator and oracle are withheld, so the suite itself does not run here |
| `longitudinal/analysis.py` `personal()` | Personal interval: 10th–90th percentile of the latest 20 to 60 strictly earlier episodes; abstains below 20 | Reference algorithm for `RoutineVersion`. Re-implemented, with a parity test against the pinned function on synthetic input |
| `longitudinal/inventory.py` `sensor_days()` | Low-event days and gaps of 24 hours or more | Reference for gap-inferred coverage windows (`basis: inferred_from_gap`) |
| `longitudinal/analysis.py` DST rule | Excludes intervals crossing the daylight-saving change | Carried over for local-clock datasets |
| `scripts/unspoken_data.py` `check_holdout_access()` | Three-condition guard on the V1 loaders | Stays as the V1 guard. V2 adds its own guard at the file-open level (T23) |
| `public_verify/screen_release.py` | Content and filename rules for publishable files | Run on every new V2 directory before commit |

Not reusable:

- Anything that loads real V1 data. The split, linkage and score files are withheld (`RELEASE_EXCLUSIONS.md`); `trace_engine/data.py` `activities()` refuses to run without them.
- `scripts/trace_suite/score.py` `hashes()` refers to two paths that do not exist in the public tree.
- V1 alert metrics (`scripts/evaluate.py`), for V2 decisions (`protocol-conflicts.md` PC-19).

Not present in V1 at all, so new in V2: hypotheses, a care-decision lifecycle, notifications, consent and authorisation, watches, versioned assessments, context facts, any persistent store.

## 4. Ontology against the existing code

### 4.1 Scripted CASAS (`scripts/unspoken_data.py`)

| V1 structure | Ontology node | Fit |
|---|---|---|
| `Event(t, sensor, msg)`; `t` is seconds from the annotated task start; the date column is ignored | `Observation` | Fits only with a relative time basis and no known-at time. The Ontology's four time fields reduce to one |
| `ActivityInstance(person, task, duration, events, errors)`, key `<person>-t<task>` | `Episode` (type: scripted task) with a source-defined participant | Fits. The episode boundary comes from annotation tokens, so it is `annotation_derived` |
| `ErrorInst(code, mode, onset, on_experimenter)` | `LabelRecord` with a human `LabelProcess` | Fits. `on_experimenter` shows a second person acting in the room, which the identity rules must represent |
| Folder `normal` / `abnormal` / `neither` | `LabelRecord` selection mechanism | Fits. `neither` (34.2% of bounded instances) maps to unknown, never to negative |
| Person-level split and holdout | No Ontology node | The Ontology has `access_class` on a release but nothing for a closed subset of persons. Add an `AccessPartition` (or a property on `StudyParticipant`) so that the guard has something to read |

### 4.2 TRACE (`scripts/trace_engine/`)

| V1 structure | Ontology node | Fit |
|---|---|---|
| Ledger entry | `Feature` (computed) or `Observation` (raw count) | Fits in content. Identifiers must become content-derived |
| Ledger `provenance` and `limitation` | Properties of `Feature`; `limits` on `Claim` | Fits |
| Claim `{type, fields, cites}` | `Claim` with `USED` edges | Fits structurally. Claim types differ (PC-16) |
| Verifier decision and reason | `EvidenceReceipt.verifier result` | Fits |
| `CANNOT_CONFIRM_STEP`, `validated_uncertainty` | Proposition status `unresolved` with an uncertainty reason | Fits; this is the V1 precedent for stating what cannot be known |
| Reference statistics with `status: insufficient_reference` | `RoutineVersion` with insufficient support | Fits |

### 4.3 Longitudinal study (`longitudinal/`)

| V1 structure | Ontology node | Fit |
|---|---|---|
| Event `(naive local datetime, sensor, value, label, kind)`; zone-aware values rejected | `Observation` on a local-clock basis | Fits with `time_basis: local_wall_clock`. It cannot populate a zoned property |
| Episode `(start, end, ln_seconds)` per canonical class, from annotator begin/end markers | `Episode` | Fits, as `annotation_derived` |
| `personal()` interval with warm-up and abstention | `RoutineVersion` (method, support, cutoff, uncertainty) | Direct fit |
| `population()` other-home norm | No node; cross-household reference | The Ontology allows cross-person use only for an authorised research purpose. Model it as a `RoutineVersion` whose scope is a declared research cohort, never as personal memory |
| `sensor_days()` low and outage days | `CoverageWindow` | Fits with `basis: inferred_from_gap` (`spec-technical-review.md` TR-15) |
| Home | `Household` | Fits. No resident identity |

### 4.4 Two findings from this mapping

1. **The V1 personal-baseline result is about annotated episodes.** The episodes whose durations were predicted exist because annotators marked their beginning and end. A deployed system, and every other dataset in the inventory, has no such markers. The Ontology needs a `construction` field on `Episode`, and the Spec's memory section needs a baseline over features that require no episode constructor.
2. **No V1 structure carries a known-at time, a coverage record, or a resident identity independent of the dataset's own key.** These three are the core of the V2 design and have no precedent in the code. They can be exercised now only on synthetic fixtures.

## 5. Ontology against Relate

Detail and check IDs are in `relate-capability-spike.md`; consequences are in `spec-technical-review.md`.

| Ontology element | Relate 1.6.0 |
|---|---|
| Namespaced stable identifiers | Node-key and uniqueness constraints: enforced |
| Required properties and property types, including temporal types | Enforced |
| Edge domain and range | Enforced through a graph type, one source and one target label per relationship type; needs super-labels |
| Closed vocabulary, enumerated states | Not enforced; write layer |
| Acyclic `DERIVED_FROM`, `DEPENDS_ON`, `SUPERSEDES` | Not enforced; write layer and audit query |
| Version chains, lineage, reverse impact | Queries work as needed |
| As-of on node properties | Works, indexed |
| Time-scoped edges | Index not used; reify as nodes |
| Nested `scope` and untyped `value` | Not storable; flatten |
| `branch_what_if` | Separate store |
| Consent and authorisation | Not available in the store |
| Watches | Application code |

## 6. Constraints any V2 code must respect

1. Do not edit a pinned file. This includes `.gitignore` and both requirements files.
2. Do not add test files to the top-level `tests/` directory.
3. Do not commit real identifiers of any dataset, a store built from real data, or `.npz` / `.pkl` files.
4. Run `public_verify/screen_release.py` on each new directory and `public_verify/verify_public.py` before each commit.
5. Do not read a scripted-CASAS session file without the development-person list, which this repository does not hold.
6. The private archive is not modified from here.
