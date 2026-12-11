# Phase 8 backend contract: `unspoken.api/1` (increment 1)

Status: **provisional, synthetic only.** This is the backend side of Devin's
`phase8-integration-plan.md` / `phase8-architecture-r34-r45.md` (`v2/frontend-audit`) and
`contract-requirements.md` (`v2/frontend-integration`). It implements those documents and
does not add a competing specification. Branch `v2/phase8-backend`, cut from the Gate 3 RC `eb6d95d`
(the RC itself is unchanged).

## Layers (ADR-01)

| Layer | Module | Holds |
|---|---|---|
| Engine | `unspoken.*` (Phases 1–7) | all intelligence; unchanged except `Store.edges_to` (incoming edges under the same read checks) |
| Product interfaces (8A) | `unspoken.product.api.ProductAPI`, `product.graph`, `product.whatif_schemas`, `product.manifest`, `product.versions` | engine-level methods over the existing engines; no transport, no session |
| Application service (8B/8C) | `unspoken.service.app.Service`, `service.host.StoreHost`, `service.bundle.Bundle` | sessions, actor selection, server-issued grants, command dispatch, idempotency, bounded wait |
| Transport (8B) | `unspoken.http.server` (stdlib `http.server`) | routing, contract negotiation, JSON, error mapping only |

The browser and the transport hold no authoritative state and make no decisions. The native Relate
store stays the store: there is no SQLite path.

## Discovery (R34)

- `GET /api/1/version` returns the version keys: `api`, `product`, `read`, `ingest`, `phase7`, `receipt`,
  `graph_schema` (`unspoken-graph/7`), `whatif_schemas`, `gateway_policy`, `engine` (commit),
  `science_release` (`release`, `registry_hash`), `fixture` (`id`, `sha256`).
  Every envelope also carries these keys under `provenance`.
- `GET /api/1/capabilities` returns:
  - `implemented[]` and `not_implemented[{kind, reason}]`;
  - the 18 `capabilities[{id, title, needs, available}]`, using the kind names from `capabilities.js`;
  - `routes{name: {method, path}}`, which is the table the client binds;
  - `commands`, `whatif_kinds` (11), `graph_operations` (10) and `graph_limits`;
  - the freshness, revision-state and command-outcome vocabularies.

  A kind is listed as implemented only if this build serves it end to end. A bundle without a science
  release lists `science_registry`, `science_applicability` and `inference_check` as not implemented.
- `GET /api/1/capabilities/availability?scope=<id>[&at=<ISO time with zone>]` (session actor) gives,
  per kind and per capability, four separate answers. It changes nothing.
  - `implemented`: the manifest's answer for this build.
  - `authorized`, with its `basis`:
    - reads use `gateway_read_grant`, the grant the gateway would issue;
    - commands use `engine_authority`, the engine's own `care.authority.authorise` over the
      household's journalled ConsentGrant records; `operations_held` lists the operations held;
    - privacy commands use `household_resident`.

    A refusal carries the engine's `reason`.
  - `prerequisites`: `met`, `unmet` (with `requires`) or `none_required`. It is `not_evaluated` when
    the actor is not authorized, so an unauthorized actor learns nothing about the household's
    records.
  - `eligible`: implemented, authorized and prerequisites met.
  - Capabilities add `eligible_parts`.
  - Authority is judged at `at`, or else at the household's latest available record time.
    `evaluated_at` and `evaluated_at_basis` say which.
  - A household outside the actor's grant gets 403 `scope_not_granted`, the same for real and
    unknown households.
  - Tests: `CapabilityAvailability` (5): authorization equals the real reads' refusals and the
    engine's `authorise`. Mutants P8M20–P8M22 were all caught.
- Negotiation:
  - `Accept-Contract` takes a comma-separated list of contracts. If one of them names a served family
    with a different major version, the server answers **406** with `error.supported`.
  - Minor versions are additive.
  - Every response carries `X-Api-Contract: unspoken.api/1`.

## Sessions and actors (R36, R37)

