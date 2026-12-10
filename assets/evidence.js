/* Evidence Lab: reading-depth tabs, overview, interactive LLM comparison, detail tables.
   Every number comes from data/evidence.json (frozen aggregates) and is shown with its interval.
   Wording rules: inconclusive differences are never called equivalence, and no cause is claimed for a difference. */
import { loadJSON, makeStatus, showState, pct, ci, num, ciNum, signed, ciSigned } from "./core.js";
import { DISPLAY_STATUS, fillDisplayStatus } from "./status-labels.js";

const $ = (id) => document.getElementById(id);

// ---------------------------------------------------------------- tabs (WAI-ARIA tabs pattern, manual activation)
function tabs() {
  const list = [...document.querySelectorAll('.depths [role="tab"]')];
  const select = (tab, focus) => {
    list.forEach((t) => {
      const on = t === tab;
      t.setAttribute("aria-selected", String(on));
      t.tabIndex = on ? 0 : -1;
      $(t.getAttribute("aria-controls")).hidden = !on;
    });
    if (focus) tab.focus();
    history.replaceState(null, "", `#${tab.id.replace("tab-", "")}`);
  };
  list.forEach((t, i) => {
    t.addEventListener("click", () => select(t));
    t.addEventListener("keydown", (e) => {
      const k = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: list.length - 1 }[e.key];
      if (k === undefined) return;
      e.preventDefault();
      select(list[(k + list.length) % list.length], true);
    });
  });
  const fromHash = list.find((t) => `#${t.id.replace("tab-", "")}` === location.hash);
  if (fromHash) select(fromHash);
  window.addEventListener("hashchange", () => {   // back/forward or an edited URL on the same page
    const t = list.find((x) => `#${x.id.replace("tab-", "")}` === location.hash);
    if (t) select(t);
  });
  document.querySelectorAll('a[href="#full"], a[href="#2min"], a[href="#30s"]').forEach((a) =>
    a.addEventListener("click", (e) => { e.preventDefault(); select($(`tab-${a.getAttribute("href").slice(1)}`), true); }));
}

// ---------------------------------------------------------------- overview (30 seconds)
function overview(ev, lg) {
  const A = ev.studyA, B = ev.studyB, L = ev.llm.primary_302;
  const m0 = A.headline_M0, al = A.headline_M0_alerts, bands = A.review_bands;
  const items = [
    ["A timer catches about one error in four, during the task.",
      `A per-task timer detected ${pct(m0.value, 1)} ${ci(m0.ci95, 1)} of errors while the task was under way, at ${al.value.toFixed(1)} unmatched alerts per 100 error-free activities. About ${pct(A.methods_at_10.rows[0][6])} were missed.`],
    ["Ranking finished activities helps decide where to look first.",
      `Ranked by task and duration, ${pct(bands.review_first.rate)} ${ci(bands.review_first.ci95)} of the top tenth had an annotated error, against ${pct(bands.routine.rate)} ${ci(bands.routine.ci95)} of the bottom 70%.`],
    ["Sensor-based machine learning showed no conclusive advantage.",
      `Against task and duration, the sensor model's ranking differed by ${signed(A.S2_M2_minus_task_duration.value)} AUROC ${ciSigned(A.S2_M2_minus_task_duration.ci95)}. The interval includes zero: this is inconclusive, not evidence that they are equivalent.`],
    ["A general-purpose LLM ranked worse than the trained baseline.",
      `On ${L.n_activities} held-out activities, zero-shot LLM conditions reached AUROC ${num(L.auroc.LLM_A.value, 2)}, ${num(L.auroc.LLM_B.value, 2)} and ${num(L.auroc.LLM_C.value, 2)}, against ${num(L.auroc.task_plus_duration.value, 2)} ${ciNum(L.auroc.task_plus_duration.ci95, 2)} for the trained task-and-duration baseline.`],
    ["Anticipating a prompt mostly failed.",
      `The selected method anticipated ${pct(B.headline_P1.value, 1)} ${ci(B.headline_P1.ci95, 1)} of observers' first prompts, and all ${B.counts.hits} of its hits were in one task.`],
    ["The sensors cannot see most task steps.",
      `${ev.limitations.documented_steps_with_documented_sensor.replace(" (tasks 1-8)", "")}. A missing sensor event cannot show that a step was skipped.`],
  ];
  // Longitudinal household study (separate data, separate file); only when its aggregates are approved and loaded.
  if (lg) {
    const d = lg.primary.interval_score;
    items.unshift(["Personal reference ranges better fit an individual's daily activity patterns.",
      `In ${lg.households} older-adult households, the paired interval-score difference (personal minus population, prespecified primary) was ${signed(d.diff, 3)} ${ciSigned(d.ci95, 3)} (personal ${d.m1.toFixed(3)} vs population ${d.m0.toFixed(3)}); all ${lg.primary.households_point_estimate_favouring_personal} household point estimates favoured the personal reference. Separate household data, the basis for Notice.`]);
  }
  const ol = $("overview");
  ol.textContent = "";
  for (const [h, p] of items) {
    const li = document.createElement("li");
    li.innerHTML = "<h3></h3><p></p>";
    li.querySelector("h3").textContent = h;
    li.querySelector("p").textContent = p;
    ol.appendChild(li);
  }
}

