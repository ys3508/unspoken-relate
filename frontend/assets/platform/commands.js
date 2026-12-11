// Command tracking (R35, R38). A command gets one client id for its whole life; retries re-send the
// same id so the service can return the stored outcome instead of journalling twice. Revision
// states are the service's; the browser only records what it was told.
export const REVISION_STATES = [
  "accepted",
  "pending",
  "completed",
  "failed",
  "retryable",
  "superseded",
];
const TERMINAL = new Set(["completed", "failed", "superseded"]);

export function newCommandId(rand = globalThis.crypto) {
  if (rand?.randomUUID) return rand.randomUUID();
  throw new Error(
    "secure random source unavailable: refusing to create a command id",
  );
}

export class CommandTracker {
  constructor({
    client,
    route = "command",
    statusRoute = "command_status",
    idFactory = newCommandId,
  } = {}) {
    Object.assign(this, { client, route, statusRoute, idFactory });
    this.commands = new Map(); // id -> {id, kind, body, outcome, revision, error, attempts}
    this.listeners = new Set();
  }
  on(fn) {
    this.listeners.add(fn);
    return () => this.listeners.delete(fn);
  }
  _emit(c) {
    for (const fn of this.listeners) fn({ ...c });
  }
  async submit(kind, fields, { id } = {}) {
    const body = fields;
    const cmd = this.commands.get(id) || {
      id: id || this.idFactory(),
      kind,
      body,
      outcome: null,
      revision: null,
      error: null,
      attempts: 0,
    };
    if (cmd.kind !== kind || JSON.stringify(cmd.body) !== JSON.stringify(body))
      throw new Error("a command id cannot be reused for a different command");
    this.commands.set(cmd.id, cmd);
    cmd.attempts += 1;
    try {
      const env = await this.client.request(this.route, {
        method: "POST",
        body: { command_id: cmd.id, kind, ...body },
      });
      Object.assign(cmd, env.data || {});
      cmd.outcome = env.data?.outcome ?? null;
      cmd.revision = REVISION_STATES.includes(env.data?.revision)
        ? env.data.revision
        : null;
      cmd.error = null;
    } catch (e) {
      if (e.error?.command) Object.assign(cmd, e.error.command);
      cmd.error = { kind: e.kind || "failed", message: e.message };
      // Network loss or timeout: the outcome is unknown; the same id may be retried safely.
      cmd.revision = ["network", "timeout"].includes(e.kind)
        ? "retryable"
        : cmd.revision;
    }
    this._emit(cmd);
    return { ...cmd };
  }
  retry(id) {
    const c = this.commands.get(id);
    if (!c) throw new Error("unknown command");
    return this.submit(c.kind, c.body, { id });
  }
  async refresh(id) {
    const c = this.commands.get(id);
    if (!c || TERMINAL.has(c.revision)) return c && { ...c };
    const env = await this.client.request(this.statusRoute, {
      query: { command_id: id },
    });
    Object.assign(c, env.data || {});
    if (REVISION_STATES.includes(env.data?.revision))
      c.revision = env.data.revision;
    this._emit(c);
    return { ...c };
  }
  isTerminal(id) {
    return TERMINAL.has(this.commands.get(id)?.revision);
  }
}
