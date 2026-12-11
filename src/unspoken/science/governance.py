"""Scientific review authority, review, policy-scope approval and correction (Phase 7C).

Spec §10. Synthetic authority only: a ReviewAuthority record names a synthetic actor and the
operations it holds (`review_scientific_claim`, `approve_policy_scope`, `record_correction`). It
is never an authenticated person, and the importer is not an authority.

- A review writes an EvidenceReview and a new version of its subject: review status and the
  eligible uses it grants (`candidate_reasoning`, `measurement_boundary`,
  `policy_consideration`). `policy_eligible` stays false.
- A subject that an UNRESOLVED reconciliation item concerns cannot be approved for scope. The
  item is resolved first, by its own review.
- Policy-scope approval needs a separate approver (not the reviewer), a subject approved for
  scope with `policy_consideration`, and the `approve_policy_scope` operation. It writes
  `policy_eligible=true` on a new version, together with a PolicyScopeApproval whose
  `activates_policy` is false. No PolicyVersion is created and no care policy changes: an active
  policy must exist separately and be valid for its scope.
- A correction or retraction is a new version (SUPERSEDES) with a Correction record. It clears
  review and eligibility, and leaves every earlier version readable for historical receipts.
"""
from __future__ import annotations

from . import model as M
from .store import RegistryError, RegistryStore

RULE = "science-governance/0.1-synthetic"
SYNTHETIC = "SYNTHETIC_FIXTURE"
CONCLUSIONS = {"approved_for_scope": "REVIEWED_APPROVED_FOR_SCOPE", "limited": "REVIEWED_LIMITED",
               "needs_reconciliation": "NEEDS_RECONCILIATION", "resolved": "REVIEWED_LIMITED"}


