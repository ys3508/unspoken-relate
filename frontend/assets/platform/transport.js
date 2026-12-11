// HTTP transport for the Unspoken application service. Contract-independent: routes, accepted
// contract versions and payload schemas are supplied by the agreed backend contract (`bind`).
// Until bound, every call fails with `contract_not_bound`; nothing is synthesised.
export class TransportError extends Error {
  constructor(kind, message, extra = {}) {
    super(message);
    this.name = "TransportError";
    this.kind = kind;
    Object.assign(this, extra);
  }
}
export const ERROR_KINDS = [
  "contract_not_bound",
  "network",
  "timeout",
  "http",
  "unsupported_version",
  "contract_mismatch",
  "malformed",
  "refused",
  "session_expired",
  "command_conflict",
  "withdrawn",
];

const major = (v) =>
  String(v || "")
    .split("/")[1]
    ?.split(".")[0];

export function createClient({
  baseUrl = "",
  fetchImpl = globalThis.fetch?.bind(globalThis),
  timeoutMs = 30000,
} = {}) {
  let contract = null; // {api, read: [accepted read contracts], routes: {name: path}}
  let capabilities = null;
  let session = null; // {token, expiresAt}
  const client = {
    bind(c) {
      if (!c?.api || !Array.isArray(c.accepted) || typeof c.routes !== "object")
        throw new TransportError(
          "contract_not_bound",
          "incomplete contract binding",
        );
      const routes = Object.fromEntries(
        Object.entries(c.routes).map(([name, route]) => [
          name,
          typeof route === "string" ? { path: route } : { ...route },
        ]),
      );
      contract = { ...c, routes };
      capabilities = null;
      return client;
    },
    get bound() {
      return contract !== null;
    },
    setSession(s) {
      session = s
        ? { token: s.token, expiresAt: s.expiresAt ?? s.expires_at ?? null }
        : null;
    },
    get session() {
      return session;
    },
    async request(route, { method = "GET", body, query, headers = {}, signal } = {}) {
      if (!contract)
        throw new TransportError(
          "contract_not_bound",
          `route ${route} has no agreed contract yet`,
        );
      const spec = contract.routes[route];
      if (!spec?.path)
        throw new TransportError(
          "contract_not_bound",
          `route ${route} is not in the agreed contract`,
        );
      if (method === "GET" && spec.method) method = spec.method;
      if (session?.expiresAt && Date.parse(session.expiresAt) <= Date.now()) {
        session = null;
        throw new TransportError("session_expired", "session expired");
      }
      const url = new URL(
        baseUrl + spec.path,
        globalThis.location?.href || "http://localhost/",
      );
      for (const [k, v] of Object.entries(query || {}))
        if (v !== undefined && v !== null) url.searchParams.set(k, v);
      const ctl = new AbortController();
      const timer = setTimeout(() => ctl.abort(), timeoutMs);
      // An authorisation-context change aborts every request issued under the previous context.
      const onAbort = () => ctl.abort();
      if (signal?.aborted) ctl.abort();
      signal?.addEventListener("abort", onAbort, { once: true });
      let res;
      try {
        res = await fetchImpl(url.toString(), {
          method,
          signal: ctl.signal,
          body: body === undefined ? undefined : JSON.stringify(body),
          headers: {
            Accept: "application/json",
            "Accept-Contract": contract.accepted.join(", "),
            "X-Api-Contract": contract.api,
            ...(body === undefined
              ? {}
              : { "Content-Type": "application/json" }),
            ...(session ? { Authorization: `Bearer ${session.token}` } : {}),
            ...headers,
          },
        });
      } catch (e) {
        if (signal?.aborted)
          throw new TransportError("withdrawn", "request withdrawn: authorisation context changed");
        throw new TransportError(
          e?.name === "AbortError" ? "timeout" : "network",
          e?.message || "request failed",
        );
      } finally {
        clearTimeout(timer);
        signal?.removeEventListener("abort", onAbort);
      }
      let payload = null;
      try {
        payload = await res.json();
      } catch {
        if (res.ok)
          throw new TransportError("malformed", "response is not JSON");
      }
      if (res.status === 401 || res.status === 419) {
        session = null;
        throw new TransportError("session_expired", "session not valid", {
          status: res.status,
        });
      }
      if (res.status === 403)
        throw new TransportError("refused", payload?.error?.code || "refused", {
          status: 403,
          error: payload?.error,
        });
      if (res.status === 406)
        throw new TransportError(
          "unsupported_version",
          "contract version not supported",
          { supported: payload?.error?.supported },
        );
      if (res.status === 409)
        throw new TransportError(
          "command_conflict",
          payload?.error?.code || "conflict",
          { error: payload?.error },
        );
      if (!res.ok)
        throw new TransportError("http", `HTTP ${res.status}`, {
          status: res.status,
          error: payload?.error,
        });
      return client.validate(payload);
    },
    /** Envelope check: an accepted contract (same major), a kind, and an explicit synthetic flag. */
    validate(env) {
      if (!env || typeof env !== "object" || typeof env.kind !== "string")
        throw new TransportError("malformed", "missing envelope");
      const ok = contract.accepted.some(
        (c) =>
          c.split("/")[0] === String(env.contract).split("/")[0] &&
          major(c) === major(env.contract),
      );
      if (!ok)
        throw new TransportError(
          "contract_mismatch",
          `contract ${env.contract} not accepted`,
          { received: env.contract },
        );
      if (typeof env.synthetic !== "boolean")
        throw new TransportError("malformed", "synthetic label missing");
      return env;
    },
    async discover() {
      const env = await client.request("capabilities");
      capabilities = {
        implemented: new Set(env.data?.implemented || []),
        notImplemented: new Map(
          (env.data?.not_implemented || []).map((x) => [
            typeof x === "string" ? x : x.kind,
            x.reason || "unavailable",
          ]),
        ),
        versions: env.provenance || env.data?.versions || {},
        routes: env.data?.routes || {},
        commands: env.data?.commands || [],
        whatifKinds: env.data?.whatif_kinds || [],
        graphOperations: env.data?.graph_operations || [],
        graphLimits: env.data?.graph_limits || {},
        raw: env,
      };
      return capabilities;
    },
    supports(kind) {
      return Boolean(capabilities?.implemented.has(kind));
    },
    get capabilities() {
      return capabilities;
    },
  };
  return client;
}

/** Bootstrap the two well-known unauthenticated endpoints, then bind the server-published table. */
export async function connectClient(options = {}) {
  const client = createClient(options).bind({
    api: "unspoken.api/1",
    accepted: ["unspoken.api/1"],
    routes: {
      version: { method: "GET", path: "/api/1/version" },
      capabilities: { method: "GET", path: "/api/1/capabilities" },
    },
  });
  const [version, caps] = await Promise.all([
    client.request("version"),
    client.request("capabilities"),
  ]);
  const p = version.data || {};
  client.bind({
    api: p.api || "unspoken.api/1",
    accepted: [p.api, p.read, p.product].filter(Boolean),
    routes: caps.data.routes,
  });
  await client.discover();
  return { client, version, capabilities: client.capabilities };
}
