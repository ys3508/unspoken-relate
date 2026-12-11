import test from "node:test";
import assert from "node:assert/strict";
import {ReadCache} from "../assets/platform/cache.js";
import {buildModel, completeness, labelledDiff} from "../assets/platform/graph.js";

test("refusal, withdrawal and erasure purge cached content for that scope and block re-caching", () => {
  for (const signal of ["refused", "withdrawn", "erased"]) {
    const c = new ReadCache();
    c.put("H1", "receipt", {v: 1}, {data: "secret"}); c.put("H2", "receipt", {v: 1}, {data: "other"});
    c.apply(signal, "H1");
    assert.equal(c.get("H1", "receipt", {v: 1}), undefined, signal);
    c.put("H1", "receipt", {v: 1}, {data: "again"});
    assert.equal(c.get("H1", "receipt", {v: 1}), undefined, `${signal}: no re-caching while revoked`);
    assert.deepEqual(c.get("H2", "receipt", {v: 1}), {data: "other"}, "other households unaffected");
  }
});
test("session loss clears everything; a regrant restores caching but not old content", () => {
  const c = new ReadCache();
  c.put("H1", "k", {}, {d: 1}); c.apply("session_expired"); assert.equal(c.get("H1", "k", {}), undefined);
  c.apply("refused", "H1"); c.regrant("H1"); assert.equal(c.get("H1", "k", {}), undefined);
  c.put("H1", "k", {}, {d: 2}); assert.deepEqual(c.get("H1", "k", {}), {d: 2});
});
test("a subgraph is partial unless the engine says complete; client diffs are labelled structural", () => {
  assert.equal(completeness({nodes: [], edges: []}), "partial");
  assert.equal(completeness({complete: "yes"}), "partial");
  assert.equal(completeness({complete: true}), "complete");
  const d = labelledDiff(buildModel({nodes: [{id: "a"}]}), buildModel({nodes: [{id: "b"}]}));
  assert.deepEqual([d.kind, d.authoritative], ["structural", false]);
});
