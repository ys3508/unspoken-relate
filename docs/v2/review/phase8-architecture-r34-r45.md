# Phase 8 architecture reconciliation (R34–R45) and decision records

Supplements `phase8-integration-plan.md` (`96a3180`). All 18 mapped capabilities and the scope of 8A–8I are preserved. Inspected backend commits, read-only through git: `2c5102b` (Phase 7 delivery) and `e5fdabf` (reconciliation, **not frozen**). Every contract here is provisional until the frozen release candidate (RC).

## 1. Architecture decision records (ADR)

| ADR | Decision | Rationale |
|---|---|---|
| ADR-01 | The HTTP API version (`unspoken.api/N`) is independent of the engine contracts | Transport can evolve without changing semantics (R34) |
| ADR-02 | The bridge calls engine-level methods only. Science, What-if, the audits, capability planning, episodes and graph queries are promoted into an engine `ProductAPI` first | Keeps orchestration out of the transport layer |
| ADR-03 | The durable revision queue stays authoritative; HTTP adds bounded waiting, never a second execution path | R35 |
| ADR-04 | Session ≠ store: a session holds a lease on a store; stores have their own lifecycle | R36 |
| ADR-05 | One owner thread per store (Relate connections are thread-affine, as verified in the foundation audit R3); no multi-process writers | R39 |
| ADR-06 | No public raw Cypher; typed traversal endpoints only | R40 |
| ADR-07 | The scientific registry is read-only for sessions; adoption is a governed, journalled command from authorised operators only | R41 |
| ADR-08 | Every command carries a client command id; the journal records its outcome durably | R38 |

## 2. R34 — Contract evolution

Versions are independent and reported by `GET /api/N/version` and in every envelope's `provenance`:
- `api` (HTTP);
- `read` (`unspoken.read/0.3-provisional` today);
- `ingest` (`unspoken.ingest/1`);
- `phase7` (`unspoken.phase7/0.1-provisional`);
- `receipt` (`unspoken.trace.receipt/0.1-provisional`);
- `graph_schema` (`unspoken-graph/7`);
- `science_release` (an immutable release id with its checksum);
- `care_policy` (id, version and hash per decision);
- `engine` (commit);
- `fixture` (session journal id and checksum).

**Discovery and negotiation:**
- `GET /capabilities` lists the implemented kinds, the operations and the versions above.
- The client sends `Accept-Contract: read/0.3`. An unsupported major version gets HTTP 406 with the supported list; an unsupported minor version is served if additive. The engine semantics are never translated.
- **Compatibility rule:** additive fields within a minor version; a removal or renaming bumps the major version. A graph schema change means stores are rebuilt from the journal, never migrated in place (current policy).

## 3. R35 — Revision execution

```
command -> journal append (durable, idempotent) -> queue entries (pending)
        -> worker (same Reviser + handlers) -> one transaction -> done | failed(parked)
HTTP: returns {command_id, outcome, revision: accepted|pending|completed|failed|retryable|superseded}
      optional bounded wait (e.g. <= N s) on the queue entries of this command; then returns current state
reads: engine freshness rules (pending_revision / stale / superseded) unchanged
```

- One code path: the worker that drains the queue is the existing `Reviser` (with all extensions). An inline wait observes the queue; it does not run a different pipeline.
- **States.** `accepted`: journalled, no queue entry yet. `pending`: queued. `completed`: done. `failed`: parked after the maximum attempts. `retryable`: failed below the maximum. `superseded`: a later change covered it.
- **Authorised requeue** (Gate 2 owner item C15b) is a journalled operator command with a reason; it is never automatic for a missing handler without a log entry.
- **Invariant:** reads apply the pending rule, so a partially revised chain is never current. Atomicity per change is already verified (Gate 2 C11).

## 4. R36 — Runtime and persistence

| Mode | Store | Lifecycle | Writes |
|---|---|---|---|
| Ephemeral synthetic sandbox | in-memory Relate built from a release-pinned fixture journal | per session lease; discarded on expiry or reset | journalled commands (synthetic) |
| Persistent synthetic household | file Relate plus journal on a persistent volume | outlives sessions; rebuilt from the journal on schema change | journalled; single owner process |
| Isolated What-if branch | branch store derived per operation (`whatif.runtime`) | per request; discarded after the report | `WHAT_IF` origin only; refused by actual stores |
| Historical read-only | any store, reads with `as_of` / `horizon_replay` | per request | none |
| Future authorised real household | extension boundary only | — | **not authorised**; needs authentication, a service boundary and governance (foundation AUD-28) |

**Restart:** a persistent store reopens, `catch_up` replays the journal tail, and in-flight queue entries are requeued (existing behaviour). Storage ownership: one process owns each store file (POSIX lock); sessions never own files.

## 5. R37 — Authorisation (service level)

- Session identities are server-issued opaque tokens mapped to a **synthetic actor set**. The client selects an actor; the server issues gateway grants (`Gateway.authorise`) per call; the client never supplies grants.
- Every endpoint (read, command, graph, science, What-if) runs through engine methods that already enforce household scope, consent, withdrawal, erasure and the knowledge horizon. The bridge adds no allow rule, and it may only refuse earlier.
- The label partition is reachable only as the offline scorer; science adoption only with the `adopt_science_release` grant.
- Responses label identity as `synthetic_unauthenticated`.

## 6. R38 — Command idempotency

- Each command carries a `command_id` (client UUID) plus its canonical body hash.
- The same id with the same hash returns the stored outcome (no new journal entry). The same id with a different hash gets 409 `command_conflict`.
- The engine's own payload-hash duplicate detection remains the semantic guard: a duplicate record gives outcome `duplicate`.
- Outcomes are durable: the journal entry, plus a service command log keyed by `command_id` (synthetic, privacy-safe).
- An interrupted request is resolved by re-sending the same id.

