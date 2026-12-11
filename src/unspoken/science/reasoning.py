"""Scientific evidence reasoning for household propositions (Phase 7B). Pure apart from registry reads.

Science informs, never decides:
- Which scenarios a household change may concern, each with an applicability class.
  `applicable` needs a reviewed measurement claim and an exact modality and property match.
  A match by modality alone, with population and configuration not established, is
  `partially_applicable`. No overlap is `not_applicable`; no modality known is `undetermined`.
- Which promotions are blocked. The product constraints for the household's modality and property
  name conclusions that may not be drawn from it (`inference_check`).
- Requirements and rationale. Reviewed measurement claims and boundaries add a scientific
  rationale to a hypothesis family's requirements. Reviewed explanation templates are attached
  to the family they inform.
- Personal epistemic states never change because of science: presence and relationship status,
  supporting and contradicting evidence (`personal_states_unchanged`). Scientific references
  are context with a non-contributing role. They are never an evidence root for a resident
  proposition, and repeated citations never corroborate anything.
"""
from __future__ import annotations

from . import registry as RG
from .store import RegistryStore

RULE = "science-reasoning/0.1-synthetic"
# Household channel modality -> registry modality keys it may correspond to.
MODALITY = {"motion": ("motion_pir",), "contact": ("door_contact",), "door": ("door_contact",),
            "bed": ("bed_sensor",), "pressure": ("bed_sensor",), "power": ("appliance_power",),
            "appliance": ("appliance_power",), "dispenser": ("medication_dispenser",), "radar": ("radar",),
            "synthetic_help_signal": ()}
# Household space -> scenarios whose observation-level reading concerns that space.
SPACE_SCENARIOS = {"kitchen": ("S4",), "bathroom": ("S2",), "bedroom": ("S3", "S5"), "hall": ("S3",),
                   "door": ("S3",)}
SUSTAINED_CHANGE = ("S9",)                     # a change against a personal baseline over days
SENSING_GAP = ("S10",)
# Explanation category -> hypothesis family it informs (never decides).
CATEGORY_FAMILY = {"CLINICAL": "H1", "BEHAVIORAL": "H2", "SOCIAL": "H3", "ENVIRONMENTAL": "H4",
                   "SENSOR_SYSTEM": "H5", "OTHER_OR_UNKNOWN": "H6"}
APPLICABILITY = ("applicable", "partially_applicable", "not_applicable", "undetermined")
ROLES = ("scientific_context", "candidate_template", "inference_boundary", "measurement_rationale")


def registry_modalities(channel_modalities) -> set[str]:
    out = set()
    for m in channel_modalities or ():
        out |= set(MODALITY.get(m, ()))
    return out


def scenario_applicability(reg: RegistryStore, scenario: str, *, modalities: set[str], prop: str | None) -> tuple[str, str]:
    """(class, reason) for one scenario and the household's registry modalities and property."""
    if not reg.nodes("ScenarioDefinition", {"scenario_key": scenario}):
        return "undetermined", "scenario_not_in_registry"
    pcs = [b for b in RG.get_boundaries(reg, scenario=scenario) if b["boundary_kind"] == "product_constraint"]
    if not modalities:
        return "undetermined", "household_modality_unknown"
    hit = [b for b in pcs if b.get("modality") in modalities]
    if not hit:
        return "not_applicable", "no_modality_in_common"
    exact = [b for b in hit if b.get("property") == prop]
    reviewed = [c for c in RG.claims(reg, scenario, "MEASUREMENT")
                if c["review_status"] == "REVIEWED_APPROVED_FOR_SCOPE"
                and RG.BOUNDARY in (c.get("eligible_uses") or [])]
    if exact and reviewed:
        return "applicable", "reviewed_measurement_claim_and_exact_modality_property"
    if exact:
        return "partially_applicable", "modality_and_property_match_population_and_configuration_not_established"
    return "partially_applicable", "modality_matches_property_differs"


