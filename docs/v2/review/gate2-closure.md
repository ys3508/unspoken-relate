# Gate 2 closure: integration of the independent review, owner directions, verification

Branch `v2/gate2-integration`, started at Devin's final review commit `c7ee031` (on the frozen Gate 2 target `7c6bbd3`), so the review's commits and provenance are kept unchanged. Synthetic data only. The hidden UIB material was not accessed.

## 1. Devin's fixes, checked against the source

| Finding | Fix (Devin) | Checked here | Kept |
|---|---|---|---|
| G2-C15 (P0) required work completed as `no_handler` | `revision._request`: a grant completes (`grant_recorded`); any other request, care event or verification no extension takes raises, so it fails and stays open | Read the change and the worker's failure path (`queue_fail` → `failed` after MAX_ATTEMPTS, dependants marked stale, pending reads withhold). The exception is now the named `HandlerUnavailable(LookupError)`, so the recovery path below can tell a missing handler from a real error. Devin's mutant was re-anchored to that line; its meaning is unchanged | Yes, with the rename |
| G2-T09 (P2) public `ReadAPI` receipts had no care engine | `fitness()`/`receipt()` take `care=`; `ReadAPI.receipt` passes it; `mem.care` kept as fallback | Read the change. `test_gate2_review` passes | Yes, unchanged |

Devin's 7 tests and 2 mutants are kept.

## 2. Owner directions implemented

1. **Parked work recovery** (`observability/recovery.py`, `Store.queue_requeue`/`queue_note`):
   - **Who:** an operator requeues one parked change at a time. They must hold the synthetic operation `requeue_change` for the change's household, effective and known at that moment.
   - **What qualifies:** only retryable failures. That means `HandlerUnavailable`, or a temporary execution failure (timeout, connection, broken pipe, interrupted). Contract, schema, authorisation and data errors are refused as `not_retryable:<code>`.
   - **What is kept:** the change id, kind, subject and journal position. Only the status and attempt count are reset.
   - **Audit:** every attempt, granted or refused, is appended to the queue row's `requeue_log` with operator, reason, time, error, attempts and outcome.
   - **Idempotent:** requeueing a change that is not parked does nothing.
   - **No blind requeue on restart:** `Store.open` still requeues only `in_flight` changes.
   - **Limitation:** the log is operational store state, not a journal record. A journal rebuild recomputes everything and has no parked work.
2. **Reopening** (`lifecycle.reopen_evidence`, `REOPEN_RULE`). A closed case reopens only for exact evidence versions that meet both conditions:
   - they are in the new decision's basis but were not in the case's basis;
   - their journal position (`knowledge_seq`) is after the case's closure horizon.

   Recorded time and event time are not used, and neither is `available_at` alone. The consequences:
   - A replay of known evidence is an ingest duplicate, and so reopens nothing.
   - A recomputation of evidence known at closure has no later journal position, so it reopens nothing.
   - Late-arriving evidence reopens the case, even when it was available before the closure. So does a correction, which is a new version.
   - A basis version without a journal position counts as new. This is conservative: a safety case is never kept closed on missing provenance.

   The reopening version records the rule and the evidence ids.
3. **Unresolved urgent verification.** An urgent case becomes `UNRESOLVED` in three situations:
   - a verification covers less than the case;
   - a new `inconclusive` outcome is recorded on the full scope;
   - a lapse.

   The case keeps `unresolved_reason` and the obligation `urgent_verification_outstanding`. It also carries `escalation_rule_pending` when the policy has no escalation route. Under synthetic-care **0.2** two further steps are allowed:
   - an authorised `follow_up_verification` returns the case to `VERIFYING`;
   - an authorised `escalate` (operation `escalate`) queues one sandbox notification per escalation role the policy names, while the case stays `UNRESOLVED`. Nothing is sent, and no real emergency route exists.

   Under 0.1, escalation is refused with `no_escalation_rule_in_policy`.
