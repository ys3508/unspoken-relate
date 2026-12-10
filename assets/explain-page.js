/* Explain page: "Why this one?" Four evidence cards for one activity of the review list.
   ?activity=rNN opens that activity (the link from Prioritize carries it); without it, the first in the order.
   Reads data/research-status.json, data/evidence.json, data/review-sample.json and data/task-proportions.json
   (development-set proportions per task, exported by web/scripts/export_task_proportions.py). Never writes an
   explanation: every line is read from the record, a plain comparison, or a fixed statement. */
import { loadJSON, makeStatus, showState, duration, compareToRange } from "./core.js";
import { resolveState, renderExplanation, loadExplanationFile, explanationContext } from "./explain.js";
import { fillDisplayStatus } from "./status-labels.js";

const $ = (id) => document.getElementById(id);
const h = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; };
const CMP = { within: "Within reference range", below: "Shorter than usual", above: "Longer than usual", unavailable: "No usual range for this task" };
export const HIGHEST = "This task had the highest observed error proportion among the eight studied task types in the development data.";

/** The card data for one activity. Pure, so the tests can check it. */
export function cardFacts(a, props) {
  const t = props.tasks[String(a.task)];
  const cmp = compareToRange(a.duration_s, a.typical_duration_range_s);
  return {
    first: a.sample_rank === 1,
    rankTitle: a.sample_rank === 1 ? "Why this appears first" : `Why this is number ${a.sample_rank} in the order`,
    duration: duration(a.duration_s), events: a.n_events, cmp, cmpLabel: CMP[cmp],
    share: t ? `${t.with_error} / ${t.n}` : null, shareFoot: t ? `${t.with_error}/${t.n}` : null,
    highest: !!t && Object.keys(props.tasks).length === 8 && props.highest_task.includes(String(a.task)),
  };
}

/** Where each card's content comes from: observed in the record, computed with a fixed rule, or unknown. */
export const CARD_SOURCE = { rec: "Observed", cmp: "Computed", rank: "Computed", unk: "Unknown" };
function card(cls, title, big, small) {
  const c = h("article", `xcard xcard--${cls}`);
  const src = CARD_SOURCE[cls];
  if (src) c.append(h("span", `xsrc xsrc--${src.toLowerCase()}`, src));
  c.append(h("h3", "xcard__t", title));
  if (big instanceof Node) c.append(big); else c.append(h("p", "xcard__big", big));
  for (const s of small) c.append(s instanceof Node ? s : h("p", "xcard__s", s));
  return c;
}

function rangeBar(a) {
  const [lo, hi] = a.typical_duration_range_s || [];
  const wrap = h("div", "xcard__range");
  if (lo == null) return wrap;
  const max = Math.max(hi, a.duration_s) * 1.15, x = (s) => `${(100 * s / max).toFixed(2)}%`;
  const bar = h("div", "durbar");
  bar.setAttribute("role", "img");
  bar.setAttribute("aria-label", `Recorded ${duration(a.duration_s)}; usual duration range ${duration(lo)} to ${duration(hi)}`);
  const r = h("span", "durbar__range"); r.style.left = x(lo); r.style.width = `calc(${x(hi)} - ${x(lo)})`;
  const m = h("span", "durbar__mark"); m.style.left = x(a.duration_s);
  bar.append(r, m);
  wrap.append(bar, h("p", "xcard__s xcard__usual", `Usual range ${duration(lo)}–${duration(hi)}`));
  return wrap;
}

const recLink = (a) => { const p = h("p", "xq__link"); const l = h("a", "btn btn--ghost btn--sm", "See the recorded events"); l.href = `replay.html?activity=${encodeURIComponent(a.key)}`; l.id = "why-record-top"; p.append(l); return p; };

