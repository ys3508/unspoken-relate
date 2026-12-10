# Foundation remediation report

Baseline `499a22e5c5b4aaf757a8e598eace857468ca1262`. Branch `v2/foundation-review`. Finding IDs refer to [foundation-independent-audit.md](foundation-independent-audit.md).

Principles followed: a targeted fix per reproduced defect; no rewrite of working components; no V1 locked file, specification, fixture answer or benchmark material changed; and no legitimate test weakened. One baseline assertion changed meaning; it is explained under AUD-02.

## 1. Changes by file

| File | Change | Findings |
|---|---|---|
| `src/unspoken/governance/gateway.py` | Per-issue seal held in a `WeakKeyDictionary` together with the authorised fields; `verify` compares them. Withdrawal in force regardless of the clock | AUD-07, AUD-08 |
| `src/unspoken/store/base.py` | `_released()` / `_row_scopes()`: scoped reads checked against what they found; unscoped reads, `dump`, `content_hash` and export omit withdrawn subjects; filter values type-checked; `raw_query` read-only (classify + rollback); `apply(..., replay=True)` | AUD-01, -02, -13, -14, -03 |
| `src/unspoken/store/ingest.py` | `catch_up` rewritten around `_replay`: refuses store ahead of journal and stores built before a journal rewrite, finishes an interrupted erasure from the journal (skipping erased entries), replays `withdrawal` entries, records `journal_head`/`journal_head_seq`. New quarantine `correction_known_before_original`; observed coverage cannot be known before its window ends | AUD-03, -05, -06, -09, -12, -15 |
| `src/unspoken/governance/privacy.py` | `withdraw_consent(store, journal, …)` journals the withdrawal; `apply_withdrawal`; erasure re-ordered journal-first (`erasure_intent` → store → marker → redact → compact); `_require_level`; same-gateway check; quarantined registry bodies matched; torn tails scrubbed; `extra_paths`; directory stores refused | AUD-03, -04, -06, -10, -19, -24 |
| `src/unspoken/journal/journal.py` | Outcomes `erasure_intent`, `withdrawal`; `pending_erasure`, `erasure_marker`, `entry`, `torn_files`; torn tail written only for the current load; directory fsync on creation | AUD-03, -23, -25 |
| `src/unspoken/store/writer.py` | `check_value` public and bounded to int64; dependency cut-off requires a cut-off in the dependency's family and covers derived-on-derived | AUD-11, -13, -16 |
| `src/unspoken/store/relate_store.py`, `sql_store.py` | `is_read_only`; Relate `raw` runs in a rolled-back transaction | AUD-14 |
| `src/unspoken/contracts/records.py`, `ids.py`, `timebase.py` | `fullmatch`; int64 bounds; overflow is a contract error; text refuses controls, separators and lone surrogates; day must be `YYYY-MM-DD` | AUD-11, -17, -21, -22 |
| `src/unspoken/contracts/export_schema.py`, `schemas/ingest-1.schema.json` | Schema regenerated from code: integer bounds and the text pattern | AUD-11, -21 |
| `src/unspoken/governance/holdout.py` | Checks the given and the link-resolved path; session key up to the first dot; archives need a declared dataset; case-insensitive dataset prefix; honest docstring | AUD-18 |
| `tests/v2/test_foundation_review.py` (new) | 37 regression tests, one class per finding | all fixed findings |
| `tests/v2/_child.py` | `erase <point>` and `withdraw` crash modes | AUD-03, -06 |
| `tests/v2/_support.py` | Synthetic `CANARY` record; `assessment()` default cut-off T0; `Env` closes its handles if construction fails | AUD-16, test hygiene |
| `tests/v2/test_governance.py` | Withdrawal test adapted to the new signature and semantics (below) | AUD-02, -06 |
| `tests/v2/test_store.py` | Failed-write test simplified; both engines; also checks the node is absent | AUD-27 |
| `tests/v2/mutation_check.py` | Runs mutants in private copies, baseline-must-pass, parallel, `--only`, exit status; 35 mutants (12 original, 1 adapted) | AUD-20 |

## 2. Rationale for the less obvious choices

**Raise, don't filter, for scoped reads (AUD-01).** A caregiver who asks for household A and would receive B has made a mistake or an attack; a silent filter hides both. Unscoped reads by system roles, by contrast, *filter* withdrawn subjects: an engine sweep should keep working when one subject withdraws, and withdrawal means the subject becomes invisible, not that every query fails.

**Hiding withdrawn subjects from `content_hash` (AUD-02).** `content_hash` is a read of content, and owner decision 2 says reading stops. The baseline test `test_withdraw_consent_stops_processing_and_survives_a_restart` asserted the hash was unchanged "because nothing was deleted". I kept that intent — it now asserts the complete stored content (`_dump(..., hide_withdrawn=False)`) is unchanged — and added the assertion that the hash, being a read, changes. Parity between engines is unaffected because the withdrawal is journalled (AUD-06) and both stores load it.

