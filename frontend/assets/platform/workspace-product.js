// Live product bootstrap for workspace.html. Binds the Phase 8 service (unspoken.api/1), runs the
// synthetic session and actor selection, mounts the product views and owns authorisation epochs.
// Live failure never falls back to examples; the static snapshot loads only with ?source=example.
import {connectClient} from "./transport.js";
import {CommandTracker} from "./commands.js";
import {esc, stateBadge} from "./states.js";
import {app, newEpoch, newView, ticket, sessionTicket, paint, getRoute, StaleResponse} from "../product/app.js";
import {openReceipt, commandResult, problem} from "../product/ui.js";
import {invalidate} from "../product/model.js";
import * as overview from "../product/overview.js";
import * as memoryView from "../product/memory.js";
import * as investigation from "../product/investigation.js";
import * as graphView from "../product/graph-view.js";
import * as decision from "../product/decision.js";
import * as whatif from "../product/whatif-view.js";
import * as research from "../product/research.js";
import * as diagnostics from "../product/diagnostics.js";
import * as guided from "../product/guided.js";
import * as availability from "../product/availability.js";

const qs = new URLSearchParams(location.search);
const explicitExample = qs.get("source") === "example";
const defaultAPI = /^(localhost|127\.0\.0\.1)$/.test(location.hostname) ? "http://127.0.0.1:8765" : "";
// A deployment that serves the service on the same origin says so with
// <meta name="unspoken-api" content="same-origin"> (the staging gateway injects it).
const sameOrigin = document.querySelector('meta[name="unspoken-api"]')?.content === "same-origin";
const baseUrl = qs.get("api") ?? (sameOrigin ? location.origin : defaultAPI);
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const VIEWS = {overview, memory: memoryView, investigation, graph: graphView, history: investigation, decision, whatif, research, diagnostics, guided};
const routeOf = () => { const h = location.hash.slice(1) || "overview"; return h === "graph" ? "graph" : h === "history" ? "history" : VIEWS[h] ? h : "overview"; };
const loaded = new Set();

function sessionShell() {
  const el = document.createElement("section");
  el.className = "live-session"; el.id = "live-session";
  // One quiet row: state, household, point of view, actions; access details open as a panel.
  el.innerHTML = `<div class="ls-status"><span class="ls-kicker">Your demo household</span><strong id="live-state">Connecting…</strong><small id="live-detail">No fixture fallback</small></div>
    <div class="ls-controls"><label>Household<select id="scenario-select" disabled title="Each household is a separate synthetic scenario; changing it starts a new session"><option>…</option></select></label>
    <label>Viewing as<select id="actor-select" disabled><option>Starting session…</option></select></label>
    <div class="live-session__actions"><button id="session-reset" disabled title="Rebuild this household from the start">Start over</button><button id="session-end" disabled>End session</button></div>
    <details id="live-access" class="p-access"><summary>Your access · <span>checking…</span></summary><div class="p-access-body"></div></details></div>
    <div id="live-connection" class="p-connection" role="alert" hidden></div>`;
  document.querySelector(".topbar").after(el);
}
let preparingTimer = null;
/** A person-readable role name: the synthetic actor's label without its household qualifier
 *  ("Caregiver who may request evidence (home A)" → "Caregiver who may request evidence"). The full
 *  label and the actor id stay in the title and in "Your access". */
const roleName = label => { const base = String(label || "").split(" (")[0], m = /^(.*?) who (may .*)$/.exec(base); return m ? `${m[1]} · ${m[2]}` : base; };
function setGlobal(state, message, detail = "") {
  clearInterval(preparingTimer); preparingTimer = null; $("#live-state").title = "";
  $("#live-session").dataset.state = state; delete $("#live-detail").dataset.important; $("#live-detail").title = detail;
  $("#live-state").innerHTML = `${stateBadge(state)} ${esc(message)}`;
  $("#live-detail").textContent = detail;
  $("#workspace-source").textContent = state === "live" ? "Live Phase 8 engine" : state[0].toUpperCase() + state.slice(1);
}

/** While the service builds a household: say what is happening and how long it has taken. The
 *  badge stays the pending state (values withheld); nothing is shown in its place. */
function preparing(message, note) {
  setGlobal("pending", message, note);
  const t0 = Date.now();
  $("#live-state").innerHTML = `<span class="u-state u-state--wait" data-state="pending" role="status" aria-label="Preparing: values are withheld until the household is ready">Preparing</span> <span class="ls-preparing">${esc(message)} <span class="ls-preparing__time" aria-hidden="true">0 s</span></span>`;
  preparingTimer = setInterval(() => { const el = $(".ls-preparing__time"); if (el) el.textContent = `${Math.round((Date.now() - t0) / 1000)} s`; }, 1000);
}

