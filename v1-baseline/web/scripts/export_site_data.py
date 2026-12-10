"""Write the website's data files from committed research outputs. Read-only on the research side.

Outputs (web/public/data/):
  evidence.json       frozen holdout AGGREGATES for Care Review and Evidence Lab (no per-person record)
  review-sample.json  a small curated sample of DEVELOPMENT Study A activities for the Care Review journal

Inputs:
  data/interface/results.json              aggregates with 95% CIs (holdout and development)
  data/final/holdout/results_studyA.json   aggregate review-band counts (n and errors per band)
  data/interface/studyA_activities.json    development activities, out-of-fold scores (never published whole)

Values that exist only as text in docs/final-results.md are entered in TRANSCRIBED below, each with its section.
web/tests/test_site.py checks that every transcribed value appears in that section of docs/final-results.md.

Curated sample rule (fixed, never looks at a score, band or outcome):
  for each task 1-8, sort that task's development activities by their salted ID and take the first PER_TASK.
  The salted ID is a keyed hash, so this is a fixed pseudo-random draw. It is reproducible only with the
  git-ignored salt; the selected records are committed in review-sample.json.

Removed from every published record: the hashed ID. Durations are rounded to whole seconds.
The sample still contains full task timelines, which can be linked to the public CASAS source records
(docs/redistribution-review.md). The owner approved this curated sample (option B) on 2026-12-03.

Run from the repository root:  .venv/bin/python web/scripts/export_site_data.py
"""
import json
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RESULTS = os.path.join(ROOT, "data", "interface", "results.json")
STUDY_A_AGG = os.path.join(ROOT, "data", "final", "holdout", "results_studyA.json")
STUDY_A_DEV = os.path.join(ROOT, "data", "interface", "studyA_activities.json")
OUT = os.path.join(ROOT, "web", "public", "data")
PER_TASK = 2

# Values that are in docs/final-results.md but not in data/interface/results.json. Section, then value.
TRANSCRIBED = {
    "studyA_methods_at_10": {
        "source": "docs/final-results.md §1.2 (holdout, budget 10 unmatched alerts per 100)",
        "rows": [
            # id, family, description, sensitivity, ci, achieved alerts per 100, missed share
            ["M0", "timer", "Per-task elapsed-time threshold. Reads no sensor event.", 0.248, [0.175, 0.322], 8.0, 0.722],
            ["M1", "time model", "Task and elapsed time only. Reads no sensor event.", 0.293, [0.230, 0.352], 7.3, 0.639],
            ["M2", "sensor ML", "Gradient-boosted trees with sensor-event features.", 0.218, [0.130, 0.314], 10.7, 0.662],
            ["M3", "sensor ML", "Sensor-event features with novelty features.", 0.195, [0.134, 0.257], 8.9, 0.639],
            ["M4", "sensor ML", "Sensor-event features, variant M4.", 0.180, [0.120, 0.248], 8.0, 0.639],
            ["M5", "sensor ML", "Sensor-event features with expected-event features.", 0.256, [0.184, 0.331], 12.5, 0.632],
            ["M5-no-time", "sensor ML", "M5 without its time features.", 0.203, [0.140, 0.272], 9.8, 0.624],
            ["OC", "sensor ML", "One-class model of error-free activity.", 0.165, [0.097, 0.237], 8.3, 0.789],
        ],
    },
    "studyA_counts": {
        "source": "docs/final-results.md §1.1",
        "positives": 133, "error_free": 327, "persons": 74, "median_detection_delay_s": 396,
    },
    "studyB_methods_at_10": {
        "source": "docs/final-results.md §2.1 (holdout, budget 10 unmatched alerts per 100)",
        "rows": [
            ["P0", "timer", "A fixed alert time per task. Reads no sensor event.", 0.167, [0.075, 0.273], 9.0],
            ["P1", "time model", "Task and elapsed time only. Reads no sensor event.", 0.167, [0.075, 0.273], 9.0],
            ["P2", "sensor ML", "Adds sensor-event features.", 0.241, [0.136, 0.359], 12.3],
            ["P3", "sensor ML", "Adds sensor-event and expected-event features.", 0.185, [0.088, 0.300], 11.3],
        ],
    },
    "studyB_counts": {
        "source": "docs/final-results.md §2 and §2.1",
        "prompted": 54, "unprompted": 212, "persons": 49, "hits": 9, "task9_hits": 9, "task9_prompted": 20,
    },
    "llm_inputs": {
        "source": "scripts/run_llm_baseline.py (frozen prompts, prompt hash in data/final/frozen_config.json)",
        "model": "claude-opus-5-5",
    },
    "llm_spend_usd": {"source": "docs/final-results.md §5 (total project LLM spend)", "total": 7.55},
}


def holdout_by_name(res):
    return {r["name"]: r for r in res["holdout_results"]["results"]}


