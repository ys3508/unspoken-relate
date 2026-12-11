# Phase 6 completion (provisional, after Gate 2 acceptance)

Branch `v2/hypothesis-intelligence-provisional`, continuing from `e698025` and `d676168` (Gate 2
gap closure). Synthetic development only. Every rule here is a synthetic development rule: none is
a clinical threshold, a validated policy or an authenticated identity.

## 1. What was added

| Capability | Contract | Code |
|---|---|---|
| H5 sensing semantics | Placement verification says where a device is, not that it sensed. The sensing-limitation factor is **contradicted** only by verified placement of every channel **and** an authorised `coverage_confirmed` verification of every channel over the whole interval. An authorised `coverage_impaired` finding **independently verifies** it. The change record's own sensing-limited days **support** it (no verification). Verified placement alone leaves it `unresolved` with reason `placement_verified_coverage_unverified`. The relationship stays `unresolved` (`sensing_limited_days_are_not_the_departure_days`): memory never classes a sensing-limited day as a departure, so only a coverage verification of the departure days (listed in the gap) could link or unlink it | `hypothesis/rules.py` (rule `hyp/0.2-unvalidated`) |
| H1 authorised functional observations | Authority comes from the grant operation `record_functional_observation`, never from a role title. Authorised and independently verified: supports or contradicts the functional-change factor within its own scope. Authorised but unverified: an `unverified` contribution (`functional_observation_not_independently_verified`) with an addressable `unverified_context` gap (previously an exclusion). The relationship to the household change is never established by the observation alone | `rules.classify_context` |
| Coverage verification authority and provenance | New ingest entity `coverage_verification`: channel, space, `finding` (`coverage_confirmed` / `coverage_impaired`), method, verifier, `[valid_from, valid_to)`, available_at. Revocation only. It counts only if the verifier held `verify_coverage` for the household when it was reported, the method is real, and it is known by the cut-off. An impairment anywhere outranks confirmations. Confirmations must cover the interval without a gap. `synthetic_fixture_assumption` is reported, never verified. A heartbeat, a placement verification or a coverage record is not a coverage verification | `care/authority.coverage_status`; label `CoverageVerification`, edge `VERIFIES_COVERAGE` |
| Scoped verified source independence | New entity `independence_verification`: household, `source_kind` (reporter / channel), the two sources, method, verifier (`verify_independence`), validity, available_at. It upgrades a pair **only** from `no_known_overlap` to `verified_independent` (a known overlap or an unknown is never overridden). `independence_claimed` is true only when every pair across groups carries one. Applied to reporter pairs of context facts. Channel-kind records are accepted and stored; applying them to lineage pairs needs per-channel source analysis that Phase 4's `shared_ancestry` does not expose yet (limitation) | `care/authority.independence_verification`, `hypothesis/independence.py` |
| Evidence request lifecycle | New journalled entity `evidence_request` (events request, accept, decline, fulfil, cancel). Derived `EvidenceRequest` versions: REQUESTED → ACCEPTED → FULFILLED, or DECLINED / CANCELLED. `request` must name an exact recommendation version of the same household and change, known when requested, and an `executable_now` candidate. `fulfil` names exact evidence versions of the household, available by then, that are acquired evidence (never a hypothesis, recommendation, request, decision or case). Refused events are versioned with their refusal code. A refused first `request` writes nothing; its journalled event remains the record. **A request is never evidence**: the supplied evidence revises hypotheses through its own change | `hypothesis/requests.py`, `HypothesisEngine.apply_request_event` |
| Policy-governed care integration | `synthetic-care@0.3` = 0.2 plus two rules that read the **underlying evidence directly**, never a Hypothesis or recommendation: (a) an authorised `coverage_impaired` finding for a channel behind an input opens `COVERAGE_LOST` (`coverage_verified_impaired`), and a `not_detected` under it is not RECORDed; a confirmation removes nothing; (b) an authorised, independently verified functional observation during a memory input's interval opens a `REVIEW` obligation (`authorised_functional_observation`). Neither touches `URGENT_VERIFY`. Benign explanations never resolve or downgrade an urgent case. An unresolved H1 never escalates. `urgent_verification_outstanding` is unchanged (still first in NBE when the case is UNRESOLVED). Policies 0.1 and 0.2 are unchanged (0.1 hash `54806e94…` kept) | `care/policy.py`, `care/engine._evidence_extras` |

Execution and dependency order stay acyclic: observations → memory → ChangeRecord → care decisions
(read verifications and facts) → hypotheses → recommendation → evidence requests (act on an exact
recommendation version; nothing reads them back as evidence).

## 2. Graph and contract changes

- Graph schema `unspoken-graph/6` (`SCHEMA_VERSION = 6`). Synthetic stores rebuild from the journal.
- Labels: `CoverageVerification`, `IndependenceVerification`, `EvidenceRequestEvent` (journalled),
  `EvidenceRequest` (derived, versioned).
