"""Write web/public/data/task-proportions.json: for each Study A task (1-8), how many DEVELOPMENT activities had an
error recorded by the study observer, out of all development activities of that task. Read-only on the research side.

Input:  data/phase2/results.json  ("per_task": positives, negatives, persons; primary analysis)
Check:  web/tests/test_site.py compares every row with the table in docs/phase2-report.md §3.2
        (column "Positives / error-free / persons"; the denominator is the persons column, one activity per person).

These are development-set descriptive proportions for the Explain page. They describe a task, not an individual's
probability of error, and they say nothing about how much each ranking input contributed.

Run from the repository root:  .venv/bin/python web/scripts/export_task_proportions.py
"""
import json
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SRC = os.path.join(ROOT, "data", "phase2", "results.json")
OUT = os.path.join(ROOT, "web", "public", "data", "task-proportions.json")


def build():
    with open(SRC, encoding="utf-8") as fh:
        per_task = json.load(fh)["per_task"]
    tasks = {k: {"with_error": v["positives"], "n": v["persons"]} for k, v in sorted(per_task.items(), key=lambda kv: int(kv[0]))}
    for k, v in tasks.items():
        assert v["with_error"] + per_task[k]["negatives"] == v["n"], f"task {k}: counts do not add up"
    rate = {k: v["with_error"] / v["n"] for k, v in tasks.items()}
    top = max(rate.values())
    return {
        "label": "Development data · Activities with observer-recorded errors, per task (Study A, tasks 1-8)",
        "source": "data/phase2/results.json per_task (positives, persons); docs/phase2-report.md §3.2",
        "highest_task": [k for k, r in rate.items() if r == top],
        "tasks": tasks,
    }


if __name__ == "__main__":
    out = build()
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    print(f"wrote {os.path.relpath(OUT, ROOT)}: {len(out['tasks'])} tasks, highest {out['highest_task']}")