**Journal-first erasure (AUD-03).** The alternative — keep store-first and add more store-side flags — cannot survive the loss of the store, which is exactly when the journal is used. The intent entry names the subject and the entries to remove; it lives only until step 3, where it is redacted with them. Between step 1 and step 3 the subject's identifiers are in the journal, as they already were. Replay skips the named entries instead of applying-then-deleting them, so a rebuilt file never receives the erased bytes (an applied-then-deleted replay would also be compacted, so this is defence in depth; the corresponding mutant is equivalent and is recorded as such).

**Replay is not checked per subject (AUD-03, AUD-06).** Replay re-materialises records the journal admitted. After a journalled withdrawal no further record for that subject can be admitted (ingest refuses), so replay cannot be used to add new data for a withdrawn subject; refusing it only made rebuilds impossible. The flag is accepted only for batches with a journal sequence number.

**Stale-store detection by head hash (AUD-05).** Redaction rewrites the chain from the first stub onwards; a store that recorded the hash of entry *k* can tell whether entry *k* is still the same entry. The erasing store re-records its head after redaction, so only stores that did not take part are refused. Detection, not deletion: deleting files is left to the operator.

**Strict filter types (AUD-13).** Aware datetimes at a non-zero offset are now refused by `Store.select` rather than converted. `View` converts contract strings itself; internal callers should pass UTC. A loud refusal is preferable to a second normalisation path.

**Coverage rule (AUD-15).** Only states that claim observation (`verified_available`, `partial`) are refused before their window ends; announced outages stay possible. This is a policy choice flagged for the owner.

**Holdout guard (AUD-18).** Resolving links and refusing undeclared archives closes the cheap bypasses while keeping "never reads the file". Hard links and copies are undetectable by any path check; the docstring now says so and the readiness gate keeps real scripted-CASAS access blocked on the allowlist anyway.

## 3. Behaviour and API changes downstream code must know

- `privacy.withdraw_consent(store, journal, gateway, grant, scope_id)` — new `journal` argument; refuses a store not level with its journal or a gateway other than the store's.
- `privacy.erase_scope(..., extra_paths=())` — new optional argument; refuses directory stores and lagging stores; returns `journal_entries_removed` including the intent stub.
- `Store.select` refuses mistyped filter values (`property_type`, `time_type_mismatch`); `Store.select/get` raise `scope_not_granted` when a scoped read finds other subjects; unscoped reads omit withdrawn subjects.
- `Store.raw_query` refuses non-read statements (`raw_query_read_only`).
- Derived nodes with dependencies need a cut-off in the dependency's time family (`missing_cutoff`).
- New journal outcomes: `withdrawal`, `erasure_intent`. New quarantine reason: `correction_known_before_original`. Coverage `verified_available`/`partial` known before window end → `available_before_event`.
- Store meta gains `journal_head` and `journal_head_seq` on the authoritative store too.

Stores and journals created by the baseline remain readable (no schema version change; the new meta keys are optional), but none exist outside temporary test directories.

## 4. Regression tests

37 new tests in `tests/v2/test_foundation_review.py` (two are subTest loops over 5 crash points each). Run against the baseline `src/` in a separate worktree, the 36 tests that existed at that point gave 31 failing tests (22 failures and 17 errors, subtests counted separately) and 5 passing; the 5 are explicitly documented as pinning already-correct behaviour or positive requirements (own-household reads, canary absence after a completed erasure, repeated erasure, a grant from another gateway, equivalent offsets). The directory-store test was added after that run; its reproduction is in the audit (AUD-24). Details in `foundation-test-results.md` §4.

## 5. Remaining risks

| Risk | Why it remains | Mitigation now | Needed later |
|---|---|---|---|
| No authentication; in-process enforcement; files bypass Store (AUD-28) | Requires a service boundary | Real-data modes and erasure blocked; synthetic only | Store-owning service, authenticated callers, OS permissions, encryption at rest |
| Physical erasure | Byte scans see only the active files | Erasure enabled for synthetic stores only; `pending_governance_review` for real data | Backup/snapshot policy, media sanitisation, governance review |
| Copies outside the store directory | Not visible to the process | Stale stores refused if they ever caught up | Inventory of copies; backup purge procedure |
| Caller-held logs (AUD-19) | Logs are owned by callers | `extra_paths` residue check | Erasure-aware receipt/log store (TRACE step) |
| Power-loss durability (AUD-29) | Not testable here | Journal fsync + replay; directory fsync | Test on target hardware/FS |
| Backend refusal after journal append (AUD-30) | Validation can never be proven complete | Fails closed and is visible | Operator repair tool |
| Stale vs current presentation (AUD-31) | No consumer yet | Stale flags maintained | Phase 2 view API must refuse or label stale derived records |
| `raw_query` sees labels/withdrawn on synthetic stores (AUD-32) | Debug surface | Synthetic + researcher only, logged, read-only | Remove before any benchmark scoring run, or restrict to offline scorer |
| Re-ingest after erasure (AUD-34) | Needs a non-identifying block list | — | Owner/governance decision |
| Hard links / copies past the holdout guard | Path checks cannot see them | Allowlist absent ⇒ scripted CASAS refused | OS-level isolation of raw data |
| Linux unverified (AUD-35) | No Linux host in this session | macOS, Python 3.11–3.14 verified | CI on Linux |
