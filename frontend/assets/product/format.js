// Presentation helpers only. Nothing here derives a conclusion: values are copied from engine
// responses and given readable names.
import {esc} from "../platform/states.js";
export {esc};

export const nice = v => String(v ?? "unknown").replaceAll("_", " ");
export const cap = v => { const s = nice(v); return s.charAt(0).toUpperCase() + s.slice(1); };
/** Parse a logical or version id of the ingest contract: namespace:release:type:key[@version]. */
export function idParts(id) {
  const [base, version] = String(id || "").split("@");
  const parts = base.split(":");
  return {namespace: parts[0], release: parts[1], type: parts[2], key: parts.slice(3).join(":"), version: version ? Number(version) : null, logical: base};
}
export const shortId = id => { const p = idParts(id); return p.key ? `${p.type}:${p.key.slice(0, 12)}${p.version ? "@" + p.version : ""}` : String(id || "—"); };
export const logicalOf = id => String(id || "").split("@")[0];
// ingest entity_type for an id type (reverse of contracts.records.ID_TYPE)
const ENTITY = {context: "context_fact", authority: "authority_grant"};
export const entityOf = id => { const t = idParts(id).type; return ENTITY[t] || t; };
export const fmtDay = v => v ? new Intl.DateTimeFormat("en", {month: "short", day: "numeric", timeZone: "UTC"}).format(new Date(v)) : "—";
export const fmtTime = v => v ? new Intl.DateTimeFormat("en", {month: "short", day: "numeric", hour: "2-digit", minute: "2-digit", timeZone: "UTC", hour12: false}).format(new Date(v)) + " UTC" : "—";
export const plural = (n, w) => `${n} ${w}${n === 1 ? "" : "s"}`;

const FAMILY = {H1: "Health or functional change", H2: "Routine or household change", H3: "Visitors or household composition",
  H4: "Environmental change", H5: "Sensing limitation", H6: "Something outside the model"};
export const familyName = (f, key) => FAMILY[f] || nice(key);
const STATUS_TONE = {supported: "supported", independently_verified: "verified", contradicted: "contradicted", unresolved: "unknown"};
export const toneOf = s => STATUS_TONE[s] || "unknown";

/** Status pill for an engine freshness value (never upgraded). */
export function freshnessPill(f) {
  const map = {current: ["current", "Current"], pending_revision: ["pending", "Pending revision"], stale: ["stale", "Stale"],
    superseded: ["historical", "Superseded"], not_fit_for_current_use: ["stale", "Not fit for current use"]};
  const [cls, label] = map[f] || ["unknown", "Unknown freshness"];
  return `<span class="status-pill ${cls}" data-freshness="${esc(f ?? "unknown")}">${esc(label)}</span>`;
}

/** Human-readable error with its exact code; refusals are never shown as empty data. */
export function errorText(e) {
  const code = e?.error?.code || e?.kind || "failed";
  const human = {scope_not_granted: "This actor holds no grant for the household.", label_partition: "Labels are readable only by the offline scorer.",
    device_admin_scope: "Device administrators may not read household reasoning.", role_cannot_read_derived: "This role may not read derived household reasoning.",
    not_found_in_scope: "Not found in this household (the answer is the same for another household's id and a missing id).",
    consent_withdrawn: "Consent for this household has been withdrawn.", no_actor_selected: "Select an actor first.",
    record_rejected: "The engine's ingest contract rejected the record.", command_conflict: "This command id was already used with a different body.",
    reset_not_available_in_persistent_mode: "Reset is not available in persistent mode."}[code];
  const timeBug = /^ambiguous_time:/.test(code) ? "Backend discrepancy D-01: the service passes datetime values where ReadAPI expects ISO strings." : "";
  return {code, status: e?.status, message: human || timeBug || e?.error?.message || e?.message || "Request failed", refusal: e?.error?.refusal};
}
