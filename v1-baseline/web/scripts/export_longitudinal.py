"""Write the website's longitudinal files from the APPROVED public/ members of the v3 public handoff.

Source: external/casas_longitudinal/longitudinal-website-public-v3.zip (owner decision 2026-12-03).
Only these members are read, in memory: public/aggregate.json, public/demo.json, public/ATTRIBUTION.txt.
The ZIP itself, its notes, older handoff packages and any review_only/ folder are never copied, served or committed.

Outputs (web/public/data/):
  longitudinal-results.json      aggregates, restructured for the site (below)
  longitudinal-demo-v3.json      public/demo.json, byte for byte: all 22 activities of one day, as rounded by Research
  longitudinal-attribution.txt   public/ATTRIBUTION.txt, byte for byte

Published: household count, arm means, paired differences with 95% CIs, counts, as rounded in the approved
aggregate. Nothing per household, no household identifier, no date, no event.
The interval score is the prespecified primary outcome. The 12.7% relative difference is a descriptive
derived statistic with no CI. The two abstention rates (pooled over activities, and the per-household mean)
are different quantities and are both labelled.

If the ZIP is absent (a clean clone), the script stops and web/tests/test_site.py skips its reproducibility test.

Run from the repository root:  .venv/bin/python web/scripts/export_longitudinal.py
"""
import hashlib
import json
import os
import re
import sys
import zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
HANDOFF = os.path.join(ROOT, "external", "casas_longitudinal", "longitudinal-website-public-v3.zip")
MEMBER = "public/aggregate.json"
VERBATIM = {"public/demo.json": "longitudinal-demo-v3.json", "public/ATTRIBUTION.txt": "longitudinal-attribution.txt"}
FORMAL_RESULTS = os.path.join(ROOT, "external", "casas_longitudinal", "formal", "results.json")
OUT = os.path.join(ROOT, "web", "public", "data")
NAME = "longitudinal-results.json"

TAG = "longitudinal-protocol-v1"
COMMIT = "3eeca27c00b7a0283bbead975a4e672fcd0a4ab4"


def read_aggregate():
    with zipfile.ZipFile(HANDOFF) as z:
        raw = z.read(MEMBER)  # public/ only; no other member is read
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def est(m):
    return {"m0": m["m0"], "m1": m["m1"], "diff": m["paired_difference"], "ci95": list(m["paired_ci95"]),
            "n_households": m["paired_households"]}


def unfavourable(text, total):
    """The aggregate states this count only in its approved sentence ("278 个户×类别组合中有 61 个 M1 评分更高")."""
    hit = re.search(rf"{total} 个户×类别组合中有 (\d+) 个 M1 评分更高", text)
    if not hit:
        raise SystemExit("could not read the unfavourable household-category count")
    return int(hit.group(1))


def build():
    agg, member_sha = read_aggregate()
    if agg.get("status") != "closed_study_aggregate_only":
        raise SystemExit("unexpected aggregate status")
    m = {x["id"]: x for x in agg["metrics"]}
    den, pi, q = agg["denominators"], agg["primary_interpretation"], agg["quality_and_negative_findings"]
    pooled = agg["pooled_activity_abstention"]["m1"]
    return {
        "_comment": "Approved aggregates only. Written by web/scripts/export_longitudinal.py from public/aggregate.json "
                    "of the longitudinal website handoff. M0 = population reference (fixed offline donor households), "
                    "M1 = personal reference (needs 20 prior same-category activities). Differences are M1 minus M0, "
                    "household-level, 95% CI from 10,000 household resamples.",
        "provenance": {
            "tag": TAG, "commit": COMMIT,
            "source": "longitudinal-website-public-v3.zip, member public/aggregate.json",
            "source_sha256": member_sha,
        },
        "households": den["analyzed_households"],
        "common_activities": den["common_scored_episodes"],
        "valid_activities": den["valid_episodes"],
        "target_coverage_pct": 80,
        "min_personal_history": 20,
        "primary": {
            "outcome": "interval score on log seconds, lower is better; prespecified primary",
            "interval_score": est(m["IS"]),
            "households_point_estimate_favouring_personal": pi["favorable_household_point_estimates"],
            "individual_significance_established": pi["individual_significance_established"],
        },
        "derived": {
            "relative_is_difference_pct": pi["relative_score_difference_percent"],
            "ci95": None,
            "note": "Mean interval score relative to M0. Descriptive only; not the primary estimand; no CI.",
        },
        "secondary": {
            "abs_calibration_gap_pp": est(m["abs_coverage_gap"]),
            "coverage_pct": est(m["coverage"]),
            "flags_per_week": est(m["flags_per_week"]),
            "weekly_cv": est(m["weekly_cv"]),
        },
        "availability": {
            "personal_abstentions_pooled": pooled["abstentions"],
            "personal_abstention_pooled_pct": pooled["percent"],
            "personal_abstention_household_mean_pct": m["abstain_rate"]["m1"],
            "population_abstentions": agg["pooled_activity_abstention"]["m0"]["abstentions"],
        },
        "household_category": {
            "comparisons": den["retained_home_classes"],
            "unfavourable_to_personal": unfavourable(q["exceptions"], den["retained_home_classes"]),
        },
    }


def main():
    if not os.path.exists(HANDOFF):
        sys.exit("longitudinal handoff ZIP not present; nothing written")
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, NAME), "w") as f:
        json.dump(build(), f, indent=1, ensure_ascii=False)
        f.write("\n")
    print("wrote", os.path.relpath(os.path.join(OUT, NAME), ROOT))
    for member, raw in verbatim().items():
        path = os.path.join(OUT, VERBATIM[member])
        with open(path, "wb") as f:
            f.write(raw)
        print("wrote", os.path.relpath(path, ROOT), "(verbatim", member + ")")


# Owner decision 2026-12-05: the two Chinese display strings in public/demo.json are served in English.
# Nothing else in the member changes.
TRANSLATE = {"public/demo.json": [
    ("这是时长落在参考范围之外，不代表出错或需要帮助。",
     "This duration falls outside the reference range; it does not mean an error or a need for help."),
    ("数值已取整：实际时长和区间端点均以分钟显示，保留一位小数；开始时刻取最近的 15 分钟。标记沿用冻结判断，区间包含两端。",
     "Values are rounded: actual durations and range endpoints are shown in minutes to one decimal place; "
     "start times are rounded to the nearest 15 minutes. Marks follow the frozen judgements, and ranges include both endpoints."),
]}


def verbatim():
    """The approved public/ members, served unchanged except for the owner-approved translations above."""
    out = {}
    with zipfile.ZipFile(HANDOFF) as z:
        for m in VERBATIM:
            raw = z.read(m)
            for zh, en in TRANSLATE.get(m, []):
                a, b = zh.encode("utf-8"), en.encode("utf-8")
                if raw.count(a) != 1:
                    raise SystemExit(f"{m}: expected one occurrence of a string to translate")
                raw = raw.replace(a, b)
            out[m] = raw
    return out


if __name__ == "__main__":
    main()
