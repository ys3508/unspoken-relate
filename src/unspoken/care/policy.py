"""Care policies: versioned rule tables. Pure: no store, no clock.

Every policy here is a **synthetic development policy**: it names which input pattern leads to
which action class so the engine can be built and tested. None is a clinical rule, a validated
threshold or an approved escalation protocol (Spec v0.2 §10; lifecycle review §5 Q1-Q9). A
policy that is not registered here, or whose status the store's mode does not admit, is refused
(fail closed): no decision is produced under it.

Rules (synthetic-care/0.1):

- URGENT_VERIFY  a source request about a property listed in `urgent_properties` is `supported`
                 (a detection under the observability rules). The synthetic property stands for a
                 help-request or concerning-posture channel of a fixture; it is not a fall detector.
                 Never suppressed by coverage loss or by any other input.
- REVIEW         a temporal-memory change record (the active comparison) reports a sustained
                 observed pattern change. Cause is not assessed.
- RECORD         a scoped `not_detected` finding under verified coverage whose placement is
                 independently verified (or, in a synthetic store, a labelled fixture assumption).
                 It documents the observation only; it is never a safety conclusion.
- COVERAGE_LOST  a source's capability is unavailable, unknown or partial, or a change record is
                 not assessable because of sensing. A separate technical case; it never edits a
                 safety case (I5).
- (0.3) COVERAGE_LOST also when an authorised coverage verification found a channel behind an
                 input impaired during its window; a `not_detected` under such a finding is not
                 RECORDed (abstain, reason kept). A confirmed coverage verification removes nothing.
- (0.3) REVIEW   also when an authorised, independently verified functional observation (a
                 ContextFact recorded under `record_functional_observation`) reports a functional
                 change during a memory input's interval. It opens a review obligation only: it
                 never opens, resolves, downgrades or escalates an URGENT_VERIFY case.
                 Care never reads a Hypothesis or a recommendation: no hypothesis label or
                 epistemic status sets an action, an unresolved health hypothesis never
                 escalates, and a benign explanation never establishes safety (acyclic graph).
- ABSTAIN        no substantive class (URGENT_VERIFY, REVIEW, RECORD) is supported: each reason
                 is recorded. A first-class outcome, not a default fallback.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field

from ..contracts import enums as E

SUBSTANTIVE = ("URGENT_VERIFY", "REVIEW", "RECORD")
LOW_CAPABILITY = ("unavailable", "unknown", "partial")
SENSING_DAY_CLASSES = {"device_failure", "device_relocation", "incomplete_sensing"}   # memory day classes


@dataclass(frozen=True)
class Policy:
    policy_id: str
    version: str
    status: str                                   # synthetic_development | reviewed
    urgent_properties: tuple[str, ...]
    case_classes: tuple[str, ...]                 # classes that open a care case
    recipients: dict = field(default_factory=dict)   # action class -> recipient roles (sandbox)
    resolvable_by: dict = field(default_factory=dict)  # action class -> outcome sources that may resolve it
    cancel_rules: dict = field(default_factory=dict)   # rule id -> classes it may cancel (never URGENT_VERIFY)
    verification_deadline: dict = field(default_factory=dict)  # class -> a lapse is admitted (no time value invented)
    allow_fixture_placement: bool = True          # synthetic stores only; labelled in every decision
    # Gate 2 owner directions (2026-12-10), present only from synthetic-care/0.2:
    escalation: dict = field(default_factory=dict)     # class -> sandbox roles an UNRESOLVED case may be escalated to
    admin_cancel: dict = field(default_factory=dict)   # class -> reasons a reviewed administrative cancellation may name
    coverage_verification: bool = False           # 0.3: authorised coverage findings feed COVERAGE_LOST
    functional_review: bool = False               # 0.3: verified functional observations open REVIEW

    @property
    def key(self) -> str:
        return f"{self.policy_id}@{self.version}"

    def table(self) -> dict:
        return {"policy_id": self.policy_id, "version": self.version, "status": self.status,
                "urgent_properties": list(self.urgent_properties), "case_classes": list(self.case_classes),
                "recipients": self.recipients, "resolvable_by": self.resolvable_by,
                "cancel_rules": self.cancel_rules, "verification_deadline": self.verification_deadline,
                "allow_fixture_placement": self.allow_fixture_placement,
                # listed only when set, so earlier policy versions keep their published hash
                **({"escalation": self.escalation} if self.escalation else {}),
                **({"admin_cancel": self.admin_cancel} if self.admin_cancel else {}),
                **({"coverage_verification": True} if self.coverage_verification else {}),
                **({"functional_review": True} if self.functional_review else {})}

    @property
    def hash(self) -> str:
        return hashlib.sha256(json.dumps(self.table(), sort_keys=True).encode()).hexdigest()


_BASE = dict(urgent_properties=("synthetic_help_signal",),
             case_classes=("URGENT_VERIFY", "REVIEW", "COVERAGE_LOST"),
             recipients={"URGENT_VERIFY": ["caregiver"], "REVIEW": ["caregiver"], "COVERAGE_LOST": ["operator"]},
             # Who may resolve what is a care-practice question (Q3). Synthetic choice: a resident's
             # own report does not resolve an urgent verification.
             resolvable_by={"URGENT_VERIFY": ["direct_observation", "clinical_confirmation"],
                            "REVIEW": ["direct_observation", "resident_report", "clinical_confirmation"],
                            "COVERAGE_LOST": ["direct_observation"]},
             cancel_rules={"synthetic-cancel/superseded-review": ["REVIEW", "COVERAGE_LOST"]})

POLICIES: dict[str, Policy] = {p.key: p for p in [
    Policy("synthetic-care", "0.1", "synthetic_development", **_BASE),
    # Same rules, plus an admitted verification lapse for REVIEW: exercises lifecycle L6 without
    # inventing a time limit (the lapse is an explicit, authorised event).
    Policy("synthetic-care", "0.1-lapse", "synthetic_development", **_BASE,
           verification_deadline={"REVIEW": "explicit_lapse_event"}),
    # 0.1 plus the Gate 2 owner directions: an UNRESOLVED urgent verification keeps its outstanding
    # obligation and may be escalated, by an authorised actor, to a synthetic sandbox role (nothing
    # is sent; no real emergency route exists); and a reviewed administrative cancellation is
    # admitted only for a confirmed duplicate, a test case or an incorrectly attributed case. It is
    # never a safety verification or a resolution. Synthetic development values, not care policy.
    Policy("synthetic-care", "0.2", "synthetic_development", **_BASE,
           escalation={"URGENT_VERIFY": ["operator"]},
           admin_cancel={c: ["confirmed_duplicate", "test_case", "incorrectly_attributed"]
                         for c in ("URGENT_VERIFY", "REVIEW", "COVERAGE_LOST")}),
    # 0.2 plus the Phase 6 completion rules (owner direction 2026-12-10): verified underlying
    # coverage evidence and authorised verified functional evidence, read directly (never via a
    # hypothesis). Synthetic development values, not care policy.
    Policy("synthetic-care", "0.3", "synthetic_development", **_BASE,
           escalation={"URGENT_VERIFY": ["operator"]},
           admin_cancel={c: ["confirmed_duplicate", "test_case", "incorrectly_attributed"]
                         for c in ("URGENT_VERIFY", "REVIEW", "COVERAGE_LOST")},
           coverage_verification=True, functional_review=True),
]}


class PolicyRefused(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def resolve(policy_id: str, version: str, store_mode: str) -> Policy:
    """The registered policy, or a refusal. Synthetic policies run only in SYNTHETIC_LAB;
    no reviewed policy exists yet, so every other mode is refused too."""
    p = POLICIES.get(f"{policy_id}@{version}")
    if p is None:
        raise PolicyRefused("policy_unknown")
    if p.status == "synthetic_development" and store_mode not in E.SYNTHETIC_MODES:
        raise PolicyRefused("policy_not_admitted_in_mode")
    if p.status != "synthetic_development":
        raise PolicyRefused("policy_not_admitted_in_mode")
    return p


# --------------------------------------------------------------------------- decide
def decide(policy: Policy, inputs: list[dict], placement: dict[str, str]) -> dict:
    """Action classes for one episode from the latest inputs. Pure and deterministic.

    `inputs`: one entry per source answer, as the engine reads them:
      {"kind": "observation_assessment" | "change_record", "id", "property", "status", "result",
       "capability", "supporting_ids", "contradicting_ids", "coverage_basis_ids", "uncertainty_reasons",
       "comparison", "reasons", "context_ids"}
    `placement`: placement id -> "independently_verified" | "fixture_assumption" | "unverified".
    """
    actions: dict[str, dict] = {}
    abstain: list[str] = []
    limitations: list[str] = []
    basis_kinds: set[str] = set()

    def add(cls: str, rule: str, basis: list[str], spaces=()) -> None:
        a = actions.setdefault(cls, {"rules": [], "basis_ids": [], "spaces": []})
        if rule not in a["rules"]:
            a["rules"].append(rule)
        a["basis_ids"] = sorted(set(a["basis_ids"]) | set(basis))
        a["spaces"] = sorted(set(a["spaces"]) | set(spaces))   # what a verification must cover

    for x in sorted(inputs, key=lambda i: i["id"]):
        if x["kind"] == "observation_assessment":
            low = x["capability"] in LOW_CAPABILITY
            if x["property"] in policy.urgent_properties and x["status"] == "supported":
                add("URGENT_VERIFY", "urgent_signal_supported", (x["supporting_ids"] or []) + [x["id"]], x["spaces"])
            if low:
                add("COVERAGE_LOST", f"capability_{x['capability']}", [x["id"]], x["spaces"])
            impaired = policy.coverage_verification and x.get("coverage_impaired_ids")
            if impaired:
                add("COVERAGE_LOST", "coverage_verified_impaired", list(impaired) + [x["id"]], x["spaces"])
            if x["status"] == "contradicted" and x["result"] == "not_detected" and impaired:
                abstain.append(f"coverage_verified_impaired:{x['id'].split('@')[0]}")
            elif x["status"] == "contradicted" and x["result"] == "not_detected" and not low:
                kinds = {placement.get(p, "unverified") for p in x["coverage_basis_ids"] if p in placement}
                if not kinds:
                    kinds = {"unverified"}
                if kinds == {"independently_verified"}:
                    add("RECORD", "verified_not_detected", [x["id"]])
                    basis_kinds.add("independently_verified")
                elif "unverified" not in kinds and policy.allow_fixture_placement:
                    add("RECORD", "not_detected_fixture_placement", [x["id"]])
                    basis_kinds.add("fixture_assumption")
                    limitations.append("placement_is_synthetic_fixture_assumption")
                else:
                    basis_kinds.add("unverified")
                    abstain.append(f"placement_unverified:{x['id'].split('@')[0]}")
            elif x["status"] == "unresolved":
                abstain += [f"unresolved:{r}" for r in (x["uncertainty_reasons"] or ["unspecified"])]
            elif x["status"] == "supported" and x["property"] not in policy.urgent_properties:
                add("RECORD", "detection_recorded", [x["id"]])
                limitations.append("detection_is_not_a_safety_conclusion")
        else:                                        # change_record
            if x["status"] == "observed_pattern_change":
                add("REVIEW", f"sustained_change_{x['comparison']}", [x["id"]], x["spaces"])
            elif x["status"] == "not_assessable":
                abstain += [f"memory_not_assessable:{r}" for r in (x["reasons"] or ["unspecified"])]
            # Days that could not be compared because of sensing open a technical case even when
            # the record itself is assessable (a gap does not become "no change").
            sensing = sorted(set(x["reasons"] or []) & SENSING_DAY_CLASSES)
            if sensing:
                add("COVERAGE_LOST", "memory_days_lost_to_sensing:" + ",".join(sensing), [x["id"]], x["spaces"])
            if policy.coverage_verification and x.get("coverage_impaired_ids"):
                add("COVERAGE_LOST", "coverage_verified_impaired", list(x["coverage_impaired_ids"]) + [x["id"]],
                    x["spaces"])
            if policy.functional_review and x.get("functional_ids"):
                add("REVIEW", "authorised_functional_observation", list(x["functional_ids"]) + [x["id"]], x["spaces"])
    if not any(c in actions for c in SUBSTANTIVE):
        add("ABSTAIN", "no_substantive_class_supported", [])
        if not abstain:
            abstain.append("no_input_supports_a_substantive_class")
    pb = "not_used" if not basis_kinds else (
        "unverified" if "unverified" in basis_kinds else
        "fixture_assumption" if "fixture_assumption" in basis_kinds else "independently_verified")
    return {"action_classes": sorted(actions), "actions": actions, "abstain_reasons": sorted(set(abstain)),
            "limitations": sorted(set(limitations)), "placement_basis": pb}