/** Withhold every live value: used before an actor change, a reset, an end or a lost session. */
function withholdAll(reason) {
  newEpoch(); loaded.clear(); invalidate();
  $$("[data-live-view]").forEach(v => v.querySelectorAll(".p-out,[aria-live]").forEach(x => x.replaceChildren()));
  $$("[data-live-view] [id]").forEach(x => { if (x.matches("#ov-floorplan,#ov-change,#ov-known,#ov-obs,#ov-care,#mem-chart,#mem-day,#mem-baselines,#inv-change,#inv-hyps,#inv-nbe-top,#inv-nbe,#inv-requests,#inv-findings,#inv-hyp-detail,#inv-investigations,#inv-history,#g-stage,#g-inspector,#g-status,#dc-decision,#dc-cases,#dc-policy,#dc-notifications,#dc-versions,#wi-out,#rp-science,#rp-reasoning,#rp-audit,#rp-planning,#rp-episodes,#rp-labels,#rp-replay,#dg-caps,#dg-out,#gd-body"))
    x.innerHTML = `<p class="p-withheld" data-withheld>${esc(reason)}</p>`; });
}

// Each route load is a new view generation (app.js `newView`): the previous load's requests are
// aborted and its late output is withheld. Views start sub-panels without awaiting them, so ordering
// the loads alone could not stop an earlier load from painting over a later one; the generation does.
// (F-01: an automatic reconnection retry and a Retry click repainted the science panel concurrently.)
function loadRoute(force = false) {
  const r = routeOf();
  if (!app.actor || (!force && loaded.has(r))) return Promise.resolve();
  loaded.add(r);
  newView();
  return Promise.resolve().then(() => VIEWS[r].load()).catch(e => { if (!(e instanceof StaleResponse)) console.error(e); });
}

// One recovery at a time: the `online` event and the Retry button share it. A recovery hides the
// notice and re-reads the current route from the engine; if the engine is still unreachable, the
// failing reads raise the notice again (nothing is restored from memory).
let recovery = null;
function recover() {
  if (recovery) return recovery;
  const box = $("#live-connection"); if (box) box.hidden = true;
  recovery = loadRoute(true).finally(() => { recovery = null; });
  return recovery;
}

async function selectActor(id) {
  const t = sessionTicket();
  const env = await app.client.request("session_actor", {method: "POST", body: {actor_id: id}, signal: t.signal});
  if (!t.live()) throw new StaleResponse();
  const scope = env.data.actor.scopes[0];
  if (scope !== app.scope) app.clock = null;          // household knowledge time is per household, not per actor
  app.actor = env.data.actor; app.scope = scope;
  $("#actor-select").value = id;
  setGlobal("live", "synthetic", `Synthetic household · engine ${String(app.version.data.engine || "unknown").slice(0, 7)} · values below are live engine records unless marked otherwise`);
  $("#live-state").title = `${app.actor.label} · ${app.actor.actor_id} · ${app.scope} · engine ${app.version.data.engine} · synthetic, unauthenticated actor`;
  availability.load();
}
export async function switchActor(id) {
  withholdAll("Changing actor: values of the previous actor are withheld.");
  setGlobal("pending", "Changing actor", "Prior actor values are withheld.");
  await selectActor(id);
  await loadRoute(true);
}
app.switchActor = switchActor;
// Browser tests read the context through this hook; it is installed only with ?test=1.
if (qs.get("test") === "1") window.__unspoken = app;

function connectionLost(e) {
  const box = $("#live-connection"); if (!box) return;
  box.hidden = false;
  box.innerHTML = `${stateBadge("failed")} <strong>${e.kind === "session_expired" ? "The session is no longer valid." : "Connection to the engine was interrupted."}</strong> Values are withheld; nothing is shown from memory. ${e.kind === "session_expired" ? `<button type="button" id="conn-new">Start a new session</button>` : `<button type="button" id="conn-retry">Retry</button>`}`;
  $("#conn-retry")?.addEventListener("click", () => recover());
  $("#conn-new")?.addEventListener("click", () => { forgetSession(); location.reload(); });
  if (e.kind === "session_expired") { withholdAll("Session ended: live values withheld."); setGlobal("unavailable", "Session expired", "Start a new session."); }
}

