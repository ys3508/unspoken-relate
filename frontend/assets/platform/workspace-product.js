// Mounts the platform components into the existing workspace. Until the service contract is
// bound, every capability reports "unavailable"; no engine value is shown or invented here.
import {createClient} from "./transport.js";
import {stateBadge} from "./states.js";
import {statusStrip} from "./status.js";
import {panel, capabilityIndex, whatifPicker} from "./components.js";
import {WHATIF_OPERATIONS} from "./whatif.js";
import {renderOperationForm} from "./whatif-forms.js";

const client = createClient();                       // unbound: no contract agreed yet
const pending = "Awaiting the agreed application-service contract.";
const unavailable = (title, body) => panel({title, state: "unavailable", detail: pending,
  body: `${statusStrip({outcome: "unavailable"})}<p>${body}</p>`});

function mountDecision() {
  const ws = document.querySelector('[data-route="decision"] .decision-workspace');
  if (!ws) return;
  document.querySelector('[data-route="decision"] .intro-aside .source-badge')?.replaceWith(document.createRange().createContextualFragment(stateBadge("unavailable", pending)));
  ws.innerHTML = unavailable("Care decision and cases", "The current recommended action, its policy, the open care cases and their separate notification lifecycle will appear here from the engine. Nothing is calculated in the browser.")
    + unavailable("Next Best Evidence", "One discriminating evidence request with its scientific rationale, or an explicit abstention, from the engine.")
    + unavailable("Belief revision", "Before and after versions with the change that caused the revision. Historical versions stay readable as history.");
  ws.dataset.product = "mounted";
}

function mountWhatif() {
  const shell = document.querySelector('[data-route="whatif"] .whatif-shell');
  if (!shell) return;
  document.querySelector('[data-route="whatif"] .intro-aside .source-badge')?.replaceWith(document.createRange().createContextualFragment(stateBadge("unavailable", pending)));
  shell.innerHTML = `<aside class="whatif-controls">${whatifPicker(WHATIF_OPERATIONS[0].kind)}</aside><div class="whatif-canvas" aria-live="polite" id="whatif-form"></div>`;
  const show = kind => { document.getElementById("whatif-form").innerHTML = `${stateBadge("unavailable", pending)}${renderOperationForm(kind, null)}`; };
  shell.addEventListener("change", e => { if (e.target.name === "whatif-op") show(e.target.value); });
  show(WHATIF_OPERATIONS[0].kind);
  shell.dataset.product = "mounted";
}

function mountWorkflows() {
  const route = document.querySelector('[data-route="research"]');
  if (!route || route.querySelector(".u-workflows")) return;
  const box = document.createElement("section");
  box.className = "u-workflows";
  box.setAttribute("aria-label", "Capabilities by workflow");
  const tabs = ["caregiver", "investigator", "researcher"];
  box.innerHTML = `<div role="tablist" class="u-tabs">${tabs.map((t, i) => `<button role="tab" id="wf-tab-${t}" aria-controls="wf-panel" aria-selected="${i === 0}" tabindex="${i === 0 ? 0 : -1}" data-workflow="${t}">${t[0].toUpperCase() + t.slice(1)}</button>`).join("")}</div><div role="tabpanel" id="wf-panel" aria-labelledby="wf-tab-caregiver"></div>`;
  route.appendChild(box);
  const select = t => {
    box.querySelectorAll('[role="tab"]').forEach(b => { const on = b.dataset.workflow === t; b.setAttribute("aria-selected", on); b.tabIndex = on ? 0 : -1; });
    const p = box.querySelector("#wf-panel"); p.setAttribute("aria-labelledby", `wf-tab-${t}`); p.innerHTML = capabilityIndex(t, client);
  };
  box.addEventListener("click", e => { const b = e.target.closest("[data-workflow]"); if (b) select(b.dataset.workflow); });
  box.addEventListener("keydown", e => {
    if (!["ArrowRight", "ArrowLeft"].includes(e.key)) return;
    const i = tabs.indexOf(document.activeElement?.dataset.workflow); if (i < 0) return;
    const next = tabs[(i + (e.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length];
    select(next); box.querySelector(`[data-workflow="${next}"]`).focus();
  });
  select("caregiver");
}

mountDecision(); mountWhatif(); mountWorkflows();