def evidence(res, agg):
    h = holdout_by_name(res)
    pick = lambda name: {"value": h[name]["value"], "ci95": h[name]["ci95"], "source": h[name].get("source", "")}
    bands = agg["studyA"]["review_bands"]
    band_out = {}
    for key, label in (("review_first", "Top 10%"), ("review_next", "Next 20%"), ("routine", "Bottom 70%")):
        b = bands[key]
        r = pick(f"Study A review band '{key}': error rate (task + duration)")
        band_out[key] = {"label": label, "n": b["n"], "n_error": b["n_error"],
                         "rate": r["value"], "ci95": r["ci95"], "source": "docs/final-results.md §1.7"}
    llm = res["holdout_results"]["llm_comparison"]
    return {
        "label": "Frozen held-out study results (one-time evaluation at tag evaluation-v1). Aggregates only.",
        "generated_from": ["data/interface/results.json", "data/final/holdout/results_studyA.json",
                           "docs/final-results.md (transcribed values, checked by web/tests/test_site.py)"],
        "studyA": {
            "headline_M0": pick("Study A headline (M0): sensitivity at 10 unmatched alerts per 100"),
            "headline_M0_alerts": pick("Study A M0 achieved unmatched alerts per 100"),
            "M1": pick("Study A M1: sensitivity at 10 per 100 (reported only)"),
            "S1_M3_minus_M1_F60": pick("Study A S1: F(60) M3 minus M1 (not supported)"),
            "S2_M2_minus_task_prior": pick("Study A S2: M2 final AUROC minus task_prior (not supported)"),
            "S2_M2_minus_task_duration": pick("Study A S2: M2 final AUROC minus task_plus_duration (not supported)"),
            "review_auroc_task_duration": pick("Study A review: task + full duration AUROC"),
            "methods_at_10": TRANSCRIBED["studyA_methods_at_10"],
            "counts": TRANSCRIBED["studyA_counts"],
            "review_bands": band_out,
            "review_population": {"activities": sum(b["n"] for b in band_out.values()),
                                  "with_error": sum(b["n_error"] for b in band_out.values())},
        },
        "studyB": {
            "headline_P1": pick("Study B headline (P1): anticipation sensitivity at 10 per 100"),
            "P2_minus_P1_full": pick("Study B P2 minus P1, sensitivity at 10, full (no advantage claimed)"),
            "P3_minus_P1_full": pick("Study B P3 minus P1, sensitivity at 10, full (no advantage claimed)"),
            "methods_at_10": TRANSCRIBED["studyB_methods_at_10"],
            "counts": TRANSCRIBED["studyB_counts"],
        },
        "llm": {
            "source": llm["source"],
            "model": TRANSCRIBED["llm_inputs"]["model"],
            "inputs_source": TRANSCRIBED["llm_inputs"]["source"],
            "primary_302": llm["primary_prespecified_302"],
            "extension_460": llm["extension_460_amendment5"],
            "spend_usd": TRANSCRIBED["llm_spend_usd"],
        },
        "limitations": res["limitations"],
    }


def review_sample(dev):
    by_task = {}
    for a in dev["activities"]:
        by_task.setdefault(a["task"], []).append(a)
    chosen = []
    for task in sorted(by_task):
        chosen += sorted(by_task[task], key=lambda a: a["id"])[:PER_TASK]
    chosen.sort(key=lambda a: (-a["review_score"], a["task"], a["id"]))   # the existing ranking, highest first
    out = []
    for k, a in enumerate(chosen, 1):
        tl = [[round(t, 1), s, m] for t, s, m, _loc in a["timeline"]]
        out.append({
            "key": f"r{k:02d}",
            "sample_rank": k,
            "task": a["task"], "task_title": a["task_title"],
            "duration_s": round(a["duration_s"]),
            "typical_duration_range_s": [round(x) for x in a["typical_duration_range_s"]],
            "review_score": a["review_score"],
            "priority_band": a["priority_band"],
            "band_development_error_rate": round(a["band_development_error_rate"], 3),
            "n_events": len(tl),
            "timeline": tl,
        })
    return {
        "label": "Curated development sample for the Care Review journal. Not holdout data.",
        "rule": f"For each task 1-8, the first {PER_TASK} development activities in salted-ID order (a fixed draw "
                "that never looks at a score, band or outcome). Ordered by the existing task-and-duration ranking.",
        "ranking": "Out-of-fold task + full duration score (gradient-boosted trees, Phase 2c). Sensor events are not an input.",
        "band_meaning": "Priority band from the score's rank within all 1,093 development activities: top 10% / next 20% / rest.",
        "band_rates_development": {k: round(v["development_error_rate"], 3) for k, v in dev["band_rates"].items()},
        "privacy": "Hashed IDs removed and durations rounded. Timelines remain linkable to the public CASAS records; "
                   "the owner approved publishing this curated sample (docs/redistribution-review.md, option B).",
        "fields_excluded": ["id", "location", "error annotation (not in the export)", "diagnosis (never exported)"],
        "activities": out,
    }


def main():
    res = json.load(open(RESULTS))
    agg = json.load(open(STUDY_A_AGG))
    dev = json.load(open(STUDY_A_DEV))
    os.makedirs(OUT, exist_ok=True)
    for name, obj in (("evidence.json", evidence(res, agg)), ("review-sample.json", review_sample(dev))):
        with open(os.path.join(OUT, name), "w") as f:
            json.dump(obj, f, indent=1, ensure_ascii=False)
            f.write("\n")
        print("wrote", os.path.relpath(os.path.join(OUT, name), ROOT))


if __name__ == "__main__":
    main()
