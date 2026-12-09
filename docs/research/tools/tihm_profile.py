"""TIHM (Zenodo 10.5281/zenodo.7622128): table profile, coverage, and label timing relative to physiology readings.

Part of docs/research (Data Inventory & Research Gap Analysis, 2026-12-09).
Reads local copies of openly licensed files; prints aggregate statistics only (no participant rows,
no participant identifiers). Standard library only. Fits no model. Usage is in docs/research/tools/README.md.
"""
import csv, sys, collections, statistics, datetime as dt, json
root = sys.argv[1]
def rd(name):
    with open(f"{root}/{name}.csv", newline="") as f:
        return list(csv.DictReader(f))
def ts(s): return dt.datetime.strptime(s[:19], "%Y-%m-%d %H:%M:%S")
def q(xs, ps=(0, .25, .5, .75, 1)):
    xs = sorted(xs); n = len(xs)
    return [xs[min(n-1, int(p*(n-1)+.5))] for p in ps] if n else []
out = {}
act, demo, lab, phy, slp = (rd(n) for n in ("Activity", "Demographics", "Labels", "Physiology", "Sleep"))
print("## Demographics rows", len(demo), "age", collections.Counter(r["age"] for r in demo), "sex", collections.Counter(r["sex"] for r in demo))
P = {}
for name, rows in (("Activity", act), ("Labels", lab), ("Physiology", phy), ("Sleep", slp)):
    pats = {r["patient_id"] for r in rows}; P[name] = pats
    d = [r["date"] for r in rows]
    pdays = {(r["patient_id"], r["date"][:10]) for r in rows}
    per = collections.Counter(p for p, _ in pdays)
    print(f"## {name}: rows={len(rows)} patients={len(pats)} range={min(d)}..{max(d)} patient-days={len(pdays)} days/patient q={q(list(per.values()))}")
    globals()[name+"_pdays"] = pdays
P["Demographics"] = {r["patient_id"] for r in demo}
allp = set().union(*P.values())
print("## patients union", len(allp), "| in all of Activity+Physiology+Labels:", len(P["Activity"] & P["Physiology"] & P["Labels"]), "| all 4 incl sleep:", len(P["Activity"] & P["Physiology"] & P["Labels"] & P["Sleep"]))
print("   activity-not-demo", len(P["Activity"]-P["Demographics"]), "labels-not-activity", len(P["Labels"]-P["Activity"]), "phys-not-activity", len(P["Physiology"]-P["Activity"]), "sleep-not-activity", len(P["Sleep"]-P["Activity"]))
anyd = Activity_pdays | Physiology_pdays | Sleep_pdays | Labels_pdays
print("## patient-days with any record:", len(anyd), "| activity∩physiology:", len(Activity_pdays & Physiology_pdays), "| activity only:", len(Activity_pdays - Physiology_pdays), "| physiology only:", len(Physiology_pdays - Activity_pdays))
# enrolment span vs observed days
span = collections.defaultdict(lambda: [None, None])
for p, d in Activity_pdays:
    s = span[p]; s[0] = d if s[0] is None or d < s[0] else s[0]; s[1] = d if s[1] is None or d > s[1] else s[1]
