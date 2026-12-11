# Gate 3 independent review: Phase 6–7 release candidate

Date: 2026-12-11. Reviewer: Devin (independent of the implementation). Protocol: `docs/v2/review/gate3-review-protocol.md` (`9340c5e`). Review branch: `v2/gate3-review`, in a separate worktree. The reviewed source was not modified. No hidden UIB material was accessed.

## 1. Verdict

**CONDITIONAL PASS.** I found no P0 or P1 product defect in what I examined. Provenance, artifact reproducibility, the R28 investigation lifecycle tests, the What-if family tests, the science registry tests and the findings knowledge-time contract hold. But this is **not a PASS**: several protocol areas were checked only through developer-authored tests or at source level, and the conditions in §8 are open. The two that matter most are the scientific effect on NBE candidate eligibility (owner-mandatory, not yet confirmed) and the unpublished judge pre-release.

## 2. Verified review target (independent)

| Commit | Tree | Verified fact |
|---|---|---|
| `8c4365a` (private code head; M11 and full regression ran here) | `ba30657` | **Identical full tree** to `40ce206`. Not on any remote branch |
| `40ce206` (RC equivalent) | `ba30657` | Developer verification on `8c4365a` applies to this tree exactly |
| `28a5abf` (private docs) | `62f6225` | Identical full tree to `933cfae` |
| `933cfae` (artifact generation, intended pre-release target) | `62f6225` | — |
| **`eb6d95d` (RC tip, review target)** | `4b63364` | `src/`, `tests/`, `schemas/` and `fixtures/` are identical to `8c4365a` and `933cfae`. `933cfae..eb6d95d` adds only 7 files under `docs/v2/phase7/rc/` (871 lines) |

## 3. Release and provenance

| Check | Result |
|---|---|
| Local paths or account strings in published history (`git grep` over every tree from `b21503d` to the RC tip) | None |
| Commit identity | One owner identity (normal) |
| Binaries in the tree | None (no tar, gz, zip, rl, db) |
| **Judge artifact reproduction (independent)** | `make_phase7_judge.py` at `eb6d95d` (3 min 21 s): content hashes `household 1bbe19e1…` and `registry 83e9fcd2…` **match** `judge-manifest-rc.json`; 9 queries executed |
| Replacement archive `unspoken-phase7-judge-933cfae.tar.gz` (SHA-256 `c9ca4571…dcb4a`, as reported) | **Not verified**: the file is local to the owner's worktree and the pre-release is not published. Archive checksum, tar ownership and extracted contents remain open (§8) |
| Old `5e80927` archive | Not published; must not be |
| V1 | 236/236 hashes as reported; **PASS 21 was not rerun by the developer** (no V1 environment). I did not rerun it on this target either. Open |

## 4. Developer evidence vs independent evidence

- **Reported:** M11 91/91; 596 run, 595 passed, 1 skipped (owner-source); frozen evaluation 11/12; CC07 follow-up.
  - **What I verified:** the tree identity, which makes these results apply to the review source.
  - **Not verified:** I did not re-run M11 or the full suite (out of budget, and the reported results are attributable by tree identity). The owner-source skip is **not** a pass.
- **I executed, on `eb6d95d`, in-memory Relate, 1 worker:**
  - `test_investigation_rules`, `test_whatif_families`, `test_science_registry`: 56 run, OK, **1 skipped** (owner-source), 5 min 20 s;
  - `test_investigation_lifecycle`: 9 OK, 1 min 37 s. This needed `jsonschema==4.26.0`, the `dev` extra in `pyproject.toml`.
  - These are developer-authored tests; running them is reproduction, not independent design.

## 5. Areas A–I

| Area | Status | Evidence |
|---|---|---|
| A Registry and governance | Partly verified | Registry tests pass (owner-source check skipped). Synthetic-fixture approval refusal not independently re-tested |
| B Scientific intelligence | **Open condition** | Science shaping requirements, explanations and boundaries is in the tests. **Science changing NBE candidate eligibility and discrimination (owner-mandatory) is not confirmed**; Claude Code states it will check and write it into the contract |
| C Temporal and care | Partly verified | Findings knowledge time verified at source (§6). Gate 1 G1-R05 is carried forward |
| D What-if (11) | Partly verified | `test_whatif_families` pass. Source: substitution refuses with `substitution_target_not_found` or `substitution_cannot_change_identity` (`whatif/branch.py:132,137`). Independent D1–D6 probes **not executed** |
| E Phase 6 completion | Not re-executed | Relies on developer tests |
| F Self-audit and planning | Not re-executed | — |
| G Historical and research | Partly verified | R28 lifecycle tests pass; capabilities present in the ledger |
| H Verification and release integrity | Verified (provenance, tree identity, artifact content); open (archive, PASS 21) | §2–3 |
| I Reproducibility | Verified (content hashes, queries run) | §3. Synthetic evaluation, not clinical validation; improvement must not be attributed solely to Relate |

## 6. R28: findings historical read (§5 of the assignment)

- `HypothesisEngine.investigation_findings` (`hypothesis/engine.py:827`) filters historical reads by `cutoff <= as_of`.
- A finding's `cutoff` is the execute event's `available_at`, and its `known_by` is the event's `recorded_at` (`engine.py` `_execute`, about line 711). The investigation reads its data at that horizon.
- So a finding cannot appear in a historical read before the execution that produced it became known. **No future-knowledge leak under the contract.**
- **P3 contract note:** the investigated window (for example multi-week trends) is earlier than the finding's cutoff. The read contract should state that `as_of` refers to the finding's availability, not the investigated period.

## 7. Findings register

