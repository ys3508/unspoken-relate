/* Shared evidence presentation for Notice, Prioritize and Explain.
   Four kinds of information, always kept apart and always labelled:
     ranking   actual ranking inputs and model-supported attribution (only what the ranking used)
     observed  observed or annotated evidence from the record
     computed  computed comparisons (reference ranges, rates)
     unknown   unknown or unconfirmed information
   A statement is one block: its text, its citations and its qualifiers are rendered together, in full.
   Nothing here truncates, collapses or hides a qualifier, and nothing here writes a statement of its own about
   a sensor or a task step. TRACE output is displayed exactly as the frozen renderer produced it.
   This is presentation only. It is not a research method, and its tests are not clinical or human-subject validation. */

export const KINDS = {
  ranking: { label: "Why this appears first", sub: "What the ranking actually used" },
  observed: { label: "What was recorded", sub: "Observed or marked in the record" },
  computed: { label: "Compared with usual", sub: "Computed comparison with a reference" },
  unknown: { label: "What we cannot tell", sub: "Unknown or cannot be confirmed" },
};
export const KIND_ORDER = ["ranking", "observed", "computed", "unknown"];
export const CONTEXT_NOTE = "Recorded context below was not an input to the ranking.";
export const FINAL_MESSAGE = "Unspoken defines not only what it can infer, but what it is not allowed to infer.";

// ------------------------------------------------------------------ TRACE (frozen trace-display/1, synthetic-only contract)
// Sentence types of the frozen renderer, mapped to a kind. The text itself is never changed.
export const TRACE_KIND = {
  RANK_REASON: "ranking", RANK_DURATION_EFFECT: "ranking",
  TASK_IS: "observed", DURATION_IS: "observed", SENSOR_COUNT_IS: "observed", ORDER_OBSERVED: "observed",
  GAP_IS: "observed", REPEAT_OBSERVED: "observed", STEP_HAS_SENSOR: "observed", STEP_HAS_NO_SENSOR: "observed",
  DURATION_COMPARED_TO_TYPICAL: "computed", TASK_ERROR_RATE: "computed", SILENCE_IS_COMMON: "computed",
  SENSOR_NOT_RECORDED: "unknown", CANNOT_CONFIRM_STEP: "unknown", FIXED: "unknown",
};
export const TRACE_QUALIFICATION = "Ranking uses task and duration only. Sensor context did not affect the ranking. "
  + "An activity not ranked high is not confirmed to be fine. These are sensor records, not observations of the person.";
const TRACE_KEYS = ["version", "origin", "status", "selector", "sentences", "evidence", "qualification", "abstention"];
const ID = /^[a-f0-9]{6}:[0-9]{2,}$/;

/** Strict check of a trace-display/1 object. Anything unexpected is refused, never repaired. */
export function validateTraceDisplay(d) {
  const errors = [];
  if (!d || typeof d !== "object" || Array.isArray(d)) return { ok: false, errors: ["not an object"] };
  for (const k of Object.keys(d)) if (!TRACE_KEYS.includes(k)) errors.push(`unknown field ${k}`);
  for (const k of TRACE_KEYS) if (!(k in d)) errors.push(`missing field ${k}`);
  if (d.version !== "trace-display/1") errors.push("version must be trace-display/1");
  if (!["ok", "parse_failure", "empty"].includes(d.status)) errors.push("unknown status");
  if (d.qualification !== TRACE_QUALIFICATION) errors.push("qualification differs from the frozen text");
  if (d.abstention !== null && d.abstention !== "No substantive verified explanation.") errors.push("unknown abstention");
  const ev = new Set();
  for (const [i, e] of (Array.isArray(d.evidence) ? d.evidence : []).entries()) {
    if (!e || !ID.test(e.id)) errors.push(`evidence[${i}]: bad id`); else ev.add(e.id);
    if (typeof (e && e.limitation) !== "string" || !e.limitation.trim()) errors.push(`evidence[${i}]: limitation required`);
  }
  if (!Array.isArray(d.sentences)) errors.push("sentences must be a list");
  else d.sentences.forEach((s, i) => {
    if (!s || !(s.type in TRACE_KIND)) errors.push(`sentences[${i}]: unknown type`);
    if (typeof (s && s.text) !== "string" || !s.text.trim()) errors.push(`sentences[${i}]: text required`);
    for (const id of (s && s.ids) || []) if (!ev.has(id)) errors.push(`sentences[${i}]: cites unknown evidence ${id}`);
  });
  if (d.status === "ok" && d.abstention !== null) errors.push("ok output cannot abstain");
  if (d.status !== "ok" && (d.sentences || []).length) errors.push("a failed or empty output carries no sentences");
  return { ok: errors.length === 0, errors };
}

