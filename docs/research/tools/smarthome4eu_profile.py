"""Smart Home environment data across 4 European countries (Zenodo 10.5281/zenodo.14243471): event-file profile.

Part of docs/research (Data Inventory & Research Gap Analysis, 2026-12-09).
Reads a local copy of the openly licensed event_data.zip; prints aggregate statistics only. Standard library only.
Fits no model. The 510 MB periodic environmental file is not read. Usage is in docs/research/tools/README.md.
"""
import csv, sys, io, zipfile, collections, datetime as dt
z = zipfile.ZipFile(sys.argv[1] + "/event_data.zip")
def q(xs, ps=(0, .25, .5, .75, 1)):
    xs = sorted(xs); n = len(xs)
    return [round(xs[min(n-1, int(p*(n-1)+.5))], 1) for p in ps] if n else []
with z.open("event_data.csv") as f:
    rdr = csv.reader(io.TextIOWrapper(f, encoding="utf-8-sig")); hdr = next(rdr)
    print("header:", hdr)
    n = 0; distinct = [collections.Counter() for _ in hdr]; days = collections.defaultdict(set); perday = collections.Counter()
    tcol = next(i for i, h in enumerate(hdr) if "time" in h.lower() or "date" in h.lower())
    ucol = next((i for i, h in enumerate(hdr) if "user" in h.lower() or "home" in h.lower() or "install" in h.lower() or h.lower() in ("id", "uid")), 0)
    tmin = tmax = None; sample = None
    for r in rdr:
        n += 1
        if sample is None: sample = r[tcol]
        for i, v in enumerate(r):
            if i != tcol and len(distinct[i]) < 5000: distinct[i][v] += 1
        d = r[tcol][:10]; days[r[ucol]].add(d); perday[(r[ucol], d)] += 1
        if tmin is None or r[tcol] < tmin: tmin = r[tcol]
        if tmax is None or r[tcol] > tmax: tmax = r[tcol]
print("rows:", n, "| time column:", hdr[tcol], "| sample format:", repr(sample), "| range:", tmin, "..", tmax)
print("unit column used for homes:", hdr[ucol], "| distinct units:", len(days))
for i, h in enumerate(hdr):
    if i == tcol: continue
    c = distinct[i]
    print(f"  column {h}: distinct {len(c)}" + (f" | values {dict(c.most_common(12))}" if len(c) <= 12 else ""))
nd = [len(v) for v in days.values()]
print("days with any event per unit: quantiles", q(nd), "| units with >=180 days:", sum(1 for x in nd if x >= 180), "| >=300 days:", sum(1 for x in nd if x >= 300))
span = []
for u, ds in days.items():
    a = dt.date.fromisoformat(min(ds)); b = dt.date.fromisoformat(max(ds)); span.append(len(ds) / ((b - a).days + 1))
print("share of days with events within each unit's span: quantiles", [round(x, 2) for x in q(span)])
print("events per unit-day: quantiles", q(list(perday.values())))
