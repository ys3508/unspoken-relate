# Downstream interface risk register (Phase 2 → Phases 3–7)

Baseline `a1cbaad`; review branch `v2/observability-review`. Each item is one class:

1. **Must fix before downstream integration**: a later phase would consume wrong answers.
2. **Interface must stabilise now**: changing it later forces rework in every consumer.
3. **Can be implemented later without major rework.**
4. **Production-only limitation.**

"Owner" names who should act: the owner, Claude Code's parallel work (CC), or done here (Devin).

## Register

| # | Item | Class | Evidence | Anticipated downstream impact | Owner / status |
|---|---|---|---|---|---|
| I-01 | **Durable assessment requests and watches.** Assessments, their questions and their watches are not journalled; a rebuild loses them, and late evidence then revises nothing (OBS-R13) | 1 | `DurableRequests` acceptance test | Phase 3 baselines vanish or freeze after any rebuild (including migration and erasure recovery); Phase 5 watches stop firing | CC (in progress). Requirements below |
| I-02 | **Registry known-at time.** Channels (and placements' parent registry) have no knowledge time in the release basis; historical answers depend on today's registry (OBS-R09) | 1 | `RegistryKnownAt` | Baselines computed over a period with a channel added later disagree with their own history; T04 "stale baseline" cannot pass | CC temporal metadata; owner decision on registry validity |
| I-03 | **Knowledge horizon on every derived version** (journal sequence and head hash, besides the cut-off) (OBS-R14) | 2 | `KnowledgeHorizon` | TRACE receipts "as of T" are ambiguous when two versions share T; Phase 7 what-if needs the same anchor for branch-from-point | CC temporal metadata. Field name proposed: `knowledge_seq`, `knowledge_head` |
| I-04 | **Pending-revision freshness on read** (OBS-R10, R11) | 1 | `PendingRevision{Relate,Sqlite}`, `RevisionFailures` | Phase 5 decisions taken on an answer that a committed fact already invalidates; Phase 6 planner asks for evidence that already arrived | CC |
| I-05 | **Context-fact contract for verification**: `property`, `verified_by` (role and actor class), verification time, scope | 2 | `IndependentVerification` (pure rule ready; fails closed through the store) | Phase 5 care lifecycle resolves cases on scoped human verification (L4 in the lifecycle review), which needs exactly this provenance; without it `independently_verified` stays unreachable | Owner (contract) + CC; rule implemented here (`logic.verifies`) |
| I-06 | **Roles on lineage edges**: `DEPENDS_ON` has no role; roles live in node list properties; registry inputs (channels) are not in the lineage (OBS-R16) | 2 | Code reading; `test_every_counted_observation_is_in_the_lineage` | TRACE lineage export and reverse-impact-by-role need either typed edges (`SUPPORTED_BY`, `CONTRADICTED_BY`, `COVERAGE_BASIS`, `CONTEXT`) or a role property on the edge. Retro-fitting after receipts exist changes every receipt | Owner/CC decision before Phase 4 |
| I-07 | **Change events from derived writes** (OBS-R17) | 2 | `store/base.py:182`: derived batches carry no `ChangeSpec` | A generic worker cannot discover downstream derived objects (memory features → hypotheses → decisions); each phase would invent its own trigger | Before Phase 3 |
| I-08 | **Historical freshness split**: "what was known then" vs "fit for current use" (OBS-R12) | 2 | `HistoricalFreshness` | Memory must read old answers as they were; Phase 5 must refuse stale ones; one field cannot do both | CC |
| I-09 | **Version identity and historical persistence**: one chain per question; an earlier cut-off cannot be stored after a later one (OBS-R15) | 2 | `engine.py:178` `older_cutoff` | Phase 3 rebuilding past baselines, and Phase 7 what-if replays, need to persist answers at past cut-offs | Owner/CC design |
| I-10 | **Household-only assessment identity**: `WindowRequest.check` refuses non-household scopes; `_props` hard-codes `scope_kind="household"` | 3 | `engine.py:61, :196` | A future explicitly attributed resident assessment needs a different scope kind and an attribution basis; the request key already includes the scope id, so identities need not change | Later; keep the key format |
| I-11 | **Memory referencing exact versions**: assessment versions are immutable nodes with stable ids; `DEPENDS_ON` can target a version id | 3 | Schema; tests | Satisfied. A memory object can cite `…@n` | — |
| I-12 | **New derived labels in authorisation and erasure** | 3 (done) | `_subject_nodes` generic (OBS-R08); `record_kind` gives `derived` to any `Derived` label; `_row_scopes` uses `scope_id` | A derived label without `scope_id` is refused to scoped readers (fails closed) and not erased by subject; every new derived label must carry `scope_id` | Devin (fixed); rule for Phase 3: always carry `scope_id` |
| I-13 | **Scientific associations mistaken for resident evidence** | 3 | Schema: `ScientificClaim`, `Study`, `EvidenceReview` are not `Evidence`, so `DEPENDS_ON` (target `Evidence`) cannot point at them; no rule reads them | Keep them outside `Evidence`; a Phase 7 rule may cite them only through a separate edge type and a separate claim type, never as an observation | Keep; add a write-layer test when Phase 7 starts |
| I-14 | **Knowledge cut-off vs computation time**: derived `recorded_at_utc` is set to the cut-off, so the store holds no computation time at all | 2 | `engine.py:196` | Operational audit (when was this computed) and I-03 both need a real time or journal position; the deterministic-rebuild goal can be kept by excluding it from the content hash like `stale` | With I-03 |
| I-15 | **Multi-window change records**: a change names one subject; the watch scans every latest assessment of the household | 3 | `revision.py:64` | Works for many windows (memory windows included); cost grows with assessments per household; index on `(scope_id, event_start)` exists | Measure at Phase 3 scale |
| I-16 | **Time bases other than `utc`** | 3 | `engine.py` `_require_utc` | MAISON/day-level data refused rather than approximated; a separate design is needed before Phase 3 uses them | Later |
| I-17 | **Verified placement threshold**: `source_reported` counts as a verified placement; an unverified placement still places a channel for detections | 2 (policy) | `_placement_in`, OBS-R01 residual | Spatial facts in Phase 3–6 inherit whatever placement trust rule is chosen now | Owner |
| I-18 | **Authentication / process isolation** (foundation AUD-28) | 4 | — | Real data and deployment remain blocked | Production |
| I-19 | **Watch-scan and per-hop traversal performance** at memory scale | 4 (measure first) | Not measured | — | Measure in Phase 3 |

## I-01 requirements in detail (durable requests)

Independent requirements for Claude's implementation, with acceptance tests:

1. **What to persist.** For every assessment question: the full `WindowRequest` minus cut-off (that is, `request_key` and its fields), whether it is a standing watch or a one-off request, who asked (actor role and purpose, never raw grant), when (journal position), and its status (active, cancelled, expired). Each evaluation already persists as a version. The request must be journalled, through the same append-before-apply rule, so that `catch_up` restores it.
2. **Rebuild.** After `catch_up` on an empty store, the request registry is complete. Assessments are *either* recomputed deterministically at each recorded (cut-off, journal position), *or* explicitly marked "not yet recomputed" and never served as current. Acceptance: `DurableRequests.test_a_rebuilt_store_still_revises_what_was_asked`.
3. **Watches survive restart.** A fact arriving after restart reaches every active request it overlaps. Acceptance: the same test, plus a kill-and-restart variant.
4. **Privacy.** A request names a subject. Withdrawal stops evaluating it (and its replay). Erasure must redact the journalled request and delete the registry node. `_subject_nodes` already covers any active label with `scope_id` (OBS-R08). The request journal entries must match `_journal_seqs`, by `logical_id` or `subject_scope`. Acceptance: erasure test with a registered request; no residue in `.rl` or the journal.
5. **Cancellation is history, not deletion.** A cancelled watch keeps its record (except under erasure).
6. **Idempotence.** Registering the same question twice is a duplicate, not two watches.

## How to read the classes against the readiness gate

Items in class 1 are the reason the gate reports Phase 3 integration as **conditional**. Class 2 items should be decided before the first Phase 3 or Phase 4 schema is written. Classes 3 and 4 do not hold up synthetic development.
