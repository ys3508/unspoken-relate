"""Build the Phase 8 service release bundle (synthetic only). Not a test module.

    python tests/v2/make_phase8_bundle.py <out-dir>

The household is the Phase 7 judge household (`make_phase7_judge`: Phase 6 world, Phase 6 grants,
the science adopter), plus two synthetic operation grants the product needs to exercise its
commands: `analyst-1` (run_investigation, from the R28 tests) and `ops-1` (requeue_change). The
registry is the judge's reviewed synthetic release. Store files stay out of git (V2-04): the
bundle is built into the given directory (container build or local run).

A second scenario, `investigations` (D-04), is the R28 long-history household
(`_inv.records(prior="normal", door="steady", comms_state="ok")`, as in
test_investigation_lifecycle): a 21-day reference and 14 monitoring days, the same series one year
earlier, a second kitchen channel and communication-status records, so all four research-derived
investigations have their data prerequisites met. Same actors and grants as the default (plus the
R28 second analyst), same science release. A session chooses it when created; the default is
unchanged, so the judge household, its fixture hash, the parity matrix and the demonstrations are
unaffected.

A third scenario, `retraction` (D-10), is the judge household with its own science release: the
judge's reviewed registry plus one governed correction before release. An authorised corrector
(`record_correction` authority) retracts the current S9 motion-PIR product constraint
(`governance.record_correction(retract=True)`, as in test_science_engine.RetractionSemantics).
The retraction is a new version; the earlier one stays in the registry's history. Retraction
semantics are the engine's (Gate 3), unchanged.
"""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "src")]
import _hyp as H  # noqa: E402
import _inv as I  # noqa: E402
import _mem as M  # noqa: E402
import _support as S  # noqa: E402
from make_phase7_judge import REL, reviewed_registry  # noqa: E402
from unspoken.science import governance as G  # noqa: E402
from unspoken.science import registry as RG  # noqa: E402
from test_science_engine import ADOPTER  # noqa: E402

OPS = M.grant("ops-1", ("requeue_change",), role="operator", key="grant-ops-1-home-a")
EXTRA = list(H.PHASE6_GRANTS) + [ADOPTER, I.ANALYST, OPS]
A, B = M.A, M.B
ACTORS = [
    {"actor_id": "carer-1", "role": "caregiver", "scopes": [A], "purpose": "care", "label": "Caregiver (home A)"},
    {"actor_id": "carer-3", "role": "caregiver", "scopes": [A], "purpose": "care",
     "label": "Caregiver who may request evidence (home A)"},
    {"actor_id": "carer-b", "role": "caregiver", "scopes": [B], "purpose": "care", "label": "Caregiver (home B)"},
    {"actor_id": "clin-1", "role": "investigator", "scopes": [A], "purpose": "research_replay",
     "label": "Investigator (synthetic clinician; home A)"},
    {"actor_id": "sci-1", "role": "investigator", "scopes": [A], "purpose": "research_replay",
     "label": "Science adopter (home A)"},
    {"actor_id": "analyst-1", "role": "investigator", "scopes": [A], "purpose": "research_replay",
     "label": "Analyst who may run investigations (home A)"},
    {"actor_id": "inst-2", "role": "installer", "scopes": [A], "purpose": "", "label": "Installer (home A)"},
    {"actor_id": "ops-1", "role": "operator", "scopes": [A], "purpose": "", "label": "Operator (requeue; home A)"},
    {"actor_id": "researcher-1", "role": "researcher", "scopes": [A], "purpose": "research_replay",
     "label": "Researcher (home A)"},
    {"actor_id": "scorer-1", "role": "offline_scorer", "scopes": [A], "purpose": "offline_scoring",
     "label": "Offline scorer (labels only; home A)"},
    {"actor_id": "resident-a", "role": "resident", "scopes": [A], "purpose": "self",
     "label": "Resident (privacy requests; home A)"},
]


def sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


INVESTIGATIONS = {"key": "investigations", "records": "scenarios/investigations.records.jsonl",
                  "label": "Long-history household (investigations)",
                  "description": "Synthetic: 21 reference days, 14 monitoring days, the same season one year "
                                 "earlier, a second kitchen sensor and device communication records, so the four "
                                 "research-derived investigations can run. Invented data; no clinical meaning."}