// ---------------------------------------------------------------- LLM comparison panel (2 minutes)
const METHOD = {
  task_plus_duration: {
    name: "Trained statistical baseline", kind: "trained",
    inputs: ["The documented task", "The full recorded duration"],
    training: "Gradient-boosted trees fitted on labelled development activities. Out-of-sample on held-out participants.",
  },
  LLM_A: {
    name: "LLM-A", kind: "zeroshot",
    inputs: ["The documented task", "The full recorded duration, in seconds"],
    training: "No training and no labelled examples (zero-shot). Frozen prompt. Returns a score from 0 to 100.",
  },
  LLM_B: {
    name: "LLM-B", kind: "zeroshot",
    inputs: ["The documented task", "Every ambient sensor event with its time from task start (no separate duration line)"],
    training: "No training and no labelled examples (zero-shot). Frozen prompt. Returns a score from 0 to 100.",
  },
  LLM_C: {
    name: "LLM-C", kind: "zeroshot",
    inputs: ["The documented task", "The documented task steps", "The documented sensor map", "Every ambient sensor event with its time"],
    training: "No training and no labelled examples (zero-shot). Frozen prompt. Also lists steps it cannot confirm.",
  },
};
const ORDER = ["task_plus_duration", "LLM_A", "LLM_B", "LLM_C"];

function forest(data, sel) {
  const W = 560, rowH = 44, top = 14, left = 200, right = 64, H = top + ORDER.length * rowH + 34;
  const lo = 0.45, hi = 0.85, x = (v) => left + (W - left - right) * (v - lo) / (hi - lo);
  const rows = ORDER.map((k, i) => {
    const a = data.auroc[k], y = top + i * rowH + rowH / 2;
    return `<g class="${k === sel ? "is-sel" : ""}">
      <text class="row-label" x="0" y="${y + 4}">${METHOD[k].name}</text>
      <line class="ci-line" x1="${x(a.ci95[0])}" x2="${x(a.ci95[1])}" y1="${y}" y2="${y}"/>
      <circle class="pt" cx="${x(a.value)}" cy="${y}" r="6"/>
      <text x="${x(a.ci95[1]) + 8}" y="${y + 4}">${num(a.value)}</text></g>`;
  }).join("");
  const ticks = [0.5, 0.6, 0.7, 0.8].map((v) => `<g class="tick"><line class="axis" x1="${x(v)}" x2="${x(v)}" y1="${top}" y2="${H - 30}"/><text x="${x(v)}" y="${H - 12}" text-anchor="middle">${v.toFixed(1)}</text></g>`).join("");
  const desc = ORDER.map((k) => `${METHOD[k].name}: AUROC ${num(data.auroc[k].value)}, 95% CI ${ciNum(data.auroc[k].ci95)}`).join("; ");
  return `<svg class="forest" viewBox="0 0 ${W} ${H}" role="img" aria-label="AUROC with 95% intervals on ${data.n_activities} held-out activities. ${desc}. 0.5 is chance.">
    ${ticks}<line class="ref" x1="${x(0.5)}" x2="${x(0.5)}" y1="${top}" y2="${H - 30}"/>${rows}
    <text x="${left}" y="${H}" >AUROC (0.5 = chance)</text></svg>`;
}

