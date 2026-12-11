import sys, os, itertools
root = os.environ["ROOT"]; sys.path.insert(0, root + "/tests/v2"); sys.path.insert(0, root + "/src")
from test_science_engine import registry, REL
from unspoken.science import governance as G, registry as RG, reasoning as RS
reg = registry(); G.grant_authority(reg, release=REL, actor_id="editor-1", operations=["record_correction"], effective_from="2026-01-01")
pcs = [b for b in reg.nodes("InferenceBoundary") if b.get("boundary_kind") == "product_constraint"]
lid = lambda x: x.split("@")[0]
def refs(ch): return {lid(d["ref"]): tuple(d["prohibited_promotions"]) for d in RS.context_for_change(reg, ch).get("boundary_details", [])}
chosen = None
for status, prop, space, sg in itertools.product(["observed_pattern_change", "no_sustained_change"], ["presence", "door_open", None], ["kitchen", "bathroom", "bedroom", "hall", "front_door"], [None, "partial"]):
    ch = {"status": status, "property": prop, "channel_modalities": ["motion"], "spaces": [space], "sensing_gap": sg}
    r = refs(ch)
    if len(r) >= 2: chosen = (ch, r); break
if not chosen: print("no context with two motion constraints found"); sys.exit()
ch, before = chosen
t = sorted(before)[0]; tnode = next(b for b in pcs if lid(b["id"]) == t)
G.record_correction(reg, subject_id=tnode["id"], actor_id="editor-1", reason="probe", at="2026-06-03", release=REL, retract=True)
after = refs(ch); ctx = RS.context_for_change(reg, ch)
print("before:", sorted(before)); print("retracted:", t); print("after:", sorted(after))
print("retracted listed as history:", [d["ref"] for d in ctx.get("retracted_boundaries", [])])
print("independent constraints unchanged:", all(after.get(k) == v for k, v in before.items() if k != t))
gb = [x for x in RG.get_boundaries(reg, modality="motion", scenario=tnode["scenario_key"]) if lid(x["id"]) == t]
print("get_boundaries flags:", [(x["id"], x.get("retracted")) for x in gb])
reg.close()
