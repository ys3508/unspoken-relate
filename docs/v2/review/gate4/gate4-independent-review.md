# Gate 4 independent engineering review: rolling checkpoint 1

Date: 2026-12-11. Reviewer: Devin (Gate 1–3 reviewer session). Branch `v2/gate4-independent-review`. No product code was modified. Hidden UIB material was not accessed.

## 0. Independence (disclosed first)

This reviewer **is not independent of the frontend**:
- Commits `19c7628`, `0ce80c4` and `2f7e134` (this session) created `frontend/assets/platform/`.
- All 12 files are in the review target, and the product views import them.
- A second Devin session authored `fee9486`, `63029c4`, `021acaf`, `5e4f629`, `2911050`, `b18fb26` (which includes part of the staging gateway) and `7d718f2`.

**Scope of this review, therefore:**
- the engine changes since Gate 3, EF-001, the ProductAPI, Service and HTTP layers, and deployment and gateway security, all as observed at HTTP level;
- release artifacts.

**Excluded from my acceptance:** the frontend (`frontend/assets/**`, browser behaviour, F-01) and the browser leg of parity. These need a reviewer with no implementation contribution.

## 1. Provenance (checkpoint)

| Item | Value |
|---|---|
| Integration head (frozen for this checkpoint) | `0fe86211e76946513f86e1a1cc0e22e486a24f2f` (`v2/phase8-product-integration`) |
| Public deployment | `https://unspoken-relate.onrender.com`. `/api/1/version` reports `code_commit 0fe86211…` = head, bundle `phase8-synthetic-df0e73a5c10e-83e9fcd2551b`, judge fixture `df0e73a5…`, investigations fixture `445e6208…`, science release `synthetic-sci-s9` / registry `83e9fcd2…`. **No repository/deployment mismatch** |
| Contracts (deployed) | api `unspoken.api/1`, read `0.3-provisional`, product `0.1-provisional`, phase7 `0.1-provisional`, ingest `/1`, graph `unspoken-graph/7`, gateway policy `gateway-policy/0` |
| Hosting | `render.yaml`: one Docker web service, Starter plan (0.5 CPU, 512 MB), 1 instance, **no disk**, `autoDeploy: true` on the moving branch. `PUBLIC_DEMO=true`, `UNSPOKEN_MAX_SESSIONS=6`, `UNSPOKEN_TTL=3600` (idle seconds). Gateway: `frontend/staging/server.mjs` on `$PORT`; service on localhost |
| Native Relate | `relate-db==1.6.0` (`requirements-v2.txt`) |
| Review environment | macOS arm64, Python 3.14.0, relate-db 1.6.0. The local service was started from the pinned head with a bundle built by `tests/v2/make_phase8_bundle.py`; its bundle id is identical to the deployed one |
| Gate 3 relation | `fae6a2b` is **not a git ancestor** of the head, but `git diff fae6a2b 0fe8621 -- src/unspoken` shows the engine identical apart from: the new `http/`, `product/` and `service/` packages; `store/base.py` (+8, a new read-only `edges_to`); `trace/lineage.py` (EF-001); and `trace/api.py` (docstring). The G3-08 and G3-09 code is present |

## 2. EF-001: independent verification

**Diff** (`trace/lineage.py`): `sources()` adds `evidence_channels`, the channels reached through contributing roles other than `coverage`. `shared_ancestry` adds `shared_evidence_channels` and `shared_evidence_devices`. `overlap_status` treats a channel or device shared **only** through coverage as `shared_coverage_basis` instead of `known_shared_source`. The function never returns independence.

**Downstream** (`hypothesis/independence.py`, source):
- `interpret` upgrades **only** `no_known_overlap` to `verified_independent`, and only with a scoped verification.
- `groups` merges every pair that is not `no_known_overlap`.
- `independence_claimed` requires verification across all groups.

**Independent controls.** Probe `probes/ef001.py`, in-memory Relate, real engine at `0fe8621`:

