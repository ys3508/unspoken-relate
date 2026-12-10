# Unspoken V2 foundation — independent audit

Date: 2026-12-09. Auditor: Devin (independent of the implementation). Baseline: branch `v2/foundation`, commit `499a22e5c5b4aaf757a8e598eace857468ca1262` (Claude Code, steps 0–1 of `docs/v2/implementation-plan.md`). Review branch: `v2/foundation-review`.

Companion documents: [foundation-remediation-report.md](foundation-remediation-report.md) (fixes), [foundation-test-results.md](foundation-test-results.md) (commands and results), [care-lifecycle-transition-review.md](care-lifecycle-transition-review.md), [foundation-readiness-gate.md](foundation-readiness-gate.md), and the implementation report [../foundation-implementation-report.md](../foundation-implementation-report.md).

## 1. Method

1. Reproduced every handoff claim before touching code (`foundation-test-results.md` §2).
2. Read all of `src/unspoken/` (2,844 lines of Python at baseline), `tests/v2/`, the fixture, the schema, and the design documents named in the brief: Spec v0.2, Ontology v0.1, the research reconciliation and roadmap, `spec-technical-review.md`, `implementation-plan.md`, `relate-capability-spike.md`, `biomni-reconciliation.md` and the holdout disclosure.
3. Wrote throwaway reproduction scripts (outside the repository). They ran against real persistent stores: Relate `.rl` files, SQLite files and journal files, which were reopened after the operation. Synthetic canary values were used for the erasure checks.
4. Fixed each reproduced defect and turned each reproduction into a regression test. I then ran that test against the baseline `src/` in a separate worktree to show it fails there (`foundation-test-results.md` §4).
5. Extended the mutation check from 12 to 35 mutants and moved it off the working tree.

What I did not do: read the untracked local Biomni/UIB files, the scripted-CASAS data, the holdout or any private archive; train or tune anything; or change any V1 locked file, `RELEASE_MANIFEST.json`, `docs/main/` or the approved specifications. During the session, three further untracked paths appeared in the working tree (`docs/UIB/`, `docs/v2_update/` and `docs/v2/observability-engine-spec.md`). I did not create, read or commit them.

## 2. Implementation inventory (baseline, independently checked)

| Area | Files | What actually exists at 499a22e | Verified by |
|---|---|---|---|
| Contracts | `contracts/{enums,ids,jsonio,records,timebase,export_schema}.py`, `schemas/ingest-1.schema.json` | `unspoken.ingest/1` for 9 entity types (release, platform, household, participant, channel, observation, coverage, context_fact, label). Closed field lists, strict JSON, per-release time basis, UTC normalisation, generated JSON Schema | reading, tests, repro |
| Modes | `governance/modes.py` | `SYNTHETIC_LAB`, `RESEARCH_REPLAY` enabled; `PROSPECTIVE_PILOT`, `LIVE_CARE` refused | tests |
| Gateway | `governance/gateway.py` | In-process policy `gateway-policy/0`; roles, actions, record-kind partitions, consent grants (in memory), withdrawal (in memory plus a store mark), decision log | tests, repro |
| Holdout guard | `governance/holdout.py` | Voluntary `guarded_open`; path markers; allowlist by environment variable | tests, repro |
| Export | `governance/export.py` | Synthetic-only export of non-label nodes; path and e-mail screen | tests |
| Privacy | `governance/privacy.py` | Revoke access (gateway), withdraw consent, erasure (synthetic only) with journal redaction and store compaction | tests, repro |
| Journal | `journal/journal.py` | Append-only JSONL with a hash chain and an fsync per entry, torn-tail set-aside, `flock` single owner, redaction | tests, repro |
| Write layer | `store/writer.py`, `store/schema.py`, `store/mapping.py` | Vocabulary, enumerations, endpoints, identity scope, time families, version chains, cut-off, bounded cycle check | tests, repro |
| Stores | `store/base.py`, `relate_store.py`, `sql_store.py` | Relate 1.6.0 authoritative store; SQLite control built only by replay; content hash; durable revision queue; compaction | tests, repro |
| Read view | `store/view.py` | As-of reads by known-at time, read log, receipt basis hash | tests |
| Not implemented | — | Observability engine, memory, TRACE claims/verifier, decisions, lifecycle, notifications, revision engine, hypotheses, planner, label audit, branches, replay runner, adapters | `implementation-plan.md` §6 steps 2–10 |

