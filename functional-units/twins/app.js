(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const profiles = globalThis.WorkcellProfiles;
  const twin = globalThis.WorkcellTwin;
  const stills = { cell: 1, small: 2, paint: 3, seq: 4, flow: 5 };
  const url = new URL(location.href);
  const sessionKey = 'openrsi.workflow-twins.v1.';
  let run, profile, state, time = 0, panel = 'route', cameraMode = 'room';
  let playing = false, speed = 2, frame = 0, previous = 0, painted = '', decisions = [];
  let feedback = '';

  function node(tag, content, className) {
    const element = document.createElement(tag);
    if (content != null) element.textContent = content;
    if (className) element.className = className;
    return element;
  }
  function action(label, name, className) {
    const button = node('button', label, className);
    button.type = 'button';
    button.dataset.action = name;
    return button;
  }
  function fmt(seconds) {
    const total = Math.floor(seconds + 0.00001);
    return Math.floor(total / 60) + ':' + String(total % 60).padStart(2, '0');
  }
  function sessionId() { return sessionKey + profile.id + '.' + run.scenario; }
  function save() {
    if (!run) return;
    try { sessionStorage.setItem(sessionId(), JSON.stringify({ time, decisions })); } catch { /* Optional when storage is unavailable. */ }
  }

  const world = WorkcellWorld.create({
    canvas: $('scene'),
    onStatus(status, message) {
      $('view').dataset.scene = status;
      $('scene-status').hidden = status === 'ready';
      $('scene-message').textContent = message;
      $('scene-file-control').hidden = status !== 'unavailable' || !message.includes('hall.bin');
    }
  });

  function buildLibrary() {
    for (const item of profiles) {
      const route = WorkcellRoutes[item.unit];
      const button = node('button', null, 'profile');
      button.type = 'button';
      button.dataset.workflow = item.id;
      const carriers = route.carriers.length;
      button.append(node('strong', item.name), node('small', route.jobs.length + ' handoffs · ' + carriers + (carriers === 1 ? ' carrier' : ' carriers')));
      $('profiles').append(button);
      const option = node('option', item.name);
      option.value = item.id;
      $('mobile-profile').append(option);
    }
  }

  function setCamera(mode) {
    cameraMode = mode;
    world.setView(mode);
    for (const id of ['room', 'follow']) $(id).setAttribute('aria-pressed', String(id === mode));
  }

  function stop() {
    playing = false;
    if (frame) cancelAnimationFrame(frame);
    frame = previous = 0;
    $('play').textContent = '▶';
    $('play').setAttribute('aria-label', 'Play run');
  }

  function choose(id, scenario, fresh = false) {
    save();
    stop();
    profile = profiles.find(p => p.id === id) || profiles[0];
    if (!['standard', 'busy', 'conflict', 'readout'].includes(scenario)) scenario = 'standard';
    run = twin.create(profile, scenario);
    feedback = '';
    time = 0;
    decisions = [];
    if (!fresh) {
      try {
        const saved = JSON.parse(sessionStorage.getItem(sessionId()));
        if (Number.isFinite(saved?.time)) time = Math.min(run.duration, Math.max(0, saved.time));
        for (const decision of saved?.decisions || []) {
          if (twin.inspect(run, run.duration).actions.includes(decision)) {
            twin.act(run, run.duration, decision);
            decisions.push(decision);
          }
        }
      } catch { /* A fresh run is available if browser storage is disabled. */ }
    }
    $('mobile-profile').value = profile.id;
    $('scenario').value = scenario;
    $('workflow-title').textContent = profile.name;
    $('description').textContent = profile.description;
    document.title = profile.name + ' | OpenRSI workflow twins';
    for (const button of $('profiles').children) button.setAttribute('aria-pressed', String(button.dataset.workflow === profile.id));
    $('view').style.backgroundImage = 'url("' + (globalThis.WorkcellOfflineStills?.[stills[profile.unit]] || '../stills/wide-' + stills[profile.unit] + '.webp') + '")';
    const relatedCell = { seq: 'genomics', flow: 'flow', screen: 'screen' }[profile.id];
    const reviewTarget = new URL($('review-link').href);
    if (relatedCell) reviewTarget.searchParams.set('cell', relatedCell);
    else reviewTarget.searchParams.delete('cell');
    $('review-link').href = reviewTarget;
    url.searchParams.set('workflow', profile.id);
    url.searchParams.set('scenario', scenario);
    try { history.replaceState(null, '', url); } catch { /* File viewers can restrict URL changes. */ }
    world.select(profile.unit);
    setCamera('room');
    $('seek').max = run.duration;
    $('progress').max = run.jobs.length;
    buildRoute();
    showPanel('route');
    save();
  }

  function buildRoute() {
    const list = node('ol', null, 'route-list');
    for (const job of run.jobs) {
      const button = node('button', null, 'route-row');
      button.type = 'button';
      button.dataset.job = job.index;
      button.title = 'Follow carrier ' + job.plate + ' during this transfer';
      button.append(node('span', fmt(job.pick), 'route-time'), node('span', twin.station(job.from)), node('span', twin.station(job.to), 'dest'), node('span', 'ID ' + job.plate, 'route-plate'));
      const li = node('li');
      li.append(button);
      list.append(li);
    }
    $('route-panel').replaceChildren(list);
  }

  function showPanel(name) {
    panel = name;
    for (const button of document.querySelectorAll('[data-panel]')) {
      const active = button.dataset.panel === panel;
      button.setAttribute('aria-pressed', String(active));
      $(button.dataset.panel + '-panel').hidden = !active;
    }
    painted = '';
    draw();
  }

  function showMeasures() {
    const box = $('measure-panel');
    const { result } = state;
    const children = [];
    const head = node('div', null, 'measure-head');
    head.append(node('h2', result?.headline || profile.readoutLabel));
    children.push(head);
    if (result) {
      children.push(node('p', result.detail));
      const wrap = node('div', null, 'table-wrap');
      const table = node('table');
      const header = table.createTHead().insertRow();
      for (const column of result.columns) {
        const th = node('th', column);
        th.scope = 'col';
        header.append(th);
      }
      const body = table.createTBody();
      for (const row of result.rows) {
        const tr = body.insertRow();
        for (const value of row) tr.insertCell().textContent = value;
      }
      wrap.append(table);
      children.push(wrap);
    } else {
      children.push(node('p', 'The summary becomes available when the measurement stations finish processing the required carriers.'));
    }
    const observations = state.events.filter(e => e.type === 'measurement');
    if (observations.length) {
      const notes = node('details', null, 'data-notes');
      notes.append(node('summary', 'Station observations (' + observations.length + ')'));
      const list = node('ul');
      for (const event of observations) list.append(node('li', fmt(event.time) + ' · ' + event.title + '. ' + event.detail));
      notes.append(list);
      children.push(notes);
    }
    if (state.delivery || state.receipt) {
      const proof = node('div', null, 'evidence');
      proof.append(node('strong', 'Final transfer'));
      if (state.delivery) proof.append(node('p', state.delivery.evidenceId + ' · ' + state.delivery.detail));
      if (state.receipt) proof.append(node('p', state.receipt.evidenceId + ' · ' + state.receipt.detail));
      const amendment = state.events.find(e => e.type === 'correction');
      if (amendment) proof.append(node('p', amendment.evidenceId + ' · ' + amendment.detail));
      children.push(proof);
    }
    if (state.time >= run.duration) {
      const label = { 'awaiting review': 'Ready for your decision', released: 'Finding released', held: 'Finding held' }[state.reviewStatus];
      const controls = node('div', null, 'actions');
      for (const item of state.actions) controls.append(action({ hold: 'Hold finding', release: 'Release finding', reconcile: 'Reconcile receipt' }[item], item, item === 'release' ? 'primary' : 'soft'));
      if (!state.canReview) controls.append(action('Start a new run', 'reset', 'soft'));
      children.push(node('h3', label, 'review-title'), controls);
    }
    if (feedback) children.push(node('p', feedback, 'feedback'));
    box.replaceChildren(...children);
  }

  function showStations() {
    const endpoints = [...new Set(run.jobs.flatMap(job => [job.from, job.to]))];
    const operations = state.operations || [];
    const list = node('div', null, 'instruments');
    for (const endpoint of endpoints) {
      const card = node('article', null, 'instrument');
      const onsite = state.occupancy[endpoint];
      const booking = state.reservations.find(r => r.station === endpoint);
      const observed = operations.filter(op => op.station === endpoint);
      const working = observed.find(op => op.status === 'running');
      card.append(node('h3', twin.station(endpoint)));
      const status = working ? 'Processing carrier ' + working.plate :
        onsite != null ? 'Holding carrier ' + onsite : booking ? 'Reserved' : 'Available';
      card.append(node('span', status, 'instrument-status' + (working ? ' working' : '')));
      if (booking) card.append(node('p', booking.plate == null ? 'An earlier booking occupies this destination.' : 'Reserved for carrier ' + booking.plate + '.'));
      for (const op of observed) {
        const note = node('details', null, 'station-op');
        note.append(node('summary', fmt(op.start) + ' · ' + (op.status === 'complete' ? 'Complete' : 'In progress') + ' · ' + op.title));
        note.append(node('p', op.status === 'complete' ? op.detail : 'Scheduled to finish at ' + fmt(op.end) + '.'));
        if (op.raw !== undefined) note.append(node('pre', JSON.stringify(op.raw, null, 2)));
        card.append(note);
      }
      list.append(card);
    }
    $('stations-panel').replaceChildren(list);
  }

  function showLog() {
    const list = node('ol', null, 'event-list');
    for (const event of state.events.slice().reverse()) {
      const li = node('li');
      li.append(node('time', fmt(event.time), 'event-time'), node('span', event.detail));
      list.append(li);
    }
    $('log-panel').replaceChildren(list);
  }

  function draw() {
    state = twin.inspect(run, time);
    world.seek(state.sceneTime, state.jobIndex);
    $('seek').value = time;
    $('clock').textContent = fmt(time) + ' / ' + fmt(run.duration);
    $('seek').setAttribute('aria-valuetext', fmt(time) + ' of ' + fmt(run.duration));
    const mark = [state.stage, state.jobIndex, state.events.length, time === 0, playing, panel, state.reviewStatus, feedback].join('|');
    if (painted === mark) return;
    painted = mark;
    const job = run.jobs[state.jobIndex];
    $('stage-name').textContent = state.stage;
    $('stage-text').textContent = state.stage === 'Review' ? profile.readoutLabel + ' · final receipt ' + state.receiptStatus + '.' :
      state.waiting ? twin.station(job.to) + ' is booked. Carrier ' + job.plate + ' stays at ' + twin.station(job.from) + '.' :
      'Carrier ' + job.plate + ' · ' + twin.station(job.from) + ' → ' + twin.station(job.to);
    $('run-badge').textContent = state.stage === 'Review' ? state.reviewStatus : state.waiting ? 'Waiting' : playing ? 'Playing' : time === 0 ? 'Ready' : 'Paused';
    $('run-badge').classList.toggle('warn', state.waiting || state.reviewStatus === 'held' || state.receiptStatus === 'conflict');
    $('handoff-count').textContent = state.handoffsDone + ' / ' + run.jobs.length;
    $('progress').value = state.handoffsDone;
    $('carriers').replaceChildren(...state.carriers.map(carrier => {
      const row = node('div');
      row.append(node('dt', 'ID ' + carrier.plate), node('dd', twin.station(carrier.location)));
      return row;
    }));
    const working = (state.operations || []).filter(op => op.status === 'running');
    $('activity').hidden = !working.length;
    $('activity').textContent = working.map(op => twin.station(op.station) + ' · ' + op.title).join(' / ');
    $('next').disabled = state.handoffsDone === run.jobs.length;
    $('to-review').textContent = state.stage === 'Review' ? 'View finding' : 'Go to review';
    for (const row of $('route-panel').querySelectorAll('[data-job]')) {
      if (Number(row.dataset.job) === state.jobIndex) row.setAttribute('aria-current', 'step');
      else row.removeAttribute('aria-current');
    }
    if (panel === 'stations') showStations();
    if (panel === 'measure') showMeasures();
    if (panel === 'log') showLog();
  }

  function seek(value) {
    stop();
    time = Math.max(0, Math.min(run.duration, value));
    feedback = '';
    painted = '';
    draw();
    save();
  }

  function tick(now) {
    if (!playing) return;
    if (previous) time = Math.min(run.duration, time + (now - previous) * speed / 1000);
    previous = now;
    if (time >= run.duration) {
      time = run.duration;
      stop();
      showPanel('measure');
      save();
      return;
    }
    draw();
    frame = requestAnimationFrame(tick);
  }

  $('profiles').addEventListener('click', event => {
    const button = event.target.closest('[data-workflow]');
    if (button) choose(button.dataset.workflow, run.scenario);
  });
  $('mobile-profile').onchange = e => choose(e.target.value, run.scenario);
  $('scenario').onchange = e => choose(profile.id, e.target.value);
  const stageCard = document.querySelector('.stage-card');
  if (stageCard.requestFullscreen && document.fullscreenEnabled) {
    $('expand').hidden = false;
    $('expand').onclick = async () => {
      try {
        if (document.fullscreenElement) await document.exitFullscreen();
        else await stageCard.requestFullscreen();
      } catch { $('notice').textContent = 'Full-screen viewing is unavailable in this window.'; }
    };
    document.addEventListener('fullscreenchange', () => {
      $('expand').setAttribute('aria-label', document.fullscreenElement ? 'Exit full screen' : 'Full-screen workcell');
    });
  }
  $('room').onclick = () => setCamera('room');
  $('follow').onclick = () => setCamera('follow');
  $('scene-file').onchange = e => { if (e.target.files[0]) world.loadFile(e.target.files[0]); };
  $('play').onclick = () => {
    if (playing) { stop(); painted = ''; draw(); save(); return; }
    if (time >= run.duration) time = 0;
    playing = true;
    painted = ''; previous = 0;
    $('play').textContent = 'Ⅱ';
    $('play').setAttribute('aria-label', 'Pause run');
    draw();
    frame = requestAnimationFrame(tick);
  };
  $('seek').oninput = event => seek(Number(event.target.value));
  $('speed').onclick = () => {
    const speeds = [1, 2, 4, 0.5];
    speed = speeds[(speeds.indexOf(speed) + 1) % speeds.length];
    $('speed').textContent = speed + '×';
  };
  $('next').onclick = () => {
    const next = run.jobs.filter(job => job.set > time).sort((a,b) => a.set - b.set)[0];
    if (next) { setCamera('follow'); seek(next.set); }
  };
  $('to-review').onclick = () => { seek(run.duration); showPanel('measure'); $('measure-panel').scrollIntoView({ block: 'nearest' }); };
  $('route-panel').onclick = event => {
    const row = event.target.closest('[data-job]');
    if (row) {
      const job = run.jobs[Number(row.dataset.job)];
      setCamera('follow');
      seek((job.pick + job.set) / 2);
    }
  };
  for (const button of document.querySelectorAll('[data-panel]')) button.onclick = () => showPanel(button.dataset.panel);
  $('measure-panel').onclick = event => {
    const name = event.target.closest('[data-action]')?.dataset.action;
    if (!name) return;
    if (name === 'reset') { choose(profile.id, run.scenario, true); return; }
    if (!state.actions.includes(name)) return;
    const outcome = twin.act(run, time, name);
    decisions.push(name);
    feedback = outcome.reason;
    $('notice').textContent = feedback;
    draw();
    save();
    $('measure-panel').querySelector('button')?.focus({ preventScroll: true });
  };
  $('download').onclick = () => {
    const value = twin.exportTrace(run, time);
    const blobUrl = URL.createObjectURL(new Blob([JSON.stringify(value, null, 2) + '\n'], {type:'application/json'}));
    const a = node('a');
    a.href = blobUrl;
    a.download = 'openrsi-' + profile.id + '-' + run.scenario + '-trace.json';
    a.click();
    setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
  };
  document.addEventListener('visibilitychange', () => {
    if (document.hidden && playing) { stop(); painted = ''; draw(); save(); }
  });
  addEventListener('pagehide', save);
  buildLibrary();
  choose(url.searchParams.get('workflow'), url.searchParams.get('scenario'));
})();
