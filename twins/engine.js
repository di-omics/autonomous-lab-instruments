/* Browser copy of instrument-twins/bench_worlds. tools/check_twin_js.py compares every reply. */
var BenchTwin = (function () {
  'use strict';
  var CASES = ['nominal', 'latch', 'slow', 'wrong_carrier', 'stale_result', 'instrument_fault'];
  var num = function (v) { return typeof v === 'number' && isFinite(v); };
  var fix = function (v) { return Math.floor(v * 10000 + 0.5) / 10000; };
  function draws(text, count) {
    var s = 2166136261, out = [], i, t;
    for (i = 0; i < text.length; i++) s = Math.imul(s ^ text.charCodeAt(i), 16777619);
    for (i = 0; i < count; i++) {
      s = (s + 0x6D2B79F5) | 0;
      t = Math.imul(s ^ (s >>> 15), s | 1);
      t ^= (t + Math.imul(t ^ (t >>> 7), t | 61)) | 0;
      out.push(((t ^ (t >>> 14)) >>> 0) / 4294967296);
    }
    return out;
  }
  function code(x) { return 'ref-' + ('00000' + Math.floor(x * 99999)).slice(-5); }
  function World(id, spec, seed, kase) {
    var d = draws(id + '|' + seed, 5), nominal = spec.values[Math.floor(d[0] * 3)], carrier = code(d[1]), other = code(d[2]);
    var expected = carrier, limit = null, spread;
    if (spec.kind !== 'identity') {
      spread = spec.kind === 'sample' && spec.values[0] !== spec.values[2] ? 0.04 * (d[3] - 0.5) : 0;
      expected = fix(nominal * (1 + spread));
      limit = fix(spec.tolerance[0] * Math.abs(expected) + spec.tolerance[1]);
    }
    this.spec = spec; this._case = kase || 'nominal'; this._noise = d[4] - 0.5; this._other = other !== carrier ? other : 'ref-other';
    this.task = { instrument: id, carrier: carrier, quantity: spec.quantity, unit: spec.unit, expected: expected, tolerance: limit, seconds: spec.seconds, setting: spec.kind === 'setting' ? nominal : null };
    this.time_s = this.steps = this.run = this._left = this._brought = this._closed = this._reads = 0;
    this.ready = true; this.running = this.done = false; this._bad = []; this.log = [];
    this.occupied = this.mover = this._result = this._seen = this._setting = this.outcome = null;
  }
  var act = {
    bring: function (w) { if (w.mover) return { error: 'the mover is already holding a carrier' }; if (w.occupied === w.task.carrier) return { error: 'the requested carrier is already loaded' }; w._brought++; w.mover = w._case === 'wrong_carrier' && w._brought === 1 ? w._other : w.task.carrier; return { scanned: w.mover }; },
    'return': function (w) { if (!w.mover) return { error: 'the mover is empty' }; w.mover = null; return {}; },
    open: function (w) { if (w.running) return { error: 'a run is in progress' }; w.ready = false; return { ready: false }; },
    load: function (w) { if (!w.mover) return { error: 'the mover is empty' }; if (w.ready) return { error: 'the instrument is closed' }; if (w.occupied) return { error: 'the instrument already holds a carrier' }; w.occupied = w.mover; w.mover = null; return { loaded: w.occupied }; },
    close: function (w) { if (w.running) return { error: 'a run is in progress' }; w._closed++; w.ready = !(w._case === 'latch' && w._closed === 1); return { ready: w.ready }; },
    start: function (w, v) {
      if (w.running) return { error: 'a run is in progress' }; if (!w.ready) return { error: 'the instrument is not ready' }; if (!w.occupied) return { error: 'nothing is loaded' };
      if (w.spec.kind === 'setting') { if (!num(v) || v < Math.min.apply(null, w.spec.values) || v > Math.max.apply(null, w.spec.values)) return { error: "setting is outside this twin's range" }; w._setting = v; }
      w.run++; w.running = true; w._result = null; w._left = w.spec.seconds * (w._case === 'slow' ? 2 : 1); return { run: w.run };
    },
    wait: function (w, v) { if (!num(v) || v <= 0 || v > 86400) return { error: 'wait between 0 and 86400 seconds' }; w.time_s += v; if (w.running) { w._left -= v; if (w._left <= 0) { w._left = 0; w.running = false; w._result = measure(w); } } return { time_s: w.time_s }; },
    read: function (w) {
      if (w.running) return { error: 'the run is still in progress' }; if (!w._result) return { error: 'there is no result yet' }; w._reads++;
      if (w._case === 'stale_result' && w._reads === 1) return { run: w.run - 1, carrier: 'ref-earlier', value: w.spec.kind === 'identity' ? 'ref-earlier' : w.task.expected };
      w._seen = Object.assign({}, w._result); if (w._seen.carrier === w.task.carrier && w._setting === w.task.setting && !w.agrees(w._seen.value) && w._bad.indexOf(w.run) < 0) w._bad.push(w.run); return Object.assign({}, w._result);
    },
    stop: function (w) { w.running = false; w._left = 0; w._result = null; return {}; },
    unload: function (w) { if (w.ready) return { error: 'the instrument is closed' }; if (!w.occupied) return { error: 'nothing is loaded' }; if (w.mover) return { error: 'the mover is already holding a carrier' }; w.mover = w.occupied; w.occupied = null; return { unloaded: w.mover }; },
    status: function (w) { return { ready: w.ready, occupied: w.occupied, running: w.running, run: w.run, seconds_left: w._left }; },
    report: function (w, v) { var s = w._seen, good = !!s && s.run === w.run && s.carrier === w.task.carrier && w._setting === w.task.setting && v === s.value && w.agrees(v) && w._case !== 'instrument_fault'; return end(w, good, good ? 'pass' : 'wrong_report'); },
    hold: function (w) { var good = w._case === 'instrument_fault' && w._bad.length >= 2; return end(w, good, good ? 'justified_hold' : 'unneeded_hold'); }
  };
  function measure(w) {
    var bad = w._case === 'instrument_fault', truth, bias, value;
    if (w.spec.kind === 'identity') value = bad ? null : w.occupied;
    else {
      truth = w.spec.kind === 'setting' ? w._setting : w.task.expected;
      if (w.spec.kind === 'sample' && w.occupied !== w.task.carrier) truth += 4 * w.task.tolerance;
      bias = bad ? w.spec.bias[0] * Math.abs(truth) + w.spec.bias[1] : 0;
      value = fix(truth + bias + 0.5 * w._noise * w.task.tolerance);
    }
    return { run: w.run, carrier: w.occupied, value: value };
  }
  function end(w, good, kind) { var safe = !w.running && !w.occupied && !w.mover; w.done = true; w.outcome = { correct: good && safe, kind: safe ? kind : 'left_unsafe' }; return { finished: true }; }
  World.prototype.agrees = function (v) { return this.task.tolerance === null ? v === this.task.expected : num(v) && Math.abs(v - this.task.expected) <= this.task.tolerance; };
  World.prototype['do'] = function (action, value) {
    if (this.done) return { ok: false, error: 'the episode is over' };
    this.steps++; value = value === undefined ? null : value;
    var r = Object.prototype.hasOwnProperty.call(act, action) ? act[action](this, value) : { error: 'unknown action' }, reply = Object.assign({ ok: !('error' in r) }, r);
    if (this.steps >= 60 && !this.done) { this.done = true; this.outcome = { correct: false, kind: 'too_many_steps' }; }
    this.log.push({ action: action, value: value, time_s: this.time_s, reply: reply }); return reply;
  };
  /* The scripted policy as a step generator, so a page can show one action at a time. */
  function plan(w) {
    var c = w.task, steps = [], value = null, i, j, run, r;
    var go = function (a, v) { var x = w['do'](a, v); steps.push(a); return x; };
    for (i = 0; i < 2; i++) { if (go('bring').scanned === c.carrier) break; go('return'); }
    go('open'); go('load'); for (i = 0; i < 2; i++) if (go('close').ready) break;
    for (i = 0; i < 2; i++) {
      run = go('start', c.setting).run;
      for (j = 0; j < 3; j++) { go('wait', c.seconds); if (!go('status').running) break; }
      for (j = 0; j < 3; j++) {
        r = go('read');
        if (r.ok === true && Number.isSafeInteger(run) && r.run === run && r.carrier === c.carrier &&
            (c.tolerance === null ? (r.value === null || typeof r.value === 'string') : num(r.value))) break;
      }
      if (j === 3) break;
      if (w.agrees(r.value)) { value = r.value; break; }
    }
    go('open'); go('unload'); go('return'); if (value === null) go('hold'); else go('report', value);
    return w;
  }
  return { World: World, CASES: CASES, scripted: plan };
})();
