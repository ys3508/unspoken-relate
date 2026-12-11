import sys, os
os.environ["UNSPOKEN_TEST_STORE"] = "memory"
sys.path.insert(0, "/Users/sissi/Desktop/unspoken-gate3-review/tests/v2")
import _mem as M
from unspoken.trace import lineage as L
w = M.World(M.base(("kitchen", "lounge")), in_memory=True)
g = w.caregiver(M.A)
foreign = [n["id"] for n in w.env.store.select(w.read, "Observation", [("scope_id", "=", M.B)], scope_ids=[M.B])][0]
missing = M.ID + "observation:does-not-exist@1"
got, withheld = L._read(w.env.store, g, [foreign, missing], M.A)
print("[G3-08] readable:", sorted(got), "| withheld_as_foreign:", sorted(withheld), "| foreign id disclosed in withheld set:", foreign in withheld, "| nonexistent classified separately:", missing not in withheld and missing not in got)
w.close()
