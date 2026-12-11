// The eighteen authorised capabilities and the workflow each appears in. `needs` names the engine
// interface family the backend contract must provide (phase8-integration-plan.md §4); a capability
// is shown as live only when capability discovery reports every one of its kinds as implemented.
export const WORKFLOWS = {
  caregiver: "Caregiver",
  investigator: "Investigator",
  researcher: "Researcher",
};
export const CAPABILITIES = [
  [
    "observability",
    "Household observability",
    ["caregiver", "investigator"],
    ["observation_assessment", "coverage", "monitoring_summary"],
  ],
  [
    "memory",
    "Living memory and baselines",
    ["caregiver", "investigator"],
    ["memory_objects", "baseline_approval"],
  ],
  [
    "hypotheses",
    "Competing hypotheses",
    ["investigator"],
    ["hypotheses", "hypothesis_history"],
  ],
  ["nbe", "Next Best Evidence", ["investigator"], ["hypotheses"]],
  [
    "acquisition",
    "Evidence acquisition and qualification",
    ["investigator", "caregiver"],
    [
      "evidence_requests",
      "evidence_request_command",
      "investigation_findings",
      "investigation_execute",
    ],
  ],
  [
    "trace",
    "TRACE and provenance",
    ["investigator", "researcher"],
    ["lineage", "receipt", "shared_ancestry"],
  ],
  [
    "care",
    "Care decisions and lifecycle",
    ["caregiver", "investigator"],
    ["care", "care_case_history", "care_policy", "care_event_command"],
  ],
  [
    "revision",
    "Selective belief revision",
    ["investigator"],
    ["version_history", "revision_compare"],
  ],
  [
    "science_graph",
    "Scientific knowledge graph",
    ["researcher", "investigator"],
    ["science_registry"],
  ],
  [
    "science_reasoning",
    "Scientific reasoning and scientific TRACE",
    ["researcher", "investigator"],
    ["science_applicability", "inference_check", "receipt", "science_adoption"],
  ],
  [
    "whatif",
    "What-if (eleven operations)",
    ["researcher", "investigator"],
    ["what_if", "whatif_schemas"],
  ],
  [
    "self_audit",
    "Observability self-audit",
    ["researcher", "investigator"],
    ["self_audit"],
  ],
  [
    "capability_planning",
    "Sensor capability planning",
    ["researcher"],
    ["capability_plan"],
  ],
  [
    "episodes",
    "Historical and comparable episodes",
    ["investigator", "researcher"],
    ["comparable_episodes", "as_of"],
  ],
  ["label_audit", "Label provenance audit", ["researcher"], ["label_audit"]],
  [
    "research",
    "Researcher workflows",
    ["researcher"],
    ["science_registry", "what_if", "label_audit"],
  ],
  ["replay", "V2 Home Replay", ["researcher"], ["what_if"]],
  [
    "graph",
    "Interactive graph queries and revision compare",
    ["investigator", "researcher"],
    ["graph_query", "revision_compare"],
  ],
].map(([id, title, workflows, needs]) =>
  Object.freeze({ id, title, workflows, needs }),
);

/** "live" only if bound and discovery lists every needed kind; otherwise "unavailable". */
export function availability(cap, client) {
  if (!client?.bound || !client.capabilities) return "unavailable";
  return cap.needs.every((k) => client.supports(k)) ? "live" : "unavailable";
}
export const forWorkflow = (w) =>
  CAPABILITIES.filter((c) => c.workflows.includes(w));