function llmPanel(ev, status) {
  const P = ev.llm.primary_302, X = ev.llm.extension_460;
  const ext = $("llm-ext");
  if (!status.approved("llm_extension_460")) ext.closest("label").hidden = true;
  const draw = () => {
    const sel = document.querySelector('input[name="llm"]:checked').value;
    const data = ext.checked ? X : P;
    const m = METHOD[sel];
    $("llm-desc").innerHTML = `
      <p style="margin:18px 0 0"><span class="llm__kind llm__kind--${m.kind}">${m.kind === "trained" ? "Trained on development data" : "Zero-shot, general-purpose LLM"}</span></p>
      <ul class="llm__inputs">
        <li><b>Inputs</b><span>${m.inputs.join("; ")}</span></li>
        <li><b>Training</b><span>${m.training}</span></li>
        ${m.kind === "zeroshot" ? `<li><b>Model</b><span><code>${ev.llm.model}</code>, frozen prompt (${ev.llm.inputs_source.split(" (")[0]})</span></li>` : ""}
      </ul>`;
    $("llm-plot").innerHTML = forest(data, sel);
    let diff;
    if (sel === "task_plus_duration") {
      diff = `The trained baseline ranked best. Every LLM condition scored lower, and each difference's 95% interval excludes zero (${data.n_activities} activities).`;
    } else {
      const d = data.paired_auroc[`${sel} - task_plus_duration`];
      diff = `${m.name} minus the trained baseline: ${signed(d.diff)} AUROC ${ciSigned(d.ci95)}. The interval excludes zero: ${m.name} ranked worse on these activities.`;
      if (sel === "LLM_C") {
        const cb = data.paired_auroc["LLM_C - LLM_B"];
        const inc = cb.ci95[0] <= 0 && cb.ci95[1] >= 0;
        diff += ` Against LLM-B, adding the steps and sensor map changed AUROC by ${signed(cb.diff)} ${ciSigned(cb.ci95)}${inc ? ": inconclusive, so no effect of the added context is claimed" : "; no cause for this difference is claimed"}.`;
      }
      if (sel === "LLM_B") {
        const ba = data.paired_auroc["LLM_B - LLM_A"];
        diff += ` Against LLM-A: ${signed(ba.diff)} ${ciSigned(ba.ci95)}, inconclusive.`;
      }
    }
    $("llm-diff").textContent = diff;
    $("llm-source").textContent = ext.checked
      ? `Logged extension: ${X.n_activities} activities, ${X.n_error_positive} with an annotated error. Not independent validation; the ${P.n_activities}-activity result is primary. Source: docs/final-results.md §5.1.`
      : `Prespecified primary comparison: ${P.n_activities} held-out activities, ${P.n_error_positive} with an annotated error. Source: docs/final-results.md §5.1.`;
  };
  document.querySelectorAll('input[name="llm"]').forEach((r) => r.addEventListener("change", draw));
  ext.addEventListener("change", draw);
  draw();
}

// ---------------------------------------------------------------- detail tables (full detail)
function table(container, caption, head, rows, headRow) {
  const t = document.createElement("table");
  t.className = "dtable";
  t.innerHTML = `<caption>${caption}</caption><thead><tr>${head.map((h) => `<th scope="col">${h}</th>`).join("")}</tr></thead>`;
  const tb = document.createElement("tbody");
  rows.forEach((r, i) => {
    const tr = document.createElement("tr");
    if (headRow === i) tr.className = "is-head";
    r.forEach((c, j) => { const td = document.createElement(j ? "td" : "th"); if (!j) td.scope = "row"; td.textContent = c; tr.appendChild(td); });
    tb.appendChild(tr);
  });
  t.appendChild(tb);
  container.textContent = "";
  container.appendChild(t);
}