| Route | Effect |
|---|---|
| `POST /api/1/session [{scenario}]` | Returns `{token, expires_at, actors[{actor_id, role, scopes, purpose, label}], fixture, scenario, mode, identity}`. `scenario` (optional, D-04) names one of the bundle's synthetic households (`version.bundle.scenarios`); absent, the default (`judge`). An unknown or non-string value is 404 `unknown_scenario`; persistent mode serves only the default (403 `scenario_not_available_in_persistent_mode`). A reset rebuilds the same scenario. Every envelope of the session names its scenario in `provenance.fixture.scenario`. **ephemeral**: the session gets its own in-memory household, built from the bundle in about 9 s. **persistent**: all sessions share one file-backed household |
| `POST /api/1/session/actor {actor_id}` | Selects one of the bundle's synthetic actors |
| `POST /api/1/session/reset` | Ephemeral only: a fresh household. Persistent mode answers 403 `reset_not_available_in_persistent_mode` |
| `DELETE /api/1/session` | Ends the session and discards its store (ephemeral) |
| `GET /api/1/session` | Returns the session view |

- The token is sent as `Authorization: Bearer <token>`. An unknown or expired token gets **401** `session_invalid`.
- Identity is always `synthetic_unauthenticated`.
- The client never sends a grant. For each read, the service asks the existing gateway for the selected
  actor's grant.
- The service may refuse earlier than the engine, never later:
  - a scope outside the actor's households is refused with 403 `scope_not_granted`;
  - a command record naming another actor is refused with 403 `record_actor_is_not_the_session_actor`.
- Actor roles map to engine roles: investigator → researcher (`research_replay`), installer and
  operator → device_admin, caregiver and resident → a synthetic consent per household.
- Labels are readable only by the offline scorer, as before.
- `x-unspoken-role` in schemas is presentation metadata only. The server ignores it.

## Reads

`GET /api/1/read/<kind>?scope=<scope_id>&...` with these kinds:
- `observation_assessment`, `assessment_history`, `explain`, `coverage`, `monitoring_summary`;
- `memory_objects`, `lineage`, `receipt`, `shared_ancestry`;
- `care`, `care_case_history`, `care_policy`;
- `hypotheses`, `hypothesis_history`, `evidence_requests`, `investigation_findings`;
- `science_registry`, `science_applicability`, `inference_check`;
- `self_audit`, `comparable_episodes`, `label_audit`.

Envelopes and payloads are the existing `unspoken.read/0.3-provisional` reads, plus `provenance`.
The test suite checks that each envelope's `data` is byte-identical to the direct engine call.
For `as_of` (ISO-8601 with a zone), see each kind's read.

**Time windows.** `observation_assessment`, `assessment_history` and `coverage` take `property`,
`space`, `start`, `end` and `cutoff`; `monitoring_summary` takes `start`, `end` and `cutoff`.
- Every time needs a zone (`Z` or an offset), else 400 `time_without_zone`. Unparseable times get
  400 `invalid_time`.
- The service normalizes each bound to UTC and hands the engine an ISO string. The engine parses it
  against the release's own time basis, and refuses an inverted window with 400 `bad_window`.
- Query strings follow RFC 3986: `+` is a literal plus, so `+01:00` may be sent unencoded or as
  `%2B01:00`. A space must be `%20`.
- Defect fixed in this increment: the service used to pass Python datetimes, so every window read
  answered 400 `ambiguous_time:start`, and no test exercised these reads through the service.
- Test: `Http.test_zoned_time_windows_over_http`. One instant written three ways gives one answer,
  equal to the direct engine call. Mutants P8M23 (the original defect) and P8M24 (`+` read as a
  space) were caught.

Science reads take the household's modalities from its Channel nodes. They never use the client's.

## POST reads

These change nothing:
- `POST /api/1/what_if {scope, operation:{kind, params}}`: one of the 11 kinds, validated against
  `GET /api/1/what_if/schemas` (JSON Schema 2020-12, `$id` `urn:unspoken:whatif-input:0.1-provisional:<kind>`).
  Records are checked against the ingest contract and the entity types that kind allows. An invalid
  operation returns `status: refusal` with `reason: operation_schema_violation | unknown_operation`.
  `isolation` confirms that the store, journal, queue and notifications were not touched.