## 3. Findings summary

| ID | Sev | Component | Finding | Status |
|---|---|---|---|---|
| AUD-01 | P0 | `store/base.py` `select`, `get` | A read limited to one household returned other households' records | Fixed |
| AUD-02 | P0 | `store/base.py` reads, `dump`, `governance/export.py` | Subjects whose consent was withdrawn stayed readable through unscoped reads, dumps, content hashes and exports | Fixed |
| AUD-03 | P0 | `governance/privacy.py`, `store/ingest.py` | A crash during erasure, followed by a rebuild of the store from the journal, brought the erased subject back | Fixed |
| AUD-04 | P0 | `governance/privacy.py` | Erasure missed quarantined registry bodies and torn-tail files, and the residue check could not see them | Fixed |
| AUD-05 | P1 | `store/ingest.py` `catch_up` | A comparator store or authoritative copy built before an erasure kept the erased data, and `catch_up` carried on silently | Fixed |
| AUD-06 | P1 | `governance/privacy.py`, `journal` | Withdrawal was not in the journal: a rebuilt store and the SQLite comparator did not know about it | Fixed |
| AUD-07 | P1 | `governance/gateway.py` | Whether a withdrawal was in force depended on the gateway clock (fail-open) | Fixed |
| AUD-08 | P1 | `governance/gateway.py` | A copy of any grant with changed role, action or kinds still verified, without a decision-log row | Fixed |
| AUD-09 | P1 | `store/ingest.py` | A store ahead of its journal reported new records as `accepted` and silently did not store them | Fixed |
| AUD-10 | P1 | `governance/privacy.py` | Erasure on a store behind its journal skipped another subject's record permanently | Fixed |
| AUD-11 | P1 | `contracts/records.py`, `store/writer.py` | An integer beyond 64 bits passed validation, was journalled, then failed in Relate, wedging ingest even after restart | Fixed |
| AUD-12 | P1 | `store/ingest.py` | A correction could declare an earlier known-at time than the record it corrects, changing past as-of answers | Fixed |
| AUD-13 | P1 | `store/base.py` `select` | A mistyped filter value matched nothing in Relate and something in SQLite (silent parity break) | Fixed |
| AUD-14 | P1 | `store/base.py` `raw_query` | A raw query could delete records, change the store meta or drop constraints, all without a journal entry | Fixed |
| AUD-15 | P2 | `store/ingest.py` | Coverage marked `verified_available` or `partial` could be known before its window ended | Fixed (owner review) |
| AUD-16 | P1 | `store/writer.py` | The cut-off check was skipped when a derived node had no cut-off, or one in another time family, and for derived-on-derived dependencies | Fixed |
| AUD-17 | P2 | `contracts/ids.py`, `records.py` | Identifier patterns accepted a trailing newline, giving a second spelling of one identifier | Fixed |
| AUD-18 | P1 | `governance/holdout.py` | The holdout guard was bypassed by symbolic links, multi-suffix names, archives and upper-case dataset ids | Fixed except hard links and copies |
| AUD-19 | P2 | `store/view.py` with `privacy.py` | A caller's read-log file keeps identifiers after an erasure; the erasure did not know about it | Partly fixed |
| AUD-20 | P2 | `tests/v2/mutation_check.py` | The mutation check mutated the working tree in place | Fixed |
| AUD-21 | P2 | `contracts/records.py` | A lone surrogate crashed `offer()` with no journal entry; control characters were accepted | Fixed |
| AUD-22 | P3 | `contracts/timebase.py` | The day basis accepted ISO week and ordinal forms | Fixed |
| AUD-23 | P2 | `journal/journal.py` | Every redaction wrote an old torn tail out again under a new name | Fixed |
| AUD-24 | P2 | `governance/privacy.py`, `store/base.py` | Erasure of a directory-mode store failed in compaction after the journal was redacted, and failed again on every restart | Fixed (refused) |
| AUD-25 | P3 | `journal/journal.py` | Creating a new journal did not fsync the directory | Fixed (not testable here) |
| AUD-26 | P3 | `public_verify/verify_public.py` (V1, locked) | Reports "235 files" for 236 manifest entries | Not changed (locked file) |
| AUD-27 | P3 | `tests/v2/test_store.py` | The SQLite branch of the failed-write test swapped journals by hand | Fixed |
| AUD-28 | P0 for real data | gateway / process model | No authentication: actors declare their own role; enforcement is in-process; `store._b` and the files bypass it; logs are not tamper-evident | Open; real data blocked |
| AUD-29 | P1 | Relate durability | Durability under power loss (as opposed to process kill) is not verified | Open |
| AUD-30 | P2 | `store/ingest.py` | A backend failure after the journal append (other than AUD-11) still stops ingest until repaired by hand (fails closed) | Open, documented |
| AUD-31 | P2 | revision queue / view | No read path yet tells current from stale derived records; derived nodes are not journalled | Open; Phase 2 requirement |
| AUD-32 | P2 | `raw_query` | Raw reads on synthetic stores see the label partition and withdrawn subjects | Open, documented |
| AUD-33 | P2 | gateway | Consent grants and revocations are in memory only (fails closed after restart) | Known limitation |
| AUD-34 | P2 | privacy | After erasure, nothing stops a record under the same source key being ingested again | Owner decision |
| AUD-35 | P2 | platform | Not run on Linux or Windows; `fcntl` rules out Windows | Open |
| AUD-36 | P3 | performance | Measured, not optimised (§5) | Information |

