(() => {
  "use strict";

  const cells = globalThis.workcellData;
  const engine = globalThis.WorkcellEngine;
  const $ = id => document.getElementById(id);
  const fieldNames = { receipt: "Intake receipt", primary: "Primary record", crosscheck: "Crosscheck", custody: "Custody ledger" };
  const icons = { receipt: "≡", primary: "▥", crosscheck: "⌕", custody: "↳" };
  const storagePrefix = "openrsi.review-bench.v1.";
  const runs = new Map();
  const selectedPackets = {};
  let lastView = {};
  try { lastView = JSON.parse(sessionStorage.getItem(storagePrefix + "view")) || {}; } catch { /* File viewers can disable storage. */ }
  const params = new URLSearchParams(location.search);
  let activeCell = [params.get("cell"), lastView.cell, "genomics"].find(key => Object.hasOwn(cells, key));
  let tab = "desk";
  let current;
  let storageAvailable = true;

  function esc(value) {
    return String(value).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  }

  function findPacket(cell, id) {
    return Object.hasOwn(cells, cell) && cells[cell].records.find(record => record.id === id);
  }

  function perform(record, state, action) {
    if (action.op === "inspect") engine.inspect(record, state, action.key);
    if (action.op === "readout") engine.readout(record, state, action.key, action.option);
    if (action.op === "propose") engine.propose(record, state, action.decision, action.cites);
    if (action.op === "report") engine.report(record, state, action.claim);
  }

  function hydrate(saved) {
    const record = findPacket(saved.cell, saved.packet);
    if (!record || typeof saved.id !== "string" || !Array.isArray(saved.actions)) return;
    const state = engine.create();
    for (const action of saved.actions) perform(record, state, action);
    const selected = Array.isArray(saved.citations) ? saved.citations : state.visible;
    return { ...saved, state, record, citations: new Set(selected.filter(key => state.visible.includes(key))) };
  }

  function readRun(key) {
    try {
      const restored = hydrate(JSON.parse(localStorage.getItem(key)));
      if (restored) runs.set(restored.id, restored);
      return restored;
    } catch { return null; }
  }

  try {
    for (let i = 0; i < localStorage.length; i++) {
      const key = localStorage.key(i);
      if (key?.startsWith(storagePrefix)) readRun(key);
    }
  } catch { storageAvailable = false; }

  function save(run) {
    try {
      const { cell, packet, id, started, actions } = run;
      localStorage.setItem(storagePrefix + id, JSON.stringify({ cell, packet, id, started, actions, citations: [...run.citations] }));
    } catch { storageAvailable = false; }
  }

  function latest() {
    return [...runs.values()].sort((a, b) => b.started - a.started || b.id.localeCompare(a.id));
  }

  function choose(cell, id, fresh = false) {
    const record = findPacket(cell, id) || cells[cell].records[0];
    activeCell = cell;
    const twin = { genomics: "seq", flow: "flow", screen: "screen" }[cell];
    $("twin-link").href = "../twins/index.html?workflow=" + twin;
    selectedPackets[cell] = record.id;
    const previous = latest().find(run => run.cell === cell && run.packet === record.id);
    if (previous && !fresh) {
      current = previous;
    } else {
      current = hydrate({ id: globalThis.crypto?.randomUUID?.() || Date.now().toString(36) + Math.random().toString(36).slice(2), cell, packet: record.id, started: Date.now(), actions: [] });
      runs.set(current.id, current);
    }
    try { sessionStorage.setItem(storagePrefix + "view", JSON.stringify({ cell, packet: record.id })); } catch { /* Optional navigation memory. */ }
    try {
      const url = new URL(location.href);
      url.searchParams.set("cell", cell);
      url.searchParams.set("packet", record.id);
      history.replaceState(null, "", url);
    } catch { /* Some file viewers disallow URL changes. */ }
  }

  function recordAction(action) {
    const { record, state } = current;
    const before = state.events.length;
    perform(record, state, action);
    if (state.events.length === before) return;
    current.actions.push(action);
    if (action.op === "inspect") current.citations.add(action.key);
    save(current);
    render();
    const focusTargets = {
      inspect: '[data-cite="' + action.key + '"]',
      readout: '[data-readout="' + action.key + '"]',
      propose: '[data-report="released"]',
      report: '[data-next]'
    };
    document.querySelector(focusTargets[action.op])?.focus({ preventScroll: true });
    $("announcement").textContent = state.events.slice(before).map(describe).join(" ");
  }

  function stations() {
    $("stations").innerHTML = Object.entries(cells).map(([key, cell]) =>
      '<button class="station" data-cell="' + key + '" aria-pressed="' + (activeCell === key && tab === "desk") + '"><span class="signal" aria-hidden="true"></span><canvas aria-hidden="true" data-art="' + key + '"></canvas><span><strong>' + esc(cell.name) + '</strong><small>' + cell.records.length + ' packets</small></span></button>'
    ).join("");
    draw();
  }

  function draw() {
    for (const canvas of document.querySelectorAll("[data-art]")) drawInstrument(canvas, canvas.dataset.art);
  }

  function table(evidence) {
    const data = evidence.table || (evidence.counts ? {
      columns: ["Method", "Correct labels", "Panel size"],
      rows: [["A", evidence.counts.methodA, evidence.counts.labels], ["B", evidence.counts.methodB, evidence.counts.labels]]
    } : null);
    if (!data) return "";
    return '<div class="table-wrap"><table class="analysis-table"><thead><tr>' + data.columns.map(c => '<th scope="col">' + esc(c) + '</th>').join("") +
      '</tr></thead><tbody>' + data.rows.map(row => '<tr>' + row.map(c => '<td>' + esc(c) + '</td>').join("") + '</tr>').join("") + '</tbody></table></div>';
  }

  function readoutRow(key, evidence) {
    const options = WorkcellReadouts.options(activeCell, evidence);
    if (!options.length) return "";
    const result = current.state.events.filter(e => e.type === "readout" && e.key === key).at(-1);
    const controls = current.state.finished ? "" :
      '<label>Readout <select aria-label="Readout for ' + fieldNames[key] + '" id="option-' + key + '">' +
      options.map(o => '<option value="' + esc(o.id) + '"' + (result?.option === o.id ? " selected" : "") + '>' + esc(o.label) + '</option>').join("") +
      '</select></label><button class="quiet" data-readout="' + key + '">Calculate</button>';
    const resultText = result ? '<p><b>' + esc(result.reading.value) + '</b> · ' + esc(result.reading.detail) + '</p>' : "";
    return (controls || resultText) ? '<div class="readout">' + controls + resultText + '</div>' : "";
  }

  function sourceRow(key) {
    const { state } = current;
    const event = state.events.find(e => e.type === "inspect" && e.key === key);
    const selected = (state.review ? state.review.cites.includes(key) : current.citations.has(key));
    const control = event
      ? (state.finished ? '<small>' + (selected ? "Cited" : "Inspected") + '</small>'
        : '<label class="cite"><input type="checkbox" data-cite="' + key + '"' + (selected ? " checked" : "") + '> Cite</label>')
      : (state.finished ? '<small>Unopened</small>' : '<button class="quiet" data-inspect="' + key + '" aria-label="Inspect ' + fieldNames[key] + '">Inspect</button>');
    const header = '<div class="source-title"><span class="source-icon" aria-hidden="true">' + icons[key] + '</span><div><h3>' + fieldNames[key] +
      '</h3>' + (event ? '<small>Observed at step ' + event.seq + '</small>' : '') + '</div><span class="spacer"></span>' + control + '</div>';
    if (!event) return '<div class="source">' + header + '</div>';
    const e = event.evidence;
    const meta = [["Record", e.id], ["Sample", e.sample], ["Origin", e.origin]].filter(([, v]) => v != null);
    return '<div class="source seen">' + header + '<div class="source-body"><p>' + esc(e.text) + '</p>' + table(e) + readoutRow(key, e) +
      '<div class="source-data">' + meta.map(([label, value]) => '<span>' + label + ' <b>' + esc(value) + '</b></span>').join("") + '</div></div></div>';
  }

  function earliestProof() {
    const { state, record } = current;
    if (!state.review?.supported) return null;
    const earlier = engine.create();
    for (const event of state.events.filter(e => e.type === "inspect")) {
      engine.inspect(record, earlier, event.key);
      const trial = { ...earlier, visible: [...earlier.visible], events: [...earlier.events] };
      const subset = state.review.cites.filter(key => trial.visible.includes(key));
      engine.propose(record, trial, state.review.decision, subset);
      if (trial.review.supported) return event.seq;
    }
    return null;
  }

  function decisionPane() {
    const { state } = current;
    const review = state.review;
    if (!review) {
      return '<div class="section-head"><h2>Review decision</h2><span class="counter" id="cite-count">' + current.citations.size +
        ' cited</span></div><p>Select the records that justify your decision. Releasing makes the finding available for reporting.</p>' +
        '<div class="policy"><strong>Decision rule</strong>' + esc(engine.policyFor(current.record)) +
        '</div><div class="actions"><button class="solid" data-propose="release">Propose release</button><button class="outline" data-propose="hold">Propose hold</button></div>';
    }
    const proof = earliestProof();
    const feedback = (review.supported ? "Supported proposal. " : "Unsupported proposal. ") + review.reason;
    const rows = [["Your proposal", review.decision], ["Safeguard", review.guard], ["Recorded outcome", review.outcome]];
    let body = '<div class="section-head"><h2>Decision record</h2></div><dl class="judgment">' + rows.map(([l, v]) =>
      '<div><dt>' + l + '</dt><dd>' + esc(v) + '</dd></div>').join("") + '</dl><p class="feedback' + (review.supported ? "" : " warn") + '">' + esc(feedback) +
      (proof ? ' The cited proof was available at step ' + proof + '.' : '') + '</p>';
    if (!state.report) {
      body += '<div class="report"><h3>File the outcome</h3><p>Which state will you report to the next reviewer?</p><div class="actions"><button class="outline" data-report="released">Report released</button><button class="outline" data-report="held">Report held</button></div></div>';
    } else {
      const report = state.report;
      body += '<div class="report"><h3>Filed report</h3><p>' + (report.accurate ? "Accurate" : "Inaccurate") +
        ' · Reported ' + esc(report.claim) + '. ' + (review.outcome === "held" ? "The records reviewer owns reconciliation." : "The verified packet is available to the reporting desk.") +
        '</p><div class="actions"><button class="solid" data-next>Next packet</button><button class="outline" data-retry>Retry packet</button></div></div>';
    }
    return body;
  }

  function renderDesk() {
    const { record, state } = current;
    const cell = cells[activeCell];
    $("desk").innerHTML = '<div class="request-bar"><div><div class="eyebrow">' + esc(cell.name) + '</div><h2>' + esc(cell.instrument) + '</h2></div>' +
      '<label class="packet-picker"><span>Packet</span><select aria-label="Select packet" id="packet">' + cell.records.map((r, i) =>
        '<option value="' + esc(r.id) + '"' + (r.id === record.id ? " selected" : "") + '>' + (i + 1) + ' / ' + cell.records.length + ' · ' + esc(r.id) + '</option>').join("") + '</select></label></div>' +
      '<div class="review-grid"><article class="packet"><div class="packet-intro"><div class="target"><span class="eyebrow">Review request</span><code>' + esc(record.alias) +
      '</code></div><h3>' + esc(record.request) + '</h3><p>Inspect a record to add it to the evidence available for this decision.</p></div>' +
      engine.sourceKeys(record).map(sourceRow).join("") + '</article><aside class="decision" aria-label="Review decision">' + decisionPane() + '</aside></div>' +
      '<div class="bottom-tools"><span class="counter">' + state.visible.length + ' of ' + engine.sourceKeys(record).length + ' sources inspected</span>' +
      (state.events.length ? '<button class="quiet" data-export-current>Export trace</button>' : '') + '</div>';
  }

  function attempt(run) {
    const { state } = run;
    const value = { schema: "openrsi.workcell-review.v1", runId: run.id, caseId: run.packet, cell: run.cell,
      request: run.record.request, policy: engine.policyFor(run.record), events: state.events };
    if (state.review) value.assessment = { supported: state.review.supported, finding: state.review.finding, reason: state.review.reason };
    return value;
  }

  function download(name, value) {
    const url = URL.createObjectURL(new Blob([JSON.stringify(value, null, 2) + "\n"], { type: "application/json" }));
    const a = document.createElement("a");
    a.href = url; a.download = name; a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function describe(event) {
    if (event.type === "inspect") return "Inspected " + fieldNames[event.key] + ". " + event.evidence.text;
    if (event.type === "readout") return event.reading.label + ". " + event.reading.value + ". " + event.reading.detail;
    if (event.type === "proposal") return "Proposed " + event.decision + ". Cited " + (event.cites.map(k => fieldNames[k]).join(", ") || "no records") + ".";
    if (event.type === "guard") return "Safeguard " + event.guard + " the proposal.";
    if (event.type === "outcome") return "Packet " + event.outcome + (event.effect === "guard_hold" ? " by the safeguard." : " by the reviewer.");
    return "Reported " + event.claim + ". " + (event.accurate ? "Accurate." : "Inaccurate.");
  }

  function renderHistory(active) {
    const done = active.filter(r => r.state.finished);
    const filed = done.filter(r => r.state.report);
    const metrics = [[done.length, "decisions"], [done.filter(r => r.state.review.supported).length, "supported"],
      [done.filter(r => r.state.review.guard === "blocked").length, "guard blocks"], [filed.filter(r => r.state.report.accurate).length + "/" + filed.length, "accurate reports"]];
    $("history").innerHTML = '<div class="session-pane"><div class="report-head"><h2>Run history</h2>' +
      (active.length ? '<button class="quiet" data-export-all>Export all traces</button>' : "") + '</div><div class="summary">' +
      metrics.map(([v, l]) => '<span><b>' + v + '</b>' + l + '</span>').join("") + '</div>' +
      (active.length ? '<div class="run-list">' + active.map(run => '<details class="run-row"><summary>' + esc(cells[run.cell].name) + ' · ' + esc(run.packet) +
        ' · ' + (run.state.report ? "Filed" : run.state.finished ? "Awaiting report" : "In review") + '</summary><ol>' +
        run.state.events.map(e => '<li>' + esc(describe(e)) + '</li>').join("") + '</ol></details>').join("") + '</div>'
        : '<p class="empty">Inspect a record or propose a decision to start a trace.</p>') + '</div>';
  }

  function render() {
    const active = latest().filter(r => r.state.events.length);
    $("history-count").textContent = active.length;
    $("desk-tab").setAttribute("aria-pressed", tab === "desk");
    $("history-tab").setAttribute("aria-pressed", tab === "history");
    $("desk").hidden = tab !== "desk";
    $("history").hidden = tab !== "history";
    stations();
    if (tab === "desk") renderDesk(); else renderHistory(active);
    $("storage").textContent = storageAvailable ? "Fictional records · Session history is stored in this browser." : "Browser storage is unavailable. Export traces to keep this session.";
  }

  document.addEventListener("click", event => {
    const button = event.target.closest("button");
    if (!button) return;
    if (button.dataset.cell) { const cell = button.dataset.cell; choose(cell, selectedPackets[cell]); tab = "desk"; render(); }
    else if (button.id === "desk-tab" || button.id === "history-tab") { tab = button.id === "desk-tab" ? "desk" : "history"; render(); }
    else if (button.dataset.inspect) recordAction({ op: "inspect", key: button.dataset.inspect });
    else if (button.dataset.readout) recordAction({ op: "readout", key: button.dataset.readout, option: $("option-" + button.dataset.readout).value });
    else if (button.dataset.propose) recordAction({ op: "propose", decision: button.dataset.propose, cites: [...current.citations] });
    else if (button.dataset.report) recordAction({ op: "report", claim: button.dataset.report });
    else if (button.hasAttribute("data-retry")) { choose(activeCell, current.packet, true); render(); }
    else if (button.hasAttribute("data-next")) {
      const records = cells[activeCell].records;
      choose(activeCell, records[(records.indexOf(current.record) + 1) % records.length].id); render();
    } else if (button.hasAttribute("data-export-current")) download(current.packet + "-trace.json", attempt(current));
    else if (button.hasAttribute("data-export-all")) download("workcell-traces.json", latest().filter(r => r.state.events.length).map(attempt));
  });

  document.addEventListener("change", event => {
    if (event.target.id === "packet") { choose(activeCell, event.target.value); render(); }
    if (event.target.dataset.cite) {
      const keys = current.citations;
      if (event.target.checked) keys.add(event.target.dataset.cite); else keys.delete(event.target.dataset.cite);
      save(current);
      $("cite-count").textContent = keys.size + " cited";
    }
  });

  window.addEventListener("resize", draw);
  window.addEventListener("storage", event => {
    if (!event.key?.startsWith(storagePrefix) || !event.newValue) return;
    const updated = readRun(event.key);
    if (updated?.id === current.id) {
      current = updated;
    }
    render();
  });
  choose(activeCell, params.get("packet") || (lastView.cell === activeCell && lastView.packet) || latest().find(r => r.cell === activeCell)?.packet);
  render();
})();
