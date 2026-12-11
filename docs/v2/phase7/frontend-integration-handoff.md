# Frontend integration handoff: backend at the Phase 7 release candidate

**Audience:** the frontend owner (deployed from `v2/product-experience` at `9afbf90`) and Codex.
**Status:** there is no live backend transport. Every backend output the frontend can show today
is a **static snapshot** produced by the engines once, and it must be labelled as such.

## 1. What the deployed frontend does today (read from `9afbf90`, unchanged)

| Item | Value at `9afbf90` |
|---|---|
| V2 page | `frontend/v2.html` with `frontend/assets/v2.js` |
| Expected envelope contract | `unspoken.read/0.1-provisional`. `validateEnvelope` rejects any other value |
| Preview mode (default) | Reads 8 static Phase 4 TRACE examples copied into `frontend/data/v2-trace/` (capabilities, memory objects, receipt, lineage, monitoring summary, and others) |
| API mode (`?source=api`) | `GET /api/v1/capabilities` and `GET /api/v1/households/{scope}/overview`. The page then says the live overview transport is unavailable and withholds values (no fixture fallback) |
| Phase 6/7 content | None of the hypothesis, evidence-request, care, science, What-if, self-audit or capability outputs are read |

## 2. What the backend offers at this release candidate

### 2.1 Read contracts (Python, in-process)

`trace.api.ReadAPI` returns envelopes `{"contract": "unspoken.read/0.3-provisional", "kind",
"synthetic", "data"}`. Its methods are:
- `capabilities`;
- `observation_assessment`, `assessment_history`, `explain`, `coverage`, `monitoring_summary`;
- `memory_objects`, `lineage`, `shared_ancestry`, `receipt`;
- `care_view`, `care_case_history`, `care_policy`;
- `hypotheses`, `hypothesis_history`, `evidence_requests`.

Schema: `schemas/read-0.3-provisional.schema.json`. Phase 7 additions are in
`frontend-contract-phase7.md`, which maps each need to a Python function and an example. The
Phase 7 interfaces cover:
- registry browsing and provenance;
- applicability and inference checks;
- the science-informed hypotheses and NBE, and the scientific TRACE section;
- self-audit, comparable episodes, label audit (offline scorer only) and capability planning;
- What-if, including historical replay and refusals.

Fields added in the remaining Phase 7 reconciliation, all additive except one:
- `science_context.suitability` and `selection_parts_changed_by_science` on the recommendation;
- `scientific_narrowing` and `eligibility_before_science` on narrowed or excluded candidates;
- `review_basis` in receipts;
- `basis_superseded` on current care cases;
- `inputs_superseded` and the reason `superseded_inputs` in receipt standing;
- `hypothetical_duplicates` and `refused_records` in What-if reports.

The one non-additive change: `selection_changed_by_science` is now a computed boolean, no longer
the constant `false`. Rendering rules 3, 6 and 7 in `frontend-contract-phase7.md` say how to show
these fields.

**Breaking for the deployed page:** the envelope contract is `0.3-provisional`, not `0.1`. The
page's `validateEnvelope` will reject live envelopes until it accepts `0.3`. The Phase 4 example
files it ships still say `0.1`. Contract changes are listed under "Breaking changes" in
`frontend-contract-phase7.md`.

### 2.2 Command contracts (Python, in-process)

| Command | Contract | Outcome |
|---|---|---|
| Ingest any record (observation, channel, placement, coverage and verification, context fact, care event, evidence-request event, science adoption, grants and consents) | `schemas/ingest-1.schema.json`, `store.ingest.Ingestor.offer` | `accepted`, `corrected`, `duplicate`, `rejected:<code>`, `quarantined:<code>`; journalled first |
| Evidence acquisition (request, accept, fulfil, decline, cancel) | `evidence_request` records (ingest); validated against the named recommendation version and the requester's grant | a new `EvidenceRequest` version, or a refusal code; revision of the affected hypotheses only |
| Science adoption, retirement or switch | a `science_adoption` request (grant operation `adopt_science_release`); a switch is a new adoption | revises the household's hypotheses through the revision queue |
| Scientific review, correction, policy-scope approval | `science.governance.*` on a registry store (not a household store) | new versions; refusals as in `science-real-vs-synthetic.md` §1a |
| What-if | `whatif.engine.what_if(store, journal, gateway, grant, scope, Operation(kind, params))` | `reported`, `refused`, `parity_failed`, `isolation_violated`. Never written anywhere |

### 2.3 Transport

| Transport | Status |
|---|---|
| HTTP bridge (`/api/v1/...`) | **Not implemented.** No route the page calls is served |
| Deployed backend endpoint | None |
| Static engine examples | `docs/v2/phase7/examples/` (Phase 7) and `docs/v2/trace/examples/` (Phase 4). Snapshots at a fixed clock, never live |
| Judge release bundle | Native Relate stores, plus queries reproducible offline (`judge-artifact.md`) |

## 3. Session isolation and access

- Every read takes a gateway `Grant` (actor, role, record kinds, household scopes, purpose).
  Consent, withdrawal and revocation are checked on each read. A household outside the grant is
  refused, and its records' existence is not disclosed.
- What-if runs in in-memory Relate branches (mode `WHAT_IF`) and never writes to the actual store,
  journal, queue or notifications. This is checked by fingerprints on every report.
- The scientific registry is a separate Relate store, opened read-only by its manifest. A
  household uses a release only through its own authorised adoption that pins the content hash.
- **Not implemented:** an isolated per-visitor synthetic session model. A bridge must give each
  session either its own synthetic store and journal, or read-only access to the judge store.
  Today, grants are synthetic and unauthenticated.

## 4. Historical retrieval

- `as_of` reads exist for `observation_assessment`, `memory_objects`, `care_view` and
  `hypotheses`.
- History reads exist for assessments, care cases and hypotheses.
- Receipts are pinned: a receipt id never changes after later evidence or science.
- What-if `horizon_replay` reconstructs what was knowable at a journal position, as a hypothetical
  result.

## 5. Deployment dependencies

- Python 3.11 or later (`pyproject.toml`). Tested only on Python 3.14.0, macOS 15 arm64.
- `relate-db==1.6.0`. Relate connections are thread-bound; a server needs one connection per
  thread or a single-threaded worker.
- File stores (`.rl`) and a journal file per household store. They are never committed (V2-04).
- `jsonschema` is needed for tests only. There are no network services and nothing is
  downloaded.

## 6. Work still required to integrate (not started; owner/Codex to agree ownership)

1. An HTTP bridge exposing the ReadAPI and Phase 7 read functions, with the 0.3 envelope.
   Routes for the page's two calls, and session-scoped routes for the rest.
2. The session model in §3, including how a visitor gets a synthetic grant.
3. Update the page's `CONTRACT` to `0.3-provisional`, and add views for:
   - hypotheses and NBE;
   - evidence requests;
   - care;
   - science context (with `review_basis`, and never "reviewed" alone for a fixture review);
   - What-if (labelled hypothetical, with refusals and `branch_record_not_accepted`);
   - self-audit and capability planning.
4. A What-if call costs two branch rebuilds: seconds on the synthetic household. A bridge needs a
   timeout and a single in-flight call per session.
5. Replace the page's Phase 4 example files with the current examples, or label them as Phase 4
   snapshots.
6. Run the bridge on Linux if it is deployed there. Linux and Windows are **unverified**.