Severity scale: P0 is a privacy, isolation or research-integrity failure in the synthetic environment, or a real-data blocker. P1 can corrupt or silently lose data, or mislead downstream modules. P2 is a defect with limited reach, or a hardening item. P3 is cosmetic or minor.

## 4. Findings in detail

Each entry gives the reproduction that failed at 499a22e. Fix, regression test and residual risk are listed briefly here and fully in the remediation report.

### AUD-01 (P0) Reads limited to named subjects returned other subjects' records

- **Where:** `Store.select`, `Store.get` (`src/unspoken/store/base.py`).
- **Reproduction:** a caregiver grant with consent for `home-a` only. `store.select(g, "Observation", [("scope_id","=",HOME_B)], scope_ids=[HOME_A])` returned `hm-0800@1` (home-b). `select(g, "Observation", [], scope_ids=[HOME_A])` returned all 7 observations. `get(g, [HOME_B, hm-0800@1], scope_ids=[HOME_A])` returned both.
- **Root cause:** the store authorised the scope the caller *declared*, never the scope of what it *found*. `View` happens to filter by its own declared scope, which is why the existing tests (all through `View`) passed.
- **Impact:** household isolation failed on the public store API. Any Phase 2 module that called `Store` directly would leak across households.
- **Fix:** `Store._released()` works out each returned row's subject: its `scope_id`, itself if it is a Scope node, or for coverage the channel's scope. A read limited to subjects raises `scope_not_granted` if any row falls outside them, or if a row's subject cannot be established and it is not non-subject metadata (release, source record, tombstone, label process).
- **Test:** `ReadsAreCheckedAgainstWhatTheyFind` (3 tests). **Mutant:** AUD-01.
- **Residual:** derived nodes carry no subject yet, so scoped readers are refused them (fails closed). Phase 2 must give derived nodes a subject scope.

### AUD-02 (P0) Withdrawn subjects stayed readable

- **Where:** `Store.select/get/dump/content_hash`, `export_snapshot`.
- **Reproduction:** after `withdraw_consent(HOME_A)`, `select(engine, ..., scope_ids=None)` returned 6 home-a observations, and `export_snapshot` wrote a snapshot containing `home-a`.
- **Root cause:** the withdrawal check sat in `Gateway._decide` and ran only when the request named scopes. Unscoped reads never consulted it.
- **Impact:** contradicts owner decision 2 ("all further reading and processing for the subject stops"). An export after withdrawal published the subject.
- **Fix:** unscoped reads leave out rows of withdrawn subjects, and so do `dump`, `content_hash` and the export (through `_dump`). Compaction still compares the full content, through `hide_withdrawn=False`.
- **Test:** `WithdrawalStopsEveryRead.test_unscoped_reads_dump_and_export_leave_the_subject_out`. The baseline test `test_withdraw_consent_stops_processing_and_survives_a_restart` asserted that the content hash was *unchanged* after withdrawal. Its stated intent is "nothing was deleted", so it now checks that the full stored content is unchanged *and* that the hash, which is a read, changes. **Mutants:** two AUD-02 mutants.
- **Residual:** `raw_query` (synthetic, researcher only) still sees everything (AUD-32).

