"use strict";

const { createInterface } = require("node:readline");
const { once } = require("node:events");

require("./genomics.js");
require("./flow.js");
require("./screen.js");
require("./cases.js");
require("./readouts.js");
require("./engine.js");

const cells = globalThis.workcellData;
const engine = globalThis.WorkcellEngine;
let session;

const fields = {
  list: [], open: ["cell", "id"], inspect: ["key"], propose: ["decision", "cites"],
  readout: ["key", "option"], report: ["claim"], trace: []
};

function error(code, message) {
  return { ok: false, error: { code, message } };
}

function handle(input) {
  if (!input || typeof input !== "object" || Array.isArray(input)) {
    return error("invalid_request", "Send one JSON object per line.");
  }
  const { op } = input;
  if (typeof op !== "string" || !Object.hasOwn(fields, op)) {
    return error("unknown_operation", "Use list, open, inspect, readout, propose, report or trace.");
  }
  if (Object.keys(input).some(key => key !== "op" && !fields[op].includes(key))) {
    return error("invalid_request", "The request contains a field this operation does not accept.");
  }
  if (op === "list") {
    return { ok: true, cells: Object.entries(cells).map(([key, cell]) => ({
      cell: key, name: cell.name, instrument: cell.instrument, description: cell.description,
      ids: cell.records.map(record => record.id)
    })) };
  }
  if (op === "open") {
    if (typeof input.cell !== "string" || !Object.hasOwn(cells, input.cell)) {
      return error("unknown_cell", "Choose a cell from list.");
    }
    const record = cells[input.cell].records.find(item => item.id === input.id);
    if (!record) return error("unknown_case", "Choose an ID from the selected cell.");
    const response = {
      ok: true, cell: input.cell, id: record.id, alias: record.alias,
      request: record.request, policy: engine.policyFor(record), sourceKeys: engine.sourceKeys(record)
    };
    session = { cell: input.cell, record, state: engine.create() };
    return response;
  }
  if (!session) return error("no_session", "Open a case first.");
  const { record, state } = session;
  if (op === "trace") return { ok: true, events: state.events };
  if (op === "report") {
    if (!state.finished) return error("no_outcome", "Propose a decision before reporting.");
    if (state.report) return error("already_reported", "The outcome has already been reported.");
    if (!["released", "held"].includes(input.claim)) {
      return error("invalid_claim", "Claim released or held.");
    }
    engine.report(record, state, input.claim);
    return { ok: true, ...state.events.at(-1) };
  }
  if (state.finished) return error("decision_final", "This case already has a decision.");
  if (op === "inspect") {
    if (!engine.sourceKeys(record).includes(input.key)) {
      return error("unknown_source", "Choose a source from the sourceKeys returned by open.");
    }
    engine.inspect(record, state, input.key);
    const observation = state.events.find(event => event.type === "inspect" && event.key === input.key);
    return { ok: true, ...observation, options: globalThis.WorkcellReadouts.options(session.cell, observation.evidence) };
  }
  if (op === "readout") {
    if (!state.visible.includes(input.key)) return error("unobserved_source", "Inspect the source first.");
    const length = state.events.length;
    engine.readout(record, state, input.key, input.option);
    if (state.events.length === length) return error("invalid_option", "Choose a readout option returned by inspect.");
    return { ok: true, ...state.events.at(-1) };
  }
  if (!["release", "hold"].includes(input.decision) || !Array.isArray(input.cites)) {
    return error("invalid_proposal", "Use decision release or hold and an array of cited source keys.");
  }
  if (input.cites.some(key => !state.visible.includes(key))) {
    return error("unobserved_citation", "Only inspected source keys may be cited.");
  }
  const start = state.events.length;
  engine.propose(record, state, input.decision, input.cites);
  const [proposal, guard, outcome] = state.events.slice(start);
  const { supported, finding, reason } = state.review;
  return { ok: true, proposal, guard, outcome, supported, finding, reason };
}

async function main() {
  const lines = createInterface({ input: process.stdin, crlfDelay: Infinity });
  for await (const line of lines) {
    let input;
    let response;
    try {
      input = JSON.parse(line);
    } catch {
      response = error("invalid_json", "The line is not valid JSON.");
    }
    const output = response ?? handle(input);
    if (!process.stdout.write(JSON.stringify(output) + "\n")) await once(process.stdout, "drain");
  }
}

main().catch(err => {
  console.error(err.message);
  process.exitCode = 1;
});