function render(a, acts, props, ctx, resolved, file) {
  const f = cardFacts(a, props);
  $("why-name").textContent = a.task_title.replace(/\.$/, "");
  const body = $("why-body");
  body.textContent = "";
  const inputs = h("p", "xcard__s"); inputs.append(h("strong", null, "Ranking inputs:"), document.createTextNode(" Task type and duration."));
  const rankSmall = ["Development data · Activities with observer-recorded errors", inputs, "Sensor events were not used to rank this item."];
  if (f.highest) rankSmall.push(h("p", "xcard__s xcard__note", HIGHEST));
  const lead = f.first ? "This activity ranks first based on its task type and recorded duration" : `This activity is number ${a.sample_rank} in the order based on its task type and recorded duration`;
  const leadLine = f.cmp === "within"
    ? `${lead}, even though its duration falls within the usual reference range. Being within that range does not establish that an activity was completed without error.`
    : `${lead}.`;
  const foot = f.shareFoot
    ? `The ${f.shareFoot} statistic describes development activities, not this individual's probability of error. It does not explain how much each input contributed to this ranking.` : "";
  const q = (cls, title, ...kids) => { const s = h("section", `xq xq--${cls}`); s.append(h("h2", "xq__t", title), ...kids.filter(Boolean)); return s; };
  const higher = f.first || a.priority_band === "review_first";
  body.append(
    q("know", "What we know",
      card("rec", "What was recorded", f.duration, [`Recorded duration · ${f.events} sensor events`]),
      card("cmp", "Compared with usual", rangeBar(a), [f.cmpLabel]),
      recLink(a)),
    q("rank", higher ? "Why it ranks higher" : "Why it ranks where it does",
      card("rank", f.rankTitle, f.share || "—", rankSmall),
      h("p", "xq__s", leadLine), foot && h("p", "xq__s xq__foot", foot)),
    q("unk", "What we don't know",
      card("unk", "What we cannot tell", h("p", "xcard__big xcard__big--text", "Whether this particular activity contained an error."), ["Repeated daily use at home has not been evaluated."]),
      h("p", "xq__s", "In the laboratory study, each participant performed a given task once. We have not established whether this ranking remains useful when the same person repeats similar activities across days at home.")),
  );
  $("why-record").href = `replay.html?activity=${encodeURIComponent(a.key)}`;
  renderExplanation($("why-panel"), a, ctx, resolved, file);
  const pick = $("why-pick"); if (pick) pick.value = a.key;
}

async function main() {
  fillDisplayStatus();
  const body = $("why-body");
  let cfg, ev, sample, props;
  try {
    [cfg, ev, sample, props] = await Promise.all([loadJSON("data/research-status.json"), loadJSON("data/evidence.json"),
      loadJSON("data/review-sample.json"), loadJSON("data/task-proportions.json")]);
  } catch (e) { showState(body, "error", `The review data could not be loaded. ${e.message}.`); return; }
  const status = makeStatus(cfg);
  const file = await loadExplanationFile(status, cfg, loadJSON);
  const resolved = resolveState(status, file);
  const acts = (sample.activities || []).slice().sort((x, y) => x.sample_rank - y.sample_rank);
  const ctx = explanationContext(acts, ev);
  const key = new URLSearchParams(location.search).get("activity");
  const a = (key && acts.find((x) => x.key === key)) || acts[0];
  if (key && !acts.find((x) => x.key === key)) showState(body, "error", `There is no activity "${key}" in the review list.`);
  const pick = $("why-pick");
  for (const x of acts) { const o = h("option", null, `${String(x.sample_rank).padStart(2, "0")} · ${x.task_title.replace(/\.$/, "")}`); o.value = x.key; pick.append(o); }
  pick.addEventListener("change", () => {
    const next = acts.find((x) => x.key === pick.value);
    history.replaceState(null, "", `explain.html?activity=${encodeURIComponent(next.key)}`);
    render(next, acts, props, ctx, resolved, file);
  });
  if (!key || acts.find((x) => x.key === key)) render(a, acts, props, ctx, resolved, file);
}

if (typeof document !== "undefined") main();
