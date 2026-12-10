"""Write web/public/data/notice-synthetic.json: the ILLUSTRATIVE SYNTHETIC scenario for the Notice view.

Every value below was written by hand to illustrate the display. None is derived from, fitted to or copied
from any household record, research output or the restricted real example day (which this script never reads).
Durations are deliberately round (whole multiples of 5 minutes, small values for brief activities) so they
cannot be mistaken for measurements, and the day is shorter than any real annotated day in the study.

What the scenario is built to show (owner decision 2026-12-03):
  - personal versus population reference ranges, side by side;
  - a duration within the population range but outside the person's own (the personal range is tighter);
  - a duration within the person's own range but outside the population range (this person differs from others);
  - a personal range that is wider than the population range (personal is not always narrower);
  - cold start: two activity kinds with fewer than 20 earlier occurrences, so the population range is shown;
  - sleep annotated as several episodes (two night segments and a nap).
It is never presented as observed data, as a research result or as clinical validation.

Run from the repository root:  .venv/bin/python web/scripts/make_notice_synthetic.py
"""
import json
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ROOT, "web", "public", "data", "notice-synthetic.json")

# Reference ranges per activity kind, in minutes: (personal or None for cold start, population).
RANGES = {
    "SLEEP": ((30, 330), (20, 480)),
    "TOILET": ((2, 8), (1, 10)),
    "PERSONAL_HYGIENE": ((5, 12), (3, 25)),
    "COOK": ((15, 45), (5, 60)),
    "EAT": ((10, 30), (5, 45)),
    "RELAX": ((60, 240), (10, 120)),
    "LEAVE_HOME": (None, (15, 240)),
    "BATHE": (None, (10, 40)),
}

# (time of day, activity kind, recorded minutes), in the order of the illustrative day.
DAY = [
    ("night", "SLEEP", 210),
    ("night", "TOILET", 4),
    ("night", "SLEEP", 150),
    ("morning", "PERSONAL_HYGIENE", 15),
    ("morning", "COOK", 25),
    ("morning", "EAT", 20),
    ("morning", "RELAX", 45),
    ("afternoon", "LEAVE_HOME", 120),
    ("afternoon", "EAT", 30),
    ("afternoon", "SLEEP", 40),
    ("evening", "COOK", 35),
    ("evening", "EAT", 25),
    ("evening", "BATHE", 25),
    ("evening", "RELAX", 180),
]


def rng(r):
    return None if r is None else {"lo": r[0], "hi": r[1]}


def build():
    return {
        "contract_version": "0.2-provisional",
        "data_kind": "synthetic_illustration",
        "label": "Illustrative synthetic scenario",
        "provenance": "Written by hand in web/scripts/make_notice_synthetic.py to illustrate the display. "
                      "Not derived from any household record.",
        "focus_category": "SLEEP",
        "reference_coverage": 0.8,
        "episodes": [
            {"order": i + 1, "category": cat, "time_of_day": tod, "recorded_min": rec,
             "personal": rng(RANGES[cat][0]), "population": rng(RANGES[cat][1])}
            for i, (tod, cat, rec) in enumerate(DAY)
        ],
    }


def main():
    with open(OUT, "w") as f:
        json.dump(build(), f, indent=1)
        f.write("\n")
    print("wrote", os.path.relpath(OUT, ROOT))


if __name__ == "__main__":
    main()