4. **Notification acknowledgement** stays separate from care acknowledgement. There is no change here; `apply_notification_event` never moves a case.
5. **Administrative cancellation** (`administrative_cancel` → `CANCELLED_ADMINISTRATIVELY`, synthetic-care 0.2 only). All of the following are required:
   - **Authority:** the operation `cancel_administratively`.
   - **Reason:** one listed by the policy: `confirmed_duplicate`, `test_case` or `incorrectly_attributed`.
   - **Evidence:** `evidence_ids`, which must be exact version ids that exist in the same household. Another household's id reads as not found and discloses nothing.
   - **Contract:** the ingest contract requires the reason and the evidence.

   An administrative cancellation is never `RESOLVED`. It carries no obligation and records `cancel_reason` and `cancel_evidence_ids`. Two cases stay refused:
   - an automatic `policy_cancel` of `URGENT_VERIFY`;
   - cancelling a `RESOLVED` case.

   If a newer decision still recommends the class, a successor case opens. This is fail-safe, as for the other permanent closures.
6. **Placement verification:** already required a matching placement, channel, room, method, validity time and knowledge time, plus a verifier holding `verify_placement`. A new test pins that an `installer` role without the operation does not verify. Physical placement remains separate from sensing coverage, which the observability layer assesses.

**Policy versioning.** synthetic-care **0.1** is unchanged and keeps its published hash: the new policy fields are listed only when set. **0.2** = 0.1 plus `escalation` and `admin_cancel`. These are synthetic development values, not care policy.

**Schema and contract changes.**
- Graph schema `unspoken-graph/4`, which adds the new case fields and state. Synthetic stores rebuild from the journal.
- Ingest:
  - care events `follow_up_verification`, `escalate`, `administrative_cancel`;
  - outcome `inconclusive`;
  - optional `evidence_ids`, of a new field type `idlist` (exact version ids);
  - operations `escalate`, `cancel_administratively`, `requeue_change`.
- The read schema 0.2 gains the state and the fields. The contract id is unchanged, and the change is listed for Codex in `frontend-read-contract.md`. The UNRESOLVED urgent obligation string was renamed.

### Lifecycle questions Q1–Q9 after these directions