### AUD-03 (P0) Erasure was not crash-safe against a rebuild from the journal

- **Where:** `erase_scope`, `resume_erasure` (`governance/privacy.py`), `catch_up` (`store/ingest.py`).
- **Reproduction:** an erasure interrupted after the store transaction and before the journal redaction (`journal.redact` raising). Then the store file was lost, which is the case the journal exists for ("the input log from which a store is built or rebuilt"). A rebuild from the journal restored all 6 erased home-a observations, and the journal still held `home-a`. A second defect showed up on the way: in the same process the gateway already knew of the withdrawal, so `catch_up` refused to replay history at all (`consent_withdrawn`). That made a rebuild impossible.
- **Root cause:** the only record that an erasure was in progress (`erasure_pending`) lived in the store. The journal, the source of truth, held no trace of the intent until the end. Replay also re-ran the per-subject consent check on records admitted before the withdrawal.
- **Fix:** the erasure now writes its intent to the journal first. There are four steps:
  1. a journal `erasure_intent` entry naming the subject and the entries to remove;
  2. one store transaction (delete, tombstone, stale marks, pending flag);
  3. the journal `erasure` marker, then the redaction, which also turns the intent into a stub;
  4. compaction, after which the pending flag is cleared.

  `catch_up` finishes whatever is left, from the journal alone if necessary, and skips the named entries rather than re-applying them. Journal replay authorises writes without the per-subject check (`Store.apply(..., replay=True)`), since replay restores records the journal admitted before any withdrawal.
- **Test:** `ErasureSurvivesACrashAtEveryStep`: real child processes die at each of 5 points (`intent`, `store`, `marker`, `redacted`, `compacted`), and the parent restarts with the store, then again with the store deleted and rebuilt (10 cases). Each case checks that there is no pending state, that `applied_seq == len(journal)`, that the chain verifies, that there is exactly one marker, that no canary, `home-a` or `km-0700` byte remains in any file, that the content hash equals an uninterrupted erasure, that a SQLite rebuild matches, and that ingest continues. **Mutant:** AUD-03.
- **Residual:** an erasure cannot reach copies outside the store directory (backups, file-system snapshots, other machines). See the readiness gate.

### AUD-04 (P0) Erasure left subject data in quarantined bodies and torn tails

- **Reproduction:** (a) a quarantined `registry_conflict` household record for `home-a` was still in the journal after erasure (`"home-a"` present), and the residue check passed. (b) A torn tail naming `home-a` was set aside as `main.journal.torn-18` and survived erasure.
- **Root cause:** `_journal_seqs` matched raw quarantined bodies only by `subject_scope` and `channel_key`. A registry body names its subject by `entity_type` and `source_key`. The residue check scanned for logical identifiers, which raw bodies never contain, so it could not see either leak. Torn files were outside the erasure entirely.
- **Fix:** registry and channel bodies are matched by type and key. Torn files naming the subject or its channels are deleted, and the residue check also scans torn files and caller-named files.
- **Test:** `ErasureLeavesNoCopyBehind` (canary, quarantined bodies, torn tail). **Mutants:** two AUD-04 mutants.

### AUD-05 (P1) Stale comparator and stale authoritative copies

