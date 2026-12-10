// Writes every [data-fig] number into the HTML itself, from the same approved data files and the same formatters the
// pages use at run time (public/assets/figures.js). There is no second set of numbers: this script only pre-fills the
// slots, so a reader without JavaScript (a link preview, a text-only tool) sees the figures instead of "…".
// It also writes the repository and video addresses from web/scripts/links.mjs (the one place they are kept).
//   node web/scripts/bake_figures.mjs           rewrite the pages
//   node web/scripts/bake_figures.mjs --check   exit 1 if any page is out of date (used by the tests)
import { readFileSync, writeFileSync, readdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { FIGURES, barVars, forestVars, axisVars, shareVars, SQUARES, squaresHTML } from "../public/assets/figures.js";
import { REPO, VIDEO, AUTHOR, DEVPOST, repoHref } from "./links.mjs";

const PUB = fileURLToPath(new URL("../public/", import.meta.url));
export function loadEvidence() {
  const read = (f) => JSON.parse(readFileSync(PUB + "data/" + f, "utf8"));
  const ev = read("evidence.json");
  ev.longitudinal = read("longitudinal-results.json");
  ev.canonical = read("canonical-reporting.json");
  ev.sample = read("review-sample.json");
  ev.noticeDay = read("longitudinal-demo-v3.json");
  ev.replay = read("replay-example.json");
  ev.layout = read("sensor-layout.json");
  ev.taskProps = read("task-proportions.json");
  ev.verification = read("verification-run.json");
  ev.rhythm = read("rhythm-card.json");
  return ev;
}
const SLOT = /<([a-z0-9]+)\b([^>]*?)\sdata-fig="([^"]+)"([^>]*)>([^<]*)<\/\1>/g;
const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const REPO_LINK = /<a\b([^>]*?)\sdata-repo="([^"]*)"([^>]*)>/g;
const VIDEO_LINK = /<a\b([^>]*?)\sdata-video\b([^>]*)>/g;
const CLONE = /<span data-repo-clone>[^<]*<\/span>/g;
const DEVPOST_LINK = /<a\b([^>]*?)\sdata-devpost\b([^>]*)>/g;
const AUTHOR_SLOT = /<span data-author(?: hidden)?>[^<]*<\/span>/g;
const noHref = (s) => s.replace(/\shref="[^"]*"/g, "");
export function bakeLinks(html) {
  return html
    .replace(REPO_LINK, (all, pre, path, post) => `<a${noHref(pre)} data-repo="${path}" href="${repoHref(path)}"${noHref(post)}>`)
    .replace(VIDEO_LINK, (all, pre, post) => {
      const attrs = noHref(pre + post).replace(/\shidden\b/g, "");
      return VIDEO ? `<a${attrs} data-video href="${VIDEO}">` : `<a${attrs} data-video hidden>`;
    })
    .replace(CLONE, `<span data-repo-clone>${REPO}.git</span>`)
    .replace(DEVPOST_LINK, (all, pre, post) => {
      const attrs = noHref(pre + post).replace(/\shidden\b/g, "");
      return DEVPOST ? `<a${attrs} data-devpost href="${DEVPOST}">` : `<a${attrs} data-devpost hidden>`;
    })
    .replace(AUTHOR_SLOT, () => (AUTHOR ? `<span data-author>${esc(AUTHOR)}</span>` : "<span data-author hidden></span>"));
}
// Chart positions ([data-bar], [data-forest], [data-forest-axis]) as inline CSS custom properties.
const TAG = /<([a-z0-9]+)(\s[^<>]*)>/g;
const attr = (attrs, name) => { const m = new RegExp(`\\s${name}(?:="([^"]*)")?(?=[\\s/]|$)`).exec(attrs); return m ? (m[1] ?? "") : undefined; };
export function bakeCharts(html, ev) {
  return html.replace(TAG, (all, tag, attrs) => {
    const bar = attr(attrs, "data-bar"), forest = attr(attrs, "data-forest"), axis = attr(attrs, "data-forest-axis"), share = attr(attrs, "data-share");
    if (bar === undefined && forest === undefined && axis === undefined && share === undefined) return all;
    const r = share !== undefined ? shareVars(share, ev) : bar !== undefined ? barVars(bar, attr(attrs, "data-max"), ev)
      : forest !== undefined ? forestVars(forest, attr(attrs, "data-min"), attr(attrs, "data-max"), ev)
      : axisVars(attr(attrs, "data-min"), attr(attrs, "data-max"));
    let a = attrs.replace(/\sstyle="[^"]*"/g, "").replace(/\sdata-baked(="[^"]*")?/g, "").replace(/(\sclass="[^"]*?)\s*\bhas-ci\b/, "$1");
    if (r.ci) a = a.replace(/\sclass="([^"]*)"/, (m, c) => ` class="${c} has-ci"`);
    const style = Object.entries(r.vars).map(([k, v]) => `${k}:${v}`).join(";");
    return `<${tag}${a} style="${style}" data-baked>`;
  });
}
// Square charts ([data-squares]): n small squares, k filled.
const SQ = /<div\b([^>]*?)\sdata-squares="([^"]+)"([^>]*)>(?:<i(?: class="on")?><\/i>)*<\/div>/g;
export function bakeSquares(html, ev) {
  return html.replace(SQ, (all, pre, key, post) => {
    const q = SQUARES[key](ev);
    const attrs = (pre + post).replace(/\saria-label="[^"]*"/, "").replace(/\sdata-baked(="[^"]*")?/g, "");
    return `<div${attrs} data-squares="${key}" aria-label="${q.label}" data-baked>${squaresHTML(q)}</div>`;
  });
}
export function bake(html, ev) {
  return bakeSquares(bakeCharts(bakeLinks(html), ev), ev).replace(SLOT, (all, tag, pre, key, post, _old) => {
    const fn = FIGURES[key];
    if (!fn) throw new Error(`unknown figure key ${key}`);
    const text = fn(ev);
    if (typeof text !== "string" || !text || /NaN|undefined/.test(text)) throw new Error(`figure ${key} did not render`);
    const attrs = (pre + post).replace(/\sdata-baked(="[^"]*")?/g, "");
    return `<${tag}${attrs} data-fig="${key}" data-baked>${esc(text)}</${tag}>`;
  });
}
export const pages = () => readdirSync(PUB).filter((f) => f.endsWith(".html"));

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const check = process.argv.includes("--check");
  const ev = loadEvidence();
  let stale = 0, slots = 0;
  for (const f of pages()) {
    const src = readFileSync(PUB + f, "utf8");
    const out = bake(src, ev);
    slots += (out.match(/data-baked/g) || []).length;
    if (out !== src) { stale++; if (!check) writeFileSync(PUB + f, out); console.log(`${check ? "out of date" : "baked"}: ${f}`); }
  }
  console.log(`${slots} figure slots in ${pages().length} pages`);
  if (check && stale) process.exit(1);
}
