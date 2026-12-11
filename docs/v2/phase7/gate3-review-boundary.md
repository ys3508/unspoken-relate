# Gate 3 review boundary (Phase 6–7 integrated)

**Status: ready for independent review. Gate 3 has not passed.** This is not a Gate 3 PASS. It
claims no full scientific validation and no clinical efficacy.

## 1. Frozen source and ancestry

| Item | Value |
|---|---|
| Branch | `v2/science-whatif-intelligence` |
| Frozen source commit | `feae61d` for code and the full regression. The next commit changes only one test's path constant and documentation (§9) |
| Accepted Gate 2 ancestry | `6ba48a0` (Gate 2 integration, accepted as PASS WITH DOCUMENTED NON-BLOCKING LIMITATIONS) → Phase 6 `2a86aac` → Phase 7 |
| Phase 7 commits | `dccf0b8` (7G), `6314ae0` (7A/7C, pure 7B), `3fb9541` (frozen evaluation protocol), then the 7B/7D/7E/7F/7H commits listed by `git log 2a86aac..HEAD` |
| Not merged | `main` is untouched |

## 2. Review map

| Review item (§48) | Where |
|---|---|
| Complete scope ledger | `capability-ledger.md`; preflight `docs/v2/science/phase7-preflight.md` |
| Scientific source and review contract | `docs/v2/science/phase7a-scientific-registry.md`; `src/unspoken/science/` |
| Actual scientific reasoning integration | `hypothesis/engine.py` (`_science_context`, `_family_science`, `_with_rationale`, `_nbe_science`); `science/reasoning.py`; `tests/v2/test_science_engine.py`; scenario D |
| What-if execution architecture | `docs/v2/science/phase7def-whatif-selfaudit-capability.md`; `src/unspoken/whatif/` |
| Isolation proof and tests | `whatif/engine.py` fingerprint (store content hash, journal entries and head, queue, notifications); `test_whatif` (IsolationGuard, Parity); Store.open refuses a persistent or non-Relate WHAT_IF store; ingest refuses `WHAT_IF` origin in actual stores |
| Capability self-audit | `audit/selfaudit.py`; `test_selfaudit_capability`; scenario F |
| Sensor capability planning | `capability/planning.py`; scenario F |
| Evidence lifecycle, care governance, source independence fixes | `docs/v2/science/phase7g-semantic-completion.md` (7G) |
| Cross-layer execution order | §4 below |
| Frontend interfaces | `frontend-contract-phase7.md`; `schemas/read-0.3-provisional.schema.json`; `examples/contracts/` |
| Verification ledger | §9 below |
| Public evaluation | `docs/v2/evaluation/connected-context-*` and `backend-comparison.*` |
| Persistent synthetic judge artifact | `judge-artifact.md`; `examples/` |

## 3. How science enters reasoning (and where it stops)

Science is adopted per household by an authorised `science_adoption` request (grant operation
`adopt_science_release`). Each adoption pins a release by content hash. The engine uses the
registry only if the open release has exactly that hash. Adopting, changing or retiring a release
retargets the household's changes through the ordinary revision queue.

What science changes:
- **requirements** gain a `scientific_rationale` (measurement conditions, what the modality cannot
  establish);
- **candidate propositions** are added from reviewed templates, each `unresolved`;
- the **NBE** carries a rationale per candidate and the unobservable questions.

What science never changes: presence, relationship, conflict and applicability states; evidence
counts; authorisation, urgency, burden, privacy and cost; and the evidence of a TRACE receipt
(`scientific_context.contributes: false`). The NBE can change only through narrow-only
scientific suitability. Narrowing or excluding a household-sensing candidate is computed and
reported (`selection_changed_by_science`, acceptance R28). Receipts of versions computed before adoption
keep their ids.

## 4. Cross-layer execution order

One journal entry is applied, then the revision worker runs these handlers in order: observability,
then memory, then care, then hypothesis. Each handler reads only versions the previous ones wrote
at or before the same journal position. A What-if branch rebuilds the same order in an in-memory
Relate store from the scope's journal records, compares a baseline rebuild with the actual store
(parity), and only then applies the operation.

## 5. Known limitations

