/* Explanation slot for the Explain capability (used on Prioritize and Explain). Three product states, chosen by data/research-status.json:
     1  Existing evidence: deterministic facts from the activity record and the actual ranking information.
     2  Approved E0 outputs (deterministic explanation engine).
     3  Approved TRACE E3 outputs.
   States 2 and 3 render ONLY a file that passes validateExplanationFile() AND whose research-status item is approved.
   This module never generates, verifies or rewrites an explanation. It displays approved files as they are.
   The contract is provisional (web/docs/explanation-contract.md); the adapter below is the only code to change
   when the TRACE integration contract arrives. */

import { renderEvidence } from "./evidence-format.js";
import { BAND_LABEL, compareToRange, duration, pct } from "./core.js";

export const CONTRACT_VERSION = "0.1-provisional";
const METHODS = { 2: "E0", 3: "E3" };
const STATUS_KEY = { 2: "explanation_e0", 3: "explanation_trace_e3" };
const STATEMENT_KINDS = new Set(["observed_fact", "reference_statistic"]);
const EVIDENCE_TYPES = new Set(["event", "reference", "documentation", "ranking"]);
const VERIFICATION = new Set(["verified", "unverified", "not_applicable"]);
const EVAL_STATUS = new Set(["frozen_approved", "implemented_not_evaluated", "evaluation_pending",
  "approved_for_integration", "not_supported", "unavailable"]);

// ------------------------------------------------------------------ adapter: contract validation (strict)
const FILE_KEYS = ["contract_version", "method", "algorithm_version", "evaluation_status", "explanations"];
const EXPL_KEYS = ["activity_ref", "verification_status", "ranking_rationale", "verified_statements",
  "sensor_context", "uncertainty_statements", "evidence"];
const STMT_KEYS = ["id", "text", "evidence_ids"];
const EVID_KEYS = ["id", "type", "provenance", "event_index", "t_s"];

function extraKeys(obj, allowed) { return Object.keys(obj).filter((k) => !allowed.includes(k)); }
const isText = (s) => typeof s === "string" && s.trim().length > 0;

/** Returns {ok, errors}. Unknown fields, missing fields, empty text and dangling evidence IDs are all errors. */
export function validateExplanationFile(file, expectedMethod) {
  const errors = [];
  if (!file || typeof file !== "object" || Array.isArray(file)) return { ok: false, errors: ["file is not an object"] };
  for (const k of extraKeys(file, FILE_KEYS)) errors.push(`unknown file field: ${k}`);
  for (const k of FILE_KEYS) if (!(k in file)) errors.push(`missing file field: ${k}`);
  if (file.contract_version !== CONTRACT_VERSION) errors.push(`contract_version must be ${CONTRACT_VERSION}`);
  if (expectedMethod && file.method !== expectedMethod) errors.push(`method must be ${expectedMethod}`);
  if (!isText(file.algorithm_version)) errors.push("algorithm_version must be non-empty text");
  if (!EVAL_STATUS.has(file.evaluation_status)) errors.push("evaluation_status is not a known status");
  if (!Array.isArray(file.explanations)) { errors.push("explanations must be a list"); return { ok: false, errors }; }
  const seen = new Set();
  file.explanations.forEach((e, n) => {
    const at = `explanations[${n}]`;
    if (!e || typeof e !== "object") { errors.push(`${at} is not an object`); return; }
    for (const k of extraKeys(e, EXPL_KEYS)) errors.push(`${at}: unknown field ${k}`);
    for (const k of EXPL_KEYS) if (!(k in e)) errors.push(`${at}: missing field ${k}`);
    if (!isText(e.activity_ref)) errors.push(`${at}: activity_ref must be text`);
    else if (seen.has(e.activity_ref)) errors.push(`${at}: duplicate activity_ref ${e.activity_ref}`);
    seen.add(e.activity_ref);
    if (!VERIFICATION.has(e.verification_status)) errors.push(`${at}: unknown verification_status`);
    const ids = new Set();
    (Array.isArray(e.evidence) ? e.evidence : []).forEach((v, j) => {
      const vat = `${at}.evidence[${j}]`;
      for (const k of extraKeys(v || {}, EVID_KEYS)) errors.push(`${vat}: unknown field ${k}`);
      if (!isText(v && v.id)) errors.push(`${vat}: id must be text`); else ids.add(v.id);
      if (!EVIDENCE_TYPES.has(v && v.type)) errors.push(`${vat}: unknown type`);
      if (!isText(v && v.provenance)) errors.push(`${vat}: provenance must be text`);
      if (v && v.type === "event" && !Number.isInteger(v.event_index)) errors.push(`${vat}: event evidence needs event_index`);
      if (v && "t_s" in v && typeof v.t_s !== "number") errors.push(`${vat}: t_s must be a number`);
    });
    if (!Array.isArray(e.evidence)) errors.push(`${at}: evidence must be a list`);
    for (const field of ["ranking_rationale", "verified_statements", "sensor_context", "uncertainty_statements"]) {
      if (!Array.isArray(e[field])) { errors.push(`${at}: ${field} must be a list`); continue; }
      e[field].forEach((s, j) => {
        const sat = `${at}.${field}[${j}]`;
        const allowed = field === "verified_statements" ? [...STMT_KEYS, "kind"] : STMT_KEYS;
        for (const k of extraKeys(s || {}, allowed)) errors.push(`${sat}: unknown field ${k}`);
        if (!isText(s && s.id)) errors.push(`${sat}: id must be text`);
        if (!isText(s && s.text)) errors.push(`${sat}: text must be non-empty`);
        if (field === "verified_statements" && !STATEMENT_KINDS.has(s && s.kind)) errors.push(`${sat}: unknown kind`);
        if (!Array.isArray(s && s.evidence_ids)) errors.push(`${sat}: evidence_ids must be a list`);
        else for (const id of s.evidence_ids) if (!ids.has(id)) errors.push(`${sat}: evidence ${id} is not in this explanation`);
        if (field !== "uncertainty_statements" && Array.isArray(s && s.evidence_ids) && s.evidence_ids.length === 0)
          errors.push(`${sat}: needs at least one evidence id`);
      });
    }
  });
  return { ok: errors.length === 0, errors };
}

