# V2 foundation — implementation report (steps 0 and 1)

Date: 2026-12-09. Implementation: Claude Code, commit `499a22e` on `v2/foundation`. Independent audit and remediation: branch `v2/foundation-review` ([review/](review/)). This report describes what the code on the review branch does, as verified, and what it does not do. Plan: [implementation-plan.md](implementation-plan.md) steps 0–1.

Status legend: **V** implemented and verified by tests on both stores where applicable · **L** implemented with a stated limitation · **P** planned, not implemented · **B** blocked for real data.

## 1. Package

`src/unspoken/` (Python ≥ 3.11, standard library plus `relate-db==1.6.0`; `pyproject.toml`, `requirements-v2.txt`). Tests in `tests/v2/` (unittest; not reached by the V1 verifier). Stores and journals live in `var/` or temporary directories and are never committed (`var/.gitignore`, test `test_repository.py`).

```
.venv/bin/python -m pip install -e .            # or: pip install -r requirements-v2.txt
.venv/bin/python -m unittest discover -s tests/v2
.venv/bin/python tests/v2/mutation_check.py . --jobs 4
.venv/bin/python -m unspoken.contracts.export_schema schemas/ingest-1.schema.json
```

## 2. What exists

| Capability | Status | Where | Notes |
|---|---|---|---|
| `unspoken.ingest/1` for release, platform, household, participant, channel, observation, coverage, context_fact, label | V | `contracts/records.py` | Closed field lists; unknown keys refused; nothing defaulted; 64-bit integers; clean single-line text |
| JSON Schema generated from the validator | V | `contracts/export_schema.py`, `schemas/ingest-1.schema.json` | Structure and vocabularies; time values depend on the release basis, so the Python validator is the authority |
| Identifiers `<namespace>:<release>:<type>:<key>[@version]`; no cross-namespace join | V | `contracts/ids.py`, `store/writer.py` | |
| Per-release time basis (`utc`, `local_wall_clock`, `relative_seconds`, `day`), suffixed properties, UTC normalisation, original offset kept | V | `contracts/timebase.py` | Local wall-clock values are naive; DST ambiguity is not resolved, only never compared across families |
| Strict JSON and canonical hashing | V | `contracts/jsonio.py` | |
| Modes: `SYNTHETIC_LAB`, `RESEARCH_REPLAY` enabled; `PROSPECTIVE_PILOT`, `LIVE_CARE` refused | V / B | `governance/modes.py` | |
| Authorization Gateway, policy `gateway-policy/0` | L / B | `governance/gateway.py` | In-process; actors self-declared; per-issue sealed grants; decision log without subject identifiers. Not a security boundary (AUD-28) |
| Subject isolation on every Store read | V | `store/base.py` | Scoped reads checked against what they found |
| Consent grants, Revoke Access | L | gateway | In memory only |
| Withdraw Consent | V | `governance/privacy.py` | Journalled; survives restart and rebuild; hides the subject from every Store read, dump, hash and export |
| Erasure | V (synthetic) / B (real) | `governance/privacy.py` | Journal-first, crash-safe at every step, journal redaction, store rewrite, tombstone, dependents marked stale. Active-file byte checks only; not physical sanitisation. Directory stores refused |
| Correct Record | V | `store/ingest.py` | New version + `SUPERSEDES`; dependents stale; may not be known before the original |
| Holdout guard | L | `governance/holdout.py` | Voluntary `guarded_open`; resolves links; refuses undeclared archives; cannot see hard links or copies |
| Export gate | V | `governance/export.py` | Synthetic only; no labels; no withdrawn subjects; path/e-mail screen; never overwrites |
| Event journal | V | `journal/journal.py` | Append-only, hash-chained, fsync per entry, torn tail set aside, single owner (`flock`), redaction, withdrawal and erasure entries. Self-consistency, not tamper-proof. Loaded fully into memory |
| Ingest outcomes accepted / duplicate / corrected / quarantined / rejected, one journal entry per offer | V | `store/ingest.py` | |
| Write layer | V | `store/writer.py`, `store/schema.py` | Vocabulary, enumerations, endpoints, identity scope, time family, version chain, dependency cut-off, bounded cycle check (20,000 nodes) |
| Relate 1.6.0 authoritative store | V | `store/relate_store.py` | Graph type set before constraints; every expected constraint checked at open; single `.rl` file; atomic batch writes; read-only raw queries on synthetic stores |
| SQLite engineering control, built only by replay | V | `store/sql_store.py` | Refused for ingest; refused if built before a journal rewrite |
| As-of view and read log | V | `store/view.py` | Known-at filtering, newest version known by then, exact returned ids, receipt basis hash |
| Content hash | V | `Store.content_hash` | Query-level, engine-independent |
| Durable revision queue | V | `Store.queue*` | Created in the same transaction as the evidence; claim / complete (atomic with the result) / fail / park; requeue on open; ids deterministic so replay never duplicates |
| Stale marking | V | `Store.mark_stale`, supersede, erasure | Presentation of stale vs current is not implemented (P) |
| Compaction | L | `Store.compact` | Single-file stores; full copy; content compared before and after |
| Observability, memory, TRACE, decisions, care lifecycle, notifications, revision engine, hypotheses, planner, label audit, branches, replay runner, real-data adapters | P | — | Plan steps 2–10. Care lifecycle proposal: [review/care-lifecycle-transition-review.md](review/care-lifecycle-transition-review.md) |

## 3. Verified results (independent)

See [review/foundation-test-results.md](review/foundation-test-results.md): 126 tests on Python 3.11–3.14, 35/35 mutants caught, 10/10 crash-injection cases, V1 Level-1 PASS 21, 236/236 locked hashes unchanged, release screen with no unexplained findings.

## 4. Performance (measured, not optimised)

2,000 synthetic observations, macOS arm64, Python 3.14: about 110–140 records/s ingest (each record is one Relate transaction plus one fsynced journal line; Relate writes are ~71% of the time), 23–29 ms for an as-of read returning ~1,000 rows, ~130–145 ms to load a 2,017-entry journal. Fine for fixtures; batch ingest and journal streaming are deferred until a measured need.

## 5. Open questions carried forward

From the plan (§8) and the audit: answer-key authorship (TR-21); revocation semantics for real data (TR-13); the lifecycle table; the coverage-in-advance rule (AUD-15); re-ingest after erasure (AUD-34); a service boundary for real data (AUD-28). After an erasure the journal keeps, for each removed entry, a stub with only its position and time (no payload hash), and one marker with two counts, a tombstone id and the head hash before the erasure. Whether that is acceptable minimal audit metadata for real data is a governance question.
