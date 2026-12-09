"""TIHM: distribution of same-day readings on label days versus other days, at fixed cut-offs chosen in advance (no fitting).

Part of docs/research (Data Inventory & Research Gap Analysis, 2026-12-09).
Reads local copies of openly licensed files; prints aggregate statistics only (no participant rows,
no participant identifiers). Standard library only. Fits no model. Usage is in docs/research/tools/README.md.
"""
import csv, sys, collections, datetime as dt
root = sys.argv[1]
def rd(n):
    with open(f"{root}/{n}.csv", newline="") as f: return list(csv.DictReader(f))
lab, phy = rd("Labels"), rd("Physiology")
day = collections.defaultdict(lambda: collections.defaultdict(list))
for r in phy:
    try: day[(r["patient_id"], r["date"][:10])][r["device_type"]].append(float(r["value"]))
    except ValueError: pass
labd = collections.defaultdict(set)
for r in lab: labd[r["type"]].add((r["patient_id"], r["date"][:10]))
def q(xs, ps=(0, .1, .25, .5, .75, .9, 1)):
    xs = sorted(xs); n = len(xs)
    return [round(xs[min(n-1, int(p*(n-1)+.5))], 1) for p in ps] if n else []
def cmp(typ, dev, agg, cuts):
    a = [agg(v[dev]) for k, v in day.items() if dev in v and k in labd[typ]]
    b = [agg(v[dev]) for k, v in day.items() if dev in v and k not in labd[typ]]
    print(f"-- {typ} / same-day {agg.__name__} {dev}: label-days n={len(a)} q={q(a)} | other days n={len(b)} q={q(b)}")
    for name, f in cuts:
        ka = sum(1 for x in a if f(x)); kb = sum(1 for x in b if f(x))
        print(f"     {name}: label-days {ka}/{len(a)} ({ka/len(a):.0%}) | other days {kb}/{len(b)} ({kb/len(b):.1%})")
cmp("Blood pressure", "Systolic blood pressure", max, [(">190 (paper)", lambda x: x > 190), (">180", lambda x: x > 180), (">160", lambda x: x > 160), (">150", lambda x: x > 150), (">140", lambda x: x > 140)])
cmp("Blood pressure", "Systolic blood pressure", min, [("<80 (paper)", lambda x: x < 80), ("<90", lambda x: x < 90), ("<100", lambda x: x < 100), ("<110", lambda x: x < 110)])
cmp("Blood pressure", "Diastolic blood pressure", max, [(">110 (paper)", lambda x: x > 110), (">100", lambda x: x > 100), (">90", lambda x: x > 90)])
cmp("Blood pressure", "Diastolic blood pressure", min, [("<50 (paper)", lambda x: x < 50), ("<60", lambda x: x < 60), ("<65", lambda x: x < 65)])
cmp("Pulse", "Heart rate", max, [(">100 (paper)", lambda x: x > 100), (">90", lambda x: x > 90)])
cmp("Pulse", "Heart rate", min, [("<55 (paper)", lambda x: x < 55), ("<60", lambda x: x < 60)])
# label-days with no matching reading that day
for typ, dev in (("Blood pressure", "Systolic blood pressure"), ("Pulse", "Heart rate"), ("Body water", "Total body water"), ("Weight", "Body weight")):
    n = len(labd[typ]); k = sum(1 for d in labd[typ] if dev in day.get(d, {}))
    print(f"## {typ}: label patient-days={n}, with a same-day {dev} reading={k} ({k/n:.0%})")
# BP label-days: combined paper rule on any same-day reading
n = k = 0
for d in labd["Blood pressure"]:
    v = day.get(d, {})
    if "Systolic blood pressure" not in v: continue
    n += 1
    if any(x < 80 or x > 190 for x in v["Systolic blood pressure"]) or any(x < 50 or x > 110 for x in v["Diastolic blood pressure"]): k += 1
print(f"## BP label-days with reading: {n}; satisfying the published rule on a same-day reading: {k} ({k/n:.0%})")
# co-occurrence of BP and Pulse labels
bp, pu = labd["Blood pressure"], labd["Pulse"]
print("## BP∩Pulse label-days:", len(bp & pu), "| agitation∩any physiology-named label-days:", len(labd["Agitation"] & (bp | pu | labd["Body water"] | labd["Weight"] | labd["Body temperature"])), "of", len(labd["Agitation"]))