def scenarios_for(change: dict) -> list[str]:
    """Scenarios a household change may concern: by space, a sustained change, a sensing gap."""
    out = set(SUSTAINED_CHANGE) if change.get("status") == "observed_pattern_change" else set()
    for sp in change.get("spaces") or ():
        out |= set(SPACE_SCENARIOS.get(sp, ()))
    if change.get("sensing_gap"):
        out |= set(SENSING_GAP)
    return sorted(out, key=lambda s: int(s[1:]))


def inference_check(reg: RegistryStore, *, modalities: set[str], prop: str | None, promotion: str) -> dict:
    """May `promotion` (e.g. 'resident_inactivity') be concluded from this modality and property?
    Blocked if any enforced product constraint names it. Unknown modality: blocked (conservative)."""
    if not modalities:
        return {"promotion": promotion, "allowed": False, "reason": "modality_unknown", "boundaries": []}
    hits = []
    for m in sorted(modalities):
        for b in RG.get_boundaries(reg, modality=m, prop=prop):
            if b["enforced"] and promotion in (b.get("prohibited_promotions") or []):
                hits.append(b["id"])
    return {"promotion": promotion, "allowed": not hits,
            "reason": "prohibited_by_product_constraint" if hits else "not_named_by_any_constraint",
            "boundaries": sorted(set(hits))}


SYNTHETIC_NOTE = ("reviewed only as a synthetic fixture: not a reading of any scientific source and not a "
                  "full-text scientific review")


def review_basis(ref: dict) -> str:
    """How a reviewed object came to be reviewed, in words a reader cannot mistake."""
    if ref.get("synthetic_fixture_review"):
        return "synthetic fixture review, not a reading of any source"
    return f"reviewed at depth {ref.get('review_depth') or 'UNKNOWN'}"


def context_for_change(reg: RegistryStore, change: dict) -> dict:
    """Everything the hypothesis engine may use from science for one change, as pinned refs.
    `change`: status, spaces, property, channel_modalities, sensing_gap."""
    mods = registry_modalities(change.get("channel_modalities"))
    prop = change.get("property")
    scen = []
    fam: dict[str, dict] = {f: {"templates": [], "rationale": [], "refs": []} for f in CATEGORY_FAMILY.values()}
    boundaries, blocked = [], set()
    for s in scenarios_for(change):
        appl, why = scenario_applicability(reg, s, modalities=mods, prop=prop)
        scen.append({"scenario": s, "applicability": appl, "reason": why})
        if appl == "not_applicable":
            continue
        for b in RG.get_boundaries(reg, scenario=s):
            if b["boundary_kind"] == "product_constraint" and b.get("modality") in mods:
                boundaries.append(RG.ref(reg, b, "inference_boundary"))
                blocked |= set(b.get("prohibited_promotions") or [])
                fam["H5"]["rationale"].append({"text": f"measurement boundary ({b['measurement_boundary']}): "
                                                       f"{b['text']}", "ref": b["id"]})
        for e in RG.get_candidate_explanations(reg, s):
            if e["usable"] and e["category"] != "OTHER_OR_UNKNOWN":
                f = CATEGORY_FAMILY[e["category"]]
                r = RG.ref(reg, e, "candidate_template")
                fam[f]["templates"].append({"scenario": s, "text": e["text"], "ref": e["id"],
                                            "applicability": appl, "review_basis": review_basis(r)})
                fam[f]["refs"].append(r)
        for c in RG.claims(reg, s, "MEASUREMENT"):
            if c["review_status"] == "REVIEWED_APPROVED_FOR_SCOPE" and RG.BOUNDARY in (c.get("eligible_uses") or []):
                r = RG.ref(reg, c, "measurement_rationale")
                fam["H5"]["rationale"].append({"text": f"measurement claim ({s}; {review_basis(r)}; grade as "
                                                       f"reported: {c.get('source_grade_raw')})", "ref": c["id"],
                                               "applicability": appl, "review_basis": review_basis(r)})
                fam["H5"]["refs"].append(r)
    for f in fam.values():
        f["rationale"].sort(key=lambda r: r["ref"])
        f["templates"].sort(key=lambda r: r["ref"])
    man = getattr(reg, "manifest", None) or {}
    used = [r for f in fam.values() for r in f["refs"]]
    return {"review_basis": {"depths": sorted({r["review_depth"] for r in used if r["review_depth"]}),
                             "synthetic_fixture_reviews": any(r["synthetic_fixture_review"] for r in used),
                             "note": SYNTHETIC_NOTE if any(r["synthetic_fixture_review"] for r in used) else None},
            "rule": RULE, "registry_release": man.get("registry_release"), "registry_hash": man.get("registry_hash"),
            "modalities": sorted(mods), "property": prop, "scenarios": scen,
            "boundaries": sorted({b["object_id"]: b for b in boundaries}.values(), key=lambda b: b["object_id"]),
            "blocked_promotions": sorted(blocked), "families": fam}