| Control | Observed | Result |
|---|---|---|
| C1 shared original evidence (summary vs its own assessment) | `known_shared_evidence`; verification cannot upgrade it | PASS |
| C2 shared direct channel (kitchen D3 vs D4) | `known_shared_source` | PASS |
| C3 coverage-only overlap (kitchen D5 with zero detections vs D4) | `shared_coverage_basis`, `shared_evidence_channels: []` | PASS |
| C4 distinct direct sources (kitchen vs hall, same day) | `shared_coverage_basis` (they share the registry and coverage context); never independence | PASS (conservative) |
| C5 incomplete lineage | `independence_unknown` | PASS |
| C6a two channels, one device, evidence-bearing | `known_shared_source` | PASS |
| C6b device shared only via coverage | `shared_coverage_basis` | PASS |
| C6c shared placement or coverage records only | `shared_coverage_basis` | PASS |
| C7 verification over a coverage-basis pair | stays `shared_coverage_basis` | PASS |
| C7 verification over `no_known_overlap` | `verified_independent` (the only upgrade path) | PASS |
| C8 corroboration groups with a coverage-basis pair | one group; `independence_claimed: false` | PASS |

- **Developer tests reproduced** (not independent): `test_ef001_source_overlap`, `test_gate3_privacy`, `test_phase7_semantics`: 22 OK (log `logs/developer_tests_ef001_privacy_phase7.txt`).
- **Not done here:** the developer's targeted EF-001 mutant. The TRACE, graph-display and historical-receipt surfaces are not re-probed.
- **EF-001 disposition: PASS (engine).** No overlapping or unverified evidence is promoted to independence.

## 3. HTTP-level probes (local service from the pinned head, same bundle as deployed)

| Probe | Observed | Result |
|---|---|---|
| Own-household read (carer-1, home-a) | 200 | PASS |
| Foreign (home-b) vs nonexistent household | both `403 scope_not_granted`, identical | PASS |
| What-if operation schemas | 11 kinds: baseline, additive, scoped_removal, substitution, source_ablation, modality_ablation, horizon_replay, coverage_variation, context_variation, request_outcome, capability. 11 schemas | PASS |
| Privacy command by a non-resident | `403 privacy_command_needs_the_households_resident` | PASS |
| Command idempotency (resident withdraw) | first `applied`; same id and body → 200 (stored outcome); same id, different body → `409 command_conflict` | PASS |
| Session isolation | after session 1 withdrew consent: session 1 carer read `403 consent_withdrawn`; session 2 carer read 200 | PASS |
| Capacity (local max 4) | the over-capacity create returns `503 session_capacity`; deleting sessions frees slots | PASS |
| Contract negotiation | unsupported major → `406 unsupported_contract` with the supported list (public) | PASS |
| Session-less API read (public) | `401 session_invalid` | PASS |
| Metrics (public) | `404 "not available on staging"` with and without a token | PASS |
| Headers (public) | `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`; foreign-origin preflight → 405 | PASS |
| **D-03** evidence request naming a nonexistent recommendation (carer-3) | HTTP 200, `outcome: accepted`, `revision: completed`, **but** `revision_detail.request_effect = {applied: false, refusal: recommendation_not_found_in_scope}`, `note: request_not_opened` | PASS (engine and service disclose non-opening). See F4-02 |
| **D-12** science adoption, unauthorised (carer-1) vs authorised (sci-1) | **engine:** H5 `science_context.status` = `adoption_not_authorised:operation_not_granted` vs `applied`. **Command response:** identical for both (`accepted`, `completed`, no effect field) | Engine PASS. See F4-03 |

## 4. Public deployment

- **Status:** at every probe today (three attempts over the session), `/ready` returned `{"max_sessions": 6, "sessions": 6, "ready": true}` and `POST /api/1/session` returned `503 session_capacity`.
- **Not done:** no load or exhaustion was generated by me. Runtime probes of the public instance beyond the refusals in §3 are **BLOCKED** by capacity.

## 5. Findings register

