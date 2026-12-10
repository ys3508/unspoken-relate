/* Shared helpers for every page: data loading with loading / error states, research-status gating, formatting.
   ES module, no dependencies. Pure functions are exported for web/tests (node --test). */

export const APPROVED = new Set(["frozen_approved", "approved_for_integration"]);

/** Fetch JSON. Throws an Error with a readable message on HTTP or parse failure. */
export async function loadJSON(url, fetchImpl = globalThis.fetch) {
  let r;
  try { r = await fetchImpl(url); } catch (e) { throw new Error(`Could not reach ${url}`); }
  if (!r.ok) throw new Error(`${url} is unavailable (HTTP ${r.status})`);
  try { return await r.json(); } catch (e) { throw new Error(`${url} is not valid data`); }
}

/** Research-status lookups. An unknown item is treated as unavailable, never as approved. */
export function makeStatus(cfg) {
  const items = (cfg && cfg.items) || {};
  const labels = (cfg && cfg.status_labels) || {};
  const get = (key) => items[key] || { status: "unavailable" };
  return {
    get,
    status: (key) => get(key).status,
    approved: (key) => APPROVED.has(get(key).status),
    label: (key) => labels[get(key).status] || get(key).status,
    explanationState: () => {
      const s = cfg && cfg.explanation && cfg.explanation.state;
      return [1, 2, 3].includes(s) ? s : 1;
    },
    raw: cfg,
  };
}

/** Put a neutral loading / error / unavailable / empty message in a container. */
export function showState(container, kind, message) {
  if (!container) return;
  container.textContent = "";
  const p = document.createElement("p");
  p.className = `state state--${kind}`;
  p.setAttribute("role", kind === "error" ? "alert" : "status");
  p.textContent = message;
  container.appendChild(p);
}

export const pct = (x, d = 0) => `${(100 * x).toFixed(d)}%`;
export const ci = (c, d = 0) => `[${(100 * c[0]).toFixed(d)}%, ${(100 * c[1]).toFixed(d)}%]`;
export const num = (x, d = 3) => x.toFixed(d);
export const ciNum = (c, d = 3) => `[${c[0].toFixed(d)}, ${c[1].toFixed(d)}]`;
export const signed = (x, d = 3) => `${x >= 0 ? "+" : "−"}${Math.abs(x).toFixed(d)}`;
export const ciSigned = (c, d = 3) => `[${signed(c[0], d)}, ${signed(c[1], d)}]`;

/** 12:05 style clock and "3 min 5 s" long form (no-break spaces keep a number with its unit). */
export const clock = (s) => {
  const m = Math.floor(s / 60), r = Math.round(s - m * 60);
  return `${m}:${String(r).padStart(2, "0")}`;
};
export const duration = (s) => {
  const m = Math.floor(s / 60), r = Math.round(s - m * 60);
  return m ? `${m} min ${r} s` : `${r} s`;
};

/** Priority band to a neutral label. Never red/green, never "safe". */
export const BAND_LABEL = {
  review_first: "Higher review priority",
  review_next: "Middle review priority",
  routine: "Lower review priority",
};

/** How a recorded duration sits against a reference range [lo, hi]. A plain comparison, not a cause. */
export function compareToRange(value, range) {
  if (!Array.isArray(range) || range.length !== 2 || range.some((x) => typeof x !== "number")) return "unavailable";
  if (value < range[0]) return "below";
  if (value > range[1]) return "above";
  return "within";
}

/** ceil(share * n), with a floor of one item: the frozen review bands also use ceil. */
export function budgetCount(share, n) {
  if (share >= 1) return n;
  return Math.max(1, Math.ceil(share * n));
}

/** Inline SVG sprite-free mark for a priority band: shape and text carry the meaning, not colour alone. */
export function bandGlyph(band) {
  const filled = { review_first: 3, review_next: 2, routine: 1 }[band] || 0;
  return `<span class="glyph" aria-hidden="true">${[0, 1, 2].map((i) => `<i class="${i < filled ? "on" : ""}"></i>`).join("")}</span>`;
}
