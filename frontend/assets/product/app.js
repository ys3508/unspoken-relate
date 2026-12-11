// Live product context. One session, one selected actor, one household scope (always the actor's
// own; the browser never names another household and never sends a grant).
//
// Authorisation epochs: every actor change, session reset and session end starts a new epoch and
// aborts every request of the previous one. Every view writes through `paint`, which drops output
// whose ticket belongs to an earlier epoch, so a late response can never repopulate the interface
// after the authorisation context changed (reproduced on cc0441b; see the stale-response test).
export class StaleResponse extends Error {
  constructor() { super("response withheld: the authorisation context changed"); this.name = "StaleResponse"; this.kind = "stale"; }
}

export const app = {
  client: null, tracker: null, version: null, session: null, actor: null, scope: null,
  schemas: {}, entry: null, epoch: 0, ctl: new AbortController(), bus: new EventTarget(),
  // Route-load generation: a new load of the route supersedes the previous one in the same epoch.
  view: 0, viewCtl: new AbortController(),
  commandLog: [],
  // Evidence requests this session sent: what each request addresses (candidate, actor, interval and
  // the change's channels). Lets an addressee who may not read household reasoning (an installer)
  // still answer the request it was sent. Cleared on reset and end.
  tasks: [],
};

export function newEpoch() {
  app.epoch += 1;
  app.ctl.abort();
  app.ctl = new AbortController();
  app.bus.dispatchEvent(new CustomEvent("epoch", {detail: app.epoch}));
}

/** Start a new route load. The previous load of the route is superseded: its requests are aborted
 * and nothing it receives is painted, so two loads (for example an automatic reconnection retry and a
 * Retry click) can never interleave their output (F-01). */
export function newView() {
  app.view += 1;
  app.viewCtl.abort();
  app.viewCtl = new AbortController();
}

/** A ticket captures the epoch and the route load at the moment a user action or load starts. */
export function ticket() {
  const epoch = app.epoch, view = app.view, signal = AbortSignal.any([app.ctl.signal, app.viewCtl.signal]);
  return {epoch, view, signal, live: () => epoch === app.epoch && view === app.view && !signal.aborted};
}

/** A ticket for things that outlive a route load (the access panel, the receipt drawer): only an
 * authorisation change withholds them. */
export function sessionTicket() {
  const epoch = app.epoch, signal = app.ctl.signal;
  return {epoch, signal, live: () => epoch === app.epoch && !signal.aborted};
}

function guard(t, env) { if (!t.live()) throw new StaleResponse(); return env; }

export async function read(kind, params = {}, t = ticket()) {
  const query = kind === "care_policy" ? params : {scope: app.scope, ...params};
  return guard(t, await app.client.request(kind, {query, signal: t.signal}).catch(e => { if (!t.live()) throw new StaleResponse(); throw e; }));
}
export async function post(route, body = {}, t = ticket()) {
  return guard(t, await app.client.request(route, {method: "POST", body: {scope: app.scope, ...body}, signal: t.signal})
    .catch(e => { if (!t.live()) throw new StaleResponse(); throw e; }));
}
export async function getRoute(route, t = ticket()) {
  return guard(t, await app.client.request(route, {signal: t.signal}).catch(e => { if (!t.live()) throw new StaleResponse(); throw e; }));
}

/** Write into the interface only while the ticket's epoch is current. */
export function paint(el, html, t) {
  if (!el || (t && !t.live())) return false;
  el.innerHTML = html;
  return true;
}

/** Commands run through the idempotent tracker; the result is withheld if the epoch changed. */
export async function command(kind, fields, t = ticket(), opts = {}) {
  const res = await app.tracker.submit(kind, fields, opts);
  app.commandLog.unshift({at: new Date().toISOString(), actor: app.actor?.actor_id, epoch: t.epoch, ...res});
  app.bus.dispatchEvent(new CustomEvent("command", {detail: res}));
  if (!t.live()) throw new StaleResponse();
  return res;
}

export const can = cap => app.client?.supports(cap);
export const entryFor = () => app.entry?.households?.[app.scope] || null;
