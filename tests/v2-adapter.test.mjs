import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { validateEnvelope, partitionMemory, CONTRACT } from "../assets/v2.js";

const fixture = async name => JSON.parse(await readFile(new URL(`../data/v2-trace/${name}`, import.meta.url)));

test("accepts the generated capabilities contract", async () => {
  const value = validateEnvelope(await fixture("01_capabilities.json"), "capabilities");
  assert.equal(value.contract, CONTRACT);
  assert.equal(value.synthetic, true);
});

test("partitions real engine-generated memory objects", async () => {
  const parts = partitionMemory(await fixture("02_memory_objects_current.json"));
  assert.ok(parts.summaries.length >= 15);
  assert.equal(parts.baselines.length, 2);
  assert.equal(parts.changes.length, 1);
});

test("fails closed on a wrong contract", () => {
  assert.throws(() => validateEnvelope({ contract:"wrong", kind:"capabilities", synthetic:true }, "capabilities"), /Unsupported/);
});

test("surfaces access errors instead of rendering guessed data", () => {
  assert.throws(() => validateEnvelope({ contract:CONTRACT, kind:"error", synthetic:true, error:{code:"scope_not_granted"} }, "receipt"), /scope_not_granted/);
});