- Relations: `VERIFIES_COVERAGE`, `INDEPENDENCE_FOR`, `COVERAGE_VERIFIED_BY` and
  `INDEPENDENCE_VERIFIED_BY` (Hypothesis → verification; parallel to `DEPENDS_ON`, which the
  hypothesis also carries), `FOR_RECOMMENDATION`, `FULFILLED_BY`, `APPLIED_REQUEST_EVENT`.
- TRACE roles: `COVERAGE_VERIFIED_BY` = coverage, `INDEPENDENCE_VERIFIED_BY` = independence_basis
  (cited), `FOR_RECOMMENDATION` = acted_on (cited, never followed; a later revision of that
  recommendation does not make the request record unfit), `FULFILLED_BY` = fulfilment (cited,
  never support), `APPLIED_REQUEST_EVENT` = reported_event.
- Ingest contract `unspoken.ingest/1`, additive: three entity types, per-event field rules for
  `evidence_request` (one table shared by the Python check and the JSON Schema), operations
  `verify_independence`, `request_evidence`, `respond_evidence_request`.
- Read contract `unspoken.read/0.3-provisional`, additive: endpoint `evidence_requests`. Hypothesis
  payloads gain `verification_id` on verified pairs, `verified_pairs`, `departure_days` on the H5
  relationship gap, and new reason codes.
- Examples 39–45 (engine-generated); examples 01–38 regenerated (schema id, rule version, new
  fields, computed time only).

## 3. Selective revision and pending protection (existing mechanism)

- A coverage verification: care recomputes only decisions under a policy that reads it (0.3).
  Hypotheses reassess the household's changes, and write a version only if content changed.
- An independence verification: the household's changes are reassessed; only hypotheses whose
  content changes get a version.
- A functional observation: as any context fact for hypotheses; care 0.3 decisions only.
- An evidence request event: only that request's next version. No hypothesis is touched.
- While any of these waits in the queue, the affected hypotheses and recommendation, the 0.3
  decisions and the request read `pending_revision`, with values withheld.

## 4. Lifecycle questions still open (exact text from `care-lifecycle-transition-review.md` §5)

| Q | Original text | Recommended disposition | Needed now? |
|---|---|---|---|
| Q1 | "Values of `verification_deadline` per action class (and whether one exists for `REVIEW`)" | Keep no time value. A lapse stays an explicit, authorised `verification_lapsed` event (policy `0.1-lapse`). Any deadline value is a reviewed care-policy parameter set by a professional, not by engineering | No: the implementation needs only the explicit event. Governance |
| Q2 (remaining part) | "What happens when an `URGENT_VERIFY` case lapses (L6): who is escalated to, by which channel, how often" | Already decided: an UNRESOLVED urgent case keeps `urgent_verification_outstanding`, and an authorised actor may escalate to a sandbox role (0.2). **Still open:** automatic escalation on lapse (today `escalation_rule_pending`), real recipients and channels, and repetition frequency. Recommend that it stays manual-only until a reviewed escalation protocol exists | No for synthetic work; required before any non-sandbox notification |
| Q3 | "Which `source_kind` values may resolve which action classes (e.g. may a resident's own report resolve `URGENT_VERIFY`?)" | Keep the current table: URGENT_VERIFY by `direct_observation` / `clinical_confirmation` only; REVIEW also by `resident_report`. Whether a resident's own report may close an urgent case is a care-practice and autonomy decision for the owner with professional input | No (the table exists and fails closed). Governance |
| Q5 | "Whether a resolved case may be reopened by evidence about the same period that arrives much later, and for how long" | Already partly decided: reopening is by exact evidence identity and `knowledge_seq` after the closure horizon, and never by a replay or duplicate. Recommend: no time limit in synthetic work. A retention-linked limit belongs to the retention policy (Q9) | No. Governance (retention) |
| Q6 | "Whether `ACKNOWLEDGED` cases without verification should escalate after a time" | Do not add a timer. Acknowledgment is not resolution, and the case stays open with its obligation. Escalation remains an explicit authorised act (0.2) | No. Governance |
| Q9 | "How erasure interacts with care-case history (what minimal audit metadata may lawfully remain)" | Current behaviour: erasure removes all subject content, including care cases, requests and evidence requests, and leaves a content-free tombstone. No compliance claim is made. What minimal audit metadata may lawfully remain is a legal and governance decision | No for synthetic work; required before real data |

None of these blocks the current implementation. All are longer-term operational governance,
except that Q2's remaining part must be decided before any real-world notification route exists.

## 5. Limitations

- Channel-kind independence verifications are stored and authorised but not yet applied to
  lineage pairs (see §1).
- H5's relationship cannot become `supported` or `contradicted`: no record type yet ties a
  coverage verification to specific departure days. The gap lists those days.
- `synthetic-care@0.3` thresholds are none. The two rules are structural and synthetic, and not
  reviewed policy.
- Requests carry no due time and no reminders (Q1 / Q6 style questions apply).

## 6. Verification

The verification ledger of this increment (commands, results, durations, mutants and carry-forward)
is in `docs/v2/hypothesis/phase6-implementation-report.md` §13.
