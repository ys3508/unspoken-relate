import { connectClient } from "./transport.js";
import { CommandTracker } from "./commands.js";
import { CAPABILITIES, availability } from "./capabilities.js";
import { WHATIF_OPERATIONS } from "./whatif.js";
import { esc, stateBadge } from "./states.js";
import { statusStrip } from "./status.js";

const qs = new URLSearchParams(location.search);
const explicitExample = qs.get("source") === "example";
const defaultAPI = /^(localhost|127\.0\.0\.1)$/.test(location.hostname)
  ? "http://127.0.0.1:8765"
  : "";
const baseUrl = qs.get("api") ?? defaultAPI;
const app = {
  client: null,
  tracker: null,
  session: null,
  actor: null,
  scope: null,
  schemas: {},
  version: null,
};
const $ = (s, r = document) => r.querySelector(s),
  $$ = (s, r = document) => [...r.querySelectorAll(s)];
const pretty = (x) => JSON.stringify(x, null, 2);

const endpointMap = {
  observability: ["observation_assessment", "coverage", "monitoring_summary"],
  memory: ["memory_objects", "assessment_history"],
  hypotheses: ["hypotheses", "hypothesis_history"],
  nbe: ["hypotheses"],
  acquisition: ["evidence_requests", "investigation_findings"],
  trace: ["lineage", "receipt", "shared_ancestry"],
  care: ["care", "care_case_history", "care_policy"],
  revision: ["graph_version_history", "graph_revision_compare"],
  science_graph: ["science_registry"],
  science_reasoning: ["science_applicability", "inference_check"],
  whatif: ["what_if"],
  self_audit: ["self_audit"],
  capability_planning: ["capability_plan"],
  episodes: ["comparable_episodes"],
  label_audit: ["label_audit"],
  research: ["science_registry", "label_audit"],
  replay: ["what_if"],
  graph: [
    "graph_lineage",
    "graph_expand",
    "graph_shared_ancestry",
    "graph_dependants",
    "graph_version_history",
    "graph_scientific_context",
    "graph_observability_path",
    "graph_revision_compare",
    "graph_historical_compare",
    "graph_hypothetical_diff",
  ],
};
const time = {
  start: "2026-03-11T00:00:00+00:00",
  end: "2026-03-17T00:00:00+00:00",
  cutoff: "2026-03-18T00:00:00+00:00",
};
const defaults = {
  observation_assessment: { property: "presence", space: "kitchen", ...time },
  coverage: { property: "presence", space: "kitchen", ...time },
  monitoring_summary: { ...time },
  assessment_history: { property: "presence", space: "kitchen", ...time },
  memory_objects: { request_id: "synthetic:mem1:request:kc" },
  care: { request_id: "synthetic:mem1:request:kc" },
  hypotheses: { change_key: "" },
  evidence_requests: { change_key: "" },
  investigation_findings: { change_key: "" },
  hypothesis_history: { logical_id: "" },
  care_case_history: { case_key: "" },
  care_policy: { policy_id: "", version: "" },
  lineage: { version_id: "" },
  receipt: { version_id: "" },
  shared_ancestry: { version_ids: "" },
  science_registry: { query: "claims", scenario: "S9" },
  science_applicability: { scenario: "S9", property: "presence" },
  inference_check: { promotion: "", property: "presence" },
  self_audit: { cutoff: time.cutoff },
  comparable_episodes: { change_id: "" },
  label_audit: {},
  capability_plan: { candidates: [], cutoff: time.cutoff },
  graph_lineage: { version_id: "" },
  graph_expand: { version_id: "", rel: "DEPENDS_ON", depth: 4, fanout: 200 },
  graph_shared_ancestry: { version_ids: [] },
  graph_dependants: { version_id: "", depth: 4, fanout: 200 },
  graph_version_history: { version_id: "" },
  graph_scientific_context: { version_id: "" },
  graph_observability_path: { version_id: "" },
  graph_revision_compare: { version_a: "", version_b: "" },
  graph_historical_compare: { version_id: "", as_of_a: "", as_of_b: "" },
  graph_hypothetical_diff: { operation: { kind: "baseline", params: {} } },
};

