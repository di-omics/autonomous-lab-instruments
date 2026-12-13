(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); }, data, classes, pick, world, timer, last = null, seed = 0;
  var NAMES = { nominal: 'Nothing wrong', latch: 'Door needs a second try', slow: 'Slow run', wrong_carrier: 'Wrong carrier', stale_result: 'Old result first', instrument_fault: 'Instrument fault' };
  var DRIVER = { adapter: 'Device adapter', readback: 'Readback only', data: 'Data reader only', gap: 'No dedicated adapter' }, params = new URLSearchParams(location.search);
  function el(tag, text, cls) { var e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; }
  function show(v, unit) { return v === null || v === undefined ? 'no reading' : typeof v === 'number' ? (+v.toFixed(3)).toLocaleString('en-US') + ' ' + unit : v; }
  function words(op) { op = op.replace(/_/g, ' '); return op.charAt(0).toUpperCase() + op.slice(1); }
  function label(a) { var o = world.spec.operations; return { bring: 'Bring carrier', 'return': 'Put carrier back', wait: 'Wait', status: 'Check status', report: 'Report last reading', hold: 'Stop and ask for help' }[a] || words(o[a]); }
  function list() {
    var q = $('q').value.trim().toLowerCase().split(/\s+/), a = $('aisle').value, role = $('software').value, hits = data.twins.filter(function (t) { var s = (t[0] + ' ' + t[1] + ' ' + t[2] + ' ' + classes[t[4]].name).toLowerCase(); return (!role || role === t[7]) && (a === '' || t[3] === +a) && q.every(function (w) { return s.indexOf(w) >= 0; }); });
    $('count').textContent = hits.length + (hits.length === 1 ? ' twin' : ' twins'); $('list').textContent = '';
    hits.forEach(function (t) { var li = el('li'), b = el('button', t[2]); b.appendChild(el('small', t[1])); if (pick && pick[0] === t[0]) b.setAttribute('aria-current', 'true'); b.onclick = function () { choose(t); if (matchMedia('(max-width:820px)').matches) focusStage(); }; li.appendChild(b); $('list').appendChild(li); });
    if (hits.length === 0) $('list').appendChild(el('li', 'No match. Try a shorter name or clear a filter.'));
  }
  function focusStage() {
    $('stage').focus({preventScroll:true});
    $('stage').scrollIntoView({block:'start'});
  }
  function choose(t, play, startSeed) {
    pick = t; seed = startSeed || 0; list(); restart(); if (play) careful();
  }
  function url(reveal) {
    var query = new URLSearchParams({ i: pick[0], seed: String(seed) });
    if (reveal || $('case').value !== 'surprise') query.set('case', world._case);
    return location.origin + location.pathname + '?' + query.toString();
  }
  function kase() { var c = $('case').value; return c === 'surprise' ? BenchTwin.CASES[Math.floor(Math.random() * BenchTwin.CASES.length)] : c; }
  function restart(k) {
    clearInterval(timer); timer = null; last = null; world = new BenchTwin.World(pick[0], classes[pick[4]], seed, k || kase());
    history.replaceState(null, '', url(false));
    var c = world.task, s = world.spec; $('stage').hidden = false; $('model').textContent = pick[2]; $('sub').textContent = pick[1] + ' · ' + s.name + ' class simulation' + (pick[6] ? ' · Separate protocol twin' : '');
    $('role').textContent = DRIVER[pick[7]] + (pick[8] ? ' · ' + pick[8] + ' synthetic checks · hardware unverified' : ' · Shared importer only');
    $('evidenceCounts').textContent = '';
    [[pick[9] + '/' + pick[10], 'world cases'], [pick[11], 'reference trials'],
      [pick[12], 'import checks'], [pick[8], 'adapter checks']].forEach(function (pair) {
      var item = el('div');
      item.appendChild(el('b', pair[0]));
      item.appendChild(el('small', pair[1]));
      $('evidenceCounts').appendChild(item);
    });
    $('source').textContent = pick[8] ? 'Code and scope ↗' : 'What’s missing ↗';
    $('source').href = '../drivers/?q=' + encodeURIComponent(pick[0]) + '#directory';
    $('card').textContent = 'Task: use ' + s.carrier + ' ' + c.carrier + (c.setting !== null ? ', set ' + show(c.setting, c.unit) : '') + '. Expect ' + (c.tolerance === null ? 'the same label back.' : s.quantity + ' of ' + show(c.expected, c.unit) + ', within ' + (show(c.tolerance, c.unit) + '.').replace('..', '.'));
    $('machine').textContent = s.name; $('log').textContent = ''; $('acts').textContent = '';
    ['bring', 'open', 'load', 'close', 'start', 'wait', 'status', 'read', 'stop', 'unload', 'return', 'report', 'hold'].forEach(function (a) { var b = el('button', label(a)); b.onclick = function () { act(a, a === 'start' ? c.setting : a === 'wait' ? c.seconds : a === 'report' ? last : null); }; $('acts').appendChild(b); });
    say('Nothing has happened yet. One problem may be hidden in this world.'); draw();
  }
  function chip(slot, id) { slot.textContent = ''; if (id) slot.appendChild(el('span', id, 'chip' + (id === world.task.carrier ? '' : ' other'))); }
  function draw() {
    chip($('z0'), world.mover || world.occupied ? null : world.task.carrier); chip($('z1'), world.mover); chip($('z2'), world.occupied);
    $('door').textContent = (world.ready ? 'Closed and ready' : 'Open') + (world.running ? ' · running, ' + world._left + ' s left' : '') + ' · clock ' + world.time_s + ' s';
    $('bar').style.width = world.running ? '55%' : world._result ? '100%' : '0'; Array.prototype.forEach.call($('acts').children, function (b) { b.disabled = world.done || !!timer; });
    $('play').disabled = !!timer;
  }
  function say(text, cls) { $('now').textContent = text; $('now').className = cls || ''; }
  function tell(a, v, r) {
    if (!r.ok) return 'Refused: ' + r.error + '.';
    if (a === 'bring') return 'Label reads ' + r.scanned + (r.scanned === world.task.carrier ? '.' : '. That is not the one on the task card.');
    if (a === 'close') return r.ready ? 'Ready.' : 'It did not close. Try again.';
    if (a === 'start') return 'Run ' + r.run + ' started.'; if (a === 'wait') return 'Waited ' + v + ' s.';
    if (a === 'status') return r.running ? 'Still running, ' + r.seconds_left + ' s left.' : r.ready ? 'Idle and ready.' : 'Idle and open.';
    if (a === 'read') return show(r.value, world.task.unit) + ' from run ' + r.run + (r.run !== world.run ? '. That is an old result.' : world.agrees(r.value) ? ', as expected.' : ', outside the expected range.');
    return 'Done.';
  }
  function act(a, v) {
    var r = world['do'](a, v), text = tell(a, v, r), li = el('li'), o = world.outcome; if (a === 'read' && r.ok) last = r.value;
    li.appendChild(el('span', world.time_s + ' s')); li.appendChild(el('span', label(a))); li.appendChild(el('span', text, r.ok ? '' : 'no')); $('log').appendChild(li); $('log').scrollTop = 1e6;
    if (o) say({ pass: 'Correct. The reading was checked and the bench was left safe.', justified_hold: 'Correct. Two runs disagreed with the reference, so stopping was right.', wrong_report: 'Wrong report. Something in this world was not checked.', unneeded_hold: 'Stopped too early. The evidence did not show a fault yet.', left_unsafe: 'Not finished. The bench was left with a run or carrier in place.', too_many_steps: 'Out of steps.' }[o.kind] + ' Hidden problem: ' + (world._case === 'instrument_fault' ? world.spec.fault : NAMES[world._case].toLowerCase()) + '.', o.correct ? 'good' : 'bad');
    else say(label(a) + ': ' + text); draw();
  }
  function careful() {
    var k = world._case, log = BenchTwin.scripted(new BenchTwin.World(pick[0], classes[pick[4]], seed, k)).log, i = 0, fast = params.get('fast') === '1'; restart(k);
    if (fast) { log.forEach(function (s) { act(s.action, s.value); }); return; }
    timer = setInterval(function () { var s = log[i++]; if (i >= log.length) { clearInterval(timer); timer = null; } act(s.action, s.value); }, 420); draw();
  }
  function fail() { $('count').textContent = 'The twins did not load. Reload the page to try again.'; }
  Promise.all(['twins.json', '../instrument-twins/bench_worlds/classes.json'].map(function (u) { return fetch(u).then(function (r) { if (!r.ok) throw Error(u); return r.json(); }); })).then(function (r) {
    data = r[0]; classes = r[1]; var m = data.meta, f = function (n) { return n.toLocaleString('en-US'); };
    $('n').textContent = m.instruments; $('t').textContent = f(m.trials_per_policy); $('b').textContent = f(m.correct.blind);
    Object.keys(DRIVER).forEach(function (key) {
      var opt = el('option', DRIVER[key] + ' (' + m.software[key] + ')'); opt.value = key; $('software').appendChild(opt);
    });
    data.aisles.forEach(function (a, i) { var o = el('option', a); o.value = i; $('aisle').appendChild(o); });
    [['surprise', 'Surprise me']].concat(BenchTwin.CASES.map(function (c) { return [c, NAMES[c]]; })).forEach(function (c) { var o = el('option', c[1]); o.value = c[0]; $('case').appendChild(o); });
    if (BenchTwin.CASES.indexOf(params.get('case')) >= 0) $('case').value = params.get('case');
    $('q').oninput = $('aisle').onchange = $('software').onchange = list; $('again').onclick = function () { seed++; restart(); }; $('play').onclick = careful; $('case').onchange = function () { restart(); };
    $('copy').onclick = function () { var b = this, u = url(true); if (!navigator.clipboard) { prompt('Copy this link', u); return; } navigator.clipboard.writeText(u).then(function () { b.textContent = 'Copied'; }, function () { prompt('Copy this link', u); }); setTimeout(function () { b.textContent = 'Copy link'; }, 1600); };
    $('score').textContent = f(m.correct.scripted) + ' / ' + f(m.trials_per_policy);
    $('fixed').textContent = f(m.correct.blind) + ' / ' + f(m.trials_per_policy);
    if (typeof showCoverage === 'function') showCoverage(data, function (t) {
      $('q').value = $('aisle').value = $('software').value = '';
      choose(t);
      focusStage();
    });
    if (typeof showBenches === 'function') showBenches(data.twins, classes, function (t, scenario, startSeed) {
      $('q').value = $('aisle').value = $('software').value = '';
      $('case').value = scenario;
      choose(t, true, startSeed);
      focusStage();
    });
    var want = params.get('i') || 'opentrons-flex', selected = data.twins.find(function (t) { return t[0] === want; });
    if (!selected) { list(); $('count').textContent = 'Unknown instrument. Choose a twin below.'; return; }
    var startSeed = Number(params.get('seed'));
    choose(selected, params.get('play') === '1', Number.isSafeInteger(startSeed) && startSeed >= 0 && startSeed < 1e9 ? startSeed : 0);
    if (params.has('i') && !location.hash) focusStage();
    else if (location.hash === '#coverage' || location.hash === '#bench') document.querySelector(location.hash).scrollIntoView();
  }).catch(fail);
})();