- `POST /api/1/capability_plan {scope, candidates, cutoff, evidence_quality?}`.
- `POST /api/1/graph/<op> {scope, ...}`, where `op` is one of:
  - lineage, expand, shared_ancestry, dependants, version_history;
  - scientific_context, observability_path;
  - revision_compare, historical_compare, hypothetical_diff.

  Graph limits: depth 4 by default, 12 at most; fan-out 200 by default, 1000 at most; 5000 nodes.
  An out-of-range limit or an unknown relation returns 400.
  Every result reports `complete`, `truncated` and `inputs_not_available_to_caller`.
- **Privacy is enforced once, in the engine** (Gate 3 correction G3-08, `fae6a2b` on
  `v2/gate3-corrections`, carried here with `cherry-pick -x`):
  - An end the caller cannot read in the household, because it no longer exists or because it is
    not this household's, is one category. It is never named or traversed, and it takes no
    fan-out slot and no depth. Only `inputs_not_available_to_caller` counts it, with no split and
    no reason, and `complete` is then false.
  - A foreign end and a nonexistent end give byte-identical results. An unreadable end just past
    the depth limit is neither counted nor marked `depth`.
  - The store also refuses any edge that joins two households' data records, so engine-written
    stores have no foreign ends at all.
  - A requested id of another household is answered by the engine exactly like a nonexistent one
    (`Store.get_in_scope`). The service maps it to 404 `not_found_in_scope`, with the same message
    and no other fields. This covers every graph operation, including `revision_compare`, and the
    `lineage`, `receipt` and `explain` reads.
  - The service no longer rewrites refusals: a 403 is always a real refusal. Requesting a household
    the actor holds no grant for is 403 `scope_not_granted`, the same for real and unknown households.
  - Mutants of this carry-over:
    - P8M17 (`complete` ignores unavailable ends) and P8M18 (`revision_compare` refuses a foreign
      id) were caught.
    - **P8M19 survived on the first run.** It lost the count inside a depth-limited walk, and no
      test had an unreadable end inside a walk that reaches its limit. That case was then added to
      `GraphWithholding.test_limits_cannot_reveal_other_households_edges`, and the rerun caught it.
    - The engine side has its own 8/8 targeted mutants on the Gate 3 branch.
  - The engine's `lineage`, `receipt` and `shared_ancestry` reads carry the same single count.
    Receipts say `lineage_access: incomplete` and `not_reproducible:inputs_not_available`;
    shared ancestry says `independence_unknown`.
  Nodes carry the state `present | stale | erased`; an unreadable end is not a node.

## Commands (R35, R38, ADR-03, ADR-08)

`POST /api/1/command[?wait_ms=N] {command_id, kind, record | scope | change_id+reason}`

| kind | record / body | named actor field |
|---|---|---|
| `evidence_request_command` | `evidence_request` | `actor_id` |
| `care_event_command` | `care_event` | `actor_id` |
| `baseline_approval` | `request` (`request_kind: baseline_approval`) | `approver_id` |
| `science_adoption` | `request` (`request_kind: science_adoption`) | `adopted_by` |
| `context_report` | `context_fact` | `reported_by` |
| `verification_command` | `coverage/placement/independence_verification` | `verifier_id` |
| `withdraw_consent`, `erasure` | `{scope}`: only that household's synthetic resident may send these | n/a |
| `requeue_change` | `{change_id, reason}`: checked against the operator's journalled `requeue_change` grant | n/a |

- **Validation.** The ingest record is validated by the ingestor itself. A rejected record gets **422**
  `record_rejected` with `refusal`, and the command is still recorded.
  Outcomes `accepted`, `corrected`, `duplicate` and `quarantined` get 200.
- **Idempotency.** The same `command_id` with the same body returns the stored outcome, with
  `repeated_request: true` and no new journal entry. A different body gets **409** `command_conflict`.
  The command log is kept per store. In persistent mode it is an fsynced JSONL file next to the journal,
  so a re-send after a restart resolves to the original outcome.