function sessionShell() {
  const el = document.createElement("section");
  el.className = "live-session";
  el.id = "live-session";
  el.innerHTML = `<div><p class="eyebrow">Phase 8 live application service</p><strong id="live-state">Connecting…</strong><small id="live-detail">No fixture fallback</small></div><label>Actor<select id="actor-select" disabled><option>Starting session…</option></select></label><div class="live-session__actions"><button id="session-reset" disabled>Reset</button><button id="session-end" disabled>End session</button></div>`;
  document.querySelector(".topbar").after(el);
}
function setGlobal(state, message, detail = "") {
  $("#live-state").innerHTML = `${stateBadge(state)} ${esc(message)}`;
  $("#live-detail").textContent = detail;
  $("#workspace-source").textContent =
    state === "live"
      ? "Live Phase 8 engine"
      : state[0].toUpperCase() + state.slice(1);
}
function errorHTML(e) {
  const code = e?.error?.code || e?.kind || "failed";
  return `<div class="live-error" role="alert">${stateBadge(code === "refused" ? "refused" : "failed", e.message)}<strong>${esc(code)}</strong><p>${esc(e?.error?.message || e.message || "Request failed")}</p>${e.status ? `<small>HTTP ${e.status}</small>` : ""}</div>`;
}
function resultHTML(env) {
  const mode = env.status === "hypothetical_result" ? "hypothetical" : "actual",
    outcome = env.status === "refusal" ? "refused" : "ok";
  return `${statusStrip({ source: "live", mode, outcome })}<details open class="live-result"><summary>${esc(env.kind)} · ${esc(env.contract)}</summary><pre>${esc(pretty(env.data))}</pre><small>Synthetic: ${env.synthetic ? "yes" : "no"}</small></details>`;
}
async function invoke(route, value, target) {
  target.innerHTML = `<p class="u-muted">Requesting ${esc(route)}…</p>`;
  try {
    let env;
    if (route.startsWith("graph_") || route === "capability_plan")
      env = await app.client.request(route, {
        method: "POST",
        body: { scope: app.scope, ...value },
      });
    else
      env = await app.client.request(route, {
        query: {
          ...(route === "care_policy" ? {} : { scope: app.scope }),
          ...value,
        },
      });
    target.innerHTML = resultHTML(env);
  } catch (e) {
    target.innerHTML = errorHTML(e);
  }
}
function endpointCard(route) {
  const d = defaults[route] || {};
  const need = route.startsWith("graph_")
    ? route === "graph_revision_compare"
      ? "revision_compare"
      : "graph_query"
    : route;
  return `<article class="live-endpoint" data-endpoint="${route}"><header><div><p class="eyebrow">Engine interface</p><h3>${esc(route.replaceAll("_", " "))}</h3></div>${stateBadge(app.client.supports(need) ? "live" : "unavailable")}</header><label>Parameters <span>JSON · contract fields only</span><textarea rows="${Object.keys(d).length > 4 ? 8 : 5}" spellcheck="false">${esc(pretty(d))}</textarea></label><button type="button">Run live read</button><div class="live-output" aria-live="polite"></div></article>`;
}
function bindCards(root) {
  $$("[data-endpoint]", root).forEach(
    (card) =>
      (card.querySelector("button").onclick = () => {
        try {
          invoke(
            card.dataset.endpoint,
            JSON.parse(card.querySelector("textarea").value),
            card.querySelector(".live-output"),
          );
        } catch (e) {
          card.querySelector(".live-output").innerHTML = errorHTML({
            kind: "invalid_parameters",
            message: e.message,
          });
        }
      }),
  );
}
function workbench(ids, title) {
  const caps = CAPABILITIES.filter((c) => ids.includes(c.id));
  return `<section class="live-workbench"><header class="live-workbench__head"><div><p class="eyebrow">Live engine workspace</p><h2>${esc(title)}</h2></div><span class="source-badge engine">unspoken.api/1</span></header>${caps
    .map(
      (cap) =>
        `<section class="live-capability" data-capability="${cap.id}"><header><div><p class="eyebrow">${cap.workflows.join(" · ")}</p><h2>${esc(cap.title)}</h2></div>${stateBadge(availability(cap, app.client))}</header><p class="live-needs">Contract interfaces: ${cap.needs.map(esc).join(" · ")}</p><div class="live-endpoints">${(
          endpointMap[cap.id] || []
        )
          .filter((x) => x !== "what_if")
          .map(endpointCard)
          .join("")}</div></section>`,
    )
    .join("")}</section>`;
}
function mountWorkbenches() {
  const mapping = {
    overview: ["observability"],
    memory: ["memory"],
    investigation: ["hypotheses", "nbe", "acquisition"],
    graph: ["trace", "graph"],
    decision: ["care", "revision"],
    research: [
      "science_graph",
      "science_reasoning",
      "self_audit",
      "capability_planning",
      "episodes",
      "label_audit",
      "research",
      "replay",
    ],
  };
  for (const [route, ids] of Object.entries(mapping)) {
    const host =
      route === "graph"
        ? $('[data-route="investigation"] [data-investigation-view="graph"]')
        : $(`[data-route="${route}"]`);
    if (!host) continue;
    if (route !== "graph")
      [...host.children].forEach((x) => {
        if (
          !x.classList.contains("page-intro") &&
          !x.classList.contains("research-hero") &&
          !x.classList.contains("investigation-header") &&
          !x.classList.contains("investigation-rail")
        ) {
          x.hidden = true;
          x.style.display = "none";
        }
      });
    host.insertAdjacentHTML(
      "beforeend",
      workbench(
        ids,
        route === "overview" ? "Household overview & observability" : route,
      ),
    );
    bindCards(host.lastElementChild);
  }
  const note = $(".overview-intro .understanding-note");
  if (note) note.style.display = "none";
  const label = $(".overview-intro .eyebrow");
  if (label) label.textContent = "Synthetic Home A · Live engine session";
}

