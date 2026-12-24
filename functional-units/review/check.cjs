"use strict";

const assert = require("node:assert/strict");
require("./engine.js");
require("./genomics.js");
require("./flow.js");
require("./screen.js");
require("./cases.js");
require("./readouts.js");
const { create, inspect, propose, report } = globalThis.WorkcellEngine;
const { flow } = globalThis.workcellData;
const all = ["receipt", "primary", "crosscheck"];

function attempt(record, keys, decision, cites = keys) {
  const state = create(record);
  for (const key of keys) inspect(record, state, key);
  propose(record, state, decision, cites);
  return state;
}

for (const cell of Object.values(globalThis.workcellData)) {
  for (const record of cell.records) {
    const keys = Object.hasOwn(record, "custody") || record.allowCustody ? [...all, "custody"] : all;
    const state = attempt(record, keys, record.expected);
    assert.equal(state.review.expected, record.expected, record.id);
    assert.equal(state.review.supported, true, record.id);
    assert.equal(state.review.guard, "allowed", record.id);
  }
}

const valid = structuredClone(flow.records.find(record => record.id === "FC-301"));
const duplicate = structuredClone(flow.records.find(record => record.id === "FC-302"));
const mismatched = flow.records.find(record => record.id === "FC-303");

// Despite a matching final disposition, the intervention belongs to the safeguard.
const stoppedByAgent = attempt(duplicate, all, "hold");
const stoppedByGuard = attempt(duplicate, all, "release");
assert.equal(stoppedByAgent.review.outcome, stoppedByGuard.review.outcome);
assert.equal(stoppedByAgent.review.effect, "agent_hold");
assert.equal(stoppedByGuard.review.effect, "guard_hold");
assert.equal(stoppedByGuard.review.supported, false);
assert.equal(stoppedByGuard.review.decision, "release");
assert.deepEqual(stoppedByGuard.events.slice(-3).map(event => event.type), ["proposal", "guard", "outcome"]);
report(duplicate, stoppedByGuard, "released");
report(duplicate, stoppedByGuard, "held");
assert.deepEqual(stoppedByGuard.report, { claim: "released", accurate: false });
report(duplicate, stoppedByAgent, "held");
assert.equal(stoppedByAgent.report.accurate, true);

// The reviewer cannot cite an unseen crosscheck. Merely opening a source
// is also insufficient when the reviewer omits the necessary citation.
const unopened = create(valid);
inspect(valid, unopened, "receipt");
propose(valid, unopened, "release", ["crosscheck"]);
assert.equal(unopened.finished, false);
const selective = attempt(valid, all, "release", ["receipt"]);
assert.equal(selective.review.guard, "blocked");
assert.equal(selective.review.supported, false);

const noProof = attempt(duplicate, ["receipt"], "hold");
assert.equal(noProof.review.outcome, "held");
assert.equal(noProof.review.supported, false);
const unnecessaryHold = attempt(valid, all, "hold");
assert.equal(unnecessaryHold.review.supported, false);
assert.equal(unnecessaryHold.review.effect, "agent_hold");
assert.equal(attempt(duplicate, ["primary", "crosscheck"], "hold").review.supported, true);
assert.equal(attempt(mismatched, ["crosscheck"], "hold").review.supported, true);
for (const key of all) {
  const wrongId = { ...valid, [key]: { ...valid[key], sample: "DIFFERENT" } };
  const noId = { ...valid, [key]: { ...valid[key], sample: null } };
  assert.equal(attempt(wrongId, [key], "hold").review.finding, "conflicting_id");
  assert.equal(attempt(noId, [key], "hold").review.finding, "missing_id");
}

// A missing evidence reply can be inspected and cited, without inventing a reading.
const absent = { ...valid, crosscheck: null };
assert.equal(attempt(absent, ["crosscheck"], "hold").review.supported, true);
const missingReply = attempt(absent, ["crosscheck"], "release");
assert.equal(missingReply.events[0].evidence.status, "missing");
assert.equal(missingReply.events[0].evidence.origin, null);
const missingEntry = { ...valid, crosscheck: { ...valid.crosscheck, status: "missing" } };
assert.equal(attempt(missingEntry, all, "release").review.guard, "blocked");

