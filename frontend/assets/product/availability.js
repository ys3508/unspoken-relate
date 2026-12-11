// Per-actor capability availability (backend 2e0f93a, `capability_availability`). Four separate
// answers from the service: implemented, authorized (with the engine's reason), prerequisites,
// eligible. "Not built", "not permitted for you", "nothing to act on yet" and "available" are
// different messages; the browser derives none of them.
import {app, ticket, sessionTicket, paint, getRoute} from "./app.js";
import {esc, nice, fmtTime} from "./format.js";
import {problem} from "./ui.js";

export function verdict(x) {
  if (!x.implemented) return ["not_built", "Not built in this service"];
  if (!x.authorized) return ["not_permitted", `Not permitted for you${x.reason ? ` (${nice(x.reason)})` : ""}`];
  if (x.prerequisites?.status === "unmet") return ["nothing_yet", `Nothing to act on yet: needs ${nice(x.prerequisites.requires)}`];
  return x.eligible ? ["available", "Available"] : ["partial", "Partly available"];
}

export async function load() {
  const host = document.getElementById("live-access"); if (!host || !app.client.capabilities?.routes) return;
  const t = sessionTicket();
  host.querySelector(".p-access-body").innerHTML = "";
  try {
    const env = await app.client.request("capability_availability", {query: {scope: app.scope}, signal: t.signal});
    if (!t.live()) return;
    const d = env.data;
    const rows = (d.capabilities || []).map(c => { const kinds = c.needs.map(k => [k, d.kinds?.[k]]).filter(([, v]) => v);
      const [key, label] = verdict({...c, prerequisites: kinds.find(([, v]) => v.prerequisites?.status === "unmet")?.[1]?.prerequisites, reason: kinds.find(([, v]) => !v.authorized)?.[1]?.reason});
      return `<tr data-availability="${esc(c.id)}" data-verdict="${key}"><th scope="row">${esc(c.title)}</th><td>${c.implemented ? "yes" : "no"}</td><td>${c.authorized ? "yes" : "no"}</td><td>${esc(c.eligible_parts.length ? c.eligible_parts.map(nice).join(", ") : "—")}</td><td><span class="p-chip p-chip--${key === "available" ? "ok" : key === "partial" ? "info" : key === "nothing_yet" ? "warn" : "stop"}">${esc(label)}</span></td></tr>`; }).join("");
    paint(host.querySelector(".p-access-body"), `<p class="p-muted">As ${esc(d.actor)} (${esc(d.role)}) · evaluated at ${esc(fmtTime(d.evaluated_at))} (${esc(nice(d.evaluated_at_basis))})</p><table class="u-table"><thead><tr><th scope="col">Capability</th><th scope="col">Built</th><th scope="col">Permitted</th><th scope="col">Parts you can use</th><th scope="col">For you now</th></tr></thead><tbody>${rows}</tbody></table>`, t);
    const n = (d.capabilities || []).filter(c => c.eligible).length;
    host.querySelector("summary span").textContent = `${n} of ${(d.capabilities || []).length} capabilities available to you`;
  } catch (e) { paint(host.querySelector(".p-access-body"), problem(e, "Availability"), t); }
}