/** trace-display/1 → items. Each sentence keeps its exact text, its citations, and the limitations of the evidence
    it cites, as qualifiers in the same block. The panel-level qualification and any abstention are returned whole. */
export function traceToItems(d) {
  const v = validateTraceDisplay(d);
  if (!v.ok) return { ok: false, errors: v.errors, items: [], qualifiers: [], abstention: null };
  const byId = Object.fromEntries(d.evidence.map((e) => [e.id, e]));
  const items = d.sentences.map((s) => ({
    kind: TRACE_KIND[s.type],
    source: s.type,
    text: s.text,
    cites: s.ids.map((id) => ({ id, label: `${byId[id].type} · ${byId[id].source}${byId[id].n === null ? "" : ` · n=${byId[id].n}`}` })),
    qualifiers: [...new Set(s.ids.map((id) => byId[id].limitation))],
  }));
  return { ok: true, errors: [], items, qualifiers: [d.qualification], abstention: d.abstention };
}

// ------------------------------------------------------------------ grouping and rendering
/** Items grouped by kind, in display order. Empty kinds are left out unless listed in `keepEmpty`. */
export function groupItems(items, order = KIND_ORDER, keepEmpty = []) {
  return order.map((kind) => ({ kind, items: items.filter((i) => i.kind === kind) }))
    .filter((g) => g.items.length || keepEmpty.includes(g.kind));
}

const h = (tag, cls, text) => {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text != null) n.textContent = text;
  return n;
};

/** One statement block: text, then citations, then qualifiers, all in one element. */
export function renderItem(item) {
  const li = h("li", `evi evi--${item.kind}`);
  li.dataset.kind = item.kind;
  if (item.source) li.dataset.source = item.source;
  const text = h("p", "evi__text");
  if (item.node) text.appendChild(item.node); else text.textContent = item.text;
  li.appendChild(text);
  if (item.cites && item.cites.length) {
    const c = h("p", "evi__cites");
    c.appendChild(h("span", "evi__cites-h", "Evidence: "));
    item.cites.forEach((x, i) => {
      const el = x.href ? h("a", "evi__cite", x.id) : h("span", "evi__cite", x.id);
      if (x.href) el.href = x.href;
      el.title = x.label || "";
      el.setAttribute("aria-label", `${x.id}${x.label ? `, ${x.label}` : ""}`);
      c.appendChild(el);
      if (i < item.cites.length - 1) c.appendChild(document.createTextNode(" "));
    });
    li.appendChild(c);
  }
  for (const q of item.qualifiers || []) li.appendChild(h("p", "evi__qual", q));
  return li;
}

/** Render items into container, grouped by kind. Options:
    order, keepEmpty, emptyText{kind:text}, qualifiers (panel-level, rendered in full after the groups),
    abstention (text), contextNote (shown under "Ranking inputs" when recorded context follows). */
export function renderEvidence(container, items, opts = {}) {
  const groups = groupItems(items, opts.order, opts.keepEmpty);
  const wrap = h("div", "evf");
  const hasContext = items.some((i) => i.kind === "observed");
  for (const g of groups) {
    const sec = h("section", `evg evg--${g.kind}`);
    sec.dataset.kind = g.kind;
    const head = h("h4", "evg__h");
    head.append(h("span", "evg__tag", KINDS[g.kind].label), h("span", "evg__sub", KINDS[g.kind].sub));
    sec.appendChild(head);
    if (g.kind === "ranking" && hasContext && opts.contextNote !== false) sec.appendChild(h("p", "evg__note", opts.contextNote || CONTEXT_NOTE));
    if (g.items.length) {
      const ul = h("ul", "evg__list");
      g.items.forEach((i) => ul.appendChild(renderItem(i)));
      sec.appendChild(ul);
    } else sec.appendChild(h("p", "evg__empty", (opts.emptyText && opts.emptyText[g.kind]) || "Nothing to show."));
    wrap.appendChild(sec);
  }
  if (opts.abstention) wrap.appendChild(h("p", "evf__abstain", opts.abstention));
  for (const q of opts.qualifiers || []) wrap.appendChild(h("p", "evf__qual", q));
  container.appendChild(wrap);
  return wrap;
}