| ID | Sev | Finding | Evidence | Requirement |
|---|---|---|---|---|
| **F4-01** | **P1** | **Public demo capacity can be monopolised.** Global capacity is 6 sessions with a 3,600 s idle TTL, while the gateway lets each visitor create 20 sessions per 10 minutes (`RATE_SESSIONS_PER_10MIN` default 20 in `frontend/staging/server.mjs`). One visitor, or a few abandoned tabs or non-browser clients, can hold every slot for up to an hour. Observed live: 6/6 and `503 session_capacity` for every new visitor throughout this review | `/ready`, `POST /api/1/session` outputs §4; config `render.yaml`, `server.mjs:21-23` | R45 resource limits; §9 public access and session capacity |
| F4-02 | P2 | D-03 command response reports `outcome: accepted`, `revision: completed` for a request the engine did not open. The non-opening is only in `revision_detail.request_effect` / `note`. Any client keyed on top-level fields would present success. `refusal_source: "revision_log_this_process"` suggests the effect is reconstructed from the in-process log, so it may not survive a restart (not tested) | §3 D-03 | §7 D-03, R44 |
| F4-03 | P2 | D-12 command response is identical for authorised and unauthorised adoption. The refusal is visible only through a later hypotheses read | §3 D-12 | §7 D-12, R44 |
| F4-04 | P2 | `/ready` reports `ready: true` at full capacity, while `POST /session` fails `503` | §4 | R45 health |
| F4-05 | Advisory | `trace/api.py` `investigation_findings` lost the G3-05 `as_of` clarification in the integrated code (the docstring is shortened again) | `git diff fae6a2b 0fe8621 -- src/unspoken/trace/api.py` | G3-05 documentation |
| F4-06 | Advisory | The deployment auto-deploys the moving integration branch; sessions are in memory and lost on every deploy or restart (ephemeral, no disk). This matches the documented design; it is not durability | `render.yaml`, `run.sh` | §9 restart, durability disclosure |

## 6. Acceptance matrix (checkpoint 1)

| Requirement | Status |
|---|---|
| Provenance (§2 of the brief) | PASS |
| EF-001 (§5) | PASS (engine); mutant review and display surfaces NOT_TESTED |
| R34 contract evolution | Partial PASS (406, version provenance) |
| R37 authorisation, R38 idempotency | PASS at HTTP level for the probes above |
| R39 concurrency | NOT_TESTED |
| R40 graph queries | NOT_TESTED (operations listed: 10) |
| R41 science runtime | Partial (D-12 engine PASS; F4-03) |
| R42 What-if (11) | Schemas PASS; execution NOT_TESTED this checkpoint |
| R43 deployment | Partial (provenance PASS; Linux evidence not inspected) |
| R44 four-way parity | **Excluded for the browser leg (reviewer conflict)**; engine and HTTP partial |
| R45 recovery and observability | **FAIL (F4-01)**; F4-04 |
| D-04 research investigations, D-10 retraction live, F-01 | NOT_TESTED (F-01 excluded: frontend) |
| 18 capabilities end to end | NOT_TESTED this checkpoint |

## 7. Remaining dependencies

1. **Owner:** assign an independent reviewer for the frontend and the browser parity leg.
2. **Claude Code:** route F4-01 (P1) and the P2 findings.
3. **This reviewer, next checkpoint:**
   - R36/R39 concurrency and restart;
   - R40 graph operations at HTTP level;
   - What-if execution for all 11 kinds over HTTP;
   - D-04 and D-10 over HTTP;
   - the 18-capability HTTP inventory;
   - deployment Linux evidence.
4. A frozen final candidate from the owner before any final verdict.

**Status at checkpoint 1: not acceptable as is (open P1 F4-01).** The review continues.

---

# Checkpoint 2 (2026-12-11)

**Target for executed results:** `0fe86211e76946513f86e1a1cc0e22e486a24f2f`, the local service from the pinned head (bundle `phase8-synthetic-df0e73a5c10e-83e9fcd2551b`, identical to the deployment at the time).