cov = []
for p, (a, b) in span.items():
    n = (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days + 1
    cov.append(sum(1 for pp, _ in Activity_pdays if pp == p) / n)
print("## activity coverage within first..last day per patient q=", [round(x, 3) for x in q(cov)], "mean", round(statistics.mean(cov), 3))
# Activity
print("## Activity locations", collections.Counter(r["location_name"] for r in act).most_common())
per_pd = collections.Counter((r["patient_id"], r["date"][:10]) for r in act)
print("   events per patient-day q=", q(list(per_pd.values())))
nloc = collections.defaultdict(set)
for r in act: nloc[r["patient_id"]].add(r["location_name"])
print("   distinct locations per patient:", collections.Counter(len(v) for v in nloc.values()))
print("   seconds field distinct values:", len({r["date"][17:19] for r in act}), "| sub-second present:", any(len(r["date"]) > 19 for r in act))
# Physiology
print("## Physiology device_type x unit")
c = collections.Counter((r["device_type"], r["unit"]) for r in phy)
pp = collections.defaultdict(set); vals = collections.defaultdict(list)
for r in phy:
    pp[r["device_type"]].add(r["patient_id"])
    try: vals[r["device_type"]].append(float(r["value"]))
    except: pass
for (d, u), n in c.most_common(): print("  ", d, "|", u, "| n=", n, "| patients=", len(pp[d]), "| q=", [round(x, 1) for x in q(vals[d])])
perpd = collections.Counter((r["patient_id"], r["date"][:10], r["device_type"]) for r in phy)
bydev = collections.defaultdict(list)
for (p, d, dev), n in perpd.items(): bydev[dev].append(n)
print("   readings per patient-day by device (median,max):", {k: (statistics.median(v), max(v)) for k, v in bydev.items()})
print("   hour-of-day hist:", sorted(collections.Counter(int(r["date"][11:13]) for r in phy).items()))
# Sleep
print("## Sleep states", collections.Counter(r["state"] for r in slp), "snoring", collections.Counter(r["snoring"] for r in slp))
byp = collections.defaultdict(list)
for r in slp: byp[r["patient_id"]].append(ts(r["date"]))
deltas = []
for p, v in byp.items():
    v.sort(); deltas += [(b-a).total_seconds() for a, b in zip(v, v[1:])]
print("   delta seconds between consecutive rows: mode", collections.Counter(deltas).most_common(4), "| missing hr:", sum(1 for r in slp if r["heart_rate"] == ""), "missing rr:", sum(1 for r in slp if r["respiratory_rate"] == ""))
print("   hour-of-day hist:", sorted(collections.Counter(int(r["date"][11:13]) for r in slp).items()))
# Labels
print("## Labels types", collections.Counter(r["type"] for r in lab).most_common())
lp = collections.defaultdict(set)
for r in lab: lp[r["type"]].add(r["patient_id"])
print("   patients per type", {k: len(v) for k, v in lp.items()})
perp = collections.Counter(r["patient_id"] for r in lab)
print("   labels per patient q=", q(list(perp.values())), "| top-5 patients share:", round(sum(n for _, n in perp.most_common(5)) / len(lab), 3))
print("   label hour-of-day:", sorted(collections.Counter(int(r["date"][11:13]) for r in lab).items()))
print("   label weekday (Mon=0):", sorted(collections.Counter(ts(r["date"]).weekday() for r in lab).items()))
print("   label seconds==00 share:", round(sum(1 for r in lab if r["date"][17:19] == "00") / len(lab), 3), "| time 00:00:00 share:", round(sum(1 for r in lab if r["date"][11:19] == "00:00:00") / len(lab), 3))
dup = collections.Counter((r["patient_id"], r["date"], r["type"]) for r in lab)
print("   exact duplicate label rows:", sum(n-1 for n in dup.values() if n > 1), "| same patient+timestamp different types:", sum(1 for k, n in collections.Counter((r["patient_id"], r["date"]) for r in lab).items() if n > 1))
# label vs physiology timing
phy_idx = collections.defaultdict(list)
for r in phy:
    try: phy_idx[r["patient_id"]].append((ts(r["date"]), r["device_type"], float(r["value"])))
    except: pass
for v in phy_idx.values(): v.sort()
act_idx = collections.defaultdict(list)
for r in act: act_idx[r["patient_id"]].append(ts(r["date"]))
for v in act_idx.values(): v.sort()
import bisect
print("## Label timing relative to physiology readings (same patient)")
for typ in sorted(lp):
    rows = [r for r in lab if r["type"] == typ]
    exact = collections.Counter(); same_day = collections.Counter(); prior_24h = collections.Counter()
    nearest = []; n_any_exact = 0; n_any_day = 0; n_any_24 = 0; exact_vals = collections.defaultdict(list)
    for r in rows:
        t = ts(r["date"]); ph = phy_idx.get(r["patient_id"], [])
        e = {d for (tt, d, v) in ph if tt == t}
        for (tt, d, v) in ph:
            if tt == t: exact_vals[d].append(v)
        sd = {d for (tt, d, v) in ph if tt.date() == t.date()}
        p24 = {d for (tt, d, v) in ph if dt.timedelta(0) <= t - tt <= dt.timedelta(hours=24)}
        for d in e: exact[d] += 1
        for d in sd: same_day[d] += 1
        for d in p24: prior_24h[d] += 1
        n_any_exact += bool(e); n_any_day += bool(sd); n_any_24 += bool(p24)
        if ph: nearest.append(min(abs((t-tt).total_seconds()) for tt, _, _ in ph))
    n = len(rows)
    print(f"-- {typ}: n={n} | any phys reading: exact-timestamp {n_any_exact} ({n_any_exact/n:.0%}), same-day {n_any_day} ({n_any_day/n:.0%}), within prior 24h {n_any_24} ({n_any_24/n:.0%}) | nearest-reading |dt| sec q={[round(x) for x in q(nearest)]}")
    print("     exact-timestamp device types:", exact.most_common(6))
    print("     same-day device types:", same_day.most_common(8))
    for d, v in exact_vals.items(): print(f"     value at exact match [{d}] n={len(v)} q={[round(x,1) for x in q(v)]}")
# value distribution of ALL readings for threshold comparison
print("## Share of ALL readings beyond candidate ranges, with and without an exact-timestamp label of any type")
lab_ts = collections.defaultdict(set)
for r in lab: lab_ts[r["patient_id"]].add((ts(r["date"]), r["type"]))
lab_t_only = {p: {t for t, _ in s} for p, s in lab_ts.items()}
by = collections.defaultdict(lambda: [[], []])
for r in phy:
    try: v = float(r["value"])
    except: continue
    k = ts(r["date"]) in lab_t_only.get(r["patient_id"], set())
    by[r["device_type"]][1 if k else 0].append(v)
for d, (unl, labd) in by.items():
    print(f"   {d}: unlabeled n={len(unl)} q={[round(x,1) for x in q(unl)]} | exact-labelled n={len(labd)} q={[round(x,1) for x in q(labd)]}")
# activity presence around labels
print("## Activity presence on label days")
for typ in sorted(lp):
    rows = [r for r in lab if r["type"] == typ]
    k = sum(1 for r in rows if (r["patient_id"], r["date"][:10]) in Activity_pdays)
    print(f"   {typ}: label-days with activity data {k}/{len(rows)}")
# label positive patient-days vs all
lab_pd = collections.defaultdict(set)
for r in lab: lab_pd[r["type"]].add((r["patient_id"], r["date"][:10]))
print("## label patient-days:", {k: len(v) for k, v in lab_pd.items()}, "| any-label patient-days:", len(set().union(*lab_pd.values())), "of", len(anyd))