function delegate() {
  document.addEventListener("click", async ev => {
    const g = ev.target.closest("[data-open-graph]"); if (g) { ev.preventDefault(); return graphView.open(g.dataset.openGraph); }
    const r = ev.target.closest("[data-open-receipt-id]"); if (r) { ev.preventDefault(); return openReceipt(r.dataset.openReceiptId); }
    const a = ev.target.closest("[data-switch-actor]"); if (a) { ev.preventDefault(); return switchActor(a.dataset.switchActor); }
    const rf = ev.target.closest("[data-refresh-command]"); if (rf) { const t = ticket(); const box = rf.closest(".p-cmd");
      try { const c = await app.tracker.refresh(rf.dataset.refreshCommand); if (box) paint(box.parentElement, commandResult(c), t); if (!c?.error && t.live()) { invalidate(); loadRoute(true); } } catch (e) { if (box) box.insertAdjacentHTML("beforeend", problem(e, "Refresh")); } return; }
    const rt = ev.target.closest("[data-retry-command]"); if (rt) { const t = ticket(); const box = rt.closest(".p-cmd");
      // A retried command may have changed engine data: re-read the current view (nothing is patched locally).
      try { const c = await app.tracker.retry(rt.dataset.retryCommand); if (box) paint(box.parentElement, commandResult(c), t); invalidate(); if (!c?.error && t.live()) setTimeout(() => loadRoute(true), 600); } catch (e) { if (box) box.insertAdjacentHTML("beforeend", problem(e, "Retry")); } }
  });
  addEventListener("hashchange", () => loadRoute());
  addEventListener("offline", () => connectionLost({kind: "network"}));
  // Back online: re-read the current route from the engine (nothing is restored from memory).
  addEventListener("online", () => {
    const box = $("#live-connection"); if (!box || box.hidden || $("#conn-new")) return;
    recover();
  });
  addEventListener("unhandledrejection", ev => { const e = ev.reason; if (e instanceof StaleResponse) { ev.preventDefault(); return; } if (["network", "timeout", "session_expired"].includes(e?.kind)) { ev.preventDefault(); connectionLost(e); } });
  // Engine data changed: every route is stale and is re-read when next shown. The current view
  // re-reads itself on its own command paths (and the global retry/refresh re-read it above).
  app.bus.addEventListener("data", () => loaded.clear());
}

/** Errors from every view pass through here: a lost connection or session raises the global notice. */
const origRequest = client => { const req = client.request.bind(client); client.request = async (...args) => { try { const env = await req(...args); $("#live-connection") && ($("#live-connection").hidden = true); return env; } catch (e) { if (["network", "timeout", "session_expired"].includes(e.kind)) connectionLost(e); throw e; } }; };

function mountViews() {
  overview.mount($('[data-route="overview"]'));
  memoryView.mount($('[data-route="memory"]'));
  investigation.mount($('[data-route="investigation"]'));
  graphView.mount($('[data-route="investigation"]'));
  decision.mount($('[data-route="decision"]'));
  whatif.mount($('[data-route="whatif"]'));
  research.mount($('[data-route="research"]'));
  diagnostics.mount($('[data-route="diagnostics"]'));
  guided.mount($('[data-route="guided"]'));
  const demo = $(".demo-link"); if (demo) { demo.href = "#guided"; demo.lastChild.textContent = " Guided investigation"; }
  $$('[data-route] .source-badge.preview').forEach(b => { b.className = "source-badge engine"; b.textContent = "Live engine"; });
  $$('.intro-aside .source-badge').forEach(b => { b.className = "source-badge engine"; b.textContent = "Live engine"; });
  const aside = (route, text) => { const p = $(`[data-route="${route}"] .intro-aside p`); if (p) p.textContent = text; };
  aside("memory", "Reference patterns remain visible. Missing evidence stays missing. A candidate baseline is never applied without a recorded approval.");
  aside("decision", "Care decisions, cases and revisions come from the engine under a synthetic development policy. The browser never turns a descriptive change into a care instruction.");
  aside("whatif", "Each simulation runs in an isolated branch store owned by the service. The household record, journal, queue and notifications are never touched.");
  const banner = $(".prototype-banner span"); if (banner) banner.textContent = "Synthetic household · live engine session · research software, not a medical or safety tool";
}