- **Revision state.** After an accepted record, the store's own worker drains the durable queue on the
  store's owner thread (R39). The request waits up to `wait_ms`: 2000 ms by default, 10000 ms at most.
  - `revision` is one of six states. Each is read from the engine's own journal, store and queue;
    the service keeps no state of its own. Precedence is the order of the list:
    - `accepted`: journalled, but the store has not applied it yet (`seq > applied_seq`). This
      happens after a crash between the journal append and the store write; the engine's
      `catch_up` applies the entry when the store reopens.
    - `failed`: a change it caused is parked after `MAX_ATTEMPTS` (3). `parked` lists them.
    - `retryable`: a change failed and is waiting for another attempt.
    - `pending`: its changes are queued or in flight.
    - `superseded`: applied, and a later accepted version of the same logical record exists
      (the engine's correction rule). Note: `superseded_by_version:<n>`.
    - `completed`: applied, and all its changes are done. Note `no_revision_required` means the
      record caused no queued work.
  - `revision_detail` also gives `journal_seq`, `logical_id`, `version`, counts per queue status,
    and `parked`.
  - Test: `RevisionStates.test_the_six_states_follow_the_engine` produces each state through the
    engine itself: a simulated crash between journal and store, `catch_up`, `queue_fail` up to
    the maximum, `Reviser` drain, and an accepted correction.
- `GET /api/1/command_status?command_id=` returns the current view of a recorded command.
- **Crash recovery (persistent mode, R38).**
  - **Two-phase command log** (`commands.jsonl`, fsync on every write): an `intent` row is written
    before the command reaches the engine, and a `done` row after it.
  - **On restart, every unresolved intent is resolved from the engine's durable state:**
    - its journal entry (the entry right after the intent's journal length, matched by logical id
      and payload hash), or
    - the change's requeue log.
    - If no effect is found, the intent is abandoned, and a re-send executes the command normally.
  - **The store's own recovery runs on open:**
    - `catch_up` applies journalled entries that were not applied;
    - `Store.open` puts changes held by a dead worker back to pending;
    - the queue is drained.
  - `/ready` reports `recovery`: `journal_entries_replayed`, `in_flight_changes_requeued`,
    `changes_drained_on_open`, `intents_resolved` and `intents_abandoned`.
  - **Tests:** `CrashRecovery`, three real `SIGKILL` drills of a child service process
    (`tests/v2/p8_crash_child.py`):
    - **killed after the journal append, before the store write:** replayed on reopen;
    - **killed after the engine, before the command log's done row:** the intent is resolved from
      the journal;
    - **killed during a revision, with a change claimed:** before any drain, the change is back to
      pending and the hypothesis read shows `pending_revision` with values withheld; after
      recovery the read is current.
  - **Each drill then re-sends the same `command_id`.** It gets `repeated_request`, the original
    `journal_seq` and no new journal entry. The revision is `completed`. The queue has no pending,
    in-flight, failed or duplicated change, and `/ready` is true.

- **Scientific retraction (Gate 3 G3-09, `fae6a2b`)** reaches the product API and HTTP unchanged.
  `science_registry?query=boundaries` reports a retracted product constraint as
  `retracted: true, enforced: false`, and `inference_check` no longer blocks on it. Recorded science
  contexts list retractions under `retracted_boundaries` (history), apart from the current basis.
  Test: `ServiceReads.test_a_retracted_boundary_is_served_as_history_not_as_a_restriction`.
- Frontend compatibility for both Gate 3 corrections: `docs/v2/phase8/frontend-compatibility-handoff.md`.
  (The commit message of `9637e3e` says 32 tests; at that commit the file held 31. History is not
  rewritten; this document carries the counts.)

## Errors

`{error:{code, message, ...}, request_id}` with these statuses:

| Status | Meaning |
|---|---|
| 400 | bad parameter |
| 401 | session invalid or expired |
| 403 | refused. The code never says whether another household exists |
| 404 | unknown route, actor, command or object |
| 406 | unsupported contract |
| 409 | command conflict |
| 413 | body over 2 MiB |
| 422 | rejected record |
| 503 | session capacity reached, or the store is not ready |
| 500 | internal error: `request_id` only, never internals |

## Health and observability (R45)

- `GET /health` reports liveness.
- `GET /ready` reports readiness and, in persistent mode, queue counts. It answers 503 when the store
  does not answer.
- `GET /api/1/metrics` (session required) returns counts, timings, queue lengths and the last drain.
- Logs are JSON lines carrying event, kind, outcome and seconds. They never contain record values,
  subject keys, query strings or tokens.

## Bundle and modes

- A release bundle contains `bundle.json`, `household.records.jsonl`, `registry/registry.{rl,manifest.json}`
  and `SHA256SUMS`. Every file is verified at load time, and a changed file is refused.
- `tests/v2/make_phase8_bundle.py` builds the bundle from:
  - the Phase 7 judge household (registry hash `83e9fcd2…`, release `synthetic-sci-s9`, matching
    `judge-manifest-rc.json`);
  - the `analyst-1` investigation grant;
  - an `ops-1` requeue grant;
  - eleven synthetic actors.

  Bundles and store files are never committed.
- **Scenarios (D-04).** The bundle also carries `scenarios/investigations.records.jsonl`: the R28
  long-history household (`_inv.records(prior="normal", door="steady", comms_state="ok")`, the
  settings of `test_investigation_lifecycle`): a 21-day reference, 14 monitoring days, the same
  series one year earlier, a second kitchen channel and communication records. Its records go
  through the gateway's ordinary ingest path like the default (any refusal stops the build). The
  four research-derived investigations are `executable_now` there and run to findings through
  ordinary commands (`Scenarios`, 3 tests; mutants P8M33–36 caught). The default household, its
  fixture hash `df0e73a5…`, the registry, the parity matrix and the demonstrations are unchanged.
  `fixture` objects now also carry `scenario` (additive).
- **Retraction scenario (D-10).** `scenarios/retraction.records.jsonl` is the judge household
  itself, with its own science release `synthetic-sci-s9-retraction` (`scenarios/retraction/`).
  It is the judge's reviewed registry plus one governed correction before release:
  `record_correction` authority granted to `corrector-1`, which retracts the current S9 motion-PIR
  product constraint (`governance.record_correction(retract=True)`, a new version; the earlier
  version stays). A scenario's own registry, when present, is the session's registry and science
  release in `provenance.science_release`; the default registry (`83e9fcd2…`) is unchanged.
  Retraction semantics are the engine's (Gate 3), unchanged. Test: `ScienceRetraction` (the
  registry shows the constraint retracted and not enforced, the default does not; after sci-1
  adopts the release the recommendation's `science_context.retracted_boundaries` cites it; the
  default adoption has none). Mutants P8M37–39 caught. `make_phase7_judge.reviewed_registry` gained
  optional `amend` and `release_id` (defaults unchanged).