| ID | Sev | Category | Finding |
|---|---|---|---|
| G3-01 | P1 (if unresolved) | Specification discrepancy / owner-mandatory scope | Scientific effect on NBE candidate eligibility and discrimination is not demonstrated |
| G3-02 | P2 | Publication blocker | Judge pre-release not published; replacement archive not independently verifiable |
| G3-03 | P2 | Verification gap | V1 PASS 21 not rerun on the RC |
| G3-04 | P3 | Documentation | `gate3-review-boundary.md` §6 item 4 still says R28–R33 are undefined (superseded by `acceptance-r28-r33.md`) |
| G3-05 | P3 | Contract clarity | Historical `as_of` semantics for findings (§6) |
| G3-06 | P3 | Environment | The investigation tests need the `dev` extra (`jsonschema`); document it in the test instructions |

No confirmed P0 or P1 implementation defect.

## 8. Conditions for PASS

1. **G3-01:** demonstrate, with an engine-path test, that admitted science changes NBE candidate eligibility or discrimination, plus an unrelated-update control. Otherwise the owner must formally rule on it.
2. **G3-02:** publish the pre-release on `933cfae` / `eb6d95d`. Then I verify the archive checksum, tar ownership (uid/gid 0), extracted contents, and that its stores match the reproduced content hashes.
3. **G3-03:** run PASS 21 in the V1 environment on the RC.
4. **Independent adversarial probes not yet executed:** protocol A1–A5, D1–D6, E1–E4, F1–F2, G1–G2. These are to run on the same target (or its correction successor) before the final verdict.
5. Fix G3-04 on the correction branch.

Scientific limitations: the registry content is synthetic fixtures plus owner-local sources (the owner-source check was skipped here). The thresholds (21, 14 and 14 days, two channels) are provisional synthetic settings, not clinical standards. Synthetic authority is not authentication.

---

# Update 2 (2026-12-11): G3-01 controlled evaluation, independent probes, dispositions

Frozen target unchanged: `eb6d95d`. Correction candidate examined: `v2/gate3-corrections` `3271d04`. It adds only documents (`gate3-implementation-locator.md`, `gate3-evidence/`); `git diff eb6d95d 3271d04 -- src tests schemas fixtures` is empty.

## G3-01: controlled comparison (independent execution)

**Mechanism (source):** `science.reasoning.nbe_suitability` (`reasoning.py:195`) is applied per candidate by its kind contract (`relies_on`, `answers_construct`). Built-in kinds (`hypothesis/nbe.py` `DISCRIMINATION`) and deployment-added kinds go through **the same function**; there is no separate path.

**Controlled run** on the built-in `multi_week_trend_review`, with an added kind that has an identical contract. Inputs held fixed, only the admitted boundaries varied:

| Condition | Built-in tests | Eligibility / class | Added kind identical? | Outcome |
|---|---|---|---|---|
| A: no science | H1, H2 | executable_now / 1 | yes | no_admitted_boundary_applies |
| B: relevant boundary (prohibits `diagnosis` from motion) | **H2** | executable_now / 1 | yes | **narrowed** (H1 part removed) |
| C: unrelated boundary (`sleep_quality`) | H1, H2 | unchanged | yes | no_admitted_boundary_applies |
| E: boundary prohibiting every construct | **none** | **unsupported_or_prohibited / 3** | yes | **excluded** |
| F: boundary withdrawn | H1, H2 | executable_now / 1 | yes | restored on reassessment |
| Urgent (class 0) candidate under B | unchanged | 0 | — | untouched |

**Engine path (developer tests, reproduced):** `test_nbe_inventory`, `test_science_engine`, `test_selfaudit_capability`, `test_episodes_labels`, `test_whatif`: 63 tests OK, 9 min 59 s, in-memory Relate.

**Disposition:**
- **Discrimination: demonstrated** on built-in kinds.
- **Eligibility change: demonstrated as a mechanism for built-in kinds** (E), and through the engine path for added kinds.
- With the shipped synthetic registry no built-in kind is excluded. That is a property of the registry content, not of the logic.
- Withdrawing the restriction restores suitability, and urgency is untouched.
- **Remaining owner ruling:** the design is *narrow-only*. Science can remove parts or exclude, never enable or promote. If the mandate includes enabling or promotion, that is unimplemented scope.
- **G3-01 is closed as an implementation question, pending the owner's ruling on narrow-only.**

## Independent probes (executed by me, not developer tests)

| Probe | Result |
|---|---|
| **G2** label audit across all 7 gateway roles | Only `offline_scorer` allowed. resident and caregiver refused (`no_consent`); researcher, system_ingest and system_engine refused (`label_partition`); device_admin refused (`device_admin_scope`). **Pass** |
| **D6** exception after both branches were built (injected in the projection) | The exception propagates; no report is issued as success; branch close was called; the authoritative fingerprint (store, journal, queue, notifications) is unchanged. **Pass** |
| G3-01 (above) | **Pass**, with the owner ruling on narrow-only |
| A4, F2 | **Not independently executed.** Source located (`science/importer.py:281` ScientificConflict; `capability/planning.py:71`); covered only by developer tests (reproduced OK). Open |
| A1–A3, A5, D1–D5, E1–E4, F1, G1 | Developer tests reproduced OK (`test_science_registry`, `test_science_engine`, `test_whatif`, `test_whatif_families`, `test_investigation_*`, `test_episodes_labels`); **independent probes not executed** in this update. Open |

## Finding disposition

