// Derive the product's starting identifiers from a Phase 8 release bundle (backend contract
// "Bundle and modes"). The service publishes no household index read (discrepancy D-02), so the
// browser starts from the durable request records the bundle itself declares. Output is pinned to
// the bundle's fixture hash; the workspace uses it only when the live session reports that exact
// fixture. Nothing is invented: every value is copied from a request record in the bundle.
// Usage: node tools/entry-points.mjs <bundle-dir> > data/phase8-entry-points.json
import {readFile} from "node:fs/promises";
import {createHash} from "node:crypto";
import {join} from "node:path";

const dir = process.argv[2];
if (!dir) { console.error("usage: node tools/entry-points.mjs <bundle-dir>"); process.exit(2); }
const meta = JSON.parse(await readFile(join(dir, "bundle.json"), "utf8"));
const sums = await readFile(join(dir, "SHA256SUMS"), "utf8");

// One entry set per scenario (bundle "scenarios"; the default is household.records.jsonl), each
// pinned to its own records file's hash. The top-level fields stay the default scenario's.
async function derive(file) {
const raw = await readFile(join(dir, file));
const sha256 = createHash("sha256").update(raw).digest("hex");
if (!sums.includes(`${sha256}  ${file}`) && !sums.includes(`${sha256} ${file}`)) {
  console.error(`${file} does not match SHA256SUMS`); process.exit(1);
}
const records = raw.toString("utf8").split("\n").filter(Boolean).map(l => JSON.parse(l));
const households = {};
const scopeOf = r => `${r.dataset_id}:${r.release}:household:${r.subject_scope.key}`;
for (const r of records) {
  if (r.entity_type === "household") households[`${r.dataset_id}:${r.release}:household:${r.source_key}`] ??= {memory: [], care: [], observation: []};
  if (r.entity_type !== "request" || r.state !== "active") continue;
  const h = (households[scopeOf(r)] ??= {memory: [], care: [], observation: []});
  const request_id = `${r.dataset_id}:${r.release}:request:${r.source_key}`;
  if (r.request_kind === "memory")
    h.memory.push({request_id, property: r.property, spaces: r.spaces, construct: r.construct, attribution: r.attribution,
                   reference_window: [r.window_start, r.window_end], monitor_window: [r.monitor_start, r.monitor_end],
                   first_cutoff: r.first_cutoff});
  else if (r.request_kind === "care_decision")
    h.care.push({request_id, policy_id: r.policy_id, policy_version: r.policy_version, episode_key: r.episode_key,
                 sources: r.sources, first_cutoff: r.first_cutoff});
  else if (r.request_kind === "observation_assessment")
    h.observation.push({request_id, property: r.property, space: r.spatial_scope, predicate: r.predicate,
                        window: [r.window_start, r.window_end], first_cutoff: r.first_cutoff});
}
return {sha256, households};
}
const def = await derive("household.records.jsonl");
const sha256 = def.sha256, households = def.households;
const scenarios = {[meta.default_scenario || "judge"]: {fixture: {id: meta.fixture_id, sha256}, households}};
for (const sc of meta.scenarios || []) {
  const d = await derive(sc.records.replace(/^\.\//, ""));
  scenarios[sc.key] = {fixture: {id: sc.fixture_id, sha256: d.sha256}, households: d.households};
}
const out = {
  contract: "unspoken.frontend.entry-points/0.2",
  generator: "frontend/tools/entry-points.mjs",
  basis: "durable request records of the release bundle; no household index read is published (D-02)",
  bundle_id: meta.bundle_id, bundle_code_commit: meta.code_commit,
  fixture: {id: meta.fixture_id, sha256}, science: meta.science, synthetic: meta.synthetic === true,
  households, scenarios,
};
process.stdout.write(JSON.stringify(out, null, 2) + "\n");