- Run the service:
  ```
  python -m unspoken.http.server --bundle <dir> [--mode persistent --data <dir>] [--allow-origin <origin>]
  ```
  CORS is off unless an origin is configured.

## Investigation thresholds

`nbe-investigation-thresholds@0.1-development` holds:
- 21 baseline days;
- 14 change days;
- 14 same-season days;
- 2 channels.

These are **approved for synthetic development use only**. They stay configurable and versioned, and
they are not validated for clinical or real use. No clinical threshold claim is made.

## Verification in this increment

`tests/v2/test_phase8_service.py` holds 45 tests on the real engines and the in-memory Relate store:
- manifest coverage of every frontend kind;
- What-if schema validation of valid and invalid cases for each kind;
- bundle tamper refusal and contract negotiation;
- read parity with the engines;
- cross-household refusal;
- the label partition;
- science modalities;
- What-if isolation;
- typed graph queries;
- idempotency and 409;
- actor and scope refusals before the engine;
- 422 for a rejected record;
- science adoption as a governed command;
- requeue;
- privacy authority;
- withdrawal;
- session expiry, reset, isolation and capacity;
- the persistent store across a restart;
- HTTP status and error mapping.

Targeted mutants (P8M01–P8M12): 12/12 caught. They remove the service scope check,
idempotency hash, record-actor check, command scope check, privacy role check, persistent-reset
refusal, durable command log, major-version negotiation, the transport's 406, What-if schema
errors, the manifest's missing-registry listing, and the graph's withheld count. **P8M12 survived
the first run** (11/12 caught on the first pass); the assertion-based `GraphWithholding` test was then
added and caught it on the re-run. The later graph privacy review (increment 2) removed the
withheld count itself, so P8M12's target no longer exists; `GraphWithholding` now asserts that no
count, name or limit effect of another household's versions appears.

