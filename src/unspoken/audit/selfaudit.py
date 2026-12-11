"""Monitoring self-audit (Phase 7E, C10). Graph-derived and read-only.

Answers, for one household at a cutoff (intelligence spec v0.2 §13):
- which sensors are usable, and why not;
- which properties are observable, and where;
- when placement and coverage were last verified, and with what finding;
- where the gaps are, classified;
- which claims cannot be supported: from the registry's enforced boundaries, and from the
  hypotheses' unaddressable gaps.

Every gap is technical (about sensing) or epistemic (about what the evidence can establish).
None is a statement about the resident: a gap is never resident risk, and no coverage
percentage is invented.
"""
from __future__ import annotations

RULE = "selfaudit/0.1-synthetic"
GAP_CLASSES = {
    # technical: about the sensing itself
    "no_active_placement": "technical",
    "device_reported_fault": "technical",
    "coverage_window_gap": "technical",
    "placement_unverified": "technical",
    "coverage_unverified": "technical",
    "coverage_impaired_verified": "technical",
    # epistemic: about what the evidence can establish
    "structurally_unobservable": "epistemic",
    "not_establishable_by_modality": "epistemic",
    "missing_information": "epistemic",
    "unverified_context": "epistemic",
    "conflicting_evidence": "epistemic",
    "missing_sensing_verification": "epistemic",
    "outside_model": "epistemic",
}
WINDOW_GAP = ("partial", "unavailable", "unknown")


def classify_channel(ch: dict, *, placement: dict | None, placement_verified: bool, coverage_finding: str | None,
                     device_faults: list[str], window_gaps: list[dict]) -> tuple[bool, list[dict]]:
    """(usable, gaps) for one channel. Pure."""
    gaps = []
    if placement is None:
        gaps.append({"class": "no_active_placement"})
    if device_faults:
        gaps.append({"class": "device_reported_fault", "evidence": sorted(device_faults)})
    if placement is not None and not placement_verified:
        gaps.append({"class": "placement_unverified", "evidence": [placement["id"]]})
    if coverage_finding == "coverage_impaired":
        gaps.append({"class": "coverage_impaired_verified"})
    elif coverage_finding != "coverage_confirmed":
        gaps.append({"class": "coverage_unverified"})
    if window_gaps:
        gaps.append({"class": "coverage_window_gap", "evidence": sorted(w["id"] for w in window_gaps),
                     "statuses": sorted({w["status"] for w in window_gaps})})
    for g in gaps:
        g.update(kind=GAP_CLASSES[g["class"]], channel_id=ch["id"])
    usable = placement is not None and not device_faults and coverage_finding != "coverage_impaired"
    return usable, gaps


def hypothesis_gaps(hyps: list[dict]) -> list[dict]:
    """Unresolved evidence gaps from the latest hypothesis versions. Pure."""
    out = []
    for h in hyps:
        for g in h.get("gaps") or []:
            cls = g.get("kind")
            if cls not in GAP_CLASSES:
                cls = "missing_information"
            out.append({"class": cls, "kind": GAP_CLASSES[cls], "family": g.get("family"), "part": g.get("part"),
                        "addressable": g.get("addressable"), "hypothesis_id": h["id"], "reason": g.get("reason")})
    return sorted(out, key=lambda g: (g["family"] or "", g["part"] or "", g["class"]))


