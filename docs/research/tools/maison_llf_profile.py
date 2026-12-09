"""MAISON-LLF v4 (Zenodo 10.5281/zenodo.17943110): columns, coverage indicators, dates, clinical-period consistency.

Part of docs/research (Data Inventory & Research Gap Analysis, 2026-12-09).
Reads local copies of openly licensed files; prints aggregate statistics only. Standard library only. Fits no model.
Usage: python3 -I maison_llf_profile.py <dir with the three v4 files>
"""
import csv, sys, collections, zipfile, re, json, statistics, datetime as dt
root = sys.argv[1]
z = zipfile.ZipFile(f"{root}/maison-llf-feature-descriptions.xlsx")
x = z.read("xl/sharedStrings.xml").decode("utf-8")
ss = ["".join(re.findall(r"<t[^>]*>(.*?)</t>", si, re.S)) for si in re.findall(r"<si>(.*?)</si>", x, re.S)]
sh = z.read("xl/worksheets/sheet1.xml").decode("utf-8")
print("## feature descriptions (xlsx)")
for row in re.findall(r"<row[^>]*>(.*?)</row>", sh, re.S):
    cells = []
    for attrs, v in re.findall(r"<c([^>]*)>(?:<f>.*?</f>)?<v>(.*?)</v>", row, re.S):
        cells.append(ss[int(v)] if 't="s"' in attrs else v)
    print("  |", " | ".join(c.replace("\n", " ")[:260] for c in cells))
with open(f"{root}/maison-llf-features.csv", newline="", encoding="utf-8-sig") as f: rows = list(csv.DictReader(f))
def q(xs, ps=(0, .1, .25, .5, .75, .9, 1)):
    xs = sorted(xs); n = len(xs)
    return [round(xs[min(n-1, int(p*(n-1)+.5))], 2) for p in ps] if n else []
print("## coverage indicators (post-imputation file)")
for c in ("acceleration-minutes-with-data", "acceleration-hours-with-data", "heartrate-hours-with-data", "heartrate-count", "motion-count", "position-count", "sleep-total", "step-count"):
    v = [float(r[c]) for r in rows]
    print(f"   {c}: q={q(v)} zeros={sum(1 for a in v if a == 0)} non-integer={sum(1 for a in v if a != int(a))}")
# start/end per participant
span = {}
for r in rows:
    p = r["participant"]; d = r["timestamp"]
    a, b = span.get(p, (d, d)); span[p] = (min(a, d), max(b, d))
ends = sorted(b for a, b in span.values()); starts = sorted(a for a, b in span.values())
print("## monitoring start years:", collections.Counter(a[:4] for a, b in span.values()), "| ended on/before 2025-01-03 (date of v1-v3):", sum(1 for b in ends if b <= "2025-01-03"), "| started after 2025-01-03:", sum(1 for a in starts if a > "2025-01-03"))
gaps = []
for p in span:
    ds = sorted(dt.date.fromisoformat(r["timestamp"]) for r in rows if r["participant"] == p)
    gaps.append(((ds[-1] - ds[0]).days + 1, len(ds)))
print("   calendar span vs rows per participant (span,rows):", sorted(collections.Counter(gaps).items()))
# clinical timestamp vs daily timestamp
k = collections.Counter()
for r in rows:
    k["clin>=day" if r["clinical-timestamp"] >= r["timestamp"] else "clin<day"] += 1
print("## clinical-timestamp relative to daily timestamp:", dict(k))
lag = [(dt.date.fromisoformat(r["clinical-timestamp"]) - dt.date.fromisoformat(r["timestamp"])).days for r in rows]
print("   days from daily row to its clinical-timestamp q=", q(lag))
per = collections.defaultdict(collections.Counter)
for r in rows: per[r["participant"]][r["clinical-timestamp"]] += 1
print("   rows per (participant, clinical-timestamp):", sorted(collections.Counter(n for c in per.values() for n in c.values()).items()))
# within-period inconsistency: rows whose clinical values differ from the modal value of their clinical-timestamp group
clin = ["sis", "ohs", "oks", "tug", "chairstand"]
bad = 0
grp = collections.defaultdict(list)
for r in rows: grp[(r["participant"], r["clinical-timestamp"])].append(tuple(r[c] for c in clin))
for g in grp.values(): bad += len(g) - collections.Counter(g).most_common(1)[0][1]
print("   rows differing from modal clinical tuple within same (participant, clinical-timestamp):", bad)
# ohs vs oks both present for everyone?
print("## participants with nonconstant ohs:", sum(1 for p in span if len({r['ohs'] for r in rows if r['participant']==p})>1), "| nonconstant oks:", sum(1 for p in span if len({r['oks'] for r in rows if r['participant']==p})>1))
print("   tug==0 rows:", sum(1 for r in rows if float(r["tug"]) == 0), "| chairstand==0 rows:", sum(1 for r in rows if float(r["chairstand"]) == 0))