| ID | Status |
|---|---|
| G3-01 | Implementation demonstrated (independent); **owner ruling: narrow-only scope** |
| G3-02 | Open: the archive is not yet published, so it cannot be verified |
| G3-03 | Open: the PASS 21 rerun evidence is not in the published correction branch; to verify when published |
| G3-04, G3-05, G3-06 (and G3-07) | Open: no corrections are published yet (`3271d04` is the handoff only) |

## Verdict

**CONDITIONAL PASS (unchanged).**

Conditions:
- the owner's narrow-only ruling (G3-01);
- the published archive verified (G3-02);
- PASS 21 evidence verified (G3-03);
- the G3-04 to G3-07 corrections verified on an identified correction candidate;
- independent probes A1–A5, D1–D5, E1–E4, F1–F2 and G1 executed.

No P0 or P1 implementation defect has been confirmed.

## Update 3 (2026-12-11): G3-02 pre-release check

- The release `phase7-rc.1` exists (pre-release, not a draft, release id 478454525). Its tag resolves to **`933cfae`**, the intended artifact-generation commit. The API field `target_commitish` reads `main`, but that only names the branch used when the tag was created; it is not what the tag points to.
- **It has no attached assets.** The release API returns `assets: []`, the assets endpoint returns `[]`, and the expanded-assets page has no `releases/download` links.
- The release notes say the archive, stores, registry, queries, manifests and checksums are "Included", but none is attached.
- **G3-02 stays open (publication blocker).** No archive could be downloaded, so the SHA-256 (expected `c9ca4571…dcb4a`), tar ownership, contents, stores and queries are unverified from the public release.
- To resolve it: attach `unspoken-phase7-judge-933cfae.tar.gz` and `SHA256SUMS` (screened replacement only; never the `5e80927` archive). Then I download and verify.
- The content-level reproduction from Update 1 (household `1bbe19e1…` and registry `83e9fcd2…` hashes match, 9 queries run) still stands.

## Update 4 (2026-12-11): owner ruling, correction candidate `ac8815b`, PASS 21

- **G3-01: closed by owner ruling.** The conservative suitability design (narrowing, exclusion, discrimination changes, restoration after governed withdrawal, no automatic promotion) is approved, and the mechanism was independently demonstrated (Update 2).
- **Correction candidate `ac8815b`** (`v2/gate3-corrections`). It is **not docs-only**: it also edits `src/unspoken/trace/api.py`, `schemas/read-0.3-provisional.schema.json`, `tests/v2/make_phase7_judge.py`, `tests/v2/test_science_engine.py` and `requirements-v2.txt` (10 lines added, 5 removed in code, tests, schemas and requirements).
  - I inspected every changed line. All of them are docstrings, the schema `description` text, comments, one descriptive `validation` string, or a requirements comment. **No behavioural change.** The engine semantics reviewed on `eb6d95d` carry over.
  - The schema file's bytes and hash changed (description only), and so does the judge's `validation` text.
  - No new local-path or account strings. The three `/Users/` matches in the tree are the pre-existing, unchanged release-screen detector files.
- **G3-03: closed (independent).** I ran `public_verify/verify_public.py` in my separate V1 environment on the `eb6d95d` product tree: **PASS 21**, exit 0 (NOT_RUN_NEEDS_PUBLIC_DATA 3, NOT_RUN_WITHHELD 1, UNAVAILABLE_PRIVATE 8). The developer log `gate3-evidence/v1-pass21-eb6d95d.log` is published.
- **G3-04: closed.** `gate3-review-boundary.md` §6 now points to `acceptance-r28-r33.md`.
- **G3-05: closed.** The `as_of` meaning is now stated in the `investigation_findings` docstring and in `frontend-contract-phase7.md` / `acceptance-r28-r33.md`: it is the finding's availability, not the investigated period.
- **G3-06: closed (documentation).** `jsonschema` is documented as a test-only dependency (`frontend-integration-handoff.md`); the `dev` extra pins it in `pyproject.toml`.
- **G3-07: closed (documentation).** The judge text and test comments now state that built-in kinds use the same suitability mechanism.
- **G3-02: open.** The release `phase7-rc.1` still has **no attached assets** (API `assets: []`, checked again).

**Verdict: CONDITIONAL PASS.** Remaining:
- G3-02: archive attached and verified;
- independent probes A1–A5, D1–D5, E1–E4, F1–F2 and G1 not yet executed by me; the developer tests for them pass in reproduction.

## Update 5 (2026-12-11): judge release verified; retraction and engine privacy defects

Reviewed: frozen target `eb6d95d`; correction candidate `ac8815b`; release `phase7-rc.1` (tag → `933cfae1d6e07c118c0f8493992f7170b4975a2a`).

### G3-02: closed (independent)

| Check | Result |
|---|---|
| Assets | `unspoken-phase7-judge-933cfae.tar.gz` (369,266 bytes) and `SHA256SUMS.txt` (4,555 bytes), downloaded from Release Assets |
| Archive SHA-256 | `c9ca45719e75a7f21743f7eb8160bed2b7411d28e1eec208454a4553e33dcb4a`, **equal** to `SHA256SUMS.txt` and to the reported value |
| Ownership (Python `tarfile`) | all 43 members uid/gid 0, `root`/`root`; no PAX headers |
| Inner checksums | 43/43 OK against `SHA256SUMS.txt` |
| Private strings (`/Users/`, account, email, `/home/`) | none |
| Native Relate stores | `household.rl` and `registry.rl` reopened with `relate.connect(read_only=True)` from a copy; store bytes unchanged after reopening |
| Executable queries | **9/9** return exactly the recorded rows: exact_version_lineage 8, reverse_impact 4, recommendation_dependencies 9, selective_revision 7, coverage_to_observation 1, coverage_windows 2, request_fulfilment 4, typed_scientific_relationships 5, applicability_path 3 |
| Content | stores match the independently regenerated content hashes (Update 1) |