| Q | Status |
|---|---|
| Q1 verification deadlines per class | **Open.** No time value is invented; a lapse is an explicit event |
| Q2 escalation after an urgent lapse or unresolved outcome | **Partly decided.** Authorised synthetic escalation to policy-named sandbox roles only. Who is escalated to, through which channel and how often remain open |
| Q3 which outcome sources may resolve which class | **Open** (synthetic: a resident's own report does not resolve URGENT_VERIFY) |
| Q4 what evidence is material for reopening | **Decided for synthetic development:** new evidence versions after the closure horizon, including corrections. Relevance is the policy's basis for that class |
| Q5 how late reopening evidence may arrive | **Open.** No time limit is applied |
| Q6 escalation of ACKNOWLEDGED cases without verification | **Open** |
| Q7 notification acknowledgement as care acknowledgement | **Decided:** never automatic; separate events |
| Q8 cancellation of URGENT_VERIFY | **Decided:** a policy cancellation stays refused. Administrative cancellation is allowed only under the reviewed conditions above |
| Q9 erasure versus case history audit | **Open.** Erasure removes the household's case history entirely; no compliance claim is made |

## 3. Coverage of the areas the review did not execute

| Area | Existing assertions (file::test) | Added here (`test_gate2_closure.py`) | Remaining gap |
|---|---|---|---|
| T01 exact-version lineage | `test_trace` selective invalidation (`receipt_id` and superseded fitness); `test_care` historical decision read | `test_t01_an_old_decision_keeps_the_exact_earlier_input_version`: after a correction, the old decision's lineage names `@1` only, the new one names `@2` | — |
| T04 cross-household disclosure | `test_trace` receipt refused (`scope_not_granted`); `test_care` care read refused | `test_t04_...`: `lineage` and `shared_ancestry` refused, and the error text carries no id or channel of household A | — |
| T05 erasure-aware receipts | `test_trace` erased household refused; the other household's receipt carries no `home-a` and its reproducibility is downgraded; withdrawn consent refused | — | The `erased_inputs` / `not_reproducible:evidence_erased` path needs a derived object with inputs from two households, which the engines never build (every derived object is single-household). Not testable without a synthetic cross-household fixture: recorded as unexecuted |
| T06 shared ancestry | `test_trace` shared versus separate channels | — | `lineage_complete is False ⇒ independent_direct_sources False` is not asserted. The Phase 6 branch reads `independent_direct_sources` only as "no known overlap" (recorded for Phase 6 reconciliation) |
| C07 approval revocation | `test_care` ApproverAuthority (revoked, no grant, operation); `test_memory` m06, m16 (exact candidate, revised candidate not auto-approved); `test_gate1_review` r06–r08; `test_gate2_review` authority counterexamples | `test_c07_an_expired_grant_does_not_authorise` | — |
| C09 decision provenance | `test_care` exact input versions in the receipt, policy id and status, horizon | `test_c09_...`: `policy_hash` equals the published policy hash; `horizon_breaches == []`; derived inputs are exact versions | — |
| C10 revision fan-out | `test_care` late evidence revises only dependants; placement verification; `test_gate2_review` correction and late verification | `test_c10_...`: a care event and a new grant do not revise the decision; a relevant observation does | No per-kind matrix for coverage and context facts (covered at the memory layer by `test_memory` m11/m12) |
| C13 refused-command audit after restart | `test_care` refused acts recorded; rebuild test (applied events only) | `test_c13_a_refused_act_is_the_same_after_rebuild` (file store) | — |
| E1 erasure of new labels | `test_care` erasure (file store, 7 labels, store bytes); `test_closure` requests; `test_observability_review` mechanism | `test_e1_...` (file store): every care label, including `Outcome` and the care `MonitorRequest`, is non-empty before erasure and empty after; the signal's key is absent from the store and the journal bytes | — |
| X01–X03 schema and contracts | `test_contracts` JSON Schema in sync; `/1` store refused | `test_x01_...`: a `/3` store is refused by name; ingest rejects an administrative cancellation without evidence | No negative tests for every new enum (positive acceptance only) |
| R1 read-schema validation | `test_trace.ReadContractExamples` (hand-written checks; no `jsonschema` dependency) | `test_the_read_schema_lists_every_case_state` | Full `$defs` validation needs a `jsonschema` dev dependency, which was not added |
| F1 file-backed interruption | `test_observability_review` kill (observation layer); `test_closure` interrupted worker; `test_store` queue restart | `test_f1_a_kill_inside_a_care_pass_is_recovered_once` (`_care_child.py`, real process): the decision reads `pending_revision` after the kill, exactly one new decision version after recovery, and nothing left to do | — |

## 4. Verification (one machine, one heavy job at a time)

Commits: `9869be9` holds the frozen integration code. `871107f` follows it and changes tests, the memory demo and the saved demo output only, with no product code under `src/` other than `memory/demo.py`.

| Check | Commit | Backend | Command / scope | Result | Wall clock |
|---|---|---|---|---|---|
| Full V2 regression | `9869be9` | in-memory Relate. Tests pinned with `@S.file_store` use files | `UNSPOKEN_TEST_STORE=memory python -m unittest discover -s tests/v2` | **345 tests, OK** | 574 s, 1 process |
| Persistent store | `9869be9` | file Relate | `python -m unittest test_store` with no memory flag | 30 tests, OK | 39 s |
| File-backed checks in the suite | `9869be9` | file Relate | care erasure, rebuild and kill; Gate 2 C13, E1, X01 and F1 (a real process killed inside a care pass); observability kill; closure interruption | inside the 345, all OK | — |
| Observability demo | `9869be9` | file Relate | `python -m unspoken.observability.demo` | exit 0, byte-identical to the saved output | — |
| Memory demo | `871107f` | file Relate | `python -m unspoken.memory.demo` | exit 0. Before the fix it exited 1 at step 4 on `9869be9` **and on Devin's `c7ee031`**: the approval lacked the `approver_id` Phase 5 requires. The demo now journals a synthetic grant first. The saved output differs in that one line | — |
| Read examples | `9869be9` | in-memory Relate | `make_trace_examples.py` | 26 regenerated. They differ only in the schema id (`/4`) and computation times. The 0.1 policy hash is unchanged (`54806e94…`) | — |
| Read schema | `9869be9` | — | `test_trace.ReadContractExamples` and `test_the_read_schema_lists_every_case_state` | OK. Hand-written checks, not full JSON Schema validation, because `jsonschema` is not installed | — |
| Closure tests after the assertion fix | `871107f` | in-memory Relate (and files where pinned) | `test_gate2_closure` | 23 OK | 53 s |
| Targeted mutants G2-C15, G2-T09 (Devin) | `9869be9` | in-memory Relate | `mutation_check.py . --targeted --only G2` | 2/2 caught by failed assertions | in the 10-mutant run below |
| Targeted mutants G2-D1…D5 (new, 8) | `9869be9` | in-memory Relate | same run | 4 caught and 4 error-only. The full suite was run for the 4, and they were still error-only: in each, a test indexed a field the wrongly accepted case lacks (`KeyError`), or requeue raised on a missing grant. These were test defects, not product defects | 10-mutant run: ~45 min with 2 workers, including the full-suite escalations |
| Same 8 after the assertion fix | `871107f` | in-memory Relate | `mutation_check.py . --targeted --only G2-D` | **8/8 caught by failed assertions**, 0 missed, 0 invalid, 0 error-only | 205 s, 2 workers |
| Release screen | `871107f` | — | `screen_release.py` over src, tests/v2, schemas, docs/v2/{review,trace,care} | 0 findings | — |
| V1 | `871107f` | — | `verify_public.py` with the research venv | PASS 21, "PUBLIC LEVEL-1 CHECKS PASSED" | — |
| Locked files | `871107f` | — | SHA-256 of every `RELEASE_MANIFEST.json` entry, and `git diff 2cd3bc3` over those paths and the manifest | 236/236 match, empty diff, manifest `073f9b55…` | — |

**Carry-forward.**
- **Not rerun:** the 95 Gate 1 mutants, the 10 TRACE mutants and the 13 Care mutants, which Devin reran on committed code.
- **The 13 Care mutants:** the files they mutate changed here (`care/engine.py`, `care/lifecycle.py`). An anchor check of all 128 mutants found exactly one stale anchor: **CARE closed case never reopens**, because the reopening code was rewritten. It was re-anchored to the same mutation (never reopen) on the new rule and rerun targeted on `871107f`, with only `mutation_check.py` uncommitted: caught by `test_care.Revision.test_new_material_evidence_reopens_a_resolved_case` (154 s). The other 12 anchors match unchanged code, and their catching tests are unchanged and pass in the full regression. Their carry-forward rests on that; they were not rerun. All 128 anchors now occur exactly once.
- **The suite after the fix:** the full regression ran on `9869be9`. `871107f` changes only assertion forms in `test_gate2_closure`, which was rerun (23 OK).

During the 10-mutant run, the memory demo file was edited in the working tree. No test imports the demo or its output, so the mutant results are unaffected.

## 5. Recommendation

**Gate 2: PASS WITH DOCUMENTED NON-BLOCKING LIMITATIONS**, pending owner acceptance. Both blocking findings from the review are integrated (G2-C15 P0, G2-T09 P2). The owner directions are implemented and tested, and every area the review left unexecuted has an assertion or a named gap. The final regression, persistent tests, targeted mutants, release screen, V1 and locked files all pass.

Non-blocking limitations:
- **T05:** the cross-household `erased_inputs` path is unexecuted, because the engines never build such an object.
- **T06:** the implication from incomplete lineage to "not independent" is not asserted.
- **R1:** no full JSON Schema validation.
- **Requeue log:** operational state, not journalled.
- **No real escalation route.**
- **Open owner decisions:** Q1, Q3, Q5, Q6 and Q9 remain open; Q2 is partly decided.
- **Synthetic only:** placement verification methods and roles are synthetic, and no actor is authenticated.

**Phase 6 impact** (recorded for the merge): an `UNRESOLVED` urgent case still carries `urgent_verification_outstanding`. The Phase 6 recommendation must keep it first, and before the merge it counted only the open states.
