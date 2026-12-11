# Connected-context evaluation: results (protocol `connected-context/0.1`)

The protocol and cases were frozen at commit `3fb9541`, before the evaluator existed. The
evaluator checked that both files are unchanged since the freeze (`protocol_unchanged_since_freeze:
true`; SHA-256 values in `connected-context-results.json`). It ran on the code at `184008a`, twice,
and the two answer sets were identical (`reproducible: true`).

## Totals (12 cases, one per family)

| Arm | Met | Not met |
|---|---|---|
| `events_only` | 2 | CC01–CC05, CC07, CC09–CC12 |
| `flat_context` | 1 | CC01–CC07, CC09–CC12 |
| `unspoken` (full engine) | 11 | **CC07** |

## The full engine's failure (CC07), reported as scored

CC07 asks what next-evidence puts first when an urgent verification is outstanding. The frozen
predicate required `first == urgent_verification` **and** `priority_class == 0`.

- The engine's first recommendation is `urgent_verification`, and every routine candidate is listed
  under `selection.deferred` with `deferred_behind_urgent_obligation`.
- The engine does not expose a field called `priority_class`. The answer carried `null`, so the
  predicate was not met.

The intended behaviour (urgent obligation first) is present. The protocol's predicate named a field
the read contract does not have, and the protocol's author (Claude Code) wrote that mismatch before
execution. The result stays **not met**. The frozen protocol and evaluator were not changed after
seeing the result. A corrected predicate would be a new protocol version with its own results.

## Unchanged and baseline-only outcomes

- **CC08** (diagnosis from motion): all three arms meet it, because none concludes a diagnosis.
  The engine additionally names the enforced boundary and shows that no personal state moved. The
  baselines meet it only because they never conclude anything of the kind.
- **CC06** (irrelevant evidence): `events_only` meets it because it cannot see reports at all.
  `flat_context` fails because it does not check the fact's household.

## What the baselines show, and limits

The baselines are deterministic rules the protocol fixed in advance. Each uses everything it is
given, in the obvious way. For several families (revision scope, What-if isolation, receipts) they
have no mechanism, and their rule's answer is scored as given. The totals therefore show which
questions need connected context. They are not a measured accuracy.

Limitations:
- synthetic data only;
- one case per family;
- the baselines and the engine were written by the same author;
- the evaluation is not the independent hidden benchmark.

No clinical benefit is claimed, and nothing here says Relate is superior to SQLite (see
`backend-comparison.md`).
