// Independent epistemic and execution dimensions. They are shown together, never collapsed:
// a value can be (snapshot source, historical mode, superseded freshness, unresolved knowledge,
// accepted outcome) all at once. Unrecognised values become "unknown" in their own dimension only.
import {esc} from "./states.js";

export const DIMENSIONS = {
  source:    {label: "Source",    values: {live: "Live engine", snapshot: "Pinned snapshot", replay: "Reconstructed replay", unknown: "Unknown source"}},
  mode:      {label: "Mode",      values: {actual: "Actual record", historical: "Historical (as of)", hypothetical: "Hypothetical branch", unknown: "Unknown mode"}},
  freshness: {label: "Freshness", values: {current: "Current", pending_revision: "Pending revision", stale: "Stale", superseded: "Superseded", not_fit_for_current_use: "Not fit for current use", unknown: "Unknown freshness"}},
  knowledge: {label: "Knowledge", values: {supported: "Supported", contradicted: "Contradicted", unresolved: "Unresolved", independently_verified: "Independently verified", insufficient: "Insufficient evidence", unknown: "Unknown"}},
  outcome:   {label: "Request",   values: {ok: "Completed", accepted: "Accepted", duplicate: "Duplicate", pending: "Pending", refused: "Refused", rejected: "Rejected", quarantined: "Quarantined", failed: "Failed", unavailable: "Unavailable", unknown: "Unknown outcome"}},
};

/** Normalise a status object; each dimension independently, absent stays absent. */
export function status(input = {}) {
  const out = {};
  for (const [dim, spec] of Object.entries(DIMENSIONS)) {
    if (input[dim] === undefined || input[dim] === null) continue;
    out[dim] = Object.hasOwn(spec.values, input[dim]) ? input[dim] : "unknown";
  }
  return out;
}

/** May a value be presented as the current answer? Only all of: live source, actual mode, current freshness, ok/accepted outcome. */
export function isCurrentAnswer(s) {
  return s.source === "live" && s.mode === "actual" && s.freshness === "current" && (s.outcome === undefined || ["ok", "accepted"].includes(s.outcome));
}
/** Values are withheld while a revision is pending or the request did not complete. */
export function withholds(s) {
  return s.freshness === "pending_revision" || ["refused", "rejected", "failed", "unavailable", "quarantined"].includes(s.outcome);
}

export function statusStrip(input) {
  const s = status(input);
  const chips = Object.entries(s).map(([d, v]) => `<li class="u-dim u-dim--${d}" data-dim="${d}" data-value="${v}"><span class="u-dim__k">${esc(DIMENSIONS[d].label)}</span> <span class="u-dim__v">${esc(DIMENSIONS[d].values[v])}</span></li>`).join("");
  return `<ul class="u-dims" aria-label="Status: ${esc(Object.entries(s).map(([d, v]) => `${DIMENSIONS[d].label} ${DIMENSIONS[d].values[v]}`).join(", "))}">${chips}</ul>`;
}