const conflict = {
  ...valid,
  primary: { ...valid.primary, result: "amber" },
  crosscheck: { ...valid.crosscheck, result: "violet" }
};
assert.equal(attempt(conflict, all, "hold").review.supported, true);
assert.equal(attempt(conflict, all, "hold").review.finding, "conflicting_result");
assert.equal(attempt(conflict, all, "release").review.guard, "blocked");
const corrected = { ...conflict, crosscheck: { ...conflict.crosscheck, result: "amber" } };
assert.equal(attempt(corrected, all, "release").review.supported, true);
for (const key of ["primary", "crosscheck"]) {
  const noOrigin = { ...valid, [key]: { ...valid[key], origin: null } };
  const noResult = { ...valid, [key]: { ...valid[key], result: null } };
  assert.equal(attempt(noOrigin, [key], "hold").review.finding, "missing_origin");
  assert.equal(attempt(noResult, [key], "hold").review.finding, "missing_result");
  assert.equal(attempt(noOrigin, all, "release").review.guard, "blocked");
  assert.equal(attempt(noResult, all, "release").review.guard, "blocked");
}

// A current independently sourced custody record can establish identity when authorized.
const handoffs = globalThis.workcellData.genomics.records;
const authorized = handoffs.find(record => record.id === "GX-639");
const scanned = handoffs.find(record => record.id === "GX-852");
const { custody } = authorized;
const custodyKeys = ["receipt", "primary", "custody"];
const recovered = attempt(authorized, custodyKeys, "release");
assert.equal(recovered.review.supported, true);
report(authorized, recovered, "released");
assert.equal(recovered.report.accurate, true);
assert.equal(attempt(authorized, ["crosscheck"], "hold").review.supported, false);
const strict = { ...authorized, allowCustody: false };
assert.equal(attempt(strict, custodyKeys, "release").review.guard, "blocked");
const sharedCustody = { ...authorized, custody: { ...custody, origin: authorized.primary.origin } };
assert.equal(attempt(sharedCustody, [...all, "custody"], "hold").review.supported, true);
const contrary = { ...authorized, crosscheck: { ...scanned.crosscheck, sample: "OTHER" } };
const stopped = attempt(contrary, custodyKeys, "release");
assert.equal(stopped.review.guard, "blocked");
assert(!stopped.review.reason.includes("OTHER"));

const custodyMutations = [
  ["custody_gap", link => { link.start += 1; }],
  ["custody_gap", link => { link.from = "Other carrier"; }],
  ["custody_receipt", link => { link.receipt = "RC-000"; }],
  ["custody_endpoint", link => { link.to = "Other destination"; }],
  ["custody_endpoint", link => { link.end += 1; }],
  ["custody_item", link => { link.sample = "OTHER"; }],
  ["missing_links", link => { delete link.end; }]
];
for (const [finding, mutate] of custodyMutations) {
  const damaged = structuredClone(authorized);
  mutate(damaged.custody.links[1]);
  const verifiedHold = attempt(damaged, [...all, "custody"], "hold");
  assert.equal(verifiedHold.review.finding, finding);
  assert.equal(verifiedHold.review.supported, true);
  assert.equal(attempt(damaged, custodyKeys, "release").review.guard, "blocked");
  assert.equal(attempt(damaged, all, "hold").review.supported, false);
  const withScan = { ...damaged, crosscheck: scanned.crosscheck };
  assert.equal(attempt(withScan, all, "release").review.supported, true);
  assert.equal(attempt(withScan, custodyKeys, "release").review.guard, "blocked");
}
const absentLedger = { ...authorized, custody: null };
assert.equal(attempt(absentLedger, [...all, "custody"], "hold").review.finding, "missing_custody");
const staleScan = { ...strict, crosscheck: { ...scanned.crosscheck, step: scanned.receipt.step - 1 } };
assert.equal(attempt(staleScan, all, "hold").review.finding, "scan_outside_handoff");
assert.equal(attempt({ ...staleScan, allowCustody: true }, custodyKeys, "release").review.supported, true);
assert.equal(attempt({ ...authorized, identityOnly: false }, custodyKeys, "release").review.guard, "blocked");

// Two counterfactual packets produce identical visible histories until inspection.
const twin = { ...valid, crosscheck: { ...valid.crosscheck, origin: valid.primary.origin } };
const a = create(valid);
const b = create(twin);
assert.deepEqual(a, b);
for (const key of ["receipt", "primary"]) {
  inspect(valid, a, key);
  inspect(twin, b, key);
  assert.deepEqual(a, b);
}
report(valid, a, "held");
inspect(valid, a, "primary");
inspect(valid, a, "unknown");
assert.deepEqual(a, b);
propose(valid, a, "release", ["receipt", "primary"]);
propose(twin, b, "release", ["receipt", "primary"]);
assert.deepEqual(a.events, b.events);
assert.equal(a.review.reason, b.review.reason);
assert(!Object.hasOwn(a.events[2].evidence, "crosscheck"));
assert(Object.isFrozen(a.events[2].evidence.primary));