## 7. R39 — Concurrency

- One owner thread per store, serialising writes and the reads that need a consistent horizon. A bounded executor runs across stores; reads of one store queue behind its owner thread.
- No sharing of connections across threads (Relate raises `ProgrammingError` otherwise). No multi-worker processes over one store file (the journal and store locks forbid it).
- **Cancellation:** a client disconnect does not cancel a journalled command; a bounded wait simply returns `pending`.
- **Resource ownership:** a session lease includes a memory budget and a TTL; What-if branches are freed after each report.
- **To be measured on the RC before a host is chosen:** store build time, per-session memory, and throughput.

## 8. R40 — Graph query governance

Typed endpoints:
- lineage;
- typed-edge expansion;
- shared ancestry;
- revision dependencies (dependants);
- version history;
- scientific context;
- observability path;
- historical comparison (two `as_of` points);
- hypothetical diff (What-if report).

Each takes a scope and an optional `as_of`, runs under the session grant, and returns erased or unavailable nodes as such. Depth and fan-out limits apply. No raw Cypher.

## 9. R41 — Scientific runtime governance

- The registry is release-pinned and immutable per release.
- Sessions read it. Adoption, review and correction are journalled operator commands under grants, with the review basis and source origin recorded.
- `SYNTHETIC_FIXTURE` reviews are refused operational policy approval (reported at `e5fdabf`; to verify in Gate 3).
- Scientific eligibility for investigation is separate from authorisation of operational care policy.
- Scientific TRACE is a receipt section; selective scientific revision goes through the same queue; historical receipts stay pinned to their release.

## 10. R42 — What-if operations (11 implemented at `e5fdabf`, `whatif/branch.py:33`)

| # | Kind | Purpose | Relation to the authorised families | Isolation and acceptance |
|---|---|---|---|---|
| 1 | `baseline` | parity: branch with no change equals actual | control (supports all families) | branch result = actual result |
| 2 | `additive` | add hypothetical evidence | "add evidence" | the record is `WHAT_IF`; actual is unchanged |
| 3 | `scoped_removal` | remove evidence within a scope | "remove evidence" | removal applied only in the branch |
| 4 | `substitution` | replace evidence | "replace evidence" | a rejected substitute means the operation is refused (defect reported at `e5fdabf`); never shown as a removal |
| 5 | `source_ablation` | drop a source | "source ablation" | dependants revised in the branch only |
| 6 | `modality_ablation` | drop a modality | "modality toggle" | metamorphic checks |
| 7 | `horizon_replay` | reconstruct at a journal position | "historical replay" | `reconstructed_replay`, never actual history |
| 8 | `coverage_variation` | vary coverage | "coverage change" | no inference from absence |
| 9 | `context_variation` | vary context facts | "context change" | — |
| 10 | `request_outcome` | hypothetical evidence-request outcome | "NBE outcome" | — |
| 11 | `capability` | hypothetical sensor capability | "sensor planning" | potential capability ≠ acquired evidence |

`baseline` is the parity control that explains the 10-vs-11 difference. The exact mapping to the original authorisation text must be confirmed against the owner's list in Gate 3. **No operation is removed.** Branch records keep the states duplicate, rejected, quarantined or applied, and a report states each.

## 11. R43 — Deployment portability

- **Container:** pinned Python, `relate-db==1.6.0` (wheel availability per platform to be verified for the container's OS and architecture), a pinned commit, and the release bundle with SHA256SUMS. A read-only image, plus a persistent volume for persistent modes.
- **Process:** one service process owns its stores; graceful shutdown checkpoints stores and closes the journals.
- **Health:** `/health` (process), `/ready` (stores open, queue age), `/version`. Rollback: image tag plus a journal-compatible release; a schema change means a rebuild.
- **Blocker to resolve first:** Relate 1.6.0 is so far verified only on macOS arm64. A Linux container must be verified before any host is chosen.

## 12. R44 — End-to-end parity

For each of the 18 capabilities, four equal results: direct engine call, service, HTTP, browser. Compared as canonical JSON. Every state distinction is preserved (current, unknown, pending, stale, refused, superseded, historical, actual, hypothetical). No frontend inference, no fallback.

## 13. R45 — Operational observability

- Structured logs carry ids, kinds, outcomes and timings only: no evidence values, no subject keys, no science owner material, no benchmark content.
- Metrics: queue depth and age, failed or parked changes, session count, store memory, command latency.
- Session cleanup by TTL; persistent recovery via `catch_up`; rollback by image tag.

## 14. Ownership (updated: Codex has no quota)

| Work | Implementer | Independent acceptance |
|---|---|---|
| Phase 7 RC, engine `ProductAPI`, service, bridge, container | Claude Code | Devin (Gate 3; Phase 8 backend parts) |
| Frontend integration (live client, all 18 UIs, densities) | **Option 1:** Claude Code in a separate frontend worktree after the bridge. **Option 2:** Devin implements the frontend | **For option 1:** Devin. **For option 2:** a reviewer other than Devin (Claude Code, or the owner with a third agent); Devin must not accept its own frontend |
| Phase 8 integrated acceptance | not the implementer of the module under review | — |

**Recommendation (owner decision):** option 1 keeps Devin independent for all of Phase 8. Option 2 is faster to staff, but needs a second independent reviewer for the frontend.

## 15. Blockers and owner decisions

- The RC is neither frozen nor pushed (blocks Gate 3 and the contracts).
- The engine `ProductAPI` promotion must come before the bridge.
- Relate 1.6.0 must be verified on Linux before a container host is chosen.
- Owner decisions: the frontend ownership option (§14); the requeue authority (C15b); the What-if family mapping text (§10); bounded inline-wait limits.