**New head during the review:** `f62f3c85d28d37360d41b12d0362c90ce5afacd7`, now deployed. The impact analysis is in §C2.9.

## C2.1 Component-level independence

Method: `git log` and `git blame` per path at the head, checking the `Generated with [Devin]` commit marker.

| Component | Authorship | My review status |
|---|---|---|
| `src/unspoken/{http,product,service}/`, `deploy/`, `render.yaml`, `tests/v2/make_phase8_bundle.py` | No Devin-marked commit (Claude Code) | Independent |
| Engine (`trace/`, `store/`, …) since Gate 3 | Claude Code (EF-001, `edges_to`); earlier Gate 1/2 review fixes of mine are accepted under their gates | Independent for the Phase 8 delta |
| `frontend/staging/server.mjs` (public gateway) | **Mixed:** 60 of 137 lines blame to `b18fb26` (Devin session 2); rate-limit and public-demo lines to Claude Code (`7593db6`) | Reviewed for the Claude-authored policy (F4-01); the base proxy and authentication code is excluded |
| `frontend/assets/**`, browser behaviour, F-01, browser parity | This session (`frontend/assets/platform/`) and Devin session 2 (product views) | **Excluded** (separate reviewer) |

## C2.2 Capability inventory (HTTP, per actor)

Probe `probes/inventory.py` and `probes/inv2.py`.

- `GET /capabilities`: all reads, commands and operations implemented (`not_implemented: []`); 10 graph operations; 11 What-if kinds.
- `GET /capabilities/availability`: the 18 capabilities are reported per actor as authorised, eligible and implemented, with `eligible_parts`.
- Every capability is implemented and refuses other households (carer-b on home-a: `403 scope_not_granted`).
- Composite capabilities need more than one role:
  - memory (approval: clin-1);
  - acquisition (request plus execute);
  - science_reasoning (adoption: sci-1);
  - research (registry and What-if plus `label_audit`, which only scorer-1 holds).
- **No single actor is fully eligible for `acquisition` or `research`.** The report correctly shows the eligible parts, so this is by design, but the product must present it as role-split rather than unavailable (Advisory F4-10).

## C2.3 What-if, all 11 operations (independent runtime)

- **HTTP** (`probes/whatif_http.py`, log `logs/whatif_http_0fe8621.log`):
  - `baseline`, `additive`, `scoped_removal`, `substitution`, `source_ablation`, `modality_ablation`, `horizon_replay` (`reconstructed_replay`), `coverage_variation` and `context_variation`: all `reported`, isolation journal, notifications, queue and store all true, and the authoritative reads (memory objects, self-audit) byte-identical before and after.
  - `request_outcome`: **HTTP 500 `internal_error`** (server log: `TimeoutError`).
  - `capability` and the negative controls in the same run were invalidated, because my session expired mid-run under the then-absolute TTL (see F4-08).
- **Service rerun** in a fresh session (`probes/ro.py`, log `logs/whatif_service_rerun_0fe8621.log`): `request_outcome` and `capability` `reported`, authoritative state unchanged.
- **Negative controls:**
  - substitution of a nonexistent record → `refused substitution_target_not_found`;
  - capability adding an observation → `refused operation_schema_violation`;
  - unknown kind → `refused unknown_operation`;
  - another household's actor → `403 scope_not_granted`.
- **Result:** 11/11 execute correctly. The HTTP 500 came from the service's fixed 120 s owner-thread call timeout (`service/host.py:106`) on a long What-if under concurrent load → **F4-09**.

## C2.4 Graph operations (HTTP, `probes/graph_http.py`)

- `lineage` (123 nodes / 348 edges, complete), `expand`, `dependants`, `shared_ancestry`, `version_history`, `observability_path`, `revision_compare`, `historical_compare` and `scientific_context`: all HTTP 200.
- Another household's id and a nonexistent id: identical `404 not_found_in_scope`.
- **`hypothetical_diff`: always HTTP 500.** Reproduced through the service: `TypeError: ProductAPI.graph() got multiple values for argument 'operation'` (`service/app.py:459` passes the body as `**b`, and the required body key `operation` collides with the positional parameter `ProductAPI.graph(grant, scope_id, operation, **p)`) → **F4-11 (P1)**.