class Refused(RegistryError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def grant_authority(store: RegistryStore, *, release: str, actor_id: str, operations: list[str],
                    effective_from: str) -> str:
    """Synthetic bootstrap of a review authority (owner set-up, not an import step)."""
    lid = M.logical_id(release, "authority", actor_id)
    prev = store.latest(lid)
    v = (prev["version"] + 1) if prev else 1
    props = {"id": f"{lid}@{v}", "logical_id": lid, "version": v, "kind": "authority",
             "review_status": "IMPORTED_UNREVIEWED", "actor_id": actor_id, "operations": sorted(operations),
             "state": "active", "effective_from": effective_from}
    store.write([("ReviewAuthority", props)], [("SUPERSEDES", props["id"], prev["id"])] if prev else [])
    return props["id"]


def authority_for(store: RegistryStore, actor_id: str, operation: str, at: str) -> dict | None:
    """The latest authority version for the actor, if active at `at` with the operation."""
    rows = store.nodes("ReviewAuthority", {"actor_id": actor_id})
    if not rows:
        return None
    a = max(rows, key=lambda r: r["version"])
    if a["state"] != "active" or operation not in a["operations"] or a["effective_from"] > at:
        return None
    if a.get("effective_to") and a["effective_to"] <= at:
        return None
    return a


def _current(store: RegistryStore, subject_id: str) -> tuple[str, dict]:
    got = store.get([subject_id])
    if subject_id not in got:
        raise Refused("subject_not_found")
    n = got[subject_id]
    latest = store.latest(n["logical_id"])
    if latest["id"] != subject_id:
        raise Refused("subject_version_not_current")
    return n["label"], n


def _next(label: str, n: dict, **changes) -> tuple[str, dict]:
    keep = {k: v for k, v in n.items() if k not in ("label", "release_seq")}
    v = n["version"] + 1
    return label, {**keep, **changes, "id": f"{n['logical_id']}@{v}", "version": v}


def unresolved_items(store: RegistryStore, subject: dict) -> list[str]:
    """Unresolved reconciliation items concerning any version of the subject or its source cells."""
    versions = [x["id"] for x in store.nodes(where={"logical_id": subject["logical_id"]})]
    cells = [d for _, _, d in store.edges(versions, ["EXTRACTED_FROM"])]
    targets = set(versions) | set(cells)
    out = []
    for t, src, dst in store.edges(None, ["CONCERNS"]):
        if dst in targets:
            item = store.get([src])[src]
            if store.latest(item["logical_id"])["status"] == "UNRESOLVED":
                out.append(item["item_key"])
    return sorted(set(out))


def release_origin(store: RegistryStore) -> str:
    """The origin of a whole release, from all its source artifacts (same values as `source_origin`)."""
    flags = {bool(n.get("synthetic_fixture")) for n in store.nodes("SourceArtifact")}
    return {frozenset({True}): "synthetic_fixture", frozenset({False}): "real_source"}.get(
        frozenset(flags), "mixed" if flags else "unknown")


def adoption_admissible(store: RegistryStore, store_mode: str) -> str | None:
    """R29: a release built from any synthetic fixture source is a test and demonstration
    artifact. A household store outside the synthetic modes (SYNTHETIC_LAB, WHAT_IF) may not apply
    it in place of the real research layer. Returns the refusal code, or None."""
    from ..contracts.enums import SYNTHETIC_MODES
    origin = release_origin(store)
    if store_mode not in SYNTHETIC_MODES and origin != "real_source":
        return f"{origin}_release_outside_synthetic_mode"
    return None


def source_origin(store: RegistryStore, subject_id: str) -> str:
    """Where a registry object came from: `synthetic_fixture`, `real_source`, `mixed` or `unknown`.
    From the source artifacts of the cells it was extracted from; an object with no extraction
    edge (e.g. a reconciliation item from the specification) takes the store's artifacts."""
    cells = [d for _, _, d in store.edges([subject_id], ["EXTRACTED_FROM"])]
    arts = {c.get("artifact_id") for c in store.get(cells).values()} - {None}
    nodes = list(store.get(arts).values()) if arts else store.nodes("SourceArtifact")
    flags = {bool(n.get("synthetic_fixture")) for n in nodes}
    return {frozenset({True}): "synthetic_fixture", frozenset({False}): "real_source"}.get(
        frozenset(flags), "mixed" if flags else "unknown")


def review(store: RegistryStore, *, subject_id: str, reviewer_id: str, conclusion: str, eligible_uses: list[str],
           sections: list[str], review_depth: str, limitations: str, at: str, release: str) -> dict:
    """Write an EvidenceReview and the reviewed version of the subject. Returns both ids."""
    auth = authority_for(store, reviewer_id, "review_scientific_claim", at)
    if auth is None:
        raise Refused("reviewer_not_authorised")
    if conclusion not in CONCLUSIONS:
        raise Refused("unknown_conclusion")
    label, n = _current(store, subject_id)
    if label in ("SourceCell", "SourceArtifact", "EvidenceReview", "PolicyScopeApproval", "Correction",
                 "ReviewAuthority"):
        raise Refused("not_reviewable")
    if not sections:
        raise Refused("review_requires_named_sections")
    origin = source_origin(store, subject_id)
    if review_depth == SYNTHETIC and origin != "synthetic_fixture":
        raise Refused(f"synthetic_fixture_depth_on_{origin}_content")
    if origin == "synthetic_fixture" and review_depth != SYNTHETIC:
        raise Refused("synthetic_fixture_content_takes_only_synthetic_fixture_depth")
    if (conclusion == "resolved") != (label == "ReconciliationItem") and conclusion in ("resolved",):
        raise Refused("only_reconciliation_items_are_resolved")
    status = CONCLUSIONS[conclusion]
    if status == "REVIEWED_APPROVED_FOR_SCOPE":
        if label == "ReconciliationItem":
            raise Refused("reconciliation_items_are_resolved_not_approved")
        blocking = unresolved_items(store, n)
        if blocking:
            raise Refused("unresolved_reconciliation:" + ",".join(blocking))
        if label == "PolicyProposal":
            raise Refused("policy_proposals_are_never_approved_from_source_text")
    uses = sorted(set(eligible_uses)) if status == "REVIEWED_APPROVED_FOR_SCOPE" else []
    rid_l = M.logical_id(release, "review", f"{n['logical_id'].split(':', 2)[2]}:v{n['version']}:{reviewer_id}")
    rv = {"id": rid_l + "@1", "logical_id": rid_l, "version": 1, "kind": "review",
          "review_status": "IMPORTED_UNREVIEWED", "reviewer_id": reviewer_id, "authority_id": auth["id"],
          "subject_id": subject_id, "conclusion": conclusion, "eligible_uses": uses or None,
          "sections": list(sections), "review_depth": review_depth, "limitations": limitations, "reviewed_at": at,
          "source_origin": origin}
    changes = {"review_status": status}
    if "eligible_uses" in M.LABELS[label]:
        changes["eligible_uses"] = uses or None
    if label == "ReconciliationItem":
        changes["status"] = "RESOLVED_BY_REVIEW" if conclusion == "resolved" else n["status"]
    if "policy_eligible" in M.LABELS[label]:
        changes["policy_eligible"] = False          # a review never grants policy eligibility
    new = _next(label, n, **changes)
    store.write([("EvidenceReview", rv), new],
                [("REVIEWS", rv["id"], new[1]["id"]), ("UNDER_AUTHORITY", rv["id"], auth["id"]),
                 ("SUPERSEDES", new[1]["id"], subject_id)] + _carry(store, subject_id, new[1]["id"]))
    return {"review_id": rv["id"], "subject_id": new[1]["id"], "review_status": status}


def approve_policy_scope(store: RegistryStore, *, subject_id: str, approver_id: str, scope: str, at: str,
                         release: str) -> dict:
    auth = authority_for(store, approver_id, "approve_policy_scope", at)
    if auth is None:
        raise Refused("approver_not_authorised")
    label, n = _current(store, subject_id)
    if label != "ScientificClaim":
        raise Refused("only_claims_can_be_policy_eligible")
    if n["review_status"] != "REVIEWED_APPROVED_FOR_SCOPE" or "policy_consideration" not in (n.get("eligible_uses") or []):
        raise Refused("claim_not_reviewed_for_policy_consideration")
    reviews = [store.get([s])[s] for _, s, d in store.edges([subject_id], ["REVIEWS"], forward=False)]
    if not reviews:
        raise Refused("no_review_of_this_version")
    rv = max(reviews, key=lambda r: r["reviewed_at"])
    if rv["reviewer_id"] == approver_id:
        raise Refused("approver_must_differ_from_reviewer")
    if rv["review_depth"] == SYNTHETIC:
        raise Refused("synthetic_fixture_review_is_not_policy_grade")
    al = M.logical_id(release, "policy_scope_approval", f"{n['logical_id'].split(':', 2)[2]}:v{n['version']}")
    ap = {"id": al + "@1", "logical_id": al, "version": 1, "kind": "policy_scope_approval",
          "review_status": "IMPORTED_UNREVIEWED", "approver_id": approver_id, "authority_id": auth["id"],
          "subject_id": subject_id, "review_id": rv["id"], "scope": scope, "approved_at": at,
          "activates_policy": False}
    new = _next(label, n, policy_eligible=True)
    store.write([("PolicyScopeApproval", ap), new],
                [("APPROVES_SCOPE_OF", ap["id"], new[1]["id"]), ("UNDER_AUTHORITY", ap["id"], auth["id"]),
                 ("SUPERSEDES", new[1]["id"], subject_id)] + _carry(store, subject_id, new[1]["id"]))
    return {"approval_id": ap["id"], "subject_id": new[1]["id"], "policy_eligible": True, "activates_policy": False}


def record_correction(store: RegistryStore, *, subject_id: str, actor_id: str, reason: str, at: str, release: str,
                      changes: dict | None = None, retract: bool = False) -> dict:
    """A corrected or retracted version. Review and eligibility are cleared; history is kept."""
    auth = authority_for(store, actor_id, "record_correction", at)
    if auth is None:
        raise Refused("corrector_not_authorised")
    label, n = _current(store, subject_id)
    changes = dict(changes or {})
    bad = set(changes) - (set(M.LABELS[label]) - {"policy_eligible", "eligible_uses"})
    if bad:
        raise Refused("correction_cannot_set:" + ",".join(sorted(bad)))
    reset = {"review_status": "RETRACTED_OR_SUPERSEDED" if retract else "NEEDS_RECONCILIATION"}
    if "eligible_uses" in M.LABELS[label]:
        reset["eligible_uses"] = None
    if "policy_eligible" in M.LABELS[label]:
        reset["policy_eligible"] = False
    new = _next(label, n, **changes, **reset)
    cl = M.logical_id(release, "correction", f"{n['logical_id'].split(':', 2)[2]}:v{n['version']}")
    cor = {"id": cl + "@1", "logical_id": cl, "version": 1, "kind": "correction",
           "review_status": "IMPORTED_UNREVIEWED", "actor_id": actor_id,
           "subject_logical_id": n["logical_id"], "from_id": subject_id, "to_id": new[1]["id"],
           "reason": reason, "recorded_at": at}
    store.write([("Correction", cor), new],
                [("CORRECTS", cor["id"], new[1]["id"]), ("UNDER_AUTHORITY", cor["id"], auth["id"]),
                 ("SUPERSEDES", new[1]["id"], subject_id)] + _carry(store, subject_id, new[1]["id"]))
    return {"correction_id": cor["id"], "subject_id": new[1]["id"], "review_status": reset["review_status"]}


def _carry(store: RegistryStore, old: str, new: str) -> list[tuple[str, str, str]]:
    """A new version keeps its provenance and structural links (not reviews or approvals)."""
    out = []
    for t, s, d in store.edges([old], None):
        if t in ("EXTRACTED_FROM", "CANDIDATE_REFERENCE", "HAS_INFERENCE_LIMIT", "ABOUT_MODALITY", "STUDIED_IN",
                 "SUPPORTED_BY_STUDY", "CHALLENGED_BY_STUDY", "MAY_HELP_DISTINGUISH"):
            out.append((t, new, d))
    for t, s, d in store.edges([old], None, forward=False):
        if t in ("HAS_CLAIM", "HAS_PLAUSIBLE_EXPLANATION", "HAS_EVIDENCE_CANDIDATE", "HAS_INFERENCE_LIMIT",
                 "HAS_CONFLICT", "HAS_POLICY_PROPOSAL", "CONCERNS"):
            out.append((t, s, new))
    return out
