"""RESILIENT v3 (Zenodo 10.5281/zenodo.16755408): demographics, assessments, coverage and table schemas.

Part of docs/research (Data Inventory & Research Gap Analysis, 2026-12-09).
Reads local copies of openly licensed files; prints aggregate statistics only. Standard library only. Fits no model.
Usage: python3 -I resilient_profile.py <dir with the four v3 files>
"""
import csv, sys, io, zipfile, collections, statistics, datetime as dt
root = sys.argv[1]
def q(xs, ps=(0, .25, .5, .75, 1)):
    xs = sorted(xs); n = len(xs)
    return [round(xs[min(n-1, int(p*(n-1)+.5))], 1) for p in ps] if n else []
def num(v):
    try: return float(v)
    except (ValueError, TypeError): return None
with open(f"{root}/Demographics.csv", newline="", encoding="utf-8-sig") as f:
    rdr = csv.DictReader(f); demo = list(rdr); cols = rdr.fieldnames
print("## Demographics: rows", len(demo), "columns", len(cols), "distinct user_id", len({r["user_id"] for r in demo}))
for c in ("Sex", "Age group", "Essential hypertension", "Osteoarthritis"):
    print("  ", c, dict(collections.Counter(r[c] for r in demo)))
for c in ("phq_total", "gad_total", "gds_total", "ace_total", "ace_total_6months"):
    if c in cols:
        v = [num(r[c]) for r in demo]; v = [x for x in v if x is not None]
        print(f"   {c}: non-missing {len(v)}/{len(demo)} q={q(v)}")
both = [(num(r["ace_total"]), num(r.get("ace_total_6months"))) for r in demo]
both = [(a, b) for a, b in both if a is not None and b is not None]
if both:
    d = [b - a for a, b in both]
    print(f"   ACE-III baseline and 6-month both present: {len(both)} | change q={q(d)} | declined by >=3 points: {sum(1 for x in d if x <= -3)}")
for c in [c for c in cols if c.endswith("date") or "date_" in c]:
    v = sorted(r[c] for r in demo if r[c])
    print(f"   {c}: non-missing {len(v)} range {v[0] if v else None}..{v[-1] if v else None}")
other = [c for c in cols if not c.startswith(("phq", "gad", "gds", "ace")) and c not in ("user_id",) and not c.endswith("subscale")]
print("   non-assessment columns:", other)
with open(f"{root}/summary_stats_per_participant.csv", newline="", encoding="utf-8-sig") as f: summ = list(csv.DictReader(f))
print("## summary_stats rows", len(summ), "participants", len({r["participant"] for r in summ}))
for fn in sorted({r["file"] for r in summ}):
    rows = [r for r in summ if r["file"] == fn]
    print(f"   {fn}: participants {len(rows)} | num_days q={q([num(r['num_days']) for r in rows])} | avg_records_per_day q={q([num(r['avg_records_per_day']) for r in rows])} | dates {min(r['earliest_date'] for r in rows)}..{max(r['latest_date'] for r in rows)}")
allp = collections.Counter(r["participant"] for r in summ)
print("   participants with all four tables:", sum(1 for n in allp.values() if n == 4), "| demographics ids not in summary:", len({r["user_id"] for r in demo} - set(allp)), "| summary ids not in demographics:", len(set(allp) - {r["user_id"] for r in demo}))
z = zipfile.ZipFile(f"{root}/Sleepmat_Watch_Data.zip")
names = [n for n in z.namelist() if n.endswith(".csv") and "__MACOSX" not in n]
print("## data zip: csv members", len(names), "participant folders", len({n.split('/')[1] for n in names}))
first = sorted({n.split('/')[1] for n in names})[0]
for fn in ("ScanWatch_HR.csv", "ScanWatch_Steps.csv", "Sleep_state.csv", "Sleep_physio.csv"):
    with z.open(f"Sleepmat_Watch_Data/{first}/{fn}") as f:
        rdr = csv.reader(io.TextIOWrapper(f, encoding="utf-8-sig")); hdr = next(rdr); rows = [r for _, r in zip(range(4000), rdr)]
    tcol = next((i for i, h in enumerate(hdr) if "date" in h.lower() or "time" in h.lower() or "start" in h.lower()), None)
    deltas = []
    if tcol is not None:
        ts = []
        for r in rows:
            try: ts.append(dt.datetime.fromisoformat(r[tcol].replace("Z", "+00:00")[:25]))
            except ValueError: pass
        ts.sort(); deltas = [(b - a).total_seconds() for a, b in zip(ts, ts[1:])]
    print(f"   {fn}: header={hdr} | time format sample={rows[0][tcol][:32] if tcol is not None else None!r} | most common gaps (s)={collections.Counter(deltas).most_common(3)}")
    for i, h in enumerate(hdr):
        vals = [r[i] for r in rows if i < len(r)]
        if len(set(vals)) <= 8 and i != tcol: print(f"        {h}: values {sorted(set(vals))}")
z2 = zipfile.ZipFile(f"{root}/Resilient_metadata.zip")
for n in z2.namelist():
    if n.endswith("Sleepmat_Watch_dictionary.csv") and "__MACOSX" not in n:
        print("## device data dictionary"); print(z2.read(n).decode("utf-8-sig"))
    if n.endswith("Demographics_dictionary.csv") and "__MACOSX" not in n:
        lines = z2.read(n).decode("utf-8-sig").splitlines()
        print("## demographics dictionary: lines", len(lines)); [print("   ", l[:200]) for l in lines[:8]]
