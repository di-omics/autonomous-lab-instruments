"use strict";

const assert = require("node:assert/strict");
const { spawnSync } = require("node:child_process");
const path = require("node:path");
for (const file of ["genomics", "flow", "screen", "cases", "readouts", "engine"]) require(`./${file}.js`);

const { genomics, flow, screen } = globalThis.workcellData;
const { options, compute } = globalThis.WorkcellReadouts;
const engine = globalThis.WorkcellEngine;
const matrix = genomics.records.find(item => item.id === "GX-714");
assert.deepEqual(options("genomics", matrix.primary).map(item => item.id), ["column-1", "column-2"]);
assert.equal(compute("genomics", matrix.primary, "column-1").value, "20 shown counts");
assert.equal(compute("genomics", matrix.primary, "column-2").value, "21 shown counts");
assert.deepEqual(options("genomics", matrix.crosscheck), []);
assert.deepEqual(options("flow", matrix.primary), []);

const flowRecord = flow.records.find(item => item.id === "FC-284");
const record = structuredClone(flowRecord);
const state = engine.create();
engine.readout(record, state, "primary", "parent-0");
assert.equal(state.events.length, 0);
engine.inspect(record, state, "primary");
record.primary.table.rows[0][2] = 16;
engine.readout(record, state, "primary", "parent-0");
const first = state.events.at(-1);
assert.deepEqual(first.reading, {
  label: "Amber fraction · Singlet beads", value: "66.7%", detail: "8 amber events / 12 parent events (Singlet beads)."
});
assert.ok(Object.isFrozen(first.reading));
engine.readout(record, state, "primary", "parent-1");
assert.equal(state.events.at(-1).reading.value, "50.0%");
assert.equal(options("flow", flowRecord.crosscheck).length, 1);
assert.equal(compute("flow", flowRecord.crosscheck, "parent-1"), null);
assert.deepEqual(options("flow", { table: { ...record.primary.table, rows: [["All events", 0, 0]] } }), []);

for (const [id, source, value] of [
  ["OPT-01", "primary", "Method A"], ["OPT-04", "crosscheck", "Method B"],
  ["OPT-05", "primary", "No preference"], ["OPT-05", "crosscheck", "No preference"],
  ["OPT-06", "primary", "Method B"]
]) {
  const evidence = screen.records.find(item => item.id === id)[source];
  const result = compute("screen", evidence, "compare");
  assert.equal(result.value, value);
  assert.ok(result.detail.includes(`Margin of ${Math.abs(evidence.counts.methodA - evidence.counts.methodB)} label`));
}
assert.deepEqual(options("screen", screen.records.find(item => item.id === "OPT-03").crosscheck), []);

const commands = [
  { op: "open", cell: "flow", id: flowRecord.id },
  { op: "readout", key: "primary", option: "parent-0" },
  { op: "inspect", key: "primary" },
  { op: "readout", key: "primary", option: "parent-0" },
  { op: "readout", key: "primary", option: "parent-1" },
  { op: "readout", key: "primary", option: "parent-9" },
  { op: "trace" },
  { op: "propose", decision: "hold", cites: [] },
  { op: "readout", key: "primary", option: "parent-0" }
];
const cli = spawnSync(process.execPath, [path.join(__dirname, "replay.cjs")], {
  input: commands.map(row => JSON.stringify(row)).join("\n"), encoding: "utf8"
});
assert.equal(cli.status, 0, cli.stderr);
const replies = cli.stdout.trim().split("\n").map(line => JSON.parse(line));
assert.equal(replies[1].error.code, "unobserved_source");
assert.deepEqual(replies[2].options, options("flow", flowRecord.primary));
assert.deepEqual(replies[3].reading, first.reading);
assert.equal(replies[5].error.code, "invalid_option");
assert.deepEqual(replies[6].events, state.events);
assert.equal(replies[8].error.code, "decision_final");
