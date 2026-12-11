// Unit tests for the product layer's pure rules: authorisation epochs, the corrected privacy
// presentation (backend 9637e3e / Gate 3 G3-08), scientific boundary standing (retraction), and
// ingest record construction. Developer tests, not independent acceptance.
import test from "node:test";
import assert from "node:assert/strict";
import {app, newEpoch, ticket, paint, StaleResponse, read} from "../assets/product/app.js";
import {missingRows, receiptStanding} from "../assets/product/ui.js";
import {completenessHTML} from "../assets/product/graph-view.js";
import {boundaryStanding} from "../assets/product/research.js";
import {idParts, entityOf, logicalOf} from "../assets/product/format.js";
import * as R from "../assets/product/records.js";

test("a ticket from an earlier epoch can no longer paint", () => {
  const el = {innerHTML: "before"};
  const t = ticket();
  assert.equal(paint(el, "first", t), true);
  newEpoch();
  assert.equal(t.live(), false);
  assert.equal(t.signal.aborted, true, "requests of the previous epoch are aborted");
  assert.equal(paint(el, "late response", t), false);
  assert.equal(el.innerHTML, "first");
});

test("a response arriving after an epoch change is withheld, never returned", async () => {
  let release;
  app.client = {request: () => new Promise(r => { release = r; })};
  app.scope = "synthetic:mem1:household:home-a";
  const t = ticket(), pending = read("care", {request_id: "x"}, t);
  newEpoch();
  release({kind: "care", data: {secret: true}});
  await assert.rejects(pending, e => e instanceof StaleResponse);
});

test("unavailable inputs are one count with no split and no reason", () => {
  const html = missingRows({inputs_not_available_to_caller: 3, erased_inputs: 0, reasons: []});
  assert.match(html, /3 inputs are not available to you/);
  assert.doesNotMatch(html, /household|foreign|nonexistent|withheld|missing id/i);
  assert.match(missingRows({}), /Nothing missing or unavailable/);
});

test("receipt standing reports incomplete lineage and non-reproducibility as the engine states", () => {
  const html = receiptStanding({lineage_access: "incomplete", reproducibility: "not_reproducible:inputs_not_available"});
  assert.match(html, /data-lineage-access="incomplete"/);
  assert.match(html, /incomplete for you/);
  assert.match(html, /Cannot be reproduced by you/);
  assert.match(receiptStanding({lineage_access: "complete", reproducibility: "reproducible_from_journal_prefix"}), /evidence trail complete/);
});

test("a graph is complete only when the engine says so", () => {
  assert.match(completenessHTML({complete: true, inputs_not_available_to_caller: 0, truncated: []}), /data-complete="true"/);
  const partial = completenessHTML({complete: false, inputs_not_available_to_caller: 2, truncated: ["depth"]});
  assert.match(partial, /data-complete="false"/);
  assert.match(partial, /2 inputs are not available to you/);
  assert.match(partial, /depth limit/);
  assert.match(completenessHTML({inputs_not_available_to_caller: 0}), /data-complete="false"/, "absent `complete` is not complete");
  assert.doesNotMatch(partial, /household|foreign|nonexistent/i);
});

test("a retracted boundary is history, never an active restriction", () => {
  assert.equal(boundaryStanding({boundary_kind: "product_constraint", retracted: true, enforced: false, applicability: "applicable"}).key, "retracted");
  assert.equal(boundaryStanding({boundary_kind: "product_constraint", retracted: true, enforced: true}).key, "retracted", "retraction wins even if a stale flag says enforced");
  assert.equal(boundaryStanding({boundary_kind: "product_constraint", retracted: false, enforced: true}).key, "enforced");
  assert.equal(boundaryStanding({boundary_kind: "product_constraint", retracted: false, enforced: false, applicability: "not_applicable"}).key, "not_applicable");
  assert.equal(boundaryStanding({boundary_kind: "open_question", enforced: false}).key, "context");
});

test("ids follow the ingest contract namespace:release:type:key[@version]", () => {
  const p = idParts("synthetic:mem1:context:ui-ctx-1@2");
  assert.deepEqual([p.namespace, p.release, p.type, p.key, p.version], ["synthetic", "mem1", "context", "ui-ctx-1", 2]);
  assert.equal(entityOf("synthetic:mem1:context:k@1"), "context_fact");
  assert.equal(logicalOf("a:b:c:d@3"), "a:b:c:d");
});

test("command records carry the contract's required fields and the household's namespace", () => {
  const s = "synthetic:mem1:household:home-a";
  const er = R.evidenceRequestEvent(s, {requestKey: "r1", event: "request", actor: "carer-3", at: "2026-03-17T18:00:00Z", recommendation_id: ["x@1"], candidate_kind: "verify_device_coverage", change_key: "c"});
  for (const k of ["contract", "origin", "dataset_id", "release", "entity_type", "source_key", "subject_scope", "request_key", "event", "actor_id", "occurred_at", "available_at", "availability_basis"]) assert.ok(k in er, k);
  assert.deepEqual([er.dataset_id, er.release, er.subject_scope.key], ["synthetic", "mem1", "home-a"]);
  const sensor = R.hypotheticalSensor(s, {modality: "motion", property: "presence", space: "hall", from: "2026-03-11T00:00:00Z", to: "2026-03-17T00:00:00Z", at: "2026-03-17T18:00:00Z"});
  assert.deepEqual(sensor.map(r => r.entity_type), ["channel", "placement", "coverage"]);
  assert.ok(sensor[0].available_at, "a channel added after the release states when it became known");
  assert.notEqual(R.uniqueKey("a"), R.uniqueKey("a"));
});
