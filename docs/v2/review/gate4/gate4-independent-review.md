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
