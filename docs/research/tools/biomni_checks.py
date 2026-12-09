"""File-level checks behind docs/research/biomni-reconciliation.md (2026-12-09).

Recomputes, from local copies of open files, the figures used to test statements in the Biomni report.
Prints aggregate statistics only. Standard library only. Fits no model. Reads no CASAS file.
Usage: python3 -I biomni_checks.py <TIHM Dataset dir> <MAISON-LLF v4 dir> <biomni dir>
"""
import csv, sys, collections
tihm, maison, biomni = sys.argv[1:4]
def rd(p):
    with open(p, newline="", encoding="utf-8-sig") as f: return list(csv.DictReader(f))
print("## TIHM")
lab = rd(f"{tihm}/Labels.csv"); types = collections.Counter(r["type"] for r in lab)
print("labels by type:", dict(types), "| total", len(lab), "| not agitation:", len(lab) - types["Agitation"])
sleep_p = set()
with open(f"{tihm}/Sleep.csv", newline="") as f:
    for r in csv.DictReader(f): sleep_p.add(r["patient_id"])
agp = collections.Counter(r["patient_id"] for r in lab if r["type"] == "Agitation")
print("participants with sleep data:", len(sleep_p), "| with any label:", len({r["patient_id"] for r in lab} & sleep_p))
print("participants with agitation labels:", len(agp), "| of these with sleep data:", len(set(agp) & sleep_p),
      "| agitation labels they hold:", sum(v for k, v in agp.items() if k in sleep_p))
print("participants with any label:", len({r["patient_id"] for r in lab}))
print("age bands:", dict(collections.Counter(r["age"] for r in rd(f"{tihm}/Demographics.csv"))))
print("## MAISON-LLF v4")
print("fracture type:", dict(collections.Counter(r["fracture-type"] for r in rd(f"{maison}/maison-llf-demographics.csv"))))
bp = collections.defaultdict(list)
for r in rd(f"{maison}/maison-llf-features.csv"): bp[r["participant"]].append(r)
nvis = collections.Counter(); faster = equal = slower = 0
for rs in bp.values():
    vis = sorted({(r["clinical-timestamp"], float(r["tug"])) for r in rs}); nvis[len({d for d, _ in vis})] += 1
    a, b = vis[0][1], vis[-1][1]
    faster += b < a; equal += b == a; slower += b > a
print("distinct clinical dates per participant:", dict(nvis))
print("TUG, last assessment against first: faster", faster, "| equal", equal, "| slower", slower)
print("## Biomni dataset inventory")
rows = rd(f"{biomni}/inventory_datasets.csv"); print("rows:", len(rows))
def key(n):
    n = n.lower()
    for k in ("tihm 1.5", "tihm", "sphere house", "har70", "sisfall", "aras", "van kasteren"):
        if k in n: return k
    return n
c = collections.Counter(key(r["name"]) for r in rows)
dup = {k: v for k, v in c.items() if v > 1}
print("names listed more than once:", dup, "| distinct after merging:", len(c))
print("licence UNKNOWN:", sum(r["license"].upper().startswith("UNKNOWN") for r in rows),
      "| verification_depth mentions 'downloaded':", sum("download" in r["verification_depth"].lower() for r in rows))