/** Decide which state to show and why. Never upgrades past what research-status and a valid file allow. */
export function resolveState(status, file) {
  const wanted = status.explanationState();
  if (wanted === 1) return { state: 1, reason: "Research status selects existing evidence." };
  const key = STATUS_KEY[wanted];
  if (!status.approved(key)) return { state: 1, fallback: true, reason: `${METHODS[wanted]} is not approved for integration (${status.label(key)}).` };
  if (!file) return { state: 1, fallback: true, reason: `No approved ${METHODS[wanted]} file is available.` };
  const v = validateExplanationFile(file, METHODS[wanted]);
  if (!v.ok) return { state: 1, fallback: true, reason: `The ${METHODS[wanted]} file failed the contract check (${v.errors.length} problems).`, errors: v.errors };
  return { state: wanted, reason: `${METHODS[wanted]} ${file.algorithm_version}, approved for integration.` };
}

// ------------------------------------------------------------------ shared page helpers
/** Load the explanations file only if research status asks for state 2 or 3; any failure falls back to state 1. */
export async function loadExplanationFile(status, cfg, load) {
  const wanted = status.explanationState();
  if (wanted <= 1) return null;
  try { return await load(wanted === 2 ? cfg.explanation.e0_file : cfg.explanation.e3_file); } catch (e) { return null; }
}

/** Context strings shared by every explanation panel. */
export function explanationContext(acts, ev) {
  const m = /(\d+) of (\d+)/.exec((ev && ev.limitations && ev.limitations.documented_steps_with_documented_sensor) || "");
  return { n: acts.length, documented_steps: m ? `${m[1]} of the ${m[2]} documented task steps (tasks 1–8)` : "a few documented task steps" };
}