RETRACTION = {"key": "retraction", "records": "scenarios/retraction.records.jsonl", "registry": "scenarios/retraction",
              "label": "Judge household, science release with a governed retraction",
              "description": "Synthetic: the judge household with a science release in which an authorised corrector "
                             "retracted the S9 motion-sensor product constraint. Adopt the release to see the engine "
                             "treat the retracted constraint as history, not as a current restriction."}
RETRACTION_RELEASE = "synthetic-sci-s9-retraction"


def retract_s9_motion_constraint(st) -> None:
    """One governed correction: grant the authority, then retract the current S9 motion-PIR
    product constraint (the engine records a new version and keeps the earlier one)."""
    G.grant_authority(st, release=REL, actor_id="corrector-1", operations=["record_correction"],
                      effective_from="2026-01-01")
    b = next(x for x in RG.get_boundaries(st, scenario="S9")
             if x["boundary_kind"] == "product_constraint" and x.get("modality") == "motion_pir")
    G.record_correction(st, subject_id=b["id"], actor_id="corrector-1",
                        reason="synthetic governed retraction (Phase 8 D-10 scenario)", at="2026-06-03",
                        release=REL, retract=True)


def investigation_records() -> list[dict]:
    return S.registry_first(I.records(prior="normal", door="steady", comms_state="ok", extra=[ADOPTER, OPS]))


def build(out: pathlib.Path) -> dict:
    if out.exists():
        raise SystemExit(f"refusing to write into an existing path: {out}")
    (out / "registry").mkdir(parents=True)
    recs = S.registry_first(H.records(EXTRA))
    with (out / "household.records.jsonl").open("w", encoding="utf-8") as f:
        for r in recs:
            f.write(json.dumps(r, sort_keys=True) + "\n")
    (out / "scenarios").mkdir()
    inv = investigation_records()
    with (out / INVESTIGATIONS["records"]).open("w", encoding="utf-8") as f:
        for r in inv:
            f.write(json.dumps(r, sort_keys=True) + "\n")
    (out / "scenarios" / "retraction").mkdir()
    with (out / RETRACTION["records"]).open("w", encoding="utf-8") as f:
        for r in recs:                      # the judge household itself; only the science release differs
            f.write(json.dumps(r, sort_keys=True) + "\n")
    rman = reviewed_registry(out / "scenarios" / "retraction" / "registry.rl", amend=retract_s9_motion_constraint,
                             release_id=RETRACTION_RELEASE)
    man = reviewed_registry(out / "registry" / "registry.rl")
    head = os.environ.get("UNSPOKEN_ENGINE_COMMIT", "")
    if not head:
        try:
            head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        except OSError:                              # no git (container build): commit passed in or unknown
            head = ""
    fixture_id = "phase8-judge-household-" + sha(out / "household.records.jsonl")[:12]
    meta = {"bundle_id": f"phase8-synthetic-{fixture_id[-12:]}-{man['registry_hash'][:12]}", "synthetic": True,
            "fixture_id": fixture_id, "records": len(recs), "actors": ACTORS,
            "default_scenario": "judge", "default_label": "Judge household",
            "default_description": "Synthetic: the Phase 7 judge household (10 baseline days; a kitchen change, "
                                   "a help-button care world and the reviewed synthetic science release).",
            "scenarios": [{**INVESTIGATIONS, "fixture_id": "phase8-investigations-household-"
                           + sha(out / INVESTIGATIONS["records"])[:12], "records_count": len(inv)},
                          {**RETRACTION, "fixture_id": "phase8-retraction-household-"
                           + sha(out / RETRACTION["records"])[:12], "records_count": len(recs),
                           "science": {"release": rman.get("registry_release"), "registry_hash": rman.get("registry_hash")}}],
            "clock": {"journal_start": S.T0.isoformat(), "gateway_time": S.T0.isoformat(),
                      "note": "synthetic lab clock: one second per journal entry, as in the test harness"},
            "generator": "tests/v2/make_phase8_bundle.py", "code_commit": head or "unknown",
            "science": {"release": man.get("registry_release"), "registry_hash": man.get("registry_hash")}}
    (out / "bundle.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    files = sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file())
    (out / "SHA256SUMS").write_text("".join(f"{sha(out / n)}  {n}\n" for n in files), encoding="utf-8")
    return meta


if __name__ == "__main__":
    m = build(pathlib.Path(sys.argv[1]).resolve())
    print(json.dumps({"bundle_id": m["bundle_id"], "records": m["records"], "science": m["science"]}, indent=2))
