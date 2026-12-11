// Execution states shown next to every value. The browser never upgrades a state: anything it
// cannot recognise is "unknown", never "live". Engine freshness strings are mapped, not inferred.
export const STATES = Object.freeze({
  live:         {label: "Live",         tone: "ok",      text: "Computed now by the engine for this session."},
  historical:   {label: "Historical",   tone: "neutral", text: "What the system knew at the chosen point in time; not a current judgement."},
  snapshot:     {label: "Snapshot",     tone: "neutral", text: "A stored engine output from a pinned release, shown for reproducibility. Not live."},
  hypothetical: {label: "Hypothetical", tone: "branch",  text: "Result of an isolated What-if branch. Never part of the household record."},
  pending:      {label: "Pending revision", tone: "wait", text: "New evidence is being processed. The previous value is withheld."},
  stale:        {label: "Stale",        tone: "warn",    text: "Evidence it rests on has changed. Not fit for current use."},
  superseded:   {label: "Superseded",   tone: "warn",    text: "A newer version exists. Shown as history only."},
  unknown:      {label: "Unknown",      tone: "warn",    text: "The engine could not establish this. Not the same as none or normal."},
  refused:      {label: "Refused",      tone: "stop",    text: "Not permitted for this actor, scope or time."},
  unavailable:  {label: "Unavailable",  tone: "muted",   text: "This capability is not connected in the current build."},
  failed:       {label: "Failed",       tone: "stop",    text: "The request did not complete. Nothing was changed."},
});

// Engine freshness vocabulary (read contract `freshness_states`) -> display state.
const FRESHNESS = {current: "live", pending_revision: "pending", stale: "stale", superseded: "superseded",
                   not_fit_for_current_use: "stale", unknown: "unknown"};

/** Display state for a value. `source` is "live" | "snapshot" | "historical" | "hypothetical". */
export function stateOf({freshness, source = "live", refused = false, failed = false} = {}) {
  if (failed) return "failed";
  if (refused) return "refused";
  const mapped = Object.hasOwn(FRESHNESS, freshness) ? FRESHNESS[freshness] : "unknown";
  if (mapped !== "live") return mapped;                     // pending/stale/superseded/unknown always win
  if (source === "snapshot" || source === "historical" || source === "hypothetical") return source;
  return source === "live" ? "live" : "unknown";
}

export const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"})[c]);

/** Accessible state badge: text label (never colour alone), role=status, full description for AT. */
export function stateBadge(state, detail = "") {
  const s = STATES[state] || STATES.unknown;
  const key = STATES[state] ? state : "unknown";
  const desc = detail ? `${s.text} ${detail}` : s.text;
  return `<span class="u-state u-state--${s.tone}" data-state="${key}" role="status" aria-label="${esc(s.label)}: ${esc(desc)}" title="${esc(desc)}">${esc(s.label)}</span>`;
}

/** Withholding rule: values are shown as current only in the live state. */
export function presentable(state) {
  return {showValue: ["live", "historical", "snapshot", "hypothetical", "superseded"].includes(state),
          asCurrent: state === "live"};
}
