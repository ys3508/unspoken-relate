"""Export the approved parts of the P2 daily-rhythm study for the website (owner decision 2026-12-06).

Input: data/rhythm-health/results.json from branch long-stay-analysis (commit db6c684), passed as a path:
    git show long-stay-analysis:data/rhythm-health/results.json > /tmp/rh.json
    python3 web/scripts/export_rhythm.py /tmp/rh.json

Nothing is recomputed. Values are copied as they are. These are left out on purpose:
- the "most different day" card: its differences come mostly from sensor back-and-forth
- night bedroom exits: the report's own diagnostics say the count does not mean getting up
- every "usual" range: the prespecified stop condition fired, because personal first-activity ranges were wider than 4 h
- per-sensor silence: P1 was reduced by its stop condition, and no last-report times were generated
"""
import json
import sys

OUT = "web/public/data/rhythm-card.json"


def first_metric(block):
    m = block["metrics"]["first"]
    return {
        "homes": m["homes"],
        "evaluated_days": m["evaluated_days"],
        "interval_score_hours": {k: {"mean": v["is_mean"], "ci": v["is_ci"]} for k, v in m["refs"].items()},
        "personal_minus_group": m["personal_minus_group"],
        "personal_minus_fixed": m["personal_minus_fixed"],
        "personal_range_width_median_hours": m["personal_width_median_across_homes"],
    }


def main(path):
    src = json.load(open(path, encoding="utf-8"))
    ordinary = next(c for c in src["cards"] if c["kind"] == "ordinary")
    card = ordinary["card"]
    out = {
        "_comment": "Approved subset of rhythm-health-v1 (branch long-stay-analysis, db6c684); written by web/scripts/export_rhythm.py. Do not edit by hand.",
        "version": src["version"],
        "prereg_commit": src["prereg_commit"],
        "source": src["source"],
        "not_claimed": src["not_claimed"],
        "first_activity": {
            "definition": "Time of the first motion outside the bedroom and bathroom each day, from raw sensor events.",
            "evaluation": "Later records of the household study that no earlier analysis had used (time hold-out); prespecified.",
            "hh": first_metric(src["p2"]["hh"]),
            "rw_transfer": first_metric(src["p2"]["rw_transfer"]),
        },
        "traceability": src["traceability"],
        "range_stop": src["decisions"]["p2_first_activity_range_stop"],
        "card": {
            "selection": ordinary["selection"],
            "household": "the included household with the most evaluated days; identifier, date and weekday removed; times rounded to 15 minutes",
            "first_activity": card["first_activity"],
            "quiet_between_front_door_events": card["out_periods"],
            "quiet_minutes": card["out_of_home_minutes"],
        },
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("wrote", OUT)


if __name__ == "__main__":
    main(sys.argv[1])
