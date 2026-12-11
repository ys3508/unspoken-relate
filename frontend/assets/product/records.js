// Ingest record builders for commands and What-if inputs. Field names, enums and required sets are
// those of `unspoken.ingest/1` (contracts/records.py); the engine and the ingestor validate every
// record and remain authoritative. The browser chooses only values the user selected.
import {idParts} from "./format.js";

let seq = 0;
export const uniqueKey = prefix => `${prefix}-${Date.now().toString(36)}-${(++seq).toString(36)}`;

/** Common fields, taken from the household scope id (namespace and release of the fixture). */
export function common(scope, entity_type, source_key) {
  const p = idParts(scope);
  return {contract: "unspoken.ingest/1", origin: "SYNTHETIC_LAB", dataset_id: p.namespace, release: p.release, entity_type, source_key};
}
const subject = scope => ({kind: "household", key: idParts(scope).key});
const z = t => new Date(t).toISOString().replace(".000Z", "Z");

export function contextFact(scope, {predicate, value = "present", by, role = "caregiver", validFrom, validTo, at, state = "source_reported", key}) {
  return {...common(scope, "context_fact", key || uniqueKey("ui-ctx")), subject_scope: subject(scope), predicate, value_text: value,
    valid_from: z(validFrom), ...(validTo ? {valid_to: z(validTo)} : {}), available_at: z(at), availability_basis: "fixture",
    verification_state: state, source_role: role, ...(by ? {reported_by: by} : {})};
}
export function coverageVerification(scope, {channel, space, finding, method = "on_site_walk_test", verifier, from, to, at, key}) {
  return {...common(scope, "coverage_verification", key || uniqueKey("ui-cv")), subject_scope: subject(scope), channel_key: channel,
    spatial_scope: space, finding, method, verifier_id: verifier, valid_from: z(from), valid_to: z(to), available_at: z(at),
    availability_basis: "fixture", state: "active"};
}
export function placementVerification(scope, {placement, channel, space, method = "on_site_inspection", verifier, from, at, key}) {
  return {...common(scope, "placement_verification", key || uniqueKey("ui-pv")), subject_scope: subject(scope), placement_key: placement,
    channel_key: channel, spatial_scope: space, method, verifier_id: verifier, valid_from: z(from), available_at: z(at),
    availability_basis: "fixture", state: "active"};
}
export function evidenceRequestEvent(scope, {requestKey, event, actor, at, key, ...extra}) {
  return {...common(scope, "evidence_request", key || uniqueKey("ui-er")), subject_scope: subject(scope), request_key: requestKey,
    event, actor_id: actor, occurred_at: z(at), available_at: z(at), availability_basis: "fixture", ...extra};
}
export function careEvent(scope, {caseKey, event, actor, at, key, ...extra}) {
  return {...common(scope, "care_event", key || uniqueKey("ui-care")), subject_scope: subject(scope), case_key: caseKey, event,
    actor_id: actor, occurred_at: z(at), available_at: z(at), availability_basis: "fixture", ...extra};
}
export function baselineApproval(scope, {target, version, approver, role = "clinician", at, key}) {
  return {...common(scope, "request", key || uniqueKey("ui-approve")), subject_scope: subject(scope), request_kind: "baseline_approval",
    state: "active", rule_version: "mem/0.1-unvalidated", target_key: target, target_version: version, approver_role: role,
    approver_id: approver, available_at: z(at), availability_basis: "fixture"};
}
export function scienceAdoption(scope, {release, hash, by, at, key}) {
  return {...common(scope, "request", key || uniqueKey("ui-adopt")), subject_scope: subject(scope), request_kind: "science_adoption",
    state: "active", rule_version: "science-adoption/0.1-synthetic", registry_release: release, registry_hash: hash, adopted_by: by,
    available_at: z(at), availability_basis: "fixture"};
}
/** Hypothetical sensor for the What-if `capability` operation: channel, placement and coverage. */
export function hypotheticalSensor(scope, {key, modality, property, space, from, to, at}) {
  const ch = key || uniqueKey("whatif-sensor");
  return [
    // A channel added after the release must say when it became known (OBS-R09).
    {...common(scope, "channel", ch), modality, subject_scope: subject(scope), detectable_property: property, available_at: z(at), availability_basis: "fixture"},
    {...common(scope, "placement", `${ch}-p`), channel_key: ch, spatial_scope: space, extent: "full", valid_from: z(from), available_at: z(at),
      availability_basis: "fixture", verification_state: "unverified", source_role: "operator"},
    {...common(scope, "coverage", `${ch}-cov`), channel_key: ch, event_start: z(from), event_end: z(to), available_at: z(at),
      availability_basis: "fixture", status: "verified_available", basis: "fixture_declared"},
  ];
}
export function deviceStatus(scope, {channel, dimension = "completeness", state, from, to, at, key}) {
  return {...common(scope, "device_status", key || uniqueKey("whatif-ds")), channel_key: channel, dimension, state, basis: "operator_record",
    event_start: z(from), event_end: z(to), available_at: z(at), availability_basis: "fixture"};
}
/** Knowledge time for a new record: after the latest engine time the user has seen, editable. */
export function nextTime(after, minutes = 10) {
  const t = new Date(after || Date.now()); t.setUTCMinutes(t.getUTCMinutes() + minutes); t.setUTCSeconds(0, 0); return t.toISOString();
}