// F4-01: a tab keeps its session across reloads (sessionStorage is per tab and is cleared when the tab
// closes), so a refresh continues the same household instead of building another. Leaving the page
// only releases the session: the service keeps it for a short grace period for a reload, then closes it.
const SESSION_KEY = "unspoken.demo.session";
const rememberSession = (token, scenario) => { try { sessionStorage.setItem(SESSION_KEY, JSON.stringify({token, scenario})); } catch {} };
const forgetSession = () => { try { sessionStorage.removeItem(SESSION_KEY); } catch {} };
const storedSession = () => { try { return JSON.parse(sessionStorage.getItem(SESSION_KEY) || "null"); } catch { return null; } };

/** Continue this tab's session if the service still holds it for the wanted household; else end it. */
async function resumeSession(wanted) {
  const st = storedSession(); if (!st?.token) return null;
  app.client.setSession({token: st.token});
  try {
    const s = await app.client.request("session_view", {method: "GET"});
    if (!wanted || s.data.scenario?.key === wanted) return {...s, data: {...s.data, token: st.token}, resumed: true};
    await app.client.request("session_end", {method: "DELETE"}).catch(() => {});   // another household was chosen
  } catch {}
  app.client.setSession(null); forgetSession(); return null;
}

async function createSession(wanted, replaceOwn = false) {
  const body = {...(wanted ? {scenario: wanted} : {}), ...(replaceOwn ? {replace_own: true} : {})};
  return app.client.request("session", {method: "POST", body});
}

/** Capacity, quota and rate limits are stated as such, with what the visitor can do; nothing else is shown. */
function admissionRefused(e) {
  const code = e.error?.code, wait = Number(e.error?.retry_after_seconds) || null;
  const box = $("#live-connection"); if (!box) return;
  const after = wait ? ` A slot frees within about ${wait < 90 ? `${wait} seconds` : `${Math.ceil(wait / 60)} minutes`}.` : "";
  const msg = {
    visitor_session_limit: ["This browser already has its demo households open", `Each browser may hold ${e.error?.limit || 2} private households at once, and yours are open in other tabs or windows. Continue there, or start here: that ends the household you used least recently in this browser.`],
    network_session_limit: ["Your network already holds its share of demo households", `Visitors on one network may hold ${e.error?.limit || "a few"} households at once, so others can try the demo too.${after}`],
    session_capacity: ["Every demo household is in use", `Each visitor gets a private synthetic household, and all of them are taken right now.${after}`],
    rate_limited: ["Too many new sessions from this browser", "Please wait a moment before starting another household."],
    busy: ["The demo is busy", "Please retry in a few seconds."],
  }[code] || ["The live demo is busy", "Please retry in a minute."];
  setGlobal("unavailable", msg[0], "No fixture fallback is shown.");
  box.hidden = false;
  box.innerHTML = `${stateBadge("unavailable")} <strong>${esc(msg[0])}.</strong> ${esc(msg[1])} <button type="button" id="conn-new">Retry</button>${code === "visitor_session_limit" ? ` <button type="button" id="conn-replace">Start here instead</button>` : ""}`;
  $("#conn-new")?.addEventListener("click", () => location.reload());
  $("#conn-replace")?.addEventListener("click", () => { sessionStorage.setItem(SESSION_KEY + ".replace", "1"); location.reload(); });
}