PERSONAL = ("presence_status", "relationship_status", "presence_reason", "relationship_reason", "conflict",
            "contributions", "independence", "input_ids")


def personal_states_unchanged(before: dict, after: dict) -> list[str]:
    """Fields of a hypothesis that science must never move; returns the ones that differ."""
    return [k for k in PERSONAL if before.get(k) != after.get(k)]


# ---------------------------------------------------------------------------- engine use (7B)
TEMPLATE_RULE = "science-templates/0.1-synthetic"
ASSOCIATION_LIMIT = "a cohort-level scientific association is not personal evidence"


def candidate_propositions(templates: list[dict], *, family: str, spaces: list[str], requirements: dict,
                           blocked: list[str]) -> list[dict]:
    """Versioned candidate expansion: one scoped, unresolved proposition per reviewed template.
    Each carries its provenance, applicability, the personal evidence that would test it, its
    limitations and review eligibility. Never personally supported by the template itself."""
    where = ", ".join(spaces) if spaces else "the observed spaces"
    out = []
    for t in templates:
        out.append({"template_ref": t["ref"], "template_rule": TEMPLATE_RULE, "family": family,
                    "scenario": t["scenario"], "applicability": t["applicability"],
                    "proposition": f"{t['text']}: accounts for the observed change in {where} during its interval",
                    "status": "unresolved", "personal_evidence_requirements": requirements,
                    "would_test": requirements.get("relationship"),
                    "limitations": [ASSOCIATION_LIMIT] + [f"not_establishable_by_available_modality:{b}"
                                                          for b in blocked],
                    "review_eligibility": "reviewed_for_candidate_reasoning",
                    "review_basis": t.get("review_basis")})
    return out


def nbe_context(sci: dict, candidates: list[dict]) -> dict:
    """Science for one recommendation. It informs rationale and names what the available modality
    cannot establish; it never changes eligibility, authorisation, privacy or care constraints, so
    the selection is the one the household's evidence and grants produce."""
    h5 = sci["families"]["H5"]["rationale"]
    per = {}
    for c in candidates:
        k = c["kind"]
        if k in ("verify_device_coverage", "verify_device_placement") and h5:
            per[k] = {"measurement_conditions": h5, "boundary_refs": sci["boundaries"],
                      "rationale": "the registry's measurement boundary names the conditions a verification "
                                   "must check before the channel's records can count as coverage"}
        elif k == "additional_ambient_observation" and sci["blocked_promotions"]:
            per[k] = {"could_not_establish": sci["blocked_promotions"], "boundary_refs": sci["boundaries"],
                      "rationale": "more of the same modality cannot establish what the registry's product "
                                   "constraints prohibit concluding from it"}
    return {"role": "scientific_context", "contributes": False, "selection_changed_by_science": False,
            **{k: sci[k] for k in ("adoption_id", "registry_release", "registry_hash", "status")},
            "review_basis": sci.get("review_basis"),
            "candidate_rationale": per,
            "unobservable_questions": [{"promotion": b, "modalities": sci["modalities"], "boundaries": sci["boundaries"]}
                                       for b in sci["blocked_promotions"]],
            "registry_evidence_candidates": sci.get("evidence_candidates", []),
            "cited": sorted(set(sci["boundaries"]) | {r["ref"] for r in h5}
                            | {e["ref"] for e in sci.get("evidence_candidates", [])})}