def self_audit(store, grant, scope: str, *, cutoff, registry=None) -> dict:
    """The audit report for one household as known at `cutoff` (journal recording time)."""
    import json

    from ..care import authority as A
    known = lambda rows: [r for r in rows if r.get("recorded_at_utc") is None or r["recorded_at_utc"] <= cutoff]
    channels = known(store.select(grant, "Channel", [("scope_id", "=", scope)], scope_ids=[scope]))
    ch_ids = [c["id"] for c in channels]
    sel = lambda label: known(store.select(grant, label, [("channel_id", "in", ch_ids)], scope_ids=[scope])) \
        if ch_ids else []
    pls, cws, dss = sel("Placement"), sel("CoverageWindow"), sel("DeviceStatus")
    pvs = known(store.select(grant, "PlacementVerification", [("scope_id", "=", scope)], scope_ids=[scope]))
    cvs = known(store.select(grant, "CoverageVerification", [("scope_id", "=", scope)], scope_ids=[scope]))
    grants = known(store.select(grant, "ConsentGrant", [("scope_id", "=", scope)], scope_ids=[scope]))
    latest = lambda rows: {r["logical_id"]: r for r in sorted(rows, key=lambda r: r["version"])}.values()
    report_channels, gaps, observable = [], [], {}
    for ch in sorted(channels, key=lambda c: c["id"]):
        mine = [p for p in latest([p for p in pls if p["channel_id"] == ch["id"]])
                if p["valid_from_utc"] <= cutoff and (p.get("valid_to_utc") is None or p["valid_to_utc"] > cutoff)]
        placement = max(mine, key=lambda p: p["valid_from_utc"]) if mine else None
        pv = [v for v in latest(pvs) if placement is not None and v.get("placement_id", "").split("@")[0]
              == placement["logical_id"] and v["state"] == "active"]
        pv_ok = [v for v in pv if A._verifier_ok(v, grants, "verify_placement")[0]]
        placement_verified = bool(placement and (placement["verification_state"] == "independently_verified" or pv_ok))
        cv = sorted([v for v in latest(cvs) if v["channel_id"] == ch["id"] and v["state"] == "active"
                     and A._verifier_ok(v, grants, "verify_coverage")[0]], key=lambda v: v["valid_to_utc"])
        finding = cv[-1]["finding"] if cv else None
        faults = [d["id"] for d in latest([d for d in dss if d["channel_id"] == ch["id"]])
                  if d["state"] not in ("ok", "normal", "operational", "unknown")]
        wgaps = [w for w in latest([w for w in cws if w["channel_id"] == ch["id"]]) if w["status"] in WINDOW_GAP]
        usable, g = classify_channel(ch, placement=placement, placement_verified=placement_verified,
                                     coverage_finding=finding, device_faults=faults, window_gaps=wgaps)
        gaps += g
        space = placement["spatial_scope"] if placement else None
        if usable:
            observable.setdefault(ch["detectable_property"], set()).add(space)
        report_channels.append({
            "channel_id": ch["id"], "modality": ch["modality"], "property": ch["detectable_property"],
            "space": space, "usable": usable,
            "placement": {"id": placement["id"] if placement else None, "verified": placement_verified,
                          "verification_ids": sorted(v["id"] for v in pv_ok)},
            "coverage_verification": {"last_finding": finding, "last_id": cv[-1]["id"] if cv else None,
                                      "last_verified_until": cv[-1]["valid_to_utc"].isoformat() if cv else None},
            "gap_classes": sorted({x["class"] for x in g})})
    hyps = known(store.select(grant, "Hypothesis", [("scope_id", "=", scope)], scope_ids=[scope]))
    current = []
    for h in latest(hyps):
        if not h.get("stale"):
            h = dict(h)
            h["gaps"] = json.loads(h["gaps"]) if isinstance(h.get("gaps"), str) else (h.get("gaps") or [])
            current.append(h)
    hgaps = hypothesis_gaps(current)
    unsupported = sorted({(g["family"], g["reason"]) for g in hgaps if g["addressable"] is False})
    boundaries = []
    if registry is not None:
        from ..science import reasoning as SR
        from ..science import registry as RG
        mods = SR.registry_modalities({c["modality"] for c in channels})
        for m in sorted(mods):
            for b in RG.get_boundaries(registry, modality=m):
                if b["enforced"]:
                    boundaries.append({"modality": m, "property": b.get("property"), "boundary_id": b["id"],
                                       "prohibited_promotions": b.get("prohibited_promotions") or [],
                                       "measurement_boundary": b.get("measurement_boundary")})
                    gaps.append({"class": "structurally_unobservable", "kind": "epistemic", "boundary_id": b["id"],
                                 "promotions": b.get("prohibited_promotions") or []})
    # Questions a sensor could answer: (property, space) that a channel was meant to sense but
    # cannot be relied on for. Input to capability planning (7F); verification gaps that a
    # technician can close are listed too, since new hardware is not the only answer.
    sensing = [{"id": f"{c['channel_id']}:{g}", "needs_property": c["property"], "needs_space": c["space"],
                "addressable": True, "from_gap": g}
               for c in report_channels for g in c["gap_classes"] if GAP_CLASSES[g] == "technical"]
    return {"rule": RULE, "scope_id": scope, "cutoff": cutoff.isoformat(),
            "sensing_questions": sorted(sensing, key=lambda q: q["id"]),
            "channels": report_channels,
            "usable_channels": sorted(c["channel_id"] for c in report_channels if c["usable"]),
            "observable": {p: sorted(s for s in sp if s) for p, sp in sorted(observable.items())},
            "gaps": gaps + hgaps,
            "gap_counts": {k: sum(1 for g in gaps + hgaps if g["class"] == k) for k in GAP_CLASSES},
            "unsupported_claims": {"by_hypothesis_gap": [{"family": f, "reason": r} for f, r in unsupported],
                                   "by_scientific_boundary": boundaries},
            "statement": "technical and epistemic gaps only; no statement about the resident's safety or health"}