- **Reproduction:** a SQLite control was built before an erasure. After the erasure, `catch_up` on it returned normally and it still held 6 home-a rows, with the canary bytes in `ctl.db`. Its hash differed from the authoritative store, but nothing reported that.
- **Root cause:** the docstring "then discard and rebuild any control store" was not enforced. The journal head recorded by the control was written and never checked.
- **Fix:** each store records `(journal_head_seq, journal_head)` whenever it catches up, and erasure re-records it after redaction. `catch_up` refuses a store whose recorded entry no longer has that hash (the journal was rewritten), or which is ahead of the journal.
- **Test:** `test_a_comparator_built_before_the_erasure_is_refused_not_silently_updated`, `test_a_copy_of_the_authoritative_store_made_before_the_erasure_is_refused`. **Mutant:** AUD-05.
- **Residual:** the stale file is refused, not deleted. A copy that never caught up after creation is not detectable this way.

### AUD-06 (P1) Withdrawal was not in the journal

- **Reproduction:** after withdrawal, a Relate store rebuilt from the same journal with a fresh gateway reported `is_withdrawn(home-a) == False`. The SQLite control behaved the same way.
- **Fix:** `withdraw_consent(store, journal, gateway, grant, scope_id)` appends a `withdrawal` journal entry, and replay writes the mark and tells the gateway. The entry names the subject, so a later erasure redacts it with the rest. This changes the API: `journal` is a new parameter.
- **Test:** `test_the_withdrawal_is_journalled_and_every_rebuild_keeps_it` (both engines), `test_a_rebuild_in_a_process_that_already_knows_the_withdrawal_still_works`, and the kill test `test_a_kill_after_the_journal_entry_is_finished_on_restart`. **Mutant:** AUD-06.

### AUD-07 (P1) Withdrawal could be bypassed by the clock

- **Reproduction:** the store was reopened with a gateway whose clock was earlier than the withdrawal time, and the engine read all 6 withdrawn observations.
- **Root cause:** the check was `withdrawn_at <= now`.
- **Fix:** any withdrawal on record is in force. **Test:** `test_a_withdrawal_on_record_holds_whatever_the_clock_says`. **Mutant:** AUD-07.

### AUD-08 (P1) Grants could be edited

- **Reproduction:** `dataclasses.replace(engine_read_grant, actor=Actor("x","researcher"), action="export")` passed `verify`, and `export_snapshot` wrote 17 nodes. No export decision was logged.
- **Root cause:** one gateway-wide seal, copied with the dataclass.
- **Fix:** each issue gets its own weakly held seal, and the gateway records exactly what it authorised. `verify` compares the grant's fields with that record.
- **Test:** `GrantsCannotBeEdited`. **Mutants:** the adapted "grant seal not checked" mutant and AUD-08.
- **Residual:** AUD-28. Actors are self-declared, so any code in the process can ask for any role.

### AUD-09 (P1) Store ahead of journal: silent loss

- **Reproduction:** the journal was truncated to 10 entries while the store had applied 17. A new observation got outcome `accepted`, seq 11, and was not in the store, because `apply` treated seq ≤ `applied_seq` as "already applied".
- **Fix:** `catch_up` refuses a store whose `applied_seq` exceeds the journal length. **Test:** `test_a_store_ahead_of_its_journal_is_refused`. **Mutant:** AUD-09.

### AUD-10 (P1) Privacy operation on a lagging store

- **Reproduction:** home-b entry 18 was journalled but not stored. `erase_scope(home-a)` then advanced `applied_seq` past 18, so the home-b record was in the journal but permanently absent from the store.
- **Fix:** withdrawal and erasure require the store to be level with its journal, with no unfinished erasure. `apply_withdrawal` and `forget_in_store` also check their sequence position. **Test:** `test_privacy_operations_need_a_store_level_with_its_journal`. **Mutant:** AUD-10.

### AUD-11 (P1) Out-of-range integers wedged ingest

- **Reproduction:** an observation with `row_end = 2**70` was validated, journalled as `accepted`, and then failed in Relate (`DataError: integer parameter is out of range for a 64-bit Relate integer`). Every following offer failed with `journal entry 19 offered after 17`, and so did every restart. Separately, `value_num = 10**400` raised an uncaught `OverflowError`.
- **Fix:** the contract and the write layer bound integers to signed 64 bits, overflow is a contract error, and the generated JSON Schema states the bounds. **Test:** `ContractsRefuseWhatAStoreCannotHold` (two tests). **Mutant:** AUD-11.

### AUD-12 (P1) Corrections could rewrite the past