Increment 2 targeted mutants (graph privacy only; no broad rerun): P8M13 keeps another household's
edges until after the fan-out count; P8M14 answers another household's id with 403 instead of the
not-found answer. Both were caught (P8M13 by 2 `GraphWithholding` assertions, P8M14 by
`test_another_households_id_is_indistinguishable_from_a_missing_one`). A first invocation reported
both as passing, but it had loaded the unmutated tree: `tests/v2/_support.py` puts the
worktree's own `src` first on `sys.path`. That run is void and not counted as a survival. The
valid run used a full copy of the tree, and confirmed the mutated module was the one loaded. Increment 3: P8M15 (the `accepted` state removed) and P8M16 (the `superseded` state removed) are both caught by `RevisionStates`, on a full tree copy whose loaded module was checked.

## Not yet done (blockers and next increments)

- **R43 Linux.** `deploy/ci/phase8-linux.yml`, once copied to `.github/workflows/`, runs on every push to `v2/phase8-backend`, on
  x86_64 (`ubuntu-24.04`) and arm64 (`ubuntu-24.04-arm`) runners.
  - It builds `deploy/Dockerfile` from
    `python:3.14.0-slim-bookworm@sha256:d13fa042…1576`, pinned by its multi-architecture index digest.
    The actions are pinned by commit.
  - It runs `deploy/verify-linux.sh`:
    - a native Relate store written to disk, then reopened read-only with its bytes unchanged;
    - `test_store` on native file stores;
    - the Phase 8 service suite, including the persistent-mode SIGKILL drills;
    - the Gate 3 correction tests.
  - It then starts the service container and checks `/ready`, `/version`, `/capabilities`, a
    zoned-window read and `capabilities/availability` over HTTP.
  - Evidence is uploaded as the `phase8-linux-<runner>` artifacts. The result of the first run is
    recorded below once it completes.
  - The owner added the workflow as `.github/workflows/phase8-linux.yml` (commit `d34744b`). The
    copy in `deploy/ci/` is the reviewed source; the active file is the one under `.github/`.
  - **Run 48857664339 on `d34744b` (engine code of `0aac888`):** both jobs completed successfully,
    `linux (ubuntu-24.04)` and `linux (ubuntu-24.04-arm)`. Every step succeeded: image build, the
    in-image verification (native stores, `test_store` on files, the Phase 8 suite including the
    SIGKILL drills, the Gate 3 correction tests) and the HTTP checks of the running container.
    https://github.com/ys3508/unspoken-relate/actions/runs/48857664339
  - **Run 48859358848 on `4275113` (the staging changes: environment configuration, origin
    allow-list, `verify-linux.sh` item 5):** both jobs completed successfully, and every step
    succeeded.
    - `linux (ubuntu-24.04)`, 19:33:03 to 19:38:34 UTC:
      https://github.com/ys3508/unspoken-relate/actions/runs/48859358848/job/150245745176
    - `linux (ubuntu-24.04-arm)`, 19:33:05 to 19:40:04 UTC:
      https://github.com/ys3508/unspoken-relate/actions/runs/48859358848/job/150245744595
    - Evidence artifacts:
      - `phase8-linux-ubuntu-24.04`, digest `sha256:fb885b4b…dfbd4`;
      - `phase8-linux-ubuntu-24.04-arm`, digest `sha256:e96886dc…3403`.
    - Not recorded here: the test counts and the image digest printed inside the jobs are in the
      job logs and artifacts. Both need a signed-in GitHub download; the API returns 403 without
      credentials, and this session does not use the stored token. They are recorded once the owner
      provides the two artifacts.