async function begin() {
  sessionShell();
  if (explicitExample) { document.body.dataset.mode = "example"; setGlobal("snapshot", "Engine-generated example", "Explicit reproducibility mode; no live requests."); $("#diagnostics-link")?.remove(); return; }
  if (!baseUrl) { setGlobal("unavailable", "Application service URL required", "Add ?api=https://service.example. No fallback loaded."); return; }
  try {
    // What-if branches rebuild the household (about 20–40 s locally), so the per-request limit is generous;
    // a lost connection still fails at once.
    const c = await connectClient({baseUrl, timeoutMs: 180000});
    app.client = c.client; app.version = c.version; origRequest(app.client);
    try { app.entry = await (await fetch("data/phase8-entry-points.json")).json(); } catch { app.entry = null; }
    preparing("Preparing your private demo household", "The engine is building a synthetic home just for this visit: nothing is shared with other visitors or pre-recorded. This usually takes about 20 seconds.");
    // A household scenario is chosen when the session is created (?scenario=…); changing it starts a
    // new session, so nothing of one household is ever shown in another.
    const scenarios = app.version?.data?.bundle?.scenarios || [];
    const wanted = qs.get("scenario");
    const replaceOwn = sessionStorage.getItem(SESSION_KEY + ".replace") === "1"; sessionStorage.removeItem(SESSION_KEY + ".replace");
    const s = (await resumeSession(wanted)) || await createSession(wanted, replaceOwn);
    app.session = s.data; app.client.setSession(s.data); rememberSession(s.data.token, s.data.scenario?.key || null);
    document.body.dataset.sessionResumed = s.resumed ? "true" : "false";
    // Leaving the page releases the session (kept briefly for a reload of this tab, then closed).
    addEventListener("pagehide", () => {
      const tok = app.session?.token; if (!tok) return;
      fetch(`${baseUrl}/api/1/session/release`, {method: "POST", keepalive: true, headers: {Authorization: `Bearer ${tok}`}}).catch(() => {});
    });
    // The science release this session's household runs with (a scenario may carry its own).
    app.scienceRelease = s.provenance?.science_release || app.version?.data?.science_release || null;
    // Entry points are pinned to each scenario's fixture hash; a session whose fixture matches none of
    // them gets no household entry (D-02 still applies: there is no household index read).
    const sets = app.entry ? [{fixture: app.entry.fixture, households: app.entry.households}, ...Object.values(app.entry.scenarios || {})] : [];
    const match = sets.find(x => x.fixture?.sha256 && x.fixture.sha256 === s.data.fixture?.sha256);
    if (app.entry) app.entry = match ? {...app.entry, fixture: match.fixture, households: match.households} : {mismatch: true, households: {}};
    const scSel = $("#scenario-select");
    if (scSel && scenarios.length) {
      const cur = s.data.scenario?.key || scenarios.find(x => x.default)?.key;
      scSel.innerHTML = scenarios.map(x => `<option value="${esc(x.key)}"${x.key === cur ? " selected" : ""} title="${esc(x.description || "")}">${esc(x.label)}</option>`).join("");
      scSel.disabled = scenarios.length < 2;
      scSel.onchange = () => { const u = new URL(location.href); u.searchParams.set("scenario", scSel.value); location.assign(u.toString()); };
      document.body.dataset.scenario = cur || "";
    }
    const select = $("#actor-select");
    const startActor = qs.get("actor") || s.data.actor?.actor_id || "analyst-1";   // a resumed session keeps its actor
    select.innerHTML = s.data.actors.map(a => `<option value="${a.actor_id}" title="${esc(a.label)} · ${esc(a.actor_id)}"${a.actor_id === startActor ? " selected" : ""}>${esc(roleName(a.label))}</option>`).join("");
    select.disabled = false;
    app.tracker = new CommandTracker({client: app.client});
    await selectActor(select.value);
    const sch = await app.client.request("whatif_schemas");
    app.schemas = sch.data.schemas;
    document.body.dataset.live = "true";
    mountViews(); delegate();
    select.onchange = () => switchActor(select.value);
    $("#session-reset").disabled = false; $("#session-end").disabled = false;
    $("#session-reset").onclick = async () => {
      withholdAll("Resetting the session: values withheld."); preparing("Starting over with a fresh household", "The engine is rebuilding the synthetic home from its original records. This usually takes about 20 seconds.");
      await app.client.request("session_reset", {method: "POST", body: {}}); app.clock = null; app.commandLog = []; app.tasks = []; guided.resetGuide();
      await selectActor(select.value); await loadRoute(true);
    };
    $("#session-end").onclick = async () => {
      withholdAll("Session ended: live values withheld.");
      await app.client.request("session_end", {method: "DELETE"}).catch(() => {});
      forgetSession(); app.client.setSession(null); app.actor = null; app.tasks = []; app.commandLog = []; guided.resetGuide();
      setGlobal("unavailable", "Session ended", "Live values withheld.");
      select.disabled = true; $("#session-reset").disabled = true; $("#session-end").disabled = true;
    };
    if (app.entry?.mismatch) { setGlobal("live", roleName(app.actor.label), "This session's fixture differs from the published entry points; household views cannot start (D-02)."); $("#live-detail").dataset.important = "1"; }
    await loadRoute(true);
  } catch (e) {
    // Capacity and rate limits are stated as such, with a retry; nothing is shown in their place.
    const busy = e.status === 503 || e.status === 429 || ["session_capacity", "rate_limited", "busy", "visitor_session_limit", "network_session_limit"].includes(e.error?.code);
    if (busy) { admissionRefused(e); return; }
    setGlobal(e.kind === "refused" ? "refused" : "failed", "Live service unavailable", `${e.kind || "error"}: ${e.message}. No fixture fallback.`);
  }
}
begin();