- **Reproduction:** `km-1100` v1 has known-at 15:00. A correction declared known-at 12:30. An as-of 13:00 read, which had returned 5 records, now returned 6 including `km-1100@2`, changing an answer any receipt may already cite.
- **Fix:** such a correction is quarantined (`correction_known_before_original`). **Test:** `test_a_correction_known_before_the_original_is_quarantined_and_history_is_kept`. **Mutant:** AUD-12.

### AUD-13 (P1) Mistyped filters broke engine parity silently

- **Reproduction:** `select(..., [("available_at_utc","<=", naive datetime)])` returned 0 rows on Relate and 1 on SQLite. With an ISO string it returned 0 on Relate and 4 on SQLite. This is the Relate time-comparison behaviour from spike M03/M03b, reached through the public API.
- **Fix:** every filter value is checked against the property's kind (time family, int, float, str, bool), and `in` requires a list. Aware datetimes must be at offset zero; the `View` normalises given offsets.
- **Test:** `FiltersAreTypedOnBothEngines`. **Mutant:** AUD-13.

### AUD-14 (P1) Raw queries could write

- **Reproduction:** a researcher's `raw_query` ran `MATCH (n:Observation {id: …}) DETACH DELETE n` and the content hash changed, with no journal entry.
- **Fix:** the statement must be classified `r` by Relate's `Connection.classify` (plan only, nothing executes), and it runs in a transaction that is always rolled back. I checked that rollback also undoes `DROP CONSTRAINT` and `CREATE INDEX` in 1.6.0.
- **Test:** `RawQueriesCannotWrite`. **Mutant:** AUD-14.

### AUD-15 (P2) Coverage known in advance

- **Reproduction:** a `verified_available` coverage window 12:00–20:00, with known-at 12:00, was accepted.
- **Fix:** quarantined (`available_before_event`) for `verified_available` and `partial`. `unavailable`, `unknown` and `not_applicable` may be declared in advance, for example planned maintenance. **This encodes a policy choice and needs owner review.**
- **Test:** `test_observed_coverage_cannot_be_known_before_its_window_ends`. **Mutant:** AUD-15.

### AUD-16 (P1) Derived nodes could escape the cut-off rule

- **Reproduction:** an assessment without a cut-off was accepted on evidence known at 15:00. A cut-off in another time family was never compared with the evidence, and a derived node could depend on another derived node with a later cut-off.
- **Fix:** a derived node that depends on a node with a known-at time (an `available_at` for facts, a `cutoff` for derived nodes) needs a cut-off in that family (`missing_cutoff`, `time_type_mismatch`), and it may not be earlier (`evidence_after_cutoff`). The test helper `S.assessment` now defaults its cut-off to T0, which is after all fixture times.
- **Test:** two tests in `KnownAtTimeCannotBeRewritten`. **Mutant:** AUD-16.

### AUD-17 (P2) Trailing newline in identifiers

- **Reproduction:** `ids.parse("synthetic:v1:household:home-a\n")` and the `part` check accepted it, because Python's `$` matches before a final newline. The JSON Schema's ECMA `$` does not, so the Python validator was more lenient than the schema.
- **Fix:** `fullmatch` everywhere. **Test:** `test_a_trailing_newline_is_not_a_second_spelling_of_an_identifier`. **Mutant:** AUD-17.

### AUD-18 (P1, research integrity) Holdout guard bypasses

- **Reproduction (fabricated paths):** these were allowed without an allowlist: a symbolic link `innocent.txt` pointing to `cognitive_errors/RawData/ZZ901.txt`; a directory link; `RawData/ZZ901.txt.gz`; a `.zip` holding a session file; and `dataset_id="CASAS-Scripted"`.
- **Fix:** the check runs on the path as given *and* on the path with symbolic links resolved; the session key is the name up to its first dot; archives need a declared `dataset_id`; dataset ids are compared case-insensitively. An allowlisted session reached through a link under a different file name is refused.
- **Not fixable by a path check:** hard links and copies under unrelated names. The module docstring now says plainly that it is a voluntary in-process check and not an operating-system boundary.
- **Test:** `HoldoutGuardFollowsLinksAndNames`. **Mutant:** AUD-18.