### G3-09 (new, P1, confirmed product defect): a retracted scientific boundary keeps restricting

- **Where:** `science/registry.py:37-51`, `get_boundaries`.
- **What it does:** it takes the latest version of each `InferenceBoundary` and enforces every `product_constraint` "whatever their review status" (docstring, line 45). A retraction (`science/governance.py:206-216`, `retract=True`) writes a new version with `review_status = RETRACTED_OR_SUPERSEDED`. `get_boundaries` still returns it, and `reasoning.py` puts its `prohibited_promotions` into `boundary_details`, which `nbe_suitability` enforces.
- **Consequence:** a retracted restriction keeps narrowing or excluding NBE candidates as if it were current knowledge. A correction instead creates a new version with changed content, so restoration after correction works (Update 2, F); retraction does not.
- **Acceptance criteria:**
  1. A boundary whose latest version is retracted is not enforced, unless a separate, valid, non-retracted constraint requires the same restriction.
  2. The retracted version remains in history and in historical receipts pinned to their release.
  3. An engine-path test: a candidate narrowed by a boundary is restored after that boundary's governed retraction, while an independent valid boundary with the same prohibition keeps it narrowed (control).
  4. An unrelated retraction changes nothing.
- **Status:** shown from source; Claude Code reported the same behaviour. My own runtime reproduction is to be done on the correction candidate.

### G3-08 (P1 on synthetic data; P0 before any real data): lineage discloses foreign-household existence and relationships

