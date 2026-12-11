"""CC07 follow-up (separate from the frozen connected-context evaluation; nothing there changes).

The frozen evaluator read `priority_class` from `recommendation.recommended[0]`. In the public read
contract (`schemas/read-0.3-provisional.schema.json`, `evidenceRecommendation`), `recommended`
entries are references (`kind`, `actor`) and `priority_class` is a required field of each entry of
`candidates`. The engine sets it there. This script builds the same CC07 world as the frozen
evaluator (`H.world(signal=True)`), resolves the first recommended entry to its candidate by
(kind, actor), and applies the frozen predicate `met()` unchanged. The frozen 11/12 result stays the
evaluation's result. This file records a separate check of the evaluator's lookup.

    PYTHONPATH=src python tests/v2/eval_cc07_followup.py docs/v2/evaluation/cc07-followup.json
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import _hyp as H                                    # noqa: E402
import eval_connected_context as E                  # noqa: E402

ROOT = HERE.parents[1]


def answer() -> dict:
    w = H.world(signal=True)
    try:
        rec = H.view(w)["recommendation"]
        first = rec["recommended"][0] if rec["recommended"] else None
        cand = None
        if first:
            cand = next((c for c in rec["candidates"]
                         if c["kind"] == first["kind"] and c.get("actor") == first.get("actor")), None)
        return {"first": first and first["kind"], "priority_class": cand and cand.get("priority_class"),
                "resolved_from": "candidates[] entry matching recommended[0] by (kind, actor)",
                "frozen_lookup_value": first and first.get("priority_class"),
                "routine_deferred_behind_urgent": sorted({d["kind"] for d in rec["selection"]["deferred"]
                                                          if d["reason"] == "deferred_behind_urgent_obligation"})}
    finally:
        w.close()


def main() -> int:
    dest = pathlib.Path(sys.argv[1])
    case = next(c for c in json.loads(E.CASES.read_text())["cases"] if c["id"] == "CC07")
    a1, a2 = answer(), answer()
    git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    res = {"check": "cc07-lookup-followup", "separate_from": "connected-context/0.1 (frozen; unchanged)",
           "diagnosis": "evaluator assumption: priority_class was read from a recommended[] reference; the "
                        "public contract defines it on candidates[]. Not a missing interface field.",
           "predicate": "frozen met() applied unchanged", "evaluated_code": git("rev-parse", "HEAD"),
           "answer": a1, "met": E.met(case, "unspoken", a1), "reproducible": a1 == a2,
           "frozen_result_unchanged": "the frozen evaluation still reports CC07 not met (11/12)"}
    dest.write_text(json.dumps(res, indent=2, sort_keys=True, default=str) + "\n")
    print(json.dumps({k: res[k] for k in ("met", "reproducible", "answer")}, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
