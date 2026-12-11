"""Is a corrected or retracted measurement boundary still applied to NBE candidates?
Engine path, existing synthetic fixtures (run from tests/v2). Writes nothing outside memory.

Releases: A = fixture (motion product constraint prohibits `diagnosis`);
C = A + governed correction that changes the boundary's prohibited promotions;
R = A + governed retraction of the same boundary. Adoptions are switched A -> C -> A -> R
(each a new journalled adoption), and the built-in research kinds are read after each."""
import json, os, sys
sys.path[:0] = [os.getcwd()]
import _hyp as H
from test_science_engine import ADOPTER, REL, adoption, registry
from unspoken.science import governance as G
from unspoken.science import registry as RG

def release(kind):
    reg = registry()
    G.grant_authority(reg, release=REL, actor_id="corrector-1", operations=["record_correction"],
                      effective_from="2026-01-01")
    if kind:
        b = next(x for x in RG.get_boundaries(reg, scenario="S9")
                 if x["boundary_kind"] == "product_constraint" and x.get("modality") == "motion_pir")
        if kind == "changed":
            G.record_correction(reg, subject_id=b["id"], actor_id="corrector-1", reason="synthetic check",
                                at="2026-06-03", release=REL, changes={"prohibited_promotions": ["baseline_replacement"]})
        else:
            G.record_correction(reg, subject_id=b["id"], actor_id="corrector-1", reason="synthetic check",
                                at="2026-06-03", release=REL, retract=True)
    return reg

regs = {k: release(v) for k, v in (("A", None), ("C", "changed"), ("R", "retracted"))}
w = H.world((ADOPTER,))
w.hyp.science = {r.content_hash(): r for r in regs.values()}
KINDS = ("multi_week_trend_review", "seasonal_baseline_comparison")
def snap(label):
    rec = H.view(w)["recommendation"]
    sc = rec.get("science_context") or {}
    b = [x for x in RG.get_boundaries(regs[label], scenario="S9") if x.get("modality") == "motion_pir"] if label in regs else []
    return {"adopted": label, "science_status": sc.get("status"),
            "boundary_in_release": [{k: x.get(k) for k in ("id", "review_status", "prohibited_promotions")} for x in b],
            "candidates": {c["kind"]: {"tests": c["tests"], "narrowed": bool(c.get("scientific_narrowing"))}
                           for c in rec["candidates"] if c["kind"] in KINDS}}
out = [snap("none")]
for i, label in enumerate(("A", "C", "A", "R")):
    w.offer({**adoption(regs[label].content_hash(), at=f"{19 + i}:00"), "source_key": f"sci-adopt-{i}"}); w.run()
    out.append(snap(label))
print(json.dumps(out, indent=1, default=str))
w.close(); [r.close() for r in regs.values()]