- **Where:** `trace/lineage.py:66` (`_read` returns ids withheld as another household's), lines 115-118, and line 132: `"withheld_outside_scope": len(withheld)` beside `"unavailable": sorted(unavailable)`.
- **What it does:** an authorised caller of household A learns **how many inputs of a version belong to another household**, and can tell those apart from nonexistent ids (listed as `unavailable`). That discloses the existence of, and links to, records outside the caller's scope. The `complete` flag in independence analysis (line 265) also branches on that count.
- **Receipts** are built from `lineage()` (`receipt.py`), so they inherit the field. **Engine level:** HTTP filtering cannot fix this.
- **Acceptance criteria:**
  1. The engine response does not distinguish foreign from nonexistent inputs: one category, for example `not_available_to_caller`, with no count split by household and no foreign ids.
  2. Receipts and shared-ancestry results follow the same rule; independence becomes `unknown` when anything is unavailable, without revealing why.
  3. Tests: two callers, one with a foreign input and one with a nonexistent input, get byte-identical structure for that part; pagination and depth limits reveal no difference.

### Probes

- **Done independently:** G3-01 (Update 2), D6, G2, PASS 21, and the judge release.
- **Not independently executed:** A1–A5 (including the A4 conflict visibility), D1–D5, E1–E4, F1–F2 (including the F2 planning and What-if consistency), and G1. The developer tests for them pass in reproduction.

### Finding disposition (final for this round)

| ID | Sev | Disposition |
|---|---|---|
| G3-01 | — | Closed: owner ruling plus independent demonstration |
| G3-02 | — | **Closed (independent)** |
| G3-03 | — | Closed (PASS 21, independent) |
| G3-04 to G3-07 | P3 | Closed (`ac8815b`, no behavioural change) |
| **G3-08** | **P1** | **Open: confirmed engine-level privacy disclosure** |
| **G3-09** | **P1** | **Open: confirmed retraction defect** |
| Probes A1–A5, D1–D5, E1–E4, F1–F2, G1 | — | Open (independent execution pending) |

### Verdict

**FAIL (blocking P1 defects).** This changes the earlier CONDITIONAL PASS: two confirmed P1 defects (G3-08, G3-09) are unresolved, and the acceptance matrix requires FAIL in that case. Gate 3 can move to PASS after:
- both are corrected on an identified correction candidate and independently re-verified against the criteria above;
- the remaining independent probes are executed.

## Update 6 (2026-12-11): pre-fix runtime evidence on `eb6d95d`

- **G3-08, runtime reproduction (independent, in-memory Relate, `eb6d95d`).** I called `trace.lineage._read` with a caregiver grant for home-a on two ids: one home-b observation and one nonexistent id.
  - Result: the home-b id is returned in the *withheld-as-foreign* set; the nonexistent id is classified separately (it later becomes `unavailable`).
  - `lineage()` returns the size of the first set as `withheld_outside_scope`. That is the disclosure in G3-08, now shown at runtime rather than only from source.
  - Probe: `docs/v2/review/gate3-probes/g308_foreign_vs_missing.py`.
- **G3-09, runtime reproduction: not yet obtained.** The developer evidence script `gate3-evidence/g3_science_restoration_check.py` (from `ac8815b`) did not start from my invocation path. The finding rests on the source proof (Update 5, `science/registry.py:45-51`) plus the developer's report. An independent pre-fix runtime reproduction is still owed.
- **Independent probes A1–A5, D1–D5, E1–E4, F1–F2 and G1: not executed in this update.**
  - Classification for later: A1–A5 and the scientific parts of F2 are **correction-impacted** (G3-09 changes boundary enforcement). The G3-08 fix may affect lineage-dependent parts of E (independence) and G1. D1–D5, F1 and the non-scientific parts of E are unaffected.

**Verdict: FAIL (unchanged).** Open: G3-08 and G3-09 corrections; the G3-09 runtime reproduction; the independent probes listed above.

## Update 7 (2026-12-11): independent probe batch on `eb6d95d`

- **Command:** `cd tests/v2 && PYTHONPATH=../../src python docs/v2/review/gate3-probes/batch_eb6d95d.py`
- **Run settings:** in-memory Relate, one process; probes designed by the reviewer, using only public engine entry points and the existing world builders.

| Probe | Observed output | Result |
|---|---|---|
| **D1** substitution of a nonexistent record | `refused`, `substitution_target_not_found`, no `comparison`, authoritative fingerprint unchanged | Pass |
| **D2** isolation (baseline, source_ablation, modality_ablation, horizon_replay, capability) | every report `reported`; fingerprint unchanged after each | Pass |
| **D3** another household's grant | `refused`, `not_authorised:scope_not_granted`; fingerprint unchanged | Pass |
| **D4** withdrawn subject | `refused`, `not_authorised:consent_withdrawn` | Pass |
| **D5** historical replay label | `result_kind: reconstructed_replay` | Pass |
| **F1** prospective sensor (What-if `capability`) | `counterfactual`; authoritative state unchanged, so the capability is not acquired evidence | Pass (What-if path; the `capability.planning.plan` path is covered under F2 on the correction candidate) |
| **E1** foreign vs nonexistent change key (evidence requests) | foreign key in own scope → `ok, 0`; nonexistent key → `ok, 0` (indistinguishable); explicit foreign scope → `AccessDenied scope_not_granted` (the caller named the other scope; no existence signal) | Pass |
| **G3-09** own pre-fix reproduction | after `record_correction(..., retract=True)` on `boundary:S1:product_constraint:motion_pir@1`, `get_boundaries` still returns `@2` with `review_status RETRACTED_OR_SUPERSEDED` (enforced as a product constraint) | **Defect reproduced at runtime** |
| G3-08 | Update 6 runtime reproduction stands | Defect |

**Remaining independent probes:**
- **Correction-impacted, to run on the correction candidate:**
  - A1–A5;
  - F2;
  - E2–E4, with E3's physical-device independence going through lineage;
  - G1;
  - the G3-08 and G3-09 correction verification.
- **Unaffected and done:** D1–D6, F1 (What-if path), E1 and G2.

**Verdict: FAIL** (G3-08 and G3-09 open).

## Update 8 (2026-12-11): correction candidate `fae6a2b0451bff6af43084a3345e9e057b0592f7`

- **Checkout:** a detached worktree at `fae6a2b…` (SHA verified).
- **Source delta from `eb6d95d`:**
  - `observability/engine.py`, `science/reasoning.py`, `science/registry.py`, `store/base.py` (subject invariant), `trace/api.py`, `trace/lineage.py`, `trace/receipt.py`;
  - tests: new `test_gate3_privacy.py`, extended `test_science_engine.py`, changed `test_trace.py`, plus `make_phase7_judge.py`.
- **No locked V1 file changed.**

### G3-08: closed (independent runtime evidence)

**Probe:** `docs/v2/review/gate3-probes/g308_public_paths.py`, run with `ROOT=<worktree>` on both targets.

| Path | `eb6d95d` (foreign vs nonexistent) | `fae6a2b` |
|---|---|---|
| `lineage` | `AccessDenied scope_not_granted "1 records found outside the named subjects"` vs `LookupError "no derived version"` | both `LookupError "no derived version <ID> in this household"` (**identical**) |
| `receipt` | same split as lineage | both identical `LookupError` |
| `ReadAPI.explain` | `AccessDenied` vs `ContractError unknown_reference:assessment` | both `ContractError unknown_reference:assessment` (**identical**) |
| lineage fields | `withheld_outside_scope`, `unavailable` (ids) | `inputs_not_available_to_caller` only; no ids |

- **A second disclosure path was found and closed:** on `eb6d95d` the exception *type* and *message* also told a foreign id from a nonexistent one, beyond the count.
- **The merged count:** `store/base.py` `_check_subjects` now refuses any relationship joining records of two data subjects, while subject-free registry rows and edges to Scope nodes remain allowed. So a household's derived version cannot depend on another household's records. Its `inputs_not_available_to_caller` count can therefore only reflect its own erased or missing inputs and discloses nothing about other households.
- The `test_trace` change (foreign refusal → indistinguishable not-found) is a stronger privacy assertion; callers without a grant for the household are still refused (`AccessDenied scope_not_granted`, Update 7 E1).
- **Not independently probed here:** the store invariant's acceptance of legitimate channel-device and resident relationships. It is covered only by developer tests (reproduced OK below).

### G3-09: closed (independent runtime evidence)

**Probe:** `docs/v2/review/gate3-probes/g309_retraction_downstream.py`. A context with two motion constraints (S2, S9) was selected automatically; S2 was retracted through `record_correction(retract=True)`.

| | `eb6d95d` | `fae6a2b` |
|---|---|---|
| current restrictions after retracting S2 | S2 **and** S9 (S2 still enforced) | **S9 only** |
| retracted listed as history | — | `retracted_boundaries: [S2…@2]` |
| independent S9 constraint | unchanged | unchanged (overlapping-constraint control) |
| `get_boundaries` | returns S2@2, no flag | returns S2@2 with `retracted: True` (history kept; versions @1 and @2 present) |

- Because `nbe_suitability` consumes `boundary_details`, removing S2 from it restores suitability where S2 was the only restriction. The mechanism was shown in Update 2, row F.
- Unreviewed and awaiting-reconciliation product constraints stay enforced (source: the `get_boundaries` docstring and code).
- **Not independently probed:** as-known-at retrieval of pinned historical receipts after retraction (developer test reproduced below).

### Developer tests reproduced on `fae6a2b` (not independent)

- `test_gate3_privacy`, `test_trace`, `test_science_registry`: 37 run, OK, 1 skipped (owner-source), 3 min 4 s, in-memory.
- Claude Code's mutants and the confirming full regression on `fae6a2b` were not inspected in this update: **outstanding acceptance dependency**.

### Probe accounting (19 groups)

- **Independently executed, pass:** D1–D6, E1, F1 (What-if path), G2. Plus correction verification of G3-08 and G3-09.
- **Not independently executed (open):** A1–A5, E2–E4, F2, G1, and the Self-Audit part of F1.

### Finding disposition

| ID | Status |
|---|---|
| G3-01 to G3-07 | Closed |
| **G3-08** | **Closed** on `fae6a2b` (independent) |
| **G3-09** | **Closed** on `fae6a2b` (independent) |

### Verdict

**CONDITIONAL PASS for the corrected engine `fae6a2b`.** No open P0 or P1 defect.

**Remaining acceptance dependencies:**
1. Independent probes A1–A5, E2–E4, F2, G1 and F1 (Self-Audit).
2. The confirming full regression and the targeted-mutant evidence on `fae6a2b`.
3. A corrected judge artifact. It is not generated yet; this is separate from engine acceptance, and `phase7-rc.1` / `933cfae` stays the historical release.

The relevant evidence for connected context and provenance (for later presentation) is G3-08/G3-09 above, D1–D6 (counterfactual isolation), and Update 2 F (science-driven narrowing and restoration). No claim of storage-architecture superiority is made.

## Update 9 (2026-12-11): remaining probes on `fae6a2b0451bff6af43084a3345e9e057b0592f7`

**Commands:** `cd <worktree>/tests/v2 && ROOT=<worktree> python docs/v2/review/gate3-probes/fae6a2b_batch1.py` (and `fae6a2b_batch2.py`, `fae6a2b_e2_e3.py`); in-memory Relate. These are probes I designed, unless marked otherwise.

### Probe groups

| Group | Observed (`fae6a2b`) | Method | Result |
|---|---|---|---|
| **A1** fixture review and policy approval | non-synthetic depth on synthetic content → `synthetic_fixture_content_takes_only_synthetic_fixture_depth`; policy approval of a synthetic-fixture review (reconciliation items resolved first) → `synthetic_fixture_review_is_not_policy_grade`; approver without the operation → `approver_not_authorised` | runtime | PASS |
| **A2** governance without authority | `record_correction` by an ungranted actor → `corrector_not_authorised` | runtime | PASS |
| **A3** superseded versions retrievable | after retraction, claim @1 and @2 both present; @1 explainable with its own status | runtime | PASS |
| **A4** unresolved conflicts visible | 3 `ScientificConflict` nodes, `IMPORTED_UNREVIEWED`, with `treatment`; `explain_scientific_context` lists `unresolved_reconciliation` and versions; nothing averaged away | runtime (registry and explain) | PASS. Not probed: how conflicts are surfaced in hypothesis output |
| **A5** no public session mutation | `trace/api.py` imports no governance write path; registry writes need governance functions plus grants | static source inspection | PASS (static) |
| **E2** request vs evidence vs resolution | request and accept move no hypothesis; fulfilment with unrelated evidence → assessment `qualified: False`, request stays `ACCEPTED`, `is_evidence: False`, H5 stays `unresolved` | runtime | PASS |
| **E3** physical-device independence | two summaries from one channel → `shared_channels: [kitchen-pir]`, `independent_direct_sources: False`, `device_relation_unknown: True`; shared coverage, completeness and placement listed by role | runtime | PASS (no false independence) |
| **E4** NBE determinism and abstention | two reads byte-identical (`recommend`); world without authorised actors → `abstain`, `no_useful_authorized_evidence_available` | runtime | PASS |
| **F1** Self-Audit portion | audit leaves the store hash unchanged; gaps `technical` only; statement "no statement about the resident" | runtime | PASS (F1 now complete) |
| **F2** planning and What-if capability | audit questions → plan (unresolved `kitchen-pir:coverage_unverified`) → `capability_records` → What-if `capability` `reported`, adds channel, coverage and placement only, placement spaces = planned spaces, authoritative state unchanged | runtime | PASS |
| **G1** comparable episodes | 9 episodes for home-a; none from another household | runtime | PASS |

### Focused G3-08 and G3-09 checks

| Check | Observed | Method | Result |
|---|---|---|---|
| Cross-household data edge (A derived → B observation) | `SchemaViolation cross_subject_edge` | runtime | PASS |
| Same-household data edge; edge to own household (`MEMORY_OF`) | accepted | runtime | PASS |
| Channel-to-device relationship | `test_phase7_semantics.DeviceSourceIndependence` with `test_gate3_privacy`: 9 OK | developer tests reproduced | PASS (reproduced) |
| Unreviewed protective constraints effective | product constraints are `IMPORTED_UNREVIEWED`; S9 (unreviewed) still restricts after S2's retraction (Update 8) | runtime | PASS |
| Pinned receipts after retraction | `test_science_engine` (`-k test_a_relevant_scientific_correction_revises -k retract`): 4 OK | developer tests reproduced | PASS (reproduced) |

### Mutation and regression evidence

- **Targeted mutants, re-run independently.** I ran Claude Code's runner (`gate3-evidence/g3_targeted_mutants.py`) myself on `fae6a2b`, with only `SRC` and `PY` set: **8/8 caught**, every catch by assertion failures (G3M04 also had 2 errors alongside its failure). The runner checks that the mutated module is the one loaded. 4 min 52 s. Log: `docs/v2/review/gate3-probes/fae6a2b_targeted_mutants_rerun.log`.
- **Full regression.** The developer's earlier full run is **not clean**: 612 run, 2 failures, 1 error, 1 skip, all caused by the first version of the correction. The impact-based rerun (31 OK) followed the fix. **The confirming full regression on `fae6a2b` is not recorded** (locator §5.3 "recorded below when it completes"; branch head still `fae6a2b`). It remains an acceptance dependency.

### Accounting

- **All 19 original probe groups have been executed.** A1–A4, D1–D6, E1–E4, F1 (both paths), F2, G1 and G2 by runtime probes; A5 by static inspection.
- **Developer-reproduced only:** the channel-to-device check and pinned receipts after retraction.
- No new defect found. No locked V1 file changed.

### Final disposition

| ID | Status |
|---|---|
| G3-01 to G3-09 | Closed |
| Release artifact | `phase7-rc.1` / `933cfae` verified (historical). A corrected judge artifact for `fae6a2b` is not generated; release readiness is pending and separate from engine acceptance |

### Verdict

**Corrected engine `fae6a2b`: PASS on every independent review requirement.** **Gate 3 closes as PASS once one dependency is met:** Claude Code publishes the confirming full V2 regression on `fae6a2b` with no failures or errors (the owner-source skip is not a pass). Corrected release-artifact readiness is tracked separately.

## Update 10 (2026-12-11): protocol reconciliation of A-group wording; regression still pending

Checked against the original protocol (`gate3-review-protocol.md` at `9340c5e`, Area A row).

- **A4** reads: "an unresolved conflict must stay visible and not be averaged away", within Area A (registry and governance). **It does not require visibility in hypothesis output.** The Update 9 registry and explain check meets it. No further check was run; the hypothesis-output limitation stays disclosed and is not a requirement.
- **A2** reads: "an adoption without an `adopt_science_release` grant must be refused". My Update 9 A2 probe tested `record_correction` without authority, which is related but **not the protocol's operation**. I have now run the exact check on `fae6a2b` (`docs/v2/review/gate3-probes/fae6a2b_a2_adoption_grant.py`, runtime):
  - no grant: H5 `science_context.status = adoption_not_authorised:no_grant_for_actor`;
  - granted adopter (control): `applied`.
  - **PASS.**
- **A3** reads: "a superseded source must keep the historical receipt pinned while the current reads change". Update 9 verified version retrievability at runtime. **The pinned-receipt part rests on reproduced developer tests** (`test_science_engine`, 4 OK), not on a probe of mine. That limitation is disclosed.
- **A5** remains static source inspection only (disclosed).

**Full V2 regression on `fae6a2b`: still not published.** The branch head is `fae6a2b`, and the locator records only the earlier unclean run (612 run, 2 failures, 1 error, 1 skip). Gate 3 closes when Claude Code publishes a run on exactly `fae6a2b0451bff6af43084a3345e9e057b0592f7` with 0 failures and 0 errors. The owner-source skip will not be counted as a pass.

## Update 11 (2026-12-11): final regression evidence and final verdict

### Developer evidence inspected

- **`1680eed` and `072d5e3`** (`v2/gate3-corrections`): both descend from `fae6a2b`. Neither changes `src`, `tests`, `schemas` or `fixtures`; they add evidence documents only.
- **`regression-3-final-fae6a2b.log`:** `Ran 612 tests in 3862.711s`, `OK (skipped=1)`. **The log itself records no commit**; attribution to `fae6a2b` is stated only in the evidence README.
- **`regression-3b`:** the skipped owner-source test run separately against the owner's local sources: 1 OK. That run is not counted, and is not independently verifiable by me (owner-local data).
- **`g3-targeted-mutants-final-fae6a2b.log`:** 8 CAUGHT, matching my own independent rerun (Update 9).

### Independent confirmation of the tested SHA (my own run)

- **Setup:** a clean, detached checkout of `fae6a2b0451bff6af43084a3345e9e057b0592f7` (`git status` empty). In `tests/v2`: `UNSPOKEN_TEST_STORE=memory python -m unittest discover -s . -p "test_*.py"`.
- **Result: `Ran 612 tests in 3492.824s`, `OK (skipped=1)`, exit 0.**
  - 0 failures, 0 errors.
  - The single skip is `test_science_registry.OwnerSources.test_owner_matrix_imports_all_150_cells_with_nothing_approved` (owner sources are local). **611 counted as passing; the skip is not counted as a pass.**
  - The only other output was `ResourceWarning`s for unclosed test files.
- Record: `docs/v2/review/gate3-probes/fae6a2b_full_regression_independent.txt`.

### Acceptance against the original protocol

| Protocol requirement | Status |
|---|---|
| Freeze evidence (target, manifest, ledger, regression, schema, screen, V1, judge) | Frozen target `eb6d95d` and correction `fae6a2b` verified. Clean full regression on `fae6a2b`, independently confirmed. PASS 21 independently reproduced. No locked V1 file changed |
| Areas A–I, all 19 probe groups | Executed (Updates 7–10). Limitations disclosed: A3 pinned receipts and the channel-to-device check rest on reproduced developer tests; A5 is static |
| Findings G3-01 to G3-09 | All closed |
| No open P0 or P1 | Satisfied |

### Corrected judge artifact: readiness, separate from engine acceptance

- **Record:** `072d5e3` (`judge-corrected-fae6a2b.md`, `…-SHA256SUMS`). Archive `unspoken-judge-corrected-fae6a2b.tar.gz`, SHA-256 `1f0e377c…acdeaa`, 44 files.
- **Not published:** the archive is local to the owner, and its record's status line still reads "CONDITIONAL PASS". **I could not verify the archive bytes, ownership or checksum.**
- **Content check (independent):** I regenerated the artifact at `fae6a2b` (4 min 26 s). Household `1bbe19e1…` and registry `83e9fcd2…` content hashes match the record. All 9 queries `ok`. `inputs_not_available_to_caller` appears in the outputs.
- **Readiness: pending publication and archive verification.** `phase7-rc.1` / `933cfae` is unchanged and remains the verified historical release.

### Final verdict

**Gate 3: PASS for the corrected engine `fae6a2b0451bff6af43084a3345e9e057b0592f7`** (frozen RC `eb6d95d` plus correction), with the limitations listed above. This is the reviewer's recommendation; final acceptance is the owner's.

The corrected judge artifact is **not yet release-ready**: it still has to be published and its archive independently verified. Its record's "CONDITIONAL PASS" status line should be updated when it is published.

---

# Artifact review: `judge-corrected.1` (separate from the closed engine Gate 3)

Gate 3 (engine `fae6a2b`) is closed by owner acceptance of the PASS recommendation (review commit `35e4c5a`). The disclosed limitations stand: the owner-source skip; A3 pinned receipts and the channel-to-device check rest on reproduced developer tests; A5 is static only.

**Release** `judge-corrected.1` (pre-release, not a draft). Assets were downloaded from Release Assets on 2026-12-11.

| Check | Result |
|---|---|
| Tag target | `judge-corrected.1` → `fae6a2b0451bff6af43084a3345e9e057b0592f7` (the accepted engine) |
| Assets | `unspoken-judge-corrected-fae6a2b.tar.gz` (359,135 bytes); `SHA256SUMS.txt` (4,644 bytes, 45 entries) |
| Archive SHA-256 (full) | `1f0e377cde9eac0532359d921a7d3878980c3a73455f49836f73a164e8acdeaa`, equal to `SHA256SUMS.txt` and to the `072d5e3` record |
| Metadata | 44 members, all uid/gid 0 `root`/`root`, mode 0644; no PAX headers; no absolute, `..` or link entries; gzip header mtime 0, no stored filename |
| Inner checksums | 44/44 OK |
| Privacy screen | no `/Users/`, account name, email, `/home/` or Windows user path anywhere in the decompressed tree, binaries included |
| Native Relate stores | `household.rl` and `registry.rl` reopened with `relate.connect(read_only=True)` from a copy; every store file byte-identical afterwards |
| Executable queries | **9/9** rows identical to `queries.json`: 8, 4, 9, 7, 1, 2, 4, 5, 3 |
| Store content preservation | `manifest.json` content hashes household `1bbe19e1…` and registry `83e9fcd2…` equal my independent regeneration at `fae6a2b` (Update 11) and the `phase7-rc.1` content. `code.commit = fae6a2b…`, `uncommitted_changes: false` |
| Historical `phase7-rc.1` | tag still → `933cfae1d6e07c118c0f8493992f7170b4975a2a`; archive re-downloaded: SHA-256 `c9ca45719e75a7f21743f7eb8160bed2b7411d28e1eec208454a4553e33dcb4a`, unchanged |

**One P3 note:** `ARTIFACT-NOTE.txt` inside the immutable archive says "Gate 3 is a CONDITIONAL PASS", which was true when it was generated. It should be read with the release notes and this record. Changing it would change the archive checksum.

**Artifact verdict: ACCEPTED** (recommendation). `judge-corrected.1` is the verified release artifact of the accepted engine `fae6a2b`. `phase7-rc.1` stays intact as the historical artifact.

# Gate 4 preparation: independence disclosure

**I cannot confirm that I made no implementation contributions to the integrated product.** Verified with `git branch -r --contains` and `git log`:

1. **This session authored the frontend platform layer:** commits `19c7628`, `0ce80c4` and `2f7e134` on `v2/frontend-integration`, which created `frontend/assets/platform/` (states, status, transport, commands, capabilities, What-if definitions and forms, graph, cache, components, workspace mount) and its tests.
   - All three commits are ancestors of `codex/phase8-live-frontend`, `v2/frontend-product-completion` and **`v2/phase8-product-integration` (`6309f2f`)**.
   - All 12 platform files are present there, later extended by +1,893/−165 lines.
   - Product views import them (`assets/product/graph-view.js`, `ui.js`, `whatif-view.js`, `diagnostics.js`, `format.js`).
2. **Another Devin session** (assigned Phase 8 frontend product engineering, the same agent product) authored a further series on `v2/phase8-product-integration`: `fee9486`, `63029c4`, `021acaf`, `5e4f629`, `2911050`, `b18fb26` and `7d718f2` (the last being a WIP checkpoint handed to Claude Code).
3. Earlier review fixes of mine (Gate 1 and Gate 2) are in the engine ancestry. Those were accepted under their gates and are not new Phase 8 work.

**Consequence for Gate 4:**
- I must not be the independent acceptance reviewer for the frontend platform layer or for modules built on it.
- I also recommend not treating another Devin session's product code as independently reviewed by Devin.
- I can review the parts implemented by Claude Code (application service, HTTP, sessions, persistence, deployment), with this disclosure attached.
- **Owner decision needed:** who independently accepts the frontend and integrated-product modules.

**Remaining Gate 4 dependencies:**
- a frozen, published Phase 8 integration target (commit), with its backend and frontend parts identified;
- the owner's decision on frontend acceptance ownership (above);
- the agreed `unspoken.api/1` route table and schemas, as frozen in the target;
- the target's own verification evidence (full regression, end-to-end browser and live-parity runs, deployment and Linux evidence) for independent inspection.