## C2.5 Concurrency and restart (R36/R39)

- **Concurrent reads:** 16 parallel reads across two sessions: all 200 (0.4 s).
- **Concurrent idempotency** (persistent mode): one command id sent 4× concurrently → one original and three `repeated_request: true`; journal unchanged by the repeats. Sequential repeat → `repeated_request: true`. `probes/conc2.py`.
- **SIGKILL drill** (persistent mode, `--data`):
  - resident withdrawal applied, then `kill -9`, then restart;
  - `/ready` shows `recovery: {reopened: true, in_flight_changes_requeued: 0, intents_abandoned: []}`, 111 journal entries;
  - the withdrawal persisted (carer read still `403 consent_withdrawn`).
  - **PASS** (`probes/persist.py`).

## C2.6 D-04 and D-10 (HTTP)

- **D-04:** in the `investigations` scenario, all four research kinds (`multi_week_trend_review`, `seasonal_baseline_comparison`, `sensor_health_log_review`, `cross_sensor_consistency_check`) are `executable_now`. **Execution, results recording and authorisation of the execute lifecycle are not yet run by me** (NOT_TESTED).
- **D-10:** after an authorised adoption (sci-1) of each scenario's release:
  - judge (`synthetic-sci-s9`): H5 `blocked_promotions = [baseline_replacement, diagnosis]`, boundary `S9:product_constraint:motion_pir@1` enforced;
  - retraction scenario (`synthetic-sci-s9-retraction`): `blocked_promotions = []`, no enforced boundary.
  - Current applicability is therefore correct. The retracted boundary is not listed under the hypothesis's `science_context` (no `retracted_boundaries` key there); whether it is surfaced elsewhere (recommendation, receipt) is not checked → Advisory F4-12. Pinned receipts are not re-probed.

## C2.7 EF-001 targeted mutants (independent)

- The developer's P8M40 has **no published definition or log**: only "P8M40 caught" in `backend-contract.md:427` and the commit message. Not verifiable.
- **My own three mutants** of `trace/lineage.py`, each on a full copy of the tree, with a check that the mutated module is the one loaded (`probes/ef_mut.py`, log `logs/ef001_targeted_mutants_0fe8621.log`):

| Mutant | Developer tests (`test_ef001_source_overlap`) | My controls |
|---|---|---|
| EFM1 evidence-bearing shared channel ignored | caught (failures=1) | C2/C3 unchanged (my controls do not discriminate this one) |
| EFM2 coverage counted as evidence-bearing | caught (failures=1) | C3 → `known_shared_source` (caught) |
| EFM3 coverage-basis pair reported as `no_known_overlap` | caught (failures=2) | C3 → `no_known_overlap` (caught; this is the unsafe direction, as a verification could then upgrade the pair) |

**EF-001: PASS** (engine plus mutants). Display surfaces stay with the frontend reviewer.

## C2.8 Linux and artifacts

- **Linux:** GitHub Actions `phase8-linux` succeeded on `ubuntu-24.04` (x86_64) and `ubuntu-24.04-arm` (image build plus `verify-linux.sh`: native store round trip, store suite, Phase 8 suite with SIGKILL drills, Gate 3 tests) at `2cfd6e6` (run 48861309241).
  - `2cfd6e6` is an ancestor of the head, but `http/server.py`, `service/{app,bundle,host}.py` and `trace/lineage.py` changed since. **Linux evidence for the review head is missing** (dependency).
- **Artifacts:** both releases re-downloaded: `judge-corrected.1` `1f0e377c…acdeaa` → `fae6a2b`; `phase7-rc.1` `c9ca4571…dcb4a` → `933cfae`. Unchanged since the full verification in the Gate 3 report (`2884457`).

