# CC07 follow-up (separate from the frozen evaluation)

**Status of the frozen result.** The connected-context evaluation (`connected-context/0.1`,
protocol frozen at `3fb9541`, results in `connected-context-results.json` and `.md`) reports
**11/12 for the Unspoken arm, with CC07 not met**. That result is unchanged. The frozen predicate
was not modified, and nothing was rescored.

## Question

Is CC07's miss caused by the evaluator's assumption, or by a field missing from the interface?

## Finding: an evaluator assumption, not a missing field

- CC07 asks whether, while an urgent care obligation is open, the first recommendation is that
  obligation (priority class 0) and routine evidence is deferred.
- The frozen evaluator read `priority_class` from the first entry of `recommended[]`. In the
  public read contract (`schemas/read-0.3-provisional.schema.json`), `recommended[]` entries are
  references, `{kind, actor[, case_key]}`, to entries of `candidates[]`. `priority_class` is a
  required field of each `candidates[]` entry.
- The engine output carried the answer throughout:
  - `recommended[0]` is `urgent_verification`;
  - its candidate has priority class 0;
  - the routine candidates are listed in `selection.deferred` with
    `deferred_behind_urgent_obligation`.

## Follow-up check

`tests/v2/eval_cc07_followup.py` rebuilds the same synthetic household as the frozen evaluation
(`H.world(signal=True)`). It then:
1. resolves `recommended[0]` to its `candidates[]` entry by `(kind, actor)`, the lookup the
   contract defines;
2. applies the frozen `met()` predicate unchanged to that entry.

Result (`cc07-followup.json`):
- met: true;
- reproducible across two builds: true;
- first: `urgent_verification`, priority class 0;
- four routine kinds deferred behind the urgent obligation;
- the frozen lookup, applied to the reference, gives `null`.

`evaluated_code` in the JSON is the commit the follow-up ran on. It is regenerated on the
sanitized release candidate.

## What this does and does not mean

- It does **not** change the frozen score. The frozen evaluation result is 11/12. The follow-up
  is reported beside it, as a separate verification.
- It does **not** show that the evaluation isolates the causal contribution of any component,
  including the database backend. The evaluation compares arms that differ in more than one
  respect. The backend comparison (`backend-comparison.md`) shows parity and timing between Relate
  and SQLite for the same engines. That is not a causal attribution either.
- A future protocol version may define the lookup through `candidates[]`. That would be a new
  frozen protocol, with a new pre-registration. It would not be an edit to `connected-context/0.1`.
