// What-if interactions: purpose-built controls per operation, driven by the operation input schema
// the backend publishes. The widget choice is ours (interaction design); field names, types,
// enums and limits come only from the schema. Validation is schema-based and runs before submit.
import {esc} from "./states.js";

// Interaction design per operation: which control renders which schema `x-unspoken-role`
// annotation (proposed in contract-requirements.md); unannotated fields fall back by type.
export const INTERACTIONS = {
  baseline:           {intro: "Run the branch unchanged. Its result must match the actual record exactly.", roles: {}},
  additive:           {intro: "Suppose one more piece of evidence was recorded.", roles: {evidence: "evidence-builder", time: "time-picker", space: "room-picker"}},
  scoped_removal:     {intro: "Suppose some evidence was never recorded.", roles: {selection: "evidence-selector", scope: "scope-picker"}},
  substitution:       {intro: "Replace one record with another. If the replacement is rejected, nothing is simulated.", roles: {selection: "evidence-selector", evidence: "evidence-builder"}},
  source_ablation:    {intro: "Remove one source and see what rested on it.", roles: {source: "source-picker"}},
  modality_ablation:  {intro: "Remove a whole sensing modality.", roles: {modality: "modality-toggle"}},
  horizon_replay:     {intro: "See what the system knew at an earlier point. This is a reconstruction, not the record.", roles: {position: "journal-scrubber"}},
  coverage_variation: {intro: "Change what the sensors could observe. Gaps are never read as inactivity.", roles: {window: "window-editor", capability: "coverage-picker"}},
  context_variation:  {intro: "Change a context fact, such as household composition.", roles: {context: "context-editor"}},
  request_outcome:    {intro: "Suppose an evidence request came back with a given outcome.", roles: {request: "request-picker", outcome: "outcome-picker"}},
  capability:         {intro: "Suppose a sensor existed. Potential sensing is never counted as evidence.", roles: {sensor: "sensor-designer"}},
};

/** Minimal JSON Schema subset validator: type, required, enum, minimum/maximum, minLength, pattern, nested objects and arrays. */
export function validate(schema, value, path = "") {
  const errs = [];
  const t = schema.type;
  const typeOk = v => t === undefined || (t === "integer" ? Number.isInteger(v) : t === "array" ? Array.isArray(v) : t === "object" ? v && typeof v === "object" && !Array.isArray(v) : typeof v === t);
  if (!typeOk(value)) return [`${path || "value"}: expected ${t}`];
  if (schema.enum && !schema.enum.includes(value)) errs.push(`${path || "value"}: must be one of ${schema.enum.join(", ")}`);
  if (typeof value === "number") {
    if (schema.minimum !== undefined && value < schema.minimum) errs.push(`${path}: below ${schema.minimum}`);
    if (schema.maximum !== undefined && value > schema.maximum) errs.push(`${path}: above ${schema.maximum}`);
  }
  if (typeof value === "string") {
    if (schema.minLength !== undefined && value.length < schema.minLength) errs.push(`${path}: too short`);
    if (schema.pattern && !new RegExp(schema.pattern).test(value)) errs.push(`${path}: invalid format`);
  }
  if (t === "object") {
    for (const k of schema.required || []) if (value[k] === undefined) errs.push(`${path ? path + "." : ""}${k}: required`);
    for (const [k, sub] of Object.entries(schema.properties || {})) if (value[k] !== undefined) errs.push(...validate(sub, value[k], path ? `${path}.${k}` : k));
    if (schema.additionalProperties === false) for (const k of Object.keys(value)) if (!(schema.properties || {})[k]) errs.push(`${path ? path + "." : ""}${k}: not allowed`);
  }
  if (t === "array" && schema.items) value.forEach((v, i) => errs.push(...validate(schema.items, v, `${path}[${i}]`)));
  return errs;
}

function control(name, sub, widget, required) {
  const id = `wf-${name}`, req = required ? " required" : "";
  const label = `<label for="${id}">${esc(sub.title || name)}${required ? ' <span aria-hidden="true">*</span>' : ""}</label>`;
  const help = sub.description ? `<small id="${id}-h">${esc(sub.description)}</small>` : "";
  const aria = sub.description ? ` aria-describedby="${id}-h"` : "";
  if (sub.enum) return `<div class="u-field" data-widget="${widget}">${label}<select id="${id}" name="${esc(name)}"${req}${aria}>${sub.enum.map(v => `<option>${esc(v)}</option>`).join("")}</select>${help}</div>`;
  if (sub.type === "integer" || sub.type === "number") {
    const range = widget === "journal-scrubber" && sub.minimum !== undefined && sub.maximum !== undefined;
    return `<div class="u-field" data-widget="${widget}">${label}<input id="${id}" name="${esc(name)}" type="${range ? "range" : "number"}"${sub.minimum !== undefined ? ` min="${sub.minimum}"` : ""}${sub.maximum !== undefined ? ` max="${sub.maximum}"` : ""}${req}${aria}>${help}</div>`;
  }
  if (sub.type === "boolean") return `<div class="u-field" data-widget="${widget}"><input id="${id}" name="${esc(name)}" type="checkbox"${aria}>${label}${help}</div>`;
  const kind = sub.format === "date-time" ? "datetime-local" : "text";
  return `<div class="u-field" data-widget="${widget}">${label}<input id="${id}" name="${esc(name)}" type="${kind}"${req}${aria}>${help}</div>`;
}

/** Render the operation's form from its schema. Without a schema the form is not offered. */
export function renderOperationForm(kind, schema) {
  const it = INTERACTIONS[kind];
  if (!it) return `<p class="u-error" role="alert">Unknown operation.</p>`;
  if (!schema) return `<div class="u-whatif" data-op="${kind}"><p>${esc(it.intro)}</p><p class="u-muted">This operation becomes available when the engine publishes its input schema.</p></div>`;
  const req = new Set(schema.required || []);
  const fields = Object.entries(schema.properties || {}).map(([name, sub]) => control(name, sub, it.roles[sub["x-unspoken-role"]] || `type-${sub.type || "text"}`, req.has(name))).join("");
  return `<form class="u-whatif" data-op="${kind}" novalidate><p>${esc(it.intro)}</p>${fields}<div class="u-errors" role="alert" aria-live="polite"></div><button type="submit">Run isolated simulation</button></form>`;
}