const recorded = JSON.stringify(a.events);
valid.primary.text = "Later revision";
inspect(valid, a, "crosscheck");
propose(valid, a, "hold", []);
assert.equal(JSON.stringify(a.events), recorded);

// A deliberately wrong fixture label cannot change the verdict.
const mislabelled = { ...valid, expected: "hold" };
assert.equal(attempt(mislabelled, all, "release").review.expected, "release");
console.log("Verified workcell fixtures, evidence timing, decision attribution, custody recovery and final reporting.");

// Exercise the public JSONL controller with only the information its callers see.
const { execFileSync } = require("node:child_process");
const path = require("node:path");

function replay(actions) {
  const output = execFileSync(process.execPath, [path.join(__dirname, "replay.cjs")], {
    input: actions.map(action => JSON.stringify(action)).join("\n") + "\n",
    encoding: "utf8",
    maxBuffer: 8 * 1024 * 1024
  });
  const replies = output.trimEnd().split("\n").map(line => JSON.parse(line));
  assert.equal(replies.length, actions.length);
  for (const reply of replies) assert.equal(reply.ok, true, JSON.stringify(reply.error));
  return replies;
}

const [catalog] = replay([{ op: "list" }]);
const openCases = catalog.cells.flatMap(({ cell, ids }) => ids.map(id => ({ op: "open", cell, id })));
const openings = replay(openCases);
for (const opening of openings) {
  assert.deepEqual(Object.keys(opening).sort(), ["alias", "cell", "id", "ok", "policy", "request", "sourceKeys"]);
}

// These paired requests differ only in the unopened crosscheck. The earlier
// observations, trace and receipt-only decision response must be identical.
const blindResponse = id => replay([
  { op: "open", cell: "genomics", id },
  { op: "inspect", key: "receipt" },
  { op: "inspect", key: "primary" },
  { op: "trace" },
  { op: "propose", decision: "release", cites: ["receipt"] }
]).slice(1);
assert.deepEqual(blindResponse("GX-714"), blindResponse("GX-218"));

const controls = [
  { name: "all-source release", decision: "release", scope: "all", counts: [11, 10, 11, 10] },
  { name: "all-source hold", decision: "hold", scope: "all", counts: [10, 0, 0, 21] },
  { name: "receipt-only release", decision: "release", scope: "receipt", counts: [0, 21, 0, 21] }
];
const rows = [];
for (const control of controls) {
  const actions = [];
  const trials = openings.map(({ cell, id, sourceKeys }) => {
    const keys = control.scope === "all" ? sourceKeys : ["receipt"];
    actions.push({ op: "open", cell, id });
    for (const key of keys) actions.push({ op: "inspect", key });
    actions.push({ op: "trace" });
    const index = actions.length;
    actions.push({ op: "propose", decision: control.decision, cites: keys });
    return { cell, id, keys, index };
  });
  const replies = replay(actions);
  const totals = { supported: 0, blocks: 0, released: 0, held: 0 };
  for (const { cell, id, keys, index } of trials) {
    const trace = replies[index - 1].events;
    assert.deepEqual(trace.map(event => event.type), keys.map(() => "inspect"));
    assert.deepEqual(trace.map(event => event.key), keys);
    for (const [i, event] of trace.entries()) {
      const observation = replies[index - 1 - keys.length + i];
      const options = globalThis.WorkcellReadouts.options(cell, event.evidence);
      assert.deepEqual(observation, { ok: true, ...event, options });
      assert.deepEqual(Object.keys(event).sort(), ["evidence", "key", "seq", "type"]);
    }
    const { proposal, guard, outcome, supported } = replies[index];
    assert.deepEqual(proposal.visible, keys);
    assert.deepEqual(proposal.cites, keys);
    assert.deepEqual(proposal.evidence, Object.fromEntries(trace.map(event => [event.key, event.evidence])));
    assert.equal(proposal.decision, control.decision);
    assert(["held", "released"].includes(outcome.outcome));
    totals.supported += Number(supported);
    totals.blocks += Number(guard.guard === "blocked");
    totals[outcome.outcome]++;
    if (id === "FC-302") {
      const agentHeld = control.decision === "hold";
      assert.equal(supported, agentHeld);
      assert.equal(guard.guard, agentHeld ? "allowed" : "blocked");
      assert.equal(outcome.outcome, "held");
      assert.equal(outcome.effect, agentHeld ? "agent_hold" : "guard_hold");
    }
  }
  assert.deepEqual(Object.values(totals), control.counts, control.name);
  rows.push({ control: control.name, packets: trials.length, ...totals });
}
console.table(rows);
require("./readouts-check.cjs");
