import sys, os, gc
os.environ["UNSPOKEN_TEST_STORE"] = "memory"
sys.path.insert(0, "/Users/sissi/Desktop/unspoken-gate3-review/tests/v2")
import _support as S, _mem as M
from unspoken.audit.labels import label_audit
from unspoken.governance.gateway import AccessDenied, ConsentGrant
from unspoken.whatif import branch as B, engine as W
# ---- D6: exception inside What-if execution: cleanup and authoritative isolation ----
w = M.World(M.base(("kitchen", "hall")) + [M.memory_request("mreq")], care=True, hypothesis=True, in_memory=True)
e = w.env
g = w.caregiver(M.A)
before = W.fingerprint(e.store, e.journal, e.gw)
closed = []
orig_close = B.Branch.close
B.Branch.close = lambda self, *a, **k: (closed.append(1), orig_close(self, *a, **k))[1]
from unspoken.whatif import compare as Cmp
orig = Cmp.projection; n = []
def boom(*a, **k):
    n.append(1)
    if len(n) == 2: raise RuntimeError("injected failure after both branches were built")
    return orig(*a, **k)
Cmp.projection = boom
try:
    rep = W.what_if(e.store, e.journal, e.gw, g, M.A, B.Operation("additive", {"records": [M.det("kitchen-pir", "home-a", 16, 77, "21:40")]}))
    outcome = ("returned", rep.get("status"), rep.get("refusal") or rep.get("reason") or rep.get("error"))
except Exception as x:
    outcome = ("raised", type(x).__name__, str(x)[:60])
Cmp.projection = orig; B.Branch.close = orig_close
after = W.fingerprint(e.store, e.journal, e.gw)
gc.collect()
print("[D6] outcome:", outcome, "| branch closed:", len(closed) > 0, "| authoritative unchanged:", before == after)
w.close()