function sample(s) {
  if (s?.const !== undefined) return s.const;
  if (s?.enum) return s.enum[0];
  if (s?.type === "object")
    return Object.fromEntries(
      Object.entries(s.properties || {})
        .filter(([k]) => (s.required || []).includes(k))
        .map(([k, v]) => [k, sample(v)]),
    );
  if (s?.type === "array") return [];
  if (["integer", "number"].includes(s?.type)) return s.minimum ?? 0;
  if (s?.type === "boolean") return false;
  return "";
}
function mountWhatif() {
  const shell = $('[data-route="whatif"] .whatif-shell');
  if (!shell) return;
  shell.innerHTML = `<aside class="whatif-controls"><p class="eyebrow">Eleven isolated operations</p><label>Operation<select id="whatif-kind">${WHATIF_OPERATIONS.map((o) => `<option value="${o.kind}">${esc(o.title)}</option>`).join("")}</select></label><p id="whatif-purpose"></p></aside><div class="whatif-canvas"><div id="whatif-editor"></div><div id="whatif-output" aria-live="polite"></div></div>`;
  const paint = () => {
    const kind = $("#whatif-kind").value,
      op = WHATIF_OPERATIONS.find((x) => x.kind === kind),
      schema = app.schemas[kind]?.properties?.params;
    $("#whatif-purpose").textContent = op.summary;
    $("#whatif-editor").innerHTML =
      `${statusStrip({ source: "live", mode: "hypothetical" })}<label class="live-json">${esc(op.title)} parameters <span>Validated by the published ${esc(kind)} schema</span><textarea id="whatif-params" rows="10">${esc(pretty(sample(schema)))}</textarea></label><button class="button dark" id="run-whatif">Run isolated simulation</button>`;
    $("#run-whatif").onclick = async () => {
      const out = $("#whatif-output");
      try {
        const params = JSON.parse($("#whatif-params").value);
        out.innerHTML = "<p>Running isolated branch…</p>";
        const env = await app.client.request("what_if", {
          method: "POST",
          body: { scope: app.scope, operation: { kind, params } },
        });
        out.innerHTML =
          resultHTML(env) +
          (env.data?.isolation
            ? `<p class="isolation-check"><strong>Isolation:</strong> ${Object.entries(
                env.data.isolation,
              )
                .map(([k, v]) => `${esc(k)} ${v ? "unchanged" : "changed"}`)
                .join(" · ")}</p>`
            : "");
      } catch (e) {
        out.innerHTML = errorHTML(e);
      }
    };
  };
  $("#whatif-kind").onchange = paint;
  paint();
  shell.dataset.product = "mounted";
}
function mountCommands() {
  const route = $('[data-route="decision"] .live-workbench');
  if (!route) return;
  route.insertAdjacentHTML(
    "beforeend",
    `<section class="live-capability command-centre"><header><div><p class="eyebrow">Idempotent command lifecycle</p><h2>Command centre</h2></div>${stateBadge("live")}</header><label>Command kind<select id="command-kind">${(app.client.capabilities.commands || []).map((k) => `<option>${esc(k)}</option>`).join("")}</select></label><label>Command fields <span>Exact fields after command_id and kind</span><textarea id="command-fields" rows="8">{\n  "record": {}\n}</textarea></label><button class="button dark" id="run-command">Submit command</button><div id="command-output" aria-live="polite"></div></section>`,
  );
  $("#run-command").onclick = async () => {
    const out = $("#command-output");
    try {
      const cmd = await app.tracker.submit(
        $("#command-kind").value,
        JSON.parse($("#command-fields").value),
      );
      out.innerHTML = `${statusStrip({ source: "live", mode: "actual", outcome: cmd.error ? "failed" : cmd.outcome })}<pre>${esc(pretty(cmd))}</pre>${cmd.revision && !["completed", "failed", "superseded"].includes(cmd.revision) ? '<button id="refresh-command">Refresh revision</button>' : ""}`;
      $("#refresh-command")?.addEventListener("click", async () => {
        const next = await app.tracker.refresh(cmd.id);
        out.querySelector("pre").textContent = pretty(next);
      });
    } catch (e) {
      out.innerHTML = errorHTML(e);
    }
  };
}
async function selectActor(id) {
  const env = await app.client.request("session_actor", {
    method: "POST",
    body: { actor_id: id },
  });
  app.actor = env.data.actor;
  app.scope = app.actor.scopes[0];
  setGlobal(
    "live",
    app.actor.label,
    `${app.scope} · ${app.version.data.engine} · synthetic unauthenticated`,
  );
}
async function begin() {
  sessionShell();
  if (explicitExample) {
    setGlobal(
      "snapshot",
      "Engine-generated example",
      "Explicit reproducibility mode; no live requests.",
    );
    return;
  }
  if (!baseUrl) {
    setGlobal(
      "unavailable",
      "Application service URL required",
      "Add ?api=https://service.example. No fallback loaded.",
    );
    return;
  }
  try {
    const c = await connectClient({ baseUrl });
    app.client = c.client;
    app.version = c.version;
    setGlobal(
      "pending",
      "Building isolated synthetic session",
      "The service normally needs about nine seconds.",
    );
    const s = await app.client.request("session", { method: "POST", body: {} });
    app.session = s.data;
    app.client.setSession(s.data);
    const select = $("#actor-select");
    select.innerHTML = s.data.actors
      .map(
        (a) =>
          `<option value="${a.actor_id}"${a.actor_id === "researcher-1" ? " selected" : ""}>${esc(a.label)}</option>`,
      )
      .join("");
    select.disabled = false;
    await selectActor(select.value);
    select.onchange = async () => {
      setGlobal("pending", "Changing actor", "Prior actor values are withheld.");
      $$(".live-output,#whatif-output,#command-output").forEach((x) =>
        x.replaceChildren(),
      );
      await selectActor(select.value);
    };
    const sch = await app.client.request("whatif_schemas");
    app.schemas = sch.data.schemas;
    app.tracker = new CommandTracker({ client: app.client });
    $("#session-reset").disabled = false;
    $("#session-end").disabled = false;
    $("#session-reset").onclick = async () => {
      setGlobal("pending", "Resetting session");
      await app.client.request("session_reset", { method: "POST", body: {} });
      $$(".live-output,#whatif-output,#command-output").forEach((x) =>
        x.replaceChildren(),
      );
      await selectActor(select.value);
    };
    $("#session-end").onclick = async () => {
      await app.client.request("session_end", { method: "DELETE" });
      app.client.setSession(null);
      setGlobal("unavailable", "Session ended", "Live values withheld.");
      select.disabled = true;
      $("#session-reset").disabled = true;
      $("#session-end").disabled = true;
      $$(".live-output,#whatif-output,#command-output").forEach((x) =>
        x.replaceChildren(),
      );
    };
    mountWorkbenches();
    mountWhatif();
    mountCommands();
  } catch (e) {
    setGlobal(
      e.kind === "refused" ? "refused" : "failed",
      "Live service unavailable",
      `${e.kind || "error"}: ${e.message}. No fixture fallback.`,
    );
  }
}
begin().then(() => {
  const whatif = $('[data-route="whatif"] .whatif-shell');
  if (whatif?.dataset.product === "mounted")
    whatif.dataset.capability = "whatif";
});