## C2.9 New head `f62f3c8`: impact

- **Commits:** `9f37df0` "F4-01 first relief: idle session TTL; …; truthful approval effect" and `f62f3c8` (README).
- **Changes:**
  - `service/app.py`: `s.expires = max(s.expires, now + ttl)` on use, so the TTL is now idle;
  - `render.yaml` and the staging Dockerfile: 12 sessions, TTL 900;
  - `server.mjs`: banner only;
  - frontend files (excluded).
- **Affected checkpoint results:** F4-01 and F4-08 (re-checked below); the D-12 effect (the frontend "truthful approval effect" is out of my scope). All other results above concern unchanged code and carry forward.
- **F4-01 status at `f62f3c8`:** relieved, not resolved. Capacity 12, idle TTL 900 s. The gateway still allows **20 new sessions per visitor per 10 minutes** (`RATE_SESSIONS_PER_10MIN` default unchanged), more than total capacity: a single visitor can still fill every slot and hold it with periodic use. Public `/ready` after redeploy: 0/12.

## C2.10 Findings register (updated)

| ID | Sev | Status | Summary |
|---|---|---|---|
| F4-01 | P1 | **Open (relieved at `f62f3c8`)** | Per-visitor session allowance (20 per 10 min) exceeds global capacity (12); one visitor can monopolise the demo |
| F4-02, F4-03, F4-04 | P2 | Routed (open) | Command responses mask non-opening and non-authorisation; `/ready` true at capacity |
| F4-05 | Advisory | Open | G3-05 `as_of` docstring lost |
| F4-06 | Advisory | Disclosed | Ephemeral sessions lost on restart. Persistent mode recovers correctly (C2.5), but the deployment uses ephemeral mode with no disk |
| **F4-08** | P2 | **Resolved at `f62f3c8`** (source) | Session TTL was absolute (`expires = t + ttl` at creation), contrary to the documented idle timeout; sessions expired mid-use |
| **F4-09** | P2 | Open | A long What-if (over 120 s under load) exceeds the fixed `host.call` timeout and surfaces as `500 internal_error`, not a typed 503 or 504 |
| **F4-10** | Advisory | Open | `acquisition` and `research` are eligible for no single actor (role-split); the UI must not present them as unavailable |
| **F4-11** | **P1** | **Open** | `POST /api/1/graph/hypothetical_diff` always fails with 500 (`TypeError`, `service/app.py:459` kwargs collision). One of the 10 required graph operations is unusable |
| **F4-12** | Advisory | Open | Retracted boundary not surfaced in the hypothesis `science_context` (applicability itself is correct) |

## C2.11 Acceptance matrix (delta)

| Requirement | Status |
|---|---|
| 11 What-if operations (R42) | PASS (service); HTTP leg affected by F4-09 |
| Graph operations (R40) | **FAIL (F4-11)**; 9/10 PASS, privacy PASS |
| R36/R39 concurrency and restart | PASS (local, ephemeral and persistent) |
| R38 idempotency under concurrency | PASS |
| D-04 | Readiness PASS; execution NOT_TESTED |
| D-10 | Current applicability PASS; historical and pinned NOT_TESTED |
| D-12 | Engine PASS; response contract F4-03 |
| EF-001 | PASS (engine and independent mutants); P8M40 unverifiable |
| R43 Linux | Evidence at ancestor `2cfd6e6` only: **dependency** |
| Artifacts | PASS (unchanged) |
| Frontend, F-01, browser parity | Excluded (conflict) |

**Status: not acceptable** (open P1 F4-01 and F4-11). Next checkpoint: D-04 execution lifecycle, D-10 historical and pinned receipts, F4-01 and F4-11 re-verification when corrected, and Linux evidence at the frozen candidate.

---

# Checkpoint 3: competition candidate `68800bd71256b9a42677e801a206d3b06eefff92` (2026-12-11)

## C3.0 Process incident (disclosed)