// ------------------------------------------------------------------ State 1: facts taken directly from the record
/** Deterministic facts from an activity record. Every line is either read from the record or a plain comparison. */
export function existingEvidence(a, ctx) {
  const cmp = compareToRange(a.duration_s, a.typical_duration_range_s);
  const [lo, hi] = a.typical_duration_range_s || [];
  const cmpText = { above: "above", below: "below", within: "within" }[cmp];
  return {
    ranking: [
      `${BAND_LABEL[a.priority_band]}. Number ${a.sample_rank} of ${ctx.n} in this sample, in the order of the existing ranking.`,
      "The ranking uses two inputs only: the documented task and the recorded duration. Sensor events are not an input to this priority.",
    ],
    observed: [
      `Task ${a.task}: ${a.task_title}`,
      `Recorded duration: ${duration(a.duration_s)}.`,
      `${a.n_events} ambient sensor events were recorded during the task.`,
    ],
    reference: [
      cmp === "unavailable"
        ? "No reference duration range is available for this task."
        : `Typical duration for this task: ${duration(lo)} to ${duration(hi)} (10th to 90th percentile of error-free development activities). The recorded duration is ${cmpText} this range.`,
      `In the development data, ${pct(a.band_development_error_rate)} of all activities with this priority had an error annotated by an observer.`,
    ],
    unconfirmed: [
      "Whether an error happened in this activity. The observer's annotation is not shown on this site.",
      `Which task steps were carried out. Only ${ctx.documented_steps} have a documented sensor.`,
      "Anything about the person's health, safety or need for help.",
    ],
  };
}

// ------------------------------------------------------------------ rendering (shared evidence format, evidence-format.js)
const h = (tag, cls, text) => {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text != null) n.textContent = text;
  return n;
};

/** State 1 facts as shared-format items. Ranking inputs stay apart from recorded context, which the ranking never used. */
export function existingItems(activity, ctx) {
  const f = existingEvidence(activity, ctx);
  return [
    ...f.ranking.map((text) => ({ kind: "ranking", text })),
    ...f.observed.map((text) => ({ kind: "observed", text })),
    ...f.reference.map((text) => ({ kind: "computed", text })),
    ...f.unconfirmed.map((text) => ({ kind: "unknown", text })),
  ];
}

/** Items for an approved 0.1-provisional explanation (states 2/3). Text is shown as supplied; never rewritten. */
export function approvedItems(activity, e) {
  const ev = Object.fromEntries(e.evidence.map((v) => [v.id, v]));
  const cites = (s) => s.evidence_ids.map((id) => {
    const v = ev[id];
    return { id, label: `${v.type} · ${v.provenance}`,
      href: v.type === "event" ? `replay.html?activity=${encodeURIComponent(activity.key)}&ev=${v.event_index}` : null };
  });
  const it = (kind, s, qualifiers) => ({ kind, text: s.text, cites: cites(s), qualifiers });
  return [
    ...e.ranking_rationale.map((s) => it("ranking", s)),
    ...e.verified_statements.filter((s) => s.kind === "observed_fact").map((s) => it("observed", s)),
    ...e.sensor_context.map((s) => it("observed", s, ["Context for human review. It did not influence the priority."])),
    ...e.verified_statements.filter((s) => s.kind === "reference_statistic").map((s) => it("computed", s)),
    ...e.uncertainty_statements.map((s) => it("unknown", s)),
  ];
}

/** Render into container. Same four kinds on Prioritize, Explain and Notice. */
export function renderExplanation(container, activity, ctx, resolved, file) {
  container.textContent = "";
  const base = existingItems(activity, ctx);
  let items = base;
  if (resolved.state !== 1) {
    const e = file.explanations.find((x) => x.activity_ref === activity.key);
    if (!e) container.appendChild(h("p", "state state--unavailable", "No approved explanation exists for this activity."));
    // ranking facts and the fixed limits always stay; approved statements are added, never substituted
    items = e ? [...base.filter((i) => i.kind === "ranking"), ...approvedItems(activity, e), ...base.filter((i) => i.kind === "unknown")]
      : base.filter((i) => i.kind === "ranking" || i.kind === "unknown");
  }
  renderEvidence(container, items);
  const m = h("p", "xp__method");
  m.textContent = resolved.state === 1
    ? `Method: existing evidence only. These are facts read from the record and plain comparisons, not a generated explanation.${resolved.fallback ? ` ${resolved.reason}` : ""}`
    : `Method: ${file.method}, version ${file.algorithm_version}. ${resolved.reason}`;
  container.appendChild(m);
}