- **R44 four-way parity.** `tests/v2/p8_parity.py` runs 13 fixed scenarios through the engine,
  ProductAPI, service and HTTP in one session. Recorded: `docs/v2/phase8/parity/parity-matrix.json`
  (all agree, engine `4e88180`). Test: `Parity`. The browser layer replays the recorded requests on
  the frontend side (see `parity/README.md`).
- **Demonstrations (supported operations only).** `docs/v2/phase8/demos/`, from
  `tests/v2/make_phase8_demos.py`: seven comparisons through the service. Relationship-only
  ablation and "without the graph store" are listed as not supported and are not simulated.
- **D-03 (refused evidence request reported as success): fixed.**
  - The defect: a first `request` event that the engine refuses writes no EvidenceRequest version.
    The command still reported `accepted` / `completed` and gave no reason.
  - Revision state now carries `request_effect` for evidence-request events, from the store:
    `applied`, `request_version`, `state`, `refusal`, `refusal_source`.
  - When the engine opened nothing, `note` is `request_not_opened`. The six revision states are
    unchanged: `completed` still means the revision work finished.
  - The refusal code comes from the engine's own refusal (for example
    `candidate_not_executable_in_recommendation`). For a refused first request it is known only
    from this process's revision log (`refusal_source: revision_log_this_process`). After a restart
    it is `null` with `not_recorded`; nothing is inferred.
  - Caller-safe: the code is the engine's existing refusal, which already treats a missing object
    and another household's object the same way.
  - Tests: `RequestEffect` (2). Mutants P8M30–32 were caught.
- **EF-001 (candidate engineering contract issue; corrected on the integration branch, not independently reviewed).**
  - **Finding:** the public overlap category `known_shared_source` ("one physical source") was set
    whenever two conclusions shared any channel or device, including through coverage records
    only, which are a contextual dependency.
  - **Consequences:**
    - `shared_coverage_basis` was unreachable whenever coverage records carry a channel;
    - two features whose evidence came from separate devices were labelled one source;
    - the label did not match the detailed fields (`shared_direct_*`).
  - **Correction** (`trace/lineage.py`): a source is shared only through evidence-bearing roles
    (every contributing role except `coverage`; new additive fields `shared_evidence_channels`
    and `shared_evidence_devices`). A channel or device shared only through coverage is
    `shared_coverage_basis`. Pair dicts without the role split keep the earlier rule.
  - **Not changed:** only the label changes, and only between two overlap categories.
    Corroboration groups, `known_distinct_groups` and `independence_claimed` cannot change,
    nothing moves toward independence, and verification still upgrades only `no_known_overlap`.
  - **Tests:**
    - `test_ef001_source_overlap` (3); mutant P8M40 caught;
    - impacted suites: Phase 7 semantics, Gate 2 gaps, hypothesis, hypothesis rules, Phase 6
      completion, trace (130 OK in total);
    - the frozen public connected-context evaluation reruns identically (12/12 cases; CC02 is a
      real shared source and stays `known_shared_source`).
  - **Frozen artifacts:** the Gate 3 engine at `fae6a2b` and both judge releases are unchanged.
  - **Pending:** independent review.
- **Hosted staging (Devin Session 2 deploys; the backend team does not run a competing one).** See
  `staging-deployment.md`.
  - The image is configured from the environment: platform `PORT`, `UNSPOKEN_ALLOW_ORIGIN`, mode,
    data directory, TTL, session limit.
  - CORS uses an explicit origin allow-list. A wildcard is refused, `X-Request-Id` and
    `X-Api-Contract` are exposed, and a preflight from any other origin gets 403.
  - Tests: `HostedStaging` (4). Mutants P8M27–29 were caught.
  - `verify-linux.sh` item 5 checks this configuration through the image entrypoint on Linux.
  - Requirement for the platform: exactly one replica.
- **Durable revision lifecycle.** The six revision states, two-phase CommandLog recovery and the
  SIGKILL drills are implemented and tested (`RevisionStates`, `CrashRecovery`). No further gap is
  known. Recovery has been verified on macOS only, until the Linux workflow runs.
- Frontend acceptance needs a reviewer other than Devin (owner decision).