function details(ev) {
  const A = ev.studyA, B = ev.studyB;
  $("sa-pop").textContent = `Held-out: ${A.counts.positives} activities with an annotated error, ${A.counts.error_free} without, ${A.counts.persons} people.`;
  table($("sa-table"), "Study A, held-out, budget 10 unmatched alerts per 100",
    ["Method", "What it reads", "Sensitivity [95% CI]", "Achieved alerts / 100", "Missed"],
    A.methods_at_10.rows.map(([id, fam, d, s, c, al, miss]) => [`${id}${id === "M0" ? " (headline)" : ""}`, d, `${num(s)} ${ciNum(c)}`, al.toFixed(1), pct(miss)]), 0);
  $("sa-source").textContent = `Source: ${A.methods_at_10.source}. Achieved burden is reported, not corrected. Median detection delay of the headline timer: ${A.counts.median_detection_delay_s} s.`;
  const ul = $("sa-claims");
  [[`Timeliness (S1): M3 minus M1 on detections within 60 s`, A.S1_M3_minus_M1_F60],
   [`Retrospective sensor advantage (S2): M2 minus task prior, AUROC`, A.S2_M2_minus_task_prior],
   [`Retrospective sensor advantage (S2): M2 minus task and duration, AUROC`, A.S2_M2_minus_task_duration]].forEach(([t, r]) => {
    const li = document.createElement("li");
    li.textContent = `${t}: ${signed(r.value)} ${ciSigned(r.ci95)}. Not supported; the interval includes zero.`;
    ul.appendChild(li);
  });
  const au = A.review_auroc_task_duration;
  $("rr-auroc").textContent = `Its AUROC on the ${A.review_population.activities} held-out activities: ${num(au.value)} ${ciNum(au.ci95)}.`;
  table($("rr-table"), "Held-out activities with an annotated error, by part of the review order",
    ["Part of the order", "Activities", "With annotated error", "Share [95% CI]"],
    ["review_first", "review_next", "routine"].map((k) => { const b = A.review_bands[k]; return [b.label, String(b.n), String(b.n_error), `${pct(b.rate)} ${ci(b.ci95)}`]; }));
  $("sb-pop").textContent = `Held-out: ${B.counts.prompted} prompted and ${B.counts.unprompted} unprompted activities, ${B.counts.persons} people.`;
  table($("sb-table"), "Study B, held-out, budget 10 unmatched alerts per 100",
    ["Method", "What it reads", "Sensitivity [95% CI]", "Achieved alerts / 100"],
    B.methods_at_10.rows.map(([id, fam, d, s, c, al]) => [`${id}${id === "P1" ? " (headline)" : ""}`, d, `${num(s)} ${ciNum(c)}`, al.toFixed(1)]), 1);
  $("sb-source").textContent = `Source: ${B.methods_at_10.source}. All ${B.counts.hits} hits of the headline method were in task 9 (${B.counts.task9_hits} of ${B.counts.task9_prompted} prompted there); every other task had none. Sensor methods P2 and P3 minus P1: ${signed(B.P2_minus_P1_full.value)} ${ciSigned(B.P2_minus_P1_full.ci95)} and ${signed(B.P3_minus_P1_full.value)} ${ciSigned(B.P3_minus_P1_full.ci95)}; no advantage is claimed.`;
  const P = ev.llm.primary_302, X = ev.llm.extension_460;
  table($("llm-table"), "AUROC [95% CI] and paired differences",
    ["", `Primary, ${P.n_activities} activities`, `Extension, ${X.n_activities} activities`],
    [...ORDER.map((k) => [METHOD[k].name, `${num(P.auroc[k].value)} ${ciNum(P.auroc[k].ci95)}`, `${num(X.auroc[k].value)} ${ciNum(X.auroc[k].ci95)}`]),
     ...Object.keys(P.paired_auroc).map((k) => [k.replace(/_/g, "-").replace("task-plus-duration", "baseline").replace("LLM-", "LLM-"),
       `${signed(P.paired_auroc[k].diff)} ${ciSigned(P.paired_auroc[k].ci95)}`, `${signed(X.paired_auroc[k].diff)} ${ciSigned(X.paired_auroc[k].ci95)}`])]);
  $("audit-steps").textContent = `${ev.limitations.documented_steps_with_documented_sensor}. Silence from a sensor cannot show that a step was skipped.`;
  const neg = $("neg-list");
  [`No sensor method showed a conclusive advantage over task-and-time baselines, online or retrospectively. ${ev.limitations.holdout_inconclusive}`,
   `The timer missed about ${pct(A.methods_at_10.rows[0][6])} of errors during the task.`,
   `Prompt anticipation reached ${pct(B.headline_P1.value, 1)} ${ci(B.headline_P1.ci95, 1)}, all of it in one task.`,
   `Every zero-shot LLM condition ranked worse than the trained baseline.`,
   `The time-only model scored above the headline timer on held-out data; the frozen rule kept the timer as the headline.`]
    .forEach((t) => { const li = document.createElement("li"); li.textContent = t; neg.appendChild(li); });
  const safety = $("limits-safety");
  ["unflagged_is_not_error_free", "prompt_is_not_need", "observer_had_video"].forEach((k) => {
    const li = document.createElement("li"); li.textContent = ev.limitations[k]; safety.appendChild(li);
  });
  ["Nothing here detects falls or emergencies, or tells anyone that a person is safe.",
   "The activities are scripted tasks in a research apartment, not continuous monitoring of someone's home.",
   "No result is clinically validated, and no result concerns a diagnosis."].forEach((t) => { const li = document.createElement("li"); li.textContent = t; safety.appendChild(li); });
}