The categories below are kept apart.

| Category | Limitation |
|---|---|
| Genuine technical constraint | Relate 1.6.0 does not lock a writer against open readers, so the registry release is pinned by a content hash plus the application's own lock file. Connections are thread-bound. What-if branches are in-memory only, so a branch is discarded with its report and branch receipts are not offered. |
| Scientific inference boundary | Motion/PIR cannot establish diagnosis, cause, or a resident's identity in a shared household; enforced by `InferenceBoundary` and product constraints. Population applicability of synthetic claims is unknown by construction. |
| Governance boundary | Authority grants are synthetic and unauthenticated. The label partition is readable only by an offline scorer. Owner scientific sources stay local, and only their structure and checksums are used. |
| Missing implementation | No HTTP bridge or deployed endpoint (Phase 8, to be agreed with Codex). No resident-level attribution. Capability planning uses declared candidate attributes, not measured costs. |
| Unexecuted verification | Linux and Windows not run (Phase 7 run on macOS 15 arm64, Python 3.14.0 only). The full Gate 1/Gate 2 mutant sets were not rerun; they are carried forward per §9. Store files are packaged in a local release bundle (`judge-artifact.md`) but not published. |
| Future real-world research requirement | Real-data adapters, validation on real households, the label audit on real annotations (TIHM, MAISON), any clinical or care-effectiveness claim. |

## 6. Owner decisions outstanding

1. Whether to publish the judge release bundle (`unspoken-phase7-judge-5e80927.tar.gz`, screened
   with 0 findings) as a GitHub pre-release. That keeps store files out of git, so V2-04 is
   unchanged. The exact command is in `judge-artifact.md`; nothing has been published.
2. Bridge ownership and the isolated synthetic session model for Codex (Phase 8).
3. Whether the synthetic registry fixtures are an acceptable public stand-in for the owner's
   Biomni sources, which stay local. Fixture approvals carry review depth `SYNTHETIC_FIXTURE`. They
   are not presented as full-text scientific review, and no genuine reviewer approval exists.
4. **R28–R33.** *Corrected on `v2/gate3-corrections` (Gate 3 finding G3-04).* This item was written
   before the R28–R33 text was available and is superseded: R28–R33 are defined, implemented and
   verified in [acceptance-r28-r33.md](acceptance-r28-r33.md). The earlier wording said that no
   readable document defined them and that they were unaddressed; that was true when written and is
   no longer the state of the release candidate.

## 9. Verification ledger (actual final runs)

| Check | Code | Result |
|---|---|---|
| Full V2 regression, in-memory Relate (`unittest discover -s tests/v2`) | `feae61d`, clean | **533 tests OK**, 0 skipped, 1401 s |
| `test_store` and `test_repository` on file Relate and on SQLite | path-fix commit | OK on both |
| 7G mutants (14) | `184008a`, clean | 14/14 caught by assertion |
| Phase 7 mutants (B, D, DF, E, EF; 31) | three recorded snapshots | all caught by assertion; carried forward (`phase7-verification-ledger.md`) |
| Mutant target text present exactly once at HEAD (45 mutants) | HEAD | 45/45 |
| Connected-context evaluation (frozen at `3fb9541`) | `184008a` | engine 11/12 (CC07 not met), events-only 2/12, flat 1/12, reproducible |
| Backend comparison | `5e80927` | semantic parity identical; revision scope identical |
| Judge artifact | `5e80927`, clean | 9/9 queries; reopened read-only with identical rows; deterministic store hashes |
| Schema validation of the engine examples | `5e80927` | 4 example kinds that have a schema definition validated; others have no schema yet (read contract is provisional) |
| Release screen: judge bundle, examples, verification logs | — | 0 findings each |
| Release screen: whole tracked tree | `feae61d` | 2 unexplained (absolute local path in two files). Fixed in the next commit; earlier unpushed commits still contain it (owner decision, delivery report) |
| V1 public integrity (`verify_public.py`) | — | PASS 21; Level 2/3 not run as before |
| Tracked store files (`.rl`, `.db`, `.journal`) | HEAD | 0 |

Mutation provenance, snapshots and carry-forward: `phase7-verification-ledger.md`.
