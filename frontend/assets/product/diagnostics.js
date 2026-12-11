// Developer diagnostics (optional): the generic per-endpoint workbench from the first live
// integration (cc0441b), kept for contract inspection. It is not the product interface. Outputs
// are epoch-guarded like every other view.
import {app, ticket, paint, read, post, command} from "./app.js";
import {esc} from "./format.js";
import {problem, commandResult, rawDetails, busy} from "./ui.js";
import {CAPABILITIES, availability} from "../platform/capabilities.js";
import {stateBadge} from "../platform/states.js";
import {statusStrip} from "../platform/status.js";

const ROUTES = {observability: ["observation_assessment", "coverage", "monitoring_summary", "assessment_history", "explain"], memory: ["memory_objects"], hypotheses: ["hypotheses", "hypothesis_history"],
  acquisition: ["evidence_requests", "investigation_findings"], trace: ["lineage", "receipt", "shared_ancestry"], care: ["care", "care_case_history", "care_policy"],
  science_graph: ["science_registry"], science_reasoning: ["science_applicability", "inference_check"], self_audit: ["self_audit"], capability_planning: ["capability_plan"],
  episodes: ["comparable_episodes"], label_audit: ["label_audit"], graph: ["graph_lineage", "graph_expand", "graph_shared_ancestry", "graph_dependants", "graph_version_history", "graph_scientific_context", "graph_observability_path", "graph_revision_compare", "graph_historical_compare", "graph_hypothetical_diff"], whatif: ["what_if"]};

export function mount(section) {
  section.insertAdjacentHTML("beforeend", `<section class="p-live p-band" data-live-view="diagnostics"><header class="p-band__head"><div><p class="eyebrow">Developer diagnostics</p><h2>Every engine interface, raw</h2></div><p>For contract inspection only. Parameters are the exact contract fields; responses are shown as returned. The product views above are the interface.</p></header><div id="dg-caps"></div>
    <article class="p-card"><h3>Command</h3><label>Kind <select id="dg-kind"></select></label><label>Fields (JSON, after command_id and kind) <textarea id="dg-fields" rows="8">{\n  "record": {}\n}</textarea></label><button type="button" class="button dark small" id="dg-run">Submit command</button><div id="dg-out"></div></article></section>`);
}

export function load() {
  const t = ticket();
  paint(document.getElementById("dg-caps"), CAPABILITIES.map(c => `<details class="p-card" data-diag="${c.id}"><summary><strong>${esc(c.title)}</strong> ${stateBadge(availability(c, app.client))} <small>${esc(c.needs.join(" · "))}</small></summary>${(ROUTES[c.id] || []).map(r => `<form class="p-diag" data-route-name="${r}"><label>${esc(r)} <textarea rows="3" spellcheck="false">{}</textarea></label><button class="button outline small">Run</button><div class="p-out"></div></form>`).join("") || "<p>Uses the interfaces listed above.</p>"}</details>`).join(""), t);
  document.querySelectorAll(".p-diag").forEach(f => f.addEventListener("submit", ev => {
    ev.preventDefault(); const r = f.dataset.routeName, out = f.querySelector(".p-out");
    let v; try { v = JSON.parse(f.querySelector("textarea").value || "{}"); } catch (e) { return paint(out, problem({kind: "invalid_parameters", message: e.message}), t); }
    busy(f.querySelector("button"), async () => {
      try { const env = r.startsWith("graph_") || ["capability_plan", "what_if"].includes(r) ? await post(r, v, t) : await read(r, v, t);
        paint(out, `${statusStrip({source: "live", mode: env.status === "hypothetical_result" ? "hypothetical" : "actual", outcome: env.status === "refusal" ? "refused" : "ok"})}${rawDetails(env, `${env.kind} · ${env.contract}`)}`, t); }
      catch (e) { paint(out, problem(e, r), t); }
    });
  }));
  paint(document.getElementById("dg-kind"), (app.client.capabilities.commands || []).map(k => `<option>${esc(k)}</option>`).join(""), t);
  document.getElementById("dg-run").onclick = ev => busy(ev.currentTarget, async () => {
    const out = document.getElementById("dg-out");
    try { const cmd = await command(document.getElementById("dg-kind").value, JSON.parse(document.getElementById("dg-fields").value), t); paint(out, commandResult(cmd), t); } catch (e) { paint(out, problem(e, "Command"), t); }
  });
}
