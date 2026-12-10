"""Specification-level content the importer registers besides the source cells (Phase 7A).

Two tables, both quoted or closely paraphrased from `scientific-evidence-integration-spec.md`
(owner specification, v0.1-draft) with a section pointer. Nothing here comes from literature
review, and nothing is approved by being imported:

- `RECONCILIATION`: SE-R01…SE-R12 (§3). Imported as UNRESOLVED; only a review resolves one.
- `ROUTING`: the per-scenario observation-level interpretation and boundary (§8). These are
  product constraints. A constraint only ever narrows what may be concluded, so it is enforced as
  a design constraint without a literature review (§10.3). It never permits anything.
"""
from __future__ import annotations

SPEC = "scientific-evidence-integration-spec.md"

# key -> (summary, spec pointer, scenarios concerned, matrix columns concerned)
RECONCILIATION = {
    "SE-R01": ("V1 found no conclusive benefit beyond task/time for the tested methods and endpoints; the dominant "
               "reason is unresolved. Do not assert absence of information or blame observability or modelling.",
               "§3 SE-R01", (), ()),
    "SE-R02": ("CASAS ambiguity is 867/2,538 bounded instances (34.2%); the old 49.6% estimate is not the same "
               "denominator. Prior aggregate exposure of holdout files is disclosed; no new access.",
               "§3 SE-R02", (), ()),
    "SE-R03": ("MAISON v4 assessment and feature details stated in the reconciliation; raw embargo/access "
               "unresolved until verified.", "§3 SE-R03", (), ()),
    "SE-R04": ("TIHM alerts are confirmed software alerts, not independent clinical endpoints; label negatives and "
               "onset unknown; licence conflict remains.", "§3 SE-R04", (), ()),
    "SE-R05": ("Legacy grade N in S1/S5/S7/S9/S10: normalise only with explicit context (NOT_FOUND when the text says "
               "none found, otherwise NOT_REVIEWED or ambiguous); no automatic negative claim.",
               "§3 SE-R05", ("S1", "S5", "S7", "S9", "S10"), ("evidence_grade", "decision_evidence")),
    "SE-R06": ("S2 N-EA concerns symptom-level diagnostic utility; do not transfer it to a sensor's ability to measure "
               "nocturia or UTI. Split the claims.", "§3 SE-R06", ("S2",), ("measurement_evidence", "evidence_grade")),
    "SE-R07": ("S4/S7 'only when', S9 'never warrants urgent contact' and the S6 two-week proposal must not become "
               "policy rules; keep the original text as an unvalidated proposal and flag absolute language.",
               "§3 SE-R07", ("S4", "S6", "S7", "S9"), ("escalation_class",)),
    "SE-R08": ("Communication/heartbeat, self-test, measurement validity and coverage remain separate; cross-sensor "
               "consistency cannot certify coverage.", "§3 SE-R08", ("S1", "S10"), ("next_best_evidence",)),
    "SE-R09": ("Medication self-adjustment can be appropriate or harmful; opening or dispensing is not ingestion.",
               "§3 SE-R09", ("S8",), ("alt_explanations", "prohibited_conclusions")),
    "SE-R10": ("Internal citation keys (e.g. [@426]) stay unlinked until mapped; the scenario-wide DOI list is "
               "candidate references, not proof of each claim.", "§3 SE-R10", (), ("references",)),
    "SE-R11": ("Human verification is scoped, time-dependent and fallible.", "§3 SE-R11", (), ("next_best_evidence",)),
    "SE-R12": ("The personal-baseline advantage is limited to the cited comparison; radar capability is specific to "
               "device and configuration.", "§3 SE-R12", ("S9",), ("measurement_evidence",)),
}

MODALITIES = {
    "motion_pir": "passive infrared motion detection",
    "door_contact": "door or contact switch",
    "bed_sensor": "bed or sleep-mat related output",
    "appliance_power": "appliance power or fridge contact",
    "medication_dispenser": "medication dispenser opening or dispense signal",
    "radar": "radar presence",
    "telemetry": "device telemetry and communication status",
    "gait_instrument": "validated gait measurement",
}

# scenario -> (modalities, observable property, observation-level reading, boundary text, prohibited
# promotions, measurement boundary for the promoted constructs)
ROUTING = {
    "S1": (("motion_pir",), "presence", "absence of received PIR records or valid motion nondetection; coverage separate",
           "not resident inactivity, fall or safety from silence", ("resident_inactivity", "fall", "safety"),
           "STRUCTURALLY_UNOBSERVABLE"),
    "S2": (("door_contact", "motion_pir"), "presence", "door/contact and motion events; compatible bounded episode proxy",
           "no continuous occupancy, named toileting or UTI diagnosis from ambient events",
           ("continuous_occupancy", "toileting", "uti_diagnosis"), "STRUCTURALLY_UNOBSERVABLE"),
    "S3": (("motion_pir", "door_contact", "bed_sensor"), "presence", "night motion/door/bed-device records",
           "no wandering intent or confirmed departure from door alone", ("wandering_intent", "confirmed_departure"),
           "STRUCTURALLY_UNOBSERVABLE"),
    "S4": (("appliance_power", "door_contact", "motion_pir"), "activity", "fridge/contact/power/motion event changes",
           "no intake quantity or malnutrition diagnosis from kitchen activity",
           ("intake_quantity", "malnutrition_diagnosis"), "STRUCTURALLY_UNOBSERVABLE"),
    "S5": (("bed_sensor",), "sleep_proxy", "vendor sleep/bed-related output; rhythm proxy with wear/coverage",
           "no independent sleep stage truth or dementia prediction", ("sleep_stage_truth", "dementia_prediction"),
           "PROXY_ONLY"),
    "S6": (("motion_pir", "gait_instrument"), "transition_proxy",
           "activity/transition proxies; gait only with appropriate validated measurement",
           "no PIR gait speed, fall or clinical decline inference", ("gait_speed_from_pir", "fall", "clinical_decline"),
           "PROXY_ONLY"),
    "S7": (("appliance_power", "door_contact"), "activity", "repeated item/power/sequence observations",
           "no task error or assistance need from repeated events alone", ("task_error", "assistance_need"),
           "STRUCTURALLY_UNOBSERVABLE"),
    "S8": (("medication_dispenser",), "dispense_event", "dispenser opening/dispense signal, where measured",
           "no swallowed dose, adherence, overdose or safe self-adjustment claim",
           ("ingestion", "adherence", "overdose", "safe_self_adjustment"), "STRUCTURALLY_UNOBSERVABLE"),
    "S9": (("motion_pir",), "activity", "comparable past-only features with coverage",
           "no diagnosis or approved baseline replacement from drift alone",
           ("diagnosis", "baseline_replacement"), "STRUCTURALLY_UNOBSERVABLE"),
    "S10": (("telemetry",), "data_gap", "gap, telemetry or communication interruption as scoped",
            "no resident safety/inactivity; no automatic urgent policy", ("resident_safety", "resident_inactivity",
                                                                          "automatic_urgent_policy"),
            "STRUCTURALLY_UNOBSERVABLE"),
}