One of my first gateway probes ran on port 4199, which was already bound by a process I had not started (`node staging/server.mjs`, PID 45926, started 17:25, most likely the owner's local recording gateway).
- My own gateway failed to bind (`EADDRINUSE`), so the first `gw.py` run (about 10 session creates and deletes) went to **that** process.
- Every session token I received was ended immediately (`DELETE /session`). I sent no other commands to it, and it is still running, untouched.
- Those results are void. All gateway results below come from my own gateway on port 4291 in front of my own service on port 8799. Neither the public demo nor production was used.

## C3.1 Candidate provenance and change scope

- `68800bd` is on `v2/phase8-product-integration`. Its commit carries no Devin marker.
- **Changes since `f62f3c8`:**
  - `http/server.py`, `service/app.py` and `service/host.py`;
  - `frontend/staging/server.mjs` and `deploy/staging/run.sh`;
  - `product/api.py` and `product/manifest.py`;
  - `trace/api.py` (docstring);
  - **`hypothesis/engine.py`** (adoption rule extracted into `adoption_refusal`; the logic is moved unchanged, by diff reading);
  - tests: `test_gate4_corrections.py` (new) and `test_phase8_service.py`.
- **Gate 3 does not carry over** to `hypothesis/engine.py`. The extraction is behaviour-preserving by inspection, and D-12 behaviour was re-verified at runtime below.
- **Environment:** isolated local service built from `68800bd`, bundle `phase8-synthetic-df0e73a5c10e-83e9fcd2551b`, `--trust-gateway`, max 6. Gateway: `frontend/staging/server.mjs` on 4291, `PUBLIC_DEMO=true`.

## C3.2 Correction verification

| Finding | Independent observation | Disposition |
|---|---|---|
| **F4-01** (P1) | **Service** with valid gateway keys: visitor A third create → `429 visitor_session_limit`; fourth session on one network → `429 network_session_limit` (`retry_after` given); another network admitted; `replace_own` ends only the caller's own least recently used session. **Gateway (own instance):** a cookieless client spoofing `X-Unspoken-*` headers: the headers are dropped (the gateway sets its own network-keyed visitor id), so the third create → `429`; extra cookieless "browsers" from one address share the network visitor → `429`. `/metrics` → 404. **Service without gateway keys** (direct, as configured only behind the localhost gateway): no per-visitor quota (6 creates → 6 × 200, then `503 session_capacity`). This is accepted only because `--trust-gateway` refuses a non-localhost bind | **Resolved** at the service and gateway policy level. Limitations: (a) per-network = `max_sessions // 2` (6 of 12 deployed), so two networks can still fill the demo; (b) many visitors behind one NAT share 6 sessions; (c) quotas depend on the gateway; (d) the base proxy code of the gateway (Devin session 2) is outside my independence |
| **F4-02** (P2) | Evidence request naming a nonexistent recommendation → command `result: "refused"`, `effect: {status: refused, reason: recommendation_not_found_in_scope, source: revision_log_this_process}` | **Resolved** (top-level `result`). The source is still the in-process log; after a restart the documented answer is `unknown`/`not_recorded` (not re-tested here) |
| **F4-03** (P2) | Adoption by carer-1 → `effect {status: refused, reason: adoption_not_authorised:operation_not_granted, source: engine_rule}`; by sci-1 → `effect {status: applied}` | **Resolved** |
| **F4-04** (P2) | `/ready` at capacity: `ready: true, serving_existing_sessions: true`, `admission: {accepting_new_sessions: false, reason: session_capacity, retry_after_seconds: …}`; create → `503 session_capacity` | **Resolved** (readiness and admission separated) |
| **F4-05** | The `investigation_findings` docstring has the `as_of` clarification again | **Resolved** (source) |
| **F4-09** (P2) | With `call_timeout` forced to 0.5 s, a What-if raises `OperationTimeout` (HTTP 503 `operation_timeout`); the same session serves a read afterwards | **Resolved** |
| **F4-11** (P1) | `POST /graph/hypothetical_diff` → 200, `status reported`, `result_kind baseline`, isolation all true (positional-only `operation` in `ProductAPI.graph`) | **Resolved** |

**Developer tests reproduced** (not independent): `test_gate4_corrections`: 18 OK, 3 min 32 s (log `logs/developer_test_gate4_corrections_68800bd.txt`).

## C3.3 Remaining requirements executed

- **D-04 (full lifecycle, HTTP, `investigations` scenario).** Run at `f62f3c8`; the `hypothesis/engine.py` change in `68800bd` touches only adoption, so this carries forward by diff. Probe `probes/d04.py`.
  - Each of the four research kinds: request (carer-3) → `REQUESTED`, accept (inst-2) → `ACCEPTED`, execute (analyst-1) → `FULFILLED`. 4 findings, all `current`, `is_new_evidence: false`, fit for current use.
  - Execution by carer-1 → refused `actor_not_authorised:operation_not_granted`.
  - "Fulfil" with supplied evidence → refused `investigation_is_fulfilled_by_execution`; the request stays `ACCEPTED`.
  - **PASS.**
- **D-10 (HTTP, `68800bd`).** Probe `probes/d10r.py`. The judge release (`synthetic-sci-s9`): H5 receipt pinned to that release, S9 boundary listed, `contributes: false`; `inference_check` diagnosis and baseline_replacement → `allowed: false, prohibited_by_product_constraint`. The retraction release (`synthetic-sci-s9-retraction`): receipt pinned to the retraction release, no boundary; `inference_check` → `allowed: true, reason: not_named_by_any_constraint` for **diagnosis** and baseline_replacement → **F4-13**.

## C3.4 New finding

| ID | Sev | Finding |
|---|---|---|
| **F4-13** | **P1 (epistemic; owner may rule)** | In the public `retraction` scenario, `GET /read/inference_check?modalities=motion&property=presence&promotion=diagnosis` answers **`allowed: true`** ("not_named_by_any_constraint"). The only protective constraint (S9) is retracted, and no other constraint prohibits a diagnosis from household motion. The engine has no diagnosis construct, so nothing is inferred. But the product API states that motion may establish a diagnosis, which contradicts §10 (no unsupported clinical claims) and the retraction acceptance criterion ("unless a separate valid constraint requires the same restriction"). **Proposed acceptance criterion:** clinical promotions (at least diagnosis and baseline replacement) stay prohibited by a non-retractable product rule, or the retraction fixture keeps an independent constraint; the response then names the remaining basis. Owner decision on which |

## C3.5 Still open or not covered

- **R43 Linux:** GitHub Actions shows no run at or after `2cfd6e6` (latest runs: `2cfd6e6`, `4275113`, `d34744b`). **No Linux evidence for `68800bd`.**
- **The deployed instance** was not probed for this candidate (owner instruction: do not occupy public sessions). Deployment provenance for `68800bd` is therefore unverified by me.
- F4-06 (ephemeral runtime) and the advisories F4-10 and F4-12 remain disclosed.
- Frontend, F-01 and browser parity: excluded (conflict). The separate reviewer is pending.

## C3.6 Findings register (current)

| ID | Sev | Status at `68800bd` |
|---|---|---|
| F4-01 | P1 | Resolved (limitations listed) |
| F4-02, F4-03, F4-04, F4-09 | P2 | Resolved |
| F4-05 | Advisory | Resolved |
| F4-06 | Advisory | Disclosed limitation |
| F4-08 | P2 | Resolved (`f62f3c8`) |
| F4-10, F4-12 | Advisory | Open |
| F4-11 | P1 | Resolved |
| **F4-13** | **P1** | **Open** |

## C3.7 Status

**Gate 4: NOT_ACCEPTED.** Blocking or outstanding:
1. F4-13 (or an owner ruling);
2. Linux evidence at the frozen candidate;
3. deployment provenance of the frozen candidate;
4. the independent frontend, F-01 and browser-parity review;
5. an owner-frozen final candidate.

All other in-scope corrections verified.
