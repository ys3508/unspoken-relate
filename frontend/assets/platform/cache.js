// Read cache with authoritative withholding. A refusal, session loss, withdrawal or erasure for a
// scope purges everything cached for that scope: restricted content is never shown again from
// memory. Historical entries stay only while access to their scope stands.
export class ReadCache {
  constructor() { this.entries = new Map(); this.revoked = new Set(); }
  key(scope, kind, params = {}) { return `${scope}\u0000${kind}\u0000${JSON.stringify(params, Object.keys(params).sort())}`; }
  put(scope, kind, params, envelope) { if (!this.revoked.has(scope)) this.entries.set(this.key(scope, kind, params), envelope); }
  get(scope, kind, params) { return this.revoked.has(scope) ? undefined : this.entries.get(this.key(scope, kind, params)); }
  purgeScope(scope) { for (const k of [...this.entries.keys()]) if (k.startsWith(scope + "\u0000")) this.entries.delete(k); }
  /** Apply an authoritative signal: refused | withdrawn | erased | session_expired. */
  apply(signal, scope) {
    if (signal === "session_expired") { this.entries.clear(); this.revoked.clear(); return; }
    if (["refused", "withdrawn", "erased"].includes(signal)) { this.purgeScope(scope); this.revoked.add(scope); }
  }
  /** Access re-established by a fresh authorised response: allow caching again (nothing restored). */
  regrant(scope) { this.revoked.delete(scope); }
}
