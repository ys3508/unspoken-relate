"""Development-only export of ONE Home Replay example for the public website.

Reads only data/interface/studyB_activities.json (development participants, out-of-fold scores; produced by the
frozen scripts/make_interface_data.py). It never imports a holdout loader and never touches data/final/holdout.

Selection rule (deterministic, documented, independent of model performance):
  1. Task: the Study B task with the highest share of timeline events from sensors whose location is
     documented on the Chinook floor plan (the 16 sensors in results.json "sensor_locations").
     This uses sensor IDs only, no model output.
  2. Activity: among that task's development activities with a recorded first prompt, sort by
     (observer_first_prompt_s, duration_s, number of events) and take the lower median.
     This uses the observer's record and the recording only, no model score or alert.

What is published (see web/README.md for the field list): task, task title, duration, the observer's first-prompt
time, the event timeline up to the first prompt (time, sensor ID, message), the selected model's tick scores and
its alert time. Not published: the hashed activity id, any participant or session identifier, diagnosis, or any
other activity.

Run from the repository root:  .venv/bin/python web/scripts/export_replay.py
"""
import json
import os
import shutil

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SRC = os.path.join(ROOT, "data", "interface", "studyB_activities.json")
RESULTS = os.path.join(ROOT, "data", "interface", "results.json")
PLAN = os.path.join(ROOT, "data", "raw", "zenodo_15717153", "Chinook.jpg")
OUT = os.path.join(ROOT, "web", "public")

FIELDS = ["task", "task_title", "duration_s", "observer_first_prompt_s", "timeline_ends_at",
          "alert_s_at_10_per_100", "ticks"]


def main():
    assert "holdout" not in SRC
    src = json.load(open(SRC))
    acts = src["activities"]
    documented = set(json.load(open(RESULTS))["sensor_locations"])

    share = {}
    for t in sorted({a["task"] for a in acts}):
        ev = [e for a in acts if a["task"] == t for e in a["timeline"]]
        share[t] = sum(e[1] in documented for e in ev) / len(ev)
    task = max(share, key=lambda t: (share[t], -t))

    cand = sorted((a for a in acts if a["task"] == task and a["observer_first_prompt_s"] is not None),
                  key=lambda a: (a["observer_first_prompt_s"], a["duration_s"], len(a["timeline"])))
    pick = cand[(len(cand) - 1) // 2]

    example = {k: pick[k] for k in FIELDS}
    example["timeline"] = [[e[0], e[1], e[2]] for e in pick["timeline"]]   # time, sensor ID, message
    example["model"] = {"name": "P1 (task + elapsed time)", "scale": src["method"],
                        "alert_rule": "first 10-second tick at or above the frozen threshold for "
                                      "10 unmatched alerts per 100 unprompted activities"}
    example["selection"] = {
        "rule": "task with the highest share of events from floor-plan-documented sensors; within it, the "
                "development activity with the lower-median first-prompt time (ties: duration, event count). "
                "No model score or alert is used.",
        "task_documented_share": {str(t): round(s, 3) for t, s in share.items()},
        "n_candidates": len(cand), "candidate_rank": (len(cand) - 1) // 2 + 1}
    example["provenance"] = ("CASAS cognitive assessment data (D. Cook, Washington State University), "
                             "Zenodo 10.5281/zenodo.15717153, CC-BY-4.0; trimmed to the task window, "
                             "times relative to task start, events after the first prompt removed")

    os.makedirs(os.path.join(OUT, "data"), exist_ok=True)
    os.makedirs(os.path.join(OUT, "assets"), exist_ok=True)
    json.dump(example, open(os.path.join(OUT, "data", "replay-example.json"), "w"), indent=1)
    shutil.copyfile(PLAN, os.path.join(OUT, "assets", "chinook-floorplan.jpg"))
    print(f"task {task} ({pick['task_title']}), candidate {example['selection']['candidate_rank']} of {len(cand)}, "
          f"{len(example['timeline'])} events, first prompt {pick['observer_first_prompt_s']} s, "
          f"alert {pick['alert_s_at_10_per_100']}")


if __name__ == "__main__":
    main()
