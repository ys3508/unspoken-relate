// The eleven What-if operations (owner decision: ten transformation families plus the baseline
// parity control), as implemented in the engine's `whatif/branch.py` KINDS. Input fields are NOT
// defined here: each form is generated from the operation schema the backend contract publishes.
export const WHATIF_OPERATIONS = [
  ["baseline", "Baseline parity", "control", "Runs the branch with no change; its result must equal the actual record."],
  ["additive", "Add evidence", "transformation", "Adds hypothetical evidence to the branch only."],
  ["scoped_removal", "Remove evidence", "transformation", "Removes evidence within a declared scope, in the branch only."],
  ["substitution", "Replace evidence", "transformation", "Replaces evidence; if the substitute is rejected the whole operation is refused."],
  ["source_ablation", "Remove a source", "transformation", "Drops one source and follows what rested on it."],
  ["modality_ablation", "Remove a modality", "transformation", "Drops a sensing modality."],
  ["horizon_replay", "Historical replay", "transformation", "Reconstructs the state at a journal position; labelled reconstructed, never actual."],
  ["coverage_variation", "Vary coverage", "transformation", "Changes what could be observed; absence is never read as activity."],
  ["context_variation", "Vary context", "transformation", "Changes context facts."],
  ["request_outcome", "Evidence request outcome", "transformation", "Supposes an outcome for an evidence request."],
  ["capability", "Sensor capability", "transformation", "Supposes a sensing capability; never counted as acquired evidence."],
].map(([kind, title, role, summary]) => Object.freeze({kind, title, role, summary}));

/** Branch-record outcomes a report must distinguish; anything else is shown as unknown. */
export const BRANCH_RECORD_OUTCOMES = ["applied", "duplicate", "rejected", "quarantined"];
export function recordOutcome(o) { return BRANCH_RECORD_OUTCOMES.includes(o) ? o : "unknown"; }
