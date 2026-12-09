"""TIHM: test the alert thresholds published in Palermo et al. 2023 (Table 5) against the public Labels and Physiology tables.

Part of docs/research (Data Inventory & Research Gap Analysis, 2026-12-09).
Reads local copies of openly licensed files; prints aggregate statistics only (no participant rows,
no participant identifiers). Standard library only. Fits no model. Usage is in docs/research/tools/README.md.
"""
import csv, sys, collections, datetime as dt, bisect, statistics
root = sys.argv[1]
def rd(n):
    with open(f"{root}/{n}.csv", newline="") as f: return list(csv.DictReader(f))
def ts(s): return dt.datetime.strptime(s[:19], "%Y-%m-%d %H:%M:%S")
lab, phy = rd("Labels"), rd("Physiology")
R = collections.defaultdict(list)   # (patient, device) -> sorted [(t, v)]
for r in phy:
    try: R[(r["patient_id"], r["device_type"])].append((ts(r["date"]), float(r["value"])))
    except ValueError: pass
for v in R.values(): v.sort()
L = collections.defaultdict(list)   # (patient, type) -> sorted times
for r in lab: L[(r["patient_id"], r["type"])].append(ts(r["date"]))
for v in L.values(): v.sort()
RULE = {
 "Blood pressure": [("Systolic blood pressure", lambda x: x < 80 or x > 190), ("Diastolic blood pressure", lambda x: x < 50 or x > 110)],
 "Pulse": [("Heart rate", lambda x: x < 55 or x > 100)],
 "Body temperature": [("Body Temperature", lambda x: x < 35 or x > 37.6)],
 "Body water": [("Total body water", lambda x: x < 40 or x > 70)],
}
def q(xs, ps=(0, .1, .25, .5, .75, .9, 1)):
    xs = sorted(xs); n = len(xs)
    return [round(xs[min(n-1, int(p*(n-1)+.5))], 1) for p in ps] if n else []
print("# A. For each label: was there an out-of-threshold reading of the matching device earlier the same day / within prior 24h / prior 72h?")
for typ, rules in RULE.items():
    tot = 0; hit_day = 0; hit24 = 0; hit72 = 0; any_read24 = 0; lag = []; vals = collections.defaultdict(list)
    for (p, t_), times in L.items():
        if t_ != typ: continue
        for t in times:
            tot += 1; d = h24 = h72 = a24 = False; best = None
            for dev, bad in rules:
                for (tt, v) in R.get((p, dev), []):
                    if tt > t: break
                    age = (t - tt).total_seconds()/3600
                    if age <= 24: a24 = True
                    if bad(v):
                        if tt.date() == t.date(): d = True
                        if age <= 24: h24 = True
                        if age <= 72: h72 = True
                        if age <= 72 and (best is None or age < best[0]): best = (age, dev, v)
            hit_day += d; hit24 += h24; hit72 += h72; any_read24 += a24
            if best: lag.append(best[0]*60); vals[best[1]].append(best[2])
    print(f"-- {typ}: labels={tot} | matching-device reading in prior 24h: {any_read24} | out-of-threshold earlier same day: {hit_day} ({hit_day/tot:.0%}) | prior 24h: {hit24} ({hit24/tot:.0%}) | prior 72h: {hit72} ({hit72/tot:.0%})")
    print(f"     minutes from most recent out-of-threshold reading to label q(0,10,25,50,75,90,100)={q(lag)}")
    for dev, v in vals.items(): print(f"     triggering values [{dev}] n={len(v)} q={q(v)}")
print("# B. Reverse: of patient-days with an out-of-threshold reading, how many have a label of the matching type the same day / within 24h after?")
for typ, rules in RULE.items():
    days = collections.defaultdict(list)
    for dev, bad in rules:
        for (p, d_), rows in R.items():
            if d_ != dev: continue
            for tt, v in rows:
                if bad(v): days[(p, tt.date())].append(tt)
    n = len(days); same = 0; within = 0
    for (p, d), tts in days.items():
        lt = L.get((p, typ), [])
        if any(x.date() == d for x in lt): same += 1
        if any(0 <= (x - min(tts)).total_seconds() <= 86400 for x in lt): within += 1
    alld = len({(p, tt.date()) for dev, _ in rules for (p, d_), rows in R.items() if d_ == dev for tt, _ in rows})
    print(f"-- {typ}: patient-days with matching device reading={alld} | with out-of-threshold reading={n} ({n/alld:.1%}) | of those, label same day={same} ({(same/n if n else 0):.0%}), label within 24h after={within} ({(within/n if n else 0):.0%})")
print("# C. Weight labels (5% loss rule) - n is tiny; listing only counts")
print("   weight labels:", sum(len(v) for (p, t), v in L.items() if t == "Weight"))
print("# D. Body water: label days without any Total body water reading that day")
bw = [(p, t) for (p, ty), ts_ in L.items() if ty == "Body water" for t in ts_]
no = sum(1 for p, t in bw if not any(tt.date() == t.date() for tt, _ in R.get((p, "Total body water"), [])))
never = sum(1 for p, t in bw if not R.get((p, "Total body water")))
print(f"   body-water labels={len(bw)} | no body-water reading that day={no} | patient has no body-water readings at all in file={never}")
per = collections.Counter(p for p, _ in bw); print("   body-water labels per patient (sorted counts):", sorted(per.values(), reverse=True))
print("# E. Agitation: label spacing and clock time")
ag = [(p, t) for (p, ty), ts_ in L.items() if ty == "Agitation" for t in ts_]
print("   hour hist:", sorted(collections.Counter(t.hour for _, t in ag).items()))
per = collections.Counter(p for p, _ in ag); print("   agitation labels per patient (sorted):", sorted(per.values(), reverse=True))
gaps = []
for (p, ty), ts_ in L.items():
    if ty == "Agitation": gaps += [(b-a).total_seconds()/3600 for a, b in zip(ts_, ts_[1:])]
print("   hours between consecutive agitation labels within patient q=", q(gaps))
print("# F. All label types: hour histogram by type")
for typ in ("Blood pressure", "Pulse", "Body water"):
    print("  ", typ, sorted(collections.Counter(t.hour for (p, ty), ts_ in L.items() if ty == typ for t in ts_).items()))
