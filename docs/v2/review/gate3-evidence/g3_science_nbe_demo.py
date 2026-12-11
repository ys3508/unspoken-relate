"""Before/after NBE candidates around a science adoption, on the engine path (run from tests/v2)."""
import json, os, sys
sys.path[:0] = [os.getcwd()]
import _hyp as H
from test_science_engine import ADOPTER, adoption, registry
reg = registry(); h = reg.content_hash()
w = H.world((ADOPTER,)); w.hyp.science = {h: reg}
pick = lambda r: {(c["kind"], c.get("actor")): {k: c.get(k) for k in ("tests", "distinguishes", "eligibility", "reason", "priority_class", "scientific_narrowing", "eligibility_before_science")} for c in r["candidates"]}
before = H.view(w)["recommendation"]
w.offer(adoption(h)); w.run()
after = H.view(w)["recommendation"]
b, a = pick(before), pick(after)
changed = {f"{k[0]}|{k[1]}": {"before": b[k], "after": a[k]} for k in sorted(a, key=str) if a[k] != b.get(k)}
print(json.dumps({"candidates_changed": changed,
                  "candidates_unchanged": len([k for k in a if a[k] == b.get(k)]),
                  "recommended_before": before["recommended"], "recommended_after": after["recommended"],
                  "selection_changed_by_science": after["science_context"]["selection_changed_by_science"],
                  "suitability": [(d["kind"], d["outcome"]) for d in after["science_context"]["suitability"]]},
                 indent=1, default=str))
w.close(); reg.close()
