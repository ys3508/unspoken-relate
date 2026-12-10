/* Display labels for the explanation mechanisms, used everywhere the site names their status (Explain, Evidence Lab).
   These are display text only. The status values themselves live in data/research-status.json and are not changed here. */
export const DISPLAY_STATUS = {
  record: "In use in this demo",
  e0: "Selected default · Not evaluated with people",
  trace: "Verifier engineering-tested · Formal evaluation not run",
};
export const TRACE_LINE = "One locked internal verifier evaluation and two synthetic engineering pilots were completed. The planned formal synthetic evaluation and human evaluation were not conducted.";
/** Fill [data-display-status="record|e0|trace"] elements. */
export function fillDisplayStatus(root = document) {
  root.querySelectorAll("[data-display-status]").forEach((el) => { const t = DISPLAY_STATUS[el.dataset.displayStatus]; if (t) el.textContent = t; });
}
