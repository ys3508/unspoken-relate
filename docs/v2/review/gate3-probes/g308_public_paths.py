import sys, os, json
os.environ["UNSPOKEN_TEST_STORE"] = "memory"
root = os.environ["ROOT"]; sys.path.insert(0, root + "/tests/v2"); sys.path.insert(0, root + "/src")
import _mem as M
from unspoken.trace import lineage as L, receipt as RC
from unspoken.trace.api import ReadAPI
w = M.World(M.base(("kitchen", "lounge")) + [M.memory_request("mreq")], in_memory=True)
g = w.caregiver(M.A)
foreign = [n["id"] for n in w.env.store.select(w.read, "Observation", [("scope_id", "=", M.B)], scope_ids=[M.B])][0]
missing = M.ID + "observation:does-not-exist@1"
def outcome(fn, vid):
    try: r = fn(vid); return ("ok", sorted(r.keys()) if isinstance(r, dict) else type(r).__name__)
    except Exception as x: return (type(x).__name__, getattr(x, "code", None), str(x).replace(vid, "<ID>")[:90])
api = ReadAPI(w.env.store, w.obs, w.memory, w.env.journal)
for name, fn in (("lineage", lambda v: L.lineage(w.env.store, g, v, M.A)), ("receipt", lambda v: RC.receipt(w.env.store, g, v, M.A)),
                 ("explain", lambda v: api.explain(g, v, M.A))):
    a, b = outcome(fn, foreign), outcome(fn, missing)
    print(f"[{name}] foreign={a} | missing={b} | indistinguishable={a == b}")
# a real derived version of home-a: lineage fields
f = [n for n in w.env.store.select(w.read, "Feature", [("scope_id", "=", M.A)], scope_ids=[M.A])][0]
lin = L.lineage(w.env.store, g, f["id"], M.A)
print("[lineage keys]", sorted(k for k in lin if k not in ("nodes", "edges")))
w.close()