// ---------------------------------------------------------------- folds, expand-all, copy
/** Open every closed <details> around the element a link points to, so anchors into folded evidence work. */
function openTarget() {
  const id = decodeURIComponent(location.hash.slice(1));
  const t = id && document.getElementById(id);
  if (!t) return;
  for (let d = t.closest("details"); d; d = d.parentElement && d.parentElement.closest("details")) d.open = true;
  if (t.tagName === "DETAILS") t.open = true;
  t.scrollIntoView({ block: "start" });
}
function expandAll() {
  const btn = $("expand-all");
  if (!btn) return;
  const all = () => [...document.querySelectorAll("main details")];
  const sync = () => {
    const open = all().every((d) => d.open);
    btn.setAttribute("aria-expanded", String(open));
    btn.textContent = open ? "Collapse all" : "Expand all";
  };
  btn.addEventListener("click", () => {
    const open = btn.getAttribute("aria-expanded") !== "true";
    all().forEach((d) => { d.open = open; });
    sync();
  });
  all().forEach((d) => d.addEventListener("toggle", sync));
}
function copyButtons() {
  document.querySelectorAll("pre.repro__cmd").forEach((pre) => {
    const b = document.createElement("button");
    b.type = "button"; b.className = "copy-btn"; b.textContent = "Copy";
    b.setAttribute("aria-label", "Copy the commands");
    const note = document.createElement("span"); note.className = "visually-hidden"; note.setAttribute("aria-live", "polite");
    b.addEventListener("click", async () => {
      try { await navigator.clipboard.writeText(pre.innerText.trim()); b.textContent = "Copied"; note.textContent = "Commands copied."; }
      catch (e) { b.textContent = "Select and copy"; note.textContent = "Copying is not available; select the text instead."; }
      setTimeout(() => { b.textContent = "Copy"; }, 2000);
    });
    pre.before(b, note);
  });
}

async function main() {
  fillDisplayStatus();
  expandAll();
  copyButtons();
  openTarget();
  window.addEventListener("hashchange", openTarget);
  tabs();
  let ev, cfg;
  try { [ev, cfg] = await Promise.all([loadJSON("data/evidence.json"), loadJSON("data/research-status.json")]); }
  catch (e) {
    ["overview", "llm-plot", "sa-table"].forEach((id) => showState($(id), "error", `The results could not be loaded. ${e.message}.`));
    return;
  }
  const status = makeStatus(cfg);
  if (!status.approved("holdout_results")) {
    ["overview", "llm-plot", "sa-table"].forEach((id) => showState($(id), "unavailable", "These results are not available."));
    return;
  }
  let lg = null;
  if (status.approved("longitudinal_results")) { try { lg = await loadJSON("data/longitudinal-results.json"); } catch (e) { lg = null; } }
  overview(ev, lg);
  llmPanel(ev, status);
  details(ev);
  $("trace-status").textContent = `Status: ${DISPLAY_STATUS.trace}`;
  const e0 = $("e0-status"); if (e0) e0.textContent = DISPLAY_STATUS.e0.toLowerCase();
  document.querySelectorAll("[data-status]").forEach((el) => { el.textContent = `${el.dataset.prefix || ""}${status.label(el.dataset.status)}`; });
}

main();