### AUD-19 (P2) Read logs outlive an erasure

- **Reproduction:** `View(..., log_path=reads.jsonl)` logged home-a identifiers, and after erasure the file still held them.
- **Fix (partial):** `erase_scope(..., extra_paths=[...])` includes caller-held files in the residue check and raises `ErasureIncomplete`.
- **Residual:** the caller must name its logs, and it must redact them itself. An erasure-aware receipt store belongs to the TRACE module (step 4). **Test:** `test_files_the_caller_names_are_checked_as_well`.

### AUD-20 (P2) Mutation check mutated the working tree

- **Evidence:** while the baseline mutation run was going, I read `governance/gateway.py` and saw `ok = True` in the label rule. That was mutation 4, live in the working tree. An interrupted run (SIGKILL) would leave a mutated source file, and anything reading the tree concurrently sees mutants.
- **Fix:** each mutant runs in a private copy. The unmutated copy must pass first, the runs are parallel (`--jobs`), there is a `--only` filter, and the exit status is non-zero if any mutant is missed.

### AUD-21 (P2) Unencodable text crashed ingest

- **Reproduction:** `value_text="a\ud800b"` raised `UnicodeEncodeError` from `offer()` with no journal entry, against the module's own rule that every offer ends in exactly one entry. `"a\x00\x1b[2Jb"` was accepted.
- **Fix:** text refuses C0/C1 controls, U+2028, U+2029 and lone surrogates, and the JSON Schema has the matching pattern. **Test:** in `test_each_bad_value_ends_in_one_rejected_entry_and_ingest_continues`. **Mutant:** AUD-21.

### AUD-22 (P3) Non-canonical day forms

`timebase.parse("day", "2026-W01-1")` returned 2025-12-29. Now refused; only `YYYY-MM-DD` is accepted. **Test:** `test_a_day_is_written_one_way`.

### AUD-23 (P2) Redaction resurrected torn tails

- **Reproduction:** found while fixing AUD-04. `Journal._load` reused `self.torn_tail` from the first open, so every `redact()` (which reloads) wrote the old tail again as `torn-<n>`. That included tails just scrubbed for an erasure.
- **Fix:** only the current load's tail is written. **Test:** `test_redaction_keeps_an_unrelated_torn_tail_once`, plus the torn-tail erasure test. **Mutant:** AUD-23.

### AUD-24 (P2) Directory-mode stores and erasure

- **Reproduction:** a store path without the `.rl` suffix is a Relate directory store. Erasure redacted the journal and then failed in `os.replace` (`Directory not empty`), and the pending erasure failed again on every start.
- **Fix:** erasure of a directory store is refused before anything is written. Directory mode remains unvalidated for compaction. **Test:** `DirectoryStoresAreNotErased`. **Mutant:** AUD-24.

### AUD-25 (P3) Journal directory entry not fsynced on creation

New journals now fsync their directory. A power-loss test is not possible here; this was found by reading the code.

### AUD-26 (P3) V1 verifier count

`public_verify/verify_public.py` prints `len(files) - 1` on the assumption that the manifest lists itself. It does not, so 236 entries print as "235 files". My independent check found 236/236 matching. The file is locked and was not changed.

### AUD-27 (P3) Awkward SQLite failed-write test

The SQLite branch built a store, closed its journal and swapped in another environment's journal. It now builds the control by replay, as the parity tests do, runs the same failed write on both engines, and also checks that the node is absent. Coverage is unchanged or better.

### Open findings (not fixed in this phase)

- **AUD-28 (P0 for real data):** there is no authentication. `Actor` is whatever the caller says it is. Enforcement is in-process, and the backend (`store._b`, the `.rl` and `.db` files) bypasses it. The decision log and read log are ordinary files with default permissions and are not tamper-evident (the journal's hash chain is a self-consistency check, not tamper-proofing: anyone who can write the file can rewrite the chain). Proper isolation needs a separate store-owning service with authenticated callers. **Real-data deployment stays blocked**; synthetic development is not affected.
- **AUD-29 (P1):** process kills are tested with real processes. Durability against OS crash or power loss depends on Relate's commit and `flush()` semantics, which were not tested. The journal fsyncs, so the design tolerates a store that loses its last commits; derived nodes and queue states would then be recomputed.
- **AUD-30 (P2):** if the backend refuses a batch after its journal entry is durable (a validation gap like AUD-11), ingest stops with "offered after" until the entry is dealt with by hand. That fails closed and is visible, but there is no operator tool yet.
- **AUD-31 (P2, Phase 2 requirement):** stale marking works (supersede, mark_stale, erasure), but no read path presents derived records yet, so "stale is never presented as current" is not yet testable. Derived nodes are not journalled and are absent from a rebuilt store. The revision engine must recompute them.
- **AUD-32 (P2):** on synthetic stores, `raw_query` reads see the label partition and withdrawn subjects. It is limited to researchers and to synthetic stores, and is logged, but it must never be a path for reasoning code or benchmark scoring.
- **AUD-33 (P2):** consent grants and revocations are in memory. After a restart no consent exists until re-added, which fails closed.
- **AUD-34 (P2, owner):** erasure removes the withdrawal entry along with the subject, by design, because the entry names the subject. A record under the same source key would then be accepted again. Preventing that needs a durable non-identifying block list, which is a governance decision.
- **AUD-35 (P2):** verified on macOS 15.7.7 arm64 only, with Python 3.11–3.14. Linux was not available in this session and is unverified. Windows is unsupported (`fcntl`).

## 5. Verified working as claimed

Checked independently and found correct at baseline: strict JSON (duplicate keys, NaN, Infinity); closed field lists and enumerations; UTC normalisation, with the same instant at two offsets treated as one fact; cross-namespace and cross-household mapping refused; duplicates and conflicting duplicates; version chains and `SUPERSEDES` stale marking; the cycle check, with a bounded refusal above 20,000 nodes; the label partition in reads, hashes and export; labels raising no revision task; the hash chain detecting a changed byte or a removed line; torn-tail set-aside; single-owner locks across processes; kill and gap recovery (real child processes); a failed write leaving no trace on either engine; queue claim, completion, retry, park and requeue on open; rebuild parity of content hash, view results and read log across Relate and SQLite; blocked modes; export and raw query refused on replay stores; and the export screen.

Relate engine behaviours reproduced: re-running `ALTER CURRENT GRAPH TYPE SET` on a live store dropped 168 of 240 constraints, and reopening detected it (`store schema is incomplete: 168 constraints missing`). A dropped constraint was detected on reopen. A connection used from another thread was refused by Relate itself (`connections are thread-affine`). A deleted canary value remained in the `.rl` file after delete, checkpoint and reopen (5 occurrences). After compaction, with the queue row naming it also removed, as erasure does, none remained. A byte scan of the active file is necessary, not sufficient: it proves nothing about physical media, file-system snapshots or backups.

Performance (macOS arm64, Python 3.14, 2,000 synthetic observations, idle machine): ingest 108 rec/s at baseline and 139 rec/s after the fixes (variation between runs; no regression); as-of read returning 1,006 rows 23–29 ms both times; journal load of 2,017 entries 129–144 ms. In a profile, Relate write transactions took about 71% of ingest time and the two validation passes per record (`check`, then `apply`) about 16%. Nothing was optimised: no bottleneck blocks synthetic development.

## 6. Unresolved document conflicts

- `docs/v2/implementation-plan.md` line 3 and `docs/v2/README.md` still say no module exists. I updated `docs/v2/README.md` to point to the implementation and this review. The plan is left as the dated proposal it is.
- The plan's lifecycle table (§3.9) has no `ACKNOWLEDGED → REOPENED` path, no `OPEN → UNRESOLVED`, and lets `SUPERSEDED` be entered from "any open state". The proposed table in `care-lifecycle-transition-review.md` differs and lists each difference for the owner.
- Plan §3.3 lists entity types (`care_action`, `outcome`, `consent`, `correction`) that `unspoken.ingest/1` does not implement. It implements 9 others, including the registry types. This is not a defect in steps 0–1; it is recorded so Phase 2 does not assume them.
- Plan §4 says "a directory store for anything a second process reads". Erasure is now refused on directory stores (AUD-24), so that layout needs its own compaction design before it is used with erasure.
