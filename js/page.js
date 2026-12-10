/* page.js - the report page "Autonomous Lab Instruments".
   Reads data/inventory.json and data/twins.json, computes every number it shows from them, and draws:
   the funnel, the hall (a 3D room of drawn instrument models), the detail panel, the inventory table and the
   lower sections. The 3D models come from js/twins.js (the TW kit). They are drawings. They are not simulators.
   Plain browser JavaScript, no modules. three.js r128 is the only library and the hall is optional: without
   WebGL everything else still works.

   Test parameters (read from the query string, or from the hash when it holds key=value pairs):
   inst=<instrument id>  colour=<plr|backend|twin|hardware|s2r>  aisle=<category key>  scroll=<section id>
   sheet=open  t=<seconds, freezes the panel drawing>  q=<table search>  sort=<column>:<asc|desc>
   f=<filter>:<value>[,<filter>:<value>]  zoom=<factor>  nowebgl=1  row=<row id, opens that operation in the panel>
   from=table  az=<degrees>  el=<degrees>  pscroll=<px>  tscroll=<px>  tx=<px, table scrolled sideways>  engage=1
   click=<x>,<y>[;<x>,<y>]  find=<text>  open=<n>  bench=<frames>  dy=<px> */
(function () {
  'use strict';
  var W = window, doc = document;

  /* ------------------------------------------------------------------ small helpers */
  function $(id) { return doc.getElementById(id); }
  function el(tag, cls, text) {
    var e = doc.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = String(text);
    return e;
  }
  function add(parent) {
    for (var i = 1; i < arguments.length; i++) {
      var c = arguments[i];
      if (c === null || c === undefined || c === false || c === '') continue;
      parent.appendChild(typeof c === 'string' || typeof c === 'number' ? doc.createTextNode(String(c)) : c);
    }
    return parent;
  }
  function clear(e) { while (e.firstChild) e.removeChild(e.firstChild); return e; }
  function safeUrl(u) { return typeof u === 'string' && /^https?:\/\/[^\s]+$/i.test(u) ? u : null; }
  function link(url, text, cls) {
    var u = safeUrl(url), a;
    if (!u) return el('span', cls, text);
    a = el('a', cls, text); a.href = u; a.rel = 'noopener noreferrer';
    return a;
  }
  function host(url) {
    var m = /^https?:\/\/([^\/?#]+)/i.exec(url || '');
    return m ? m[1].replace(/^www\./, '') : '';
  }
  function num(n) { return (typeof n === 'number' && isFinite(n)) ? String(Math.round(n * 10) / 10).replace(/\B(?=(\d{3})+(?!\d))/g, ',') : '0'; }
  function str(v) { return (v === null || v === undefined) ? '' : String(v).trim(); }
  function sentence(s) { s = str(s); return s && !/[.!?]$/.test(s) ? s + '.' : s; }
  function lower(s) { return str(s).toLowerCase(); }
  function clamp(x, a, b) { return x < a ? a : (x > b ? b : x); }
  function plural(n, one, many) { return num(n) + ' ' + (n === 1 ? one : (many || one + 's')); }
  function cmp(a, b) { return a < b ? -1 : (a > b ? 1 : 0); }
  function count(list, fn) { var n = 0, i; for (i = 0; i < list.length; i++) if (fn(list[i])) n++; return n; }
  var RM = !!(W.matchMedia && W.matchMedia('(prefers-reduced-motion: reduce)').matches);
  function isNarrow() { return W.matchMedia ? W.matchMedia('(max-width: 900px)').matches : W.innerWidth <= 900; }

  /* test parameters */
  var Q = (function () {
    var q = {}, src = [W.location.search.replace(/^\?/, '')], h = W.location.hash.replace(/^#/, '');
    if (h.indexOf('=') >= 0) src.push(h);
    src.join('&').split('&').forEach(function (kv) {
      if (!kv) return;
      var i = kv.indexOf('='), k, v;
      try { k = decodeURIComponent(i < 0 ? kv : kv.slice(0, i)); v = i < 0 ? '' : decodeURIComponent(kv.slice(i + 1).replace(/\+/g, ' ')); }
      catch (e) { return; }
      q[k] = v;
    });
    return q;
  })();

  /* ------------------------------------------------------------------ levels: the same words and colours everywhere
     cls: c0 = the accent (strongest), c1 to c3 = lighter steps, n = none found (white, hairline), f = documented failure */
  /* share mode: the public report (set by the entry page) */
  var SHARE = W.SHARE === true || doc.documentElement.getAttribute('data-mode') === 'share';
  var TINT = { c0: '#2f6f6a', c1: '#75a29e', c2: '#a8c5c2', c3: '#d0e0dd', n: '#ffffff', f: '#b0705a' };
  var TINT_EDGE = { c0: '#2f6f6a', c1: '#5f8f8b', c2: '#8fb3af', c3: '#aac6c2', n: '#c6cdc9', f: '#b0705a' };
  var MEASURES = [
    { key: 'plr', label: 'PyLabRobot support', col: 'PyLabRobot', levels: [
      ['full', 'full', 'c0'], ['mostly', 'mostly', 'c1'], ['basic', 'basic', 'c2'], ['wip', 'wip', 'c3'],
      ['source_only', 'source only', 'c3'], ['not_in_plr', 'not in PyLabRobot', 'n']] },
    { key: 'backend', label: 'Backend', col: 'Backend', levels: [
      ['open_driver', 'open driver', 'c0'], ['vendor_sdk', 'vendor SDK', 'c1'], ['vendor_remote_api', 'vendor remote API', 'c2'],
      ['vendor_software_only', 'vendor software only', 'c3'], ['none_found', 'none found', 'n']] },
    { key: 'twin', label: 'Simulation', col: 'Simulation', levels: [
      ['same_commands', 'runs the same commands', 'c0'], ['separate_simulator', 'separate simulator', 'c1'],
      ['vendor_simulator', 'vendor simulator', 'c2'], ['visual_model_only', 'visual model only', 'c3'], ['none_found', 'none found', 'n']] },
    { key: 'hardware', label: 'Hardware evidence', col: 'Hardware evidence', levels: [
      ['outcome_measured', 'outcome measured', 'c0'], ['command_accepted', 'command accepted', 'c1'],
      ['documented_failure', 'documented failure', 'f'], ['vendor_claim_only', 'vendor claim only', 'c3'], ['none_found', 'none found', 'n']] },
    { key: 's2r', label: 'Sim against real', col: 'Sim against real', levels: [
      ['yes', 'compared', 'c0'], ['partial', 'partly', 'c1'], ['none_found', 'none found', 'n']] }
  ];
  if (SHARE) MEASURES.forEach(function (m) { m.levels.forEach(function (l) { l[1] = l[1].replace(/^vendor /, 'maker '); }); });
  var MEASURE = {}, LV = {};
  MEASURES.forEach(function (m) {
    MEASURE[m.key] = m; LV[m.key] = {};
    m.levels.forEach(function (l, i) { LV[m.key][l[0]] = { id: l[0], word: l[1], cls: l[2], rank: i }; });
  });
  /* a level the page does not know is shown with its own name and the "none" look: never stronger than the data */
  function lv(measure, level) {
    var t = LV[measure] || {}, id = str(level) || 'none_found';
    if (!t[id]) t[id] = { id: id, word: id.replace(/_/g, ' '), cls: 'n', rank: 99, unknown: true };
    return t[id];
  }
  function chip(measure, level) {
    var L = lv(measure, level), c = el('span', 'chip ' + (L.cls === 'n' ? 'cn' : L.cls === 'f' ? 'cf' : L.cls), L.word);
    return c;
  }
  var CAN_COMMAND = { open_driver: 1, vendor_sdk: 1, vendor_remote_api: 1 };
  /* data field names and level ids written into notes by the checks read as words on the page */
  var NOTE_FIELD_WORDS = { 'backend.level': 'the backend level', 'twin.level': 'the simulation level', 'hardware.level': 'the hardware level',
    'sim_to_real.compared': 'the sim against real level', 'backend.commands': 'the listed commands', 'plr.status': 'the PyLabRobot status' };
  var ID_RE = /\b(open_driver|vendor_sdk|vendor_remote_api|vendor_software_only|none_found|same_commands|separate_simulator|vendor_simulator|visual_model_only|outcome_measured|command_accepted|vendor_claim_only|documented_failure|not_in_plr|source_only)\b/g;
  var FIELD_RE = /\b(backend\.level|twin\.level|hardware\.level|sim_to_real\.compared|backend\.commands|plr\.status)\b/g;
  function idWords(id) { return id === 'not_in_plr' ? 'not in PyLabRobot' : id.replace(/_/g, ' ').replace(/\bsdk\b/, 'SDK').replace(/\bapi\b/, 'API'); }
  function human(t) {
    return str(t).replace(/\bruns_same_commands(\s*[:=]?\s*(true|false))?\b/g, function (m, x, v) { return v === 'false' ? '"same commands: no"' : '"same commands: yes"'; })
      .replace(FIELD_RE, function (m) { return NOTE_FIELD_WORDS[m]; }).replace(ID_RE, function (m) { return idWords(m); });
  }

  /* ------------------------------------------------------------------ state */
  var D = null;                 /* inventory.json */
  var META = {};
  var INST = [], ROWS = [], instById = {}, rowById = {}, specById = {};
  var CATS = [], catIndex = {};
  var GUARD = { s2rRows: [], s2rInst: [], twinFlagRows: 0, twinFlagInst: 0, ownRows: 0, ownInst: 0 };
  var S = { sel: null, row: null, measure: 'backend' };
  var DOSS = {};                /* closer reads by instrument id (D.real.dossiers) */
  var listeners = { select: [], measure: [] };
  function emit(name, a, b) { listeners[name].forEach(function (fn) { try { fn(a, b); } catch (e) { if (W.console) W.console.error(e); } }); }
  function catName(k) { return (META.category_names && META.category_names[k]) || str(k).replace(/_/g, ' '); }
  function shortCat(k) { return catName(k).split(/,| and /)[0]; }
  /* lower case for the middle of a sentence, keeping acronyms such as LC-MS and DMPK */
  function lowerFirst(t) { return str(t).replace(/^[A-Z](?=[a-z])/, function (x) { return x.toLowerCase(); }); }
  function aisleNo(k) { var i = catIndex[k]; return i === undefined ? '' : (i + 1 < 10 ? '0' : '') + (i + 1); }

  function prepare(inv, tw) {
    D = inv || {}; META = D.meta || {};
    INST = Array.isArray(D.instruments) ? D.instruments : [];
    ROWS = Array.isArray(D.rows) ? D.rows : [];
    ((tw && tw.specs) || (Array.isArray(tw) ? tw : [])).forEach(function (s) { if (s && s.twin_id) specById[s.twin_id] = s; });
    ROWS.forEach(function (r) {
      rowById[r.id] = r;
      r.plr = r.plr || {}; r.backend = r.backend || {}; r.twin = r.twin || {}; r.hardware = r.hardware || {};
      r.sim_to_real = r.sim_to_real || {}; r.rl = r.rl || {};
    });
    CATS = (META.aisle_order || []).slice();
    INST.forEach(function (it) { if (CATS.indexOf(it.category) < 0) CATS.push(it.category); });
    CATS.forEach(function (c, i) { catIndex[c] = i; });
    INST.forEach(function (it) {
      instById[it.id] = it;
      it._rows = (it.rows || []).map(function (id) { return rowById[id]; }).filter(Boolean);
      it._name = (str(it.manufacturer) + ' ' + str(it.model)).trim() || it.id;
      it._search = lower([it.manufacturer, it.model, it.model_family, it.device_type, it.id, catName(it.category)].join(' '));
    });
    INST.sort(function (a, b) {
      return cmp(catIndex[a.category], catIndex[b.category]) || cmp(lower(a.manufacturer), lower(b.manufacturer)) || cmp(lower(a.model), lower(b.model)) || cmp(a.id, b.id);
    });
    INST.forEach(function (it, i) { it._order = i; });
    guardLevels();
    DOSS = {}; (((D.real || {}).dossiers) || []).forEach(function (d) { if (d && instById[str(d.inst)]) DOSS[str(d.inst)] = d; });
    ROWS.forEach(function (r, i) {
      var it = instById[r.inst];
      r._inst = it || null;
      r._name = (str(r.manufacturer) + ' ' + str(r.model)).trim();
      r._key = (it ? it._order : 1e6) * 1000 + (it ? it._rows.indexOf(r) : i % 1000);
      r._search = lower([r.manufacturer, r.model, r.model_family, r.device_type, r.operation, r.id, catName(r.category), r.rl.to_build].join(' '));
    });
  }

  /* links to the author's own GitHub account are public evidence, but not independent of this project */
  var OWN_RE = /^https?:\/\/github\.com\/di-omics\//i;
  function isOwn(u) { return typeof u === 'string' && OWN_RE.test(u); }
  function rowUrls(r, measure) {
    if (measure === 'backend') return (r.backend.drivers || []).map(function (d) { return d && d.url; }).filter(safeUrl);
    if (measure === 'twin') return (r.twin.simulators || []).filter(function (x) { return x && x.runs_same_commands === true; }).map(function (x) { return x.url; }).filter(safeUrl);
    if (measure === 'hardware') return (r.hardware.items || []).filter(function (x) { return x && str(x.independent_measurement) === 'yes'; }).map(function (x) { return x.evidence_url; }).filter(safeUrl);
    return [r.sim_to_real.evidence_url].filter(safeUrl);
  }
  /* does this row reach the funnel level of the measure, and does it do so only through the author's repositories? */
  function rowAt(r, measure) {
    if (measure === 'backend') return CAN_COMMAND[str(r.backend.level)] === 1;
    if (measure === 'twin') return str(r.twin.level) === 'same_commands';
    if (measure === 'hardware') return str(r.hardware.level) === 'outcome_measured';
    return r._s2r === 'yes' || r._s2r === 'partial';
  }
  function ownOnly(it, measure) {
    var rows = it._rows.filter(function (r) { return rowAt(r, measure); }), i, u;
    if (!rows.length) return false;
    for (i = 0; i < rows.length; i++) {
      u = rowUrls(rows[i], measure);
      if (!u.length || u.some(function (x) { return !isOwn(x); })) return false;
    }
    return true;
  }
  /* The page never shows a level stronger than the row supports.
     1. A comparison of simulation against hardware counts only when the same row has a hardware record. A row that
        says "partial" with hardware "none found" is shown as not compared, and its note is printed.
     2. Rows that list a simulator flagged "runs the same commands" under a lower level keep the lower level; the
        panel says so. Both are counted for the limits section. */
  function guardLevels() {
    var rank = { none_found: 0, partial: 1, yes: 2 };
    GUARD = { s2rRows: [], s2rInst: [], twinFlagRows: 0, twinFlagInst: 0, ownRows: 0, ownInst: 0 };
    ROWS.forEach(function (r) {
      var c = str(r.sim_to_real.compared) || 'none_found', hw = str(r.hardware.level) || 'none_found', all;
      r._s2rRaw = c;
      r._s2r = ((c === 'yes' || c === 'partial') && hw === 'none_found') ? 'none_found' : c;
      if (r._s2r !== c) GUARD.s2rRows.push(r);
      r._twinFlag = str(r.twin.level) !== 'same_commands' && (r.twin.simulators || []).some(function (x) { return x && x.runs_same_commands === true; });
      if (r._twinFlag) GUARD.twinFlagRows++;
      all = (r.backend.drivers || []).map(function (d) { return d && d.url; })
        .concat((r.twin.simulators || []).map(function (x) { return x && x.url; }), (r.hardware.items || []).map(function (x) { return x && x.evidence_url; }), [r.sim_to_real.evidence_url], r.sources || []);
      r._own = all.some(isOwn);
      if (r._own) GUARD.ownRows++;
    });
    INST.forEach(function (it) {
      var best = 'none_found';
      it._rows.forEach(function (r) { if ((rank[r._s2r] || 0) > (rank[best] || 0)) best = r._s2r; });
      it._s2rData = str(it.s2r) || 'none_found';
      if (it._rows.length && (rank[best] || 0) < (rank[it._s2rData] || 0)) { it.s2r = best; GUARD.s2rInst.push(it); }
      if (it.twin !== 'same_commands' && it._rows.some(function (r) { return r._twinFlag; })) GUARD.twinFlagInst++;
      if (it._rows.some(function (r) { return r._own; })) GUARD.ownInst++;
    });
  }

  /* the spec the kit draws from: twins.json first, else the row's physical description, else a placeholder */
  function specFor(it) {
    var s = specById[it.id], p = it.physical || null, out;
    if (s && s.dims_mm && s.dims_mm.w > 0 && s.dims_mm.d > 0 && s.dims_mm.h > 0) return s;
    out = { twin_id: it.id, manufacturer: it.manufacturer, model: it.model, archetype: (s && s.archetype) || (p && p.archetype) || 'generic_box',
      colors: (s && s.colors) || {}, features: (s && s.features) || {} };
    if (p && p.w_mm > 0 && p.d_mm > 0 && p.h_mm > 0) {
      out.dims_mm = { w: p.w_mm, d: p.d_mm, h: p.h_mm }; out.dims_status = p.dims_status || 'estimated'; out.dims_source_url = p.dims_source_url || null;
    } else {
      out.dims_mm = { w: 500, d: 500, h: 500 }; out.dims_status = 'unknown'; out.no_dims = true;
    }
    return out;
  }

  /* selection: 1 instrument is always selected once the data is in */
  function select(id, o) {
    o = o || {};
    if (!instById[id]) return;
    var changed = S.sel !== id, row = (o.row && rowById[o.row] && rowById[o.row].inst === id) ? o.row : null;
    S.sel = id; S.row = row;
    emit('select', instById[id], { changed: changed, fly: !!o.fly, from: o.from || '', open: !!o.open, row: row });
  }
  function setMeasure(k) {
    if (!MEASURE[k]) return;
    S.measure = k;
    emit('measure', k);
  }
  function defaultInstrument() {
    var best = null, bs = -1;
    INST.forEach(function (it) {
      var b = lv('backend', it.backend), t = lv('twin', it.twin), h = lv('hardware', it.hardware), s = lv('s2r', it.s2r);
      function sc(L, n) { return L.unknown ? 0 : (n - 1 - L.rank) / (n - 1); }
      /* prefer one whose compared row shows both sides: what the simulator predicted and what the instrument did */
      var both = it._rows.some(function (r) { return r._s2r !== 'none_found' && str(r.sim_to_real.sim_predicted) && str(r.sim_to_real.real_observed); }) ? 0.6 : 0;
      var v = sc(b, 5) + sc(t, 5) + (it.hardware === 'documented_failure' ? 0.3 : sc(h, 5)) + sc(s, 3) + both + Math.min(it._rows.length, 9) * 0.001;
      if (v > bs) { bs = v; best = it; }
    });
    return best;
  }

  /* ------------------------------------------------------------------ header and funnel */
  function renderHeader() {
    var c = META.counts || {}, tail = 'Read from code and documents: nothing was run for this report.';
    $('stamp').textContent = (SHARE ? 'Di Hu. ' : 'Public sources only. ') + (META.generated ? 'Generated ' + META.generated + '. ' : '') +
      (SHARE ? num(INST.length) + ' instruments, ' + num(ROWS.length) + ' rows.' : plural(INST.length, 'instrument') + ' mapped in ' + plural(ROWS.length, 'row') + '. ' + tail);
    var foot = $('foot');
    clear(foot);
    add(foot, 'Autonomous Lab Instruments. ' + (SHARE ? 'Di Hu. ' : '') + (META.generated ? 'Generated ' + META.generated + ' from public sources. ' : '') +
      'Every 3D model on this page is a drawing, not a simulator.');
    if (SHARE) add(foot, ' ', link(REPO, 'Source and data on GitHub'), '. MIT license. Drawn with three.js r128.');
    void c;
  }
  var REPO = 'https://github.com/di-omics/autonomous-lab-instruments';   /* where the public copy lives */
  /* the instruments added on 10 Dec 2026: the private data names their source file, a shared copy keeps only the date */
  var ADDED_DAY = '2026-12-10';
  function isAdded(it) { return str(it.added) === ADDED_DAY; }
  /* why n instruments have no closer read, when nNew of them were added on 10 Dec 2026 */
  function addedWhy(n, nNew) {
    return !nNew ? '' : nNew === n ? ', because ' + (n === 1 ? 'it was' : 'they were') + ' added on 10 Dec 2026' : ': ' + num(nNew) + ' of them ' + (nNew === 1 ? 'was' : 'were') + ' added on 10 Dec 2026';
  }
  function unreadLine(ct, nStep) { return 'The other ' + num(ct.unread) + ' of the ' + num(nStep) + ' listed with that twin' + (ct.unread === 1 ? ' has' : ' have') + ' no closer read' + addedWhy(ct.unread, ct.unreadNew) + '.'; }
  /* the closer read set against the inventory's counts, with the same tests the instrument card uses (driveBlock).
     An agreement needs a closer read; an instrument at the same-commands step with none is counted as unread. */
  function closerTally() {
    var t = { yes: 0, echo: 0, noDrv: 0, hwGraded: 0, hwYes: 0, unread: 0, unreadNew: 0 };
    INST.forEach(function (it) {
      var d = DOSS[it.id], sm, opOk, nd;
      if (CAN_COMMAND[it.backend] !== 1) return;
      sm = d ? gSame(d) : '';
      opOk = d && d.pass === 2 ? count(d.operations || [], function (o) { return str(o.backend_1a) === 'yes' && str(o.twin_1b) === 'yes'; }) > 0 : null;
      nd = !!d && (/^\s*none\b/i.test(str((d.backend || {}).driver)) || (d.pass === 2 && (d.operations || []).length > 0 && !count(d.operations, function (o) { return str(o.backend_1a) === 'yes'; })));
      if (nd) t.noDrv++;
      if (it.twin !== 'same_commands') return;
      if (!d) { t.unread++; if (isAdded(it)) t.unreadNew++; }
      if (d && !nd && !(sm === 'no' || sm === 'none_exists' || sm === 'unknown' || opOk === false)) {
        t.yes++;
        if (str((d.twin || {}).how_it_runs) === 'echo_only' || str((d.twin || {}).tier) === 'echo') t.echo++;   /* the same test as nEcho in renderReal */
      }
      if (it.hardware === 'outcome_measured' && d && d.pass === 2) {
        t.hwGraded++;
        if (count(d.operations || [], function (o) { return str(o.outcome_2a) === 'yes'; }) > 0) t.hwYes++;
      }
    });
    return t;
  }
  /* each funnel number informs 1 step of the roadmap; steps 3 and 4 are not counted on this page */
  function funnelNumbers() {
    var ncat = count(CATS, function (c) { return count(INST, function (i) { return i.category === c; }) > 0; }), s = (D.real || {}).inst_steps || [], rw = (D.real || {}).row_steps || [], ct = closerTally();
    /* a shared copy shows 1 set of numbers: the chain, where each step also needs every step before it */
    if (SHARE && s.length >= 5) return [
      { n: s[0], step: [0, 'Mapped'], what: 'instruments mapped', how: 'in ' + plural(ncat, 'category', 'categories') },
      { n: s[1], step: [1, 'An agent can call it'], what: 'have a driver or maker interface an agent can call', how: 'an open driver, the maker\'s SDK or the maker\'s remote API' },
      { n: s[2], step: [1, 'Software twin'], what: 'also have a software twin that takes the same calls', how: 'a simulator that takes the driver\'s own calls, for at least 1 operation. A stricter read agrees for ' + num(ct.yes) + ' of the ' + num(s[2] - ct.unread) +
        (ct.unread ? ' it read. ' + unreadLine(ct, s[2]).replace(/\.$/, '') : '') },
      { n: s[3], step: [2, 'Measured on hardware'], what: 'also have a physical outcome measured independently', how: ct.hwGraded ? 'the stricter read confirmed ' + (ct.hwYes ? num(ct.hwYes) : 'none') + ' of the ' + num(ct.hwGraded) + ' it graded' : 'checked by a balance, a dye, a camera or a second instrument' },
      { n: s[4], step: [2, 'Twin compared'], what: 'also ' + (s[4] === 1 ? 'has' : 'have') + ' the twin compared against the instrument',
        how: rw.length >= 5 && !rw[4] ? 'but no single operation has both the measurement and the comparison' : 'a published comparison, full or partial' }
    ];
    return [
      { n: INST.length, step: [0, 'Step 0'], what: 'instruments mapped', how: 'mostly 1 per maker and model, a few per product family, in ' + plural(ncat, 'category', 'categories') },
      { n: count(INST, function (i) { return CAN_COMMAND[i.backend] === 1; }), step: [1, 'Needed for step 1'], what: 'with a backend an agent can command', how: 'open driver, vendor SDK or vendor remote API' },
      { n: count(INST, function (i) { return i.twin === 'same_commands'; }), step: [1, 'Step 1'], what: 'with a simulator that runs the same commands', how: 'for at least 1 operation, the simulator takes the calls the driver takes' },
      { n: count(INST, function (i) { return i.hardware === 'outcome_measured'; }), step: [2, 'Needed for step 2'], what: 'with a physical outcome independently measured', how: 'checked by a balance, a dye, a camera or a second instrument' },
      { n: count(INST, function (i) { return i.s2r === 'yes' || i.s2r === 'partial'; }), step: [2, 'Step 2'], what: 'with simulation compared against hardware', how: 'a published comparison, full or partial, on a row with a hardware record' }
    ];
  }
  function trainItems() { return Array.isArray(D.train_today) ? D.train_today.filter(function (x) { return x && (str(x.title) || str(x.body)); }) : []; }
  function renderFunnel() {
    var row = clear($('funnel-row')), f = funnelNumbers(), base = Math.max(1, f[0].n), note = clear($('funnel-note')), a;
    f.forEach(function (x, i) {
      var d = el('div', 'fn'), n = el('div', 'num', num(x.n)), bar = el('div', 'bar'), fill = el('i'), txt = el('div', 'txt'), st = el('div', 'step', x.step[1]);
      if (!SHARE) st.title = 'Informs roadmap step ' + x.step[0];
      if (i > 0) add(n, el('span', 'pct', (x.n > 0 && x.n / base < 0.01 ? '<1' : Math.round(x.n / base * 100)) + '%'));
      fill.style.width = (x.n / base * 100).toFixed(2) + '%';
      add(bar, fill);
      add(txt, el('div', 'what', x.what), el('div', 'how', x.how));
      add(row, add(d, st, n, bar, txt));
    });
    if (SHARE) {
      var fd = $('funnelfold'), fb = el('div', 'foldbody');
      if (fd) fd.parentNode.removeChild(fd);
      fd = el('details', 'fold'); fd.id = 'funnelfold';
      add(fb, el('p', 'fnote', 'Each number also needs every step before it. The counts are the inventory\'s: the first read of all ' + num(INST.length) + ' instruments. The closer read is a stricter read of ' +
        num(Object.keys(DOSS).length) + ' of them, under Gap to real, and it agrees with fewer. No instrument passes the next step, a sim-to-real gap within a stated tolerance, so none reaches roadmap step 3, a reinforcement learning (RL) environment, or step 4, a fine-tuned policy.'));
      add(fd, el('summary', null, 'How to read these numbers'), fb);
      note.parentNode.insertBefore(fd, note);
      note.hidden = true; W.__funnel = f.map(function (x) { return x.n; });
      return;
    }
    add(note, '"Needed for step N" is a precondition; "Step N" is what that step has today. Steps 3 and 4 are not counted here; each row lists what a policy would need');
    if (trainItems().length) {
      a = el('a', null, 'Where a policy can train today'); a.href = '#train';
      add(note, ', and ', a, ' names the places to start.');
    } else add(note, '.');
    note.hidden = false;
    W.__funnel = f.map(function (x) { return x.n; });
  }

  /* ------------------------------------------------------------------ the hall
     Every instrument is built once by the kit in its rest pose and its geometry is merged, 1 aisle at a time,
     into 3 meshes (opaque, translucent, edge lines). Benches, floor tiles, contact shadows and aisle labels are
     a few more meshes. Picking uses bounding boxes. The models are drawings; nothing here simulates anything. */
  var HALL = { ok: false, viewer: null, items: [], byId: {}, aisles: [], fallback: 0, box: null, refit: null, floorLabels: [] };
  var BENCH_H = 0.9, BENCH_D = 0.8, GAP = 0.24, FGAP = 0.36, WALK = 1.15, AISLE_GAP = 0.85, LABEL_W = 4.6, COL_GAP = 1.0;
  var FLOOR_ARCH = { sample_store: 1, enclosed_workcell: 1, nmr: 1, mobile_manipulator: 1 };
  var DEG = Math.PI / 180;
  /* the first frame looks down at HOME_EL from the front. A run with a tall store in it keeps clear floor behind it,
     enough for the row behind to stay in view at that angle (the back of the hall is seen about 10 degrees flatter) */
  var HOME_AZ = -12, HOME_EL = 54, SEE_Y = 1.3, TALL = 2.5, CLEAR_TAN = Math.tan((HOME_EL - 10) * DEG);

  function hallMsg(t) { var m = $('hallmsg'); m.textContent = t || ''; m.hidden = !t; }
  function hallFail(why) {
    var m = $('hallmsg');
    HALL.ok = false;
    $('hallc').hidden = true; $('zoom').hidden = true; $('hint').hidden = true;
    $('colourby').hidden = true; $('aisles').hidden = true; $('reset').hidden = true; $('legend').hidden = true;
    m.hidden = false; m.className = 'msg err';
    m.textContent = (why || 'The hall needs WebGL, and this browser did not provide it.') +
      ' Everything else on this page works without it: the search box, the detail panel, the table and the sections below.';
    $('stage').style.height = 'auto'; $('stage').style.minHeight = '0';
  }

  /* growable geometry buffers */
  function Geo(cs) { this.p = []; this.n = []; this.c = []; this.i = []; this.verts = 0; this.idx = 0; this.cs = cs; }
  Geo.prototype.addMesh = function (g, m, ox, oy, oz) {
    var pos = g.attributes.position.array, nor = g.attributes.normal.array, col = g.attributes.color.array, ind = g.index.array;
    var n = pos.length, P = new Float32Array(n), N = new Float32Array(n), e = m.elements, k, x, y, z, I;
    for (k = 0; k < n; k += 3) {
      x = pos[k]; y = pos[k + 1]; z = pos[k + 2];
      P[k] = e[0] * x + e[4] * y + e[8] * z + e[12] + ox; P[k + 1] = e[1] * x + e[5] * y + e[9] * z + e[13] + oy; P[k + 2] = e[2] * x + e[6] * y + e[10] * z + e[14] + oz;
      x = nor[k]; y = nor[k + 1]; z = nor[k + 2];
      N[k] = e[0] * x + e[4] * y + e[8] * z; N[k + 1] = e[1] * x + e[5] * y + e[9] * z; N[k + 2] = e[2] * x + e[6] * y + e[10] * z;
    }
    I = new Uint32Array(ind.length);
    for (k = 0; k < ind.length; k++) I[k] = ind[k] + this.verts;
    this.p.push(P); this.n.push(N); this.c.push(col); this.i.push(I);
    this.verts += n / 3; this.idx += ind.length;
  };
  var BOXF = [[1, 0, 0, [1, 0, 1, 1, 0, 0, 1, 1, 0, 1, 1, 1]], [-1, 0, 0, [0, 0, 0, 0, 0, 1, 0, 1, 1, 0, 1, 0]],
    [0, 1, 0, [0, 1, 1, 1, 1, 1, 1, 1, 0, 0, 1, 0]], [0, -1, 0, [0, 0, 0, 1, 0, 0, 1, 0, 1, 0, 0, 1]],
    [0, 0, 1, [0, 0, 1, 1, 0, 1, 1, 1, 1, 0, 1, 1]], [0, 0, -1, [1, 0, 0, 0, 0, 0, 0, 1, 0, 1, 1, 0]]];
  Geo.prototype.addBox = function (x0, y0, z0, x1, y1, z1, rgb, skipBottom) {
    var P = [], N = [], C = [], I = [], f, j, q, base = this.verts, v = 0;
    for (f = 0; f < 6; f++) {
      if (skipBottom && f === 3) continue;
      q = BOXF[f][3];
      for (j = 0; j < 12; j += 3) {
        P.push(q[j] ? x1 : x0, q[j + 1] ? y1 : y0, q[j + 2] ? z1 : z0);
        N.push(BOXF[f][0], BOXF[f][1], BOXF[f][2]); C.push(rgb[0], rgb[1], rgb[2]);
      }
      I.push(base + v, base + v + 1, base + v + 2, base + v, base + v + 2, base + v + 3); v += 4;
    }
    this.p.push(new Float32Array(P)); this.n.push(new Float32Array(N)); this.c.push(new Float32Array(C)); this.i.push(new Uint32Array(I));
    this.verts += v; this.idx += I.length;
  };
  function concat(chunks, total, Type) {
    var out = new Type(total), o = 0, i;
    for (i = 0; i < chunks.length; i++) { out.set(chunks[i], o); o += chunks[i].length; }
    return out;
  }
  Geo.prototype.mesh = function (material) {
    if (!this.idx) return null;
    var g = new THREE.BufferGeometry(), m;
    g.setAttribute('position', new THREE.BufferAttribute(concat(this.p, this.verts * 3, Float32Array), 3));
    g.setAttribute('normal', new THREE.BufferAttribute(concat(this.n, this.verts * 3, Float32Array), 3));
    g.setAttribute('color', new THREE.BufferAttribute(concat(this.c, this.verts * this.cs, Float32Array), this.cs));
    g.setIndex(new THREE.BufferAttribute(concat(this.i, this.idx, Uint32Array), 1));
    g.computeBoundingSphere();
    m = new THREE.Mesh(g, material); m.matrixAutoUpdate = false;
    this.p = this.n = this.c = this.i = null;
    return m;
  };
  function Lin() { this.p = []; this.c = []; this.n = 0; }
  Lin.prototype.addLines = function (g, m, ox, oy, oz) {
    var pos = g.attributes.position.array, n = pos.length, P = new Float32Array(n), e = m.elements, k, x, y, z;
    for (k = 0; k < n; k += 3) {
      x = pos[k]; y = pos[k + 1]; z = pos[k + 2];
      P[k] = e[0] * x + e[4] * y + e[8] * z + e[12] + ox; P[k + 1] = e[1] * x + e[5] * y + e[9] * z + e[13] + oy; P[k + 2] = e[2] * x + e[6] * y + e[10] * z + e[14] + oz;
    }
    this.p.push(P); this.c.push(g.attributes.color.array); this.n += n;
  };
  Lin.prototype.seg = function (ax, ay, az, bx, by, bz, rgb) {
    this.p.push(new Float32Array([ax, ay, az, bx, by, bz])); this.c.push(new Float32Array([rgb[0], rgb[1], rgb[2], rgb[0], rgb[1], rgb[2]])); this.n += 6;
  };
  Lin.prototype.boxEdges = function (x0, y0, z0, x1, y1, z1, rgb, topOnly) {
    var X = [x0, x1], Y = [y0, y1], Z = [z0, z1], a, b;
    for (a = 0; a < 2; a++) for (b = 0; b < 2; b++) {
      if (!topOnly || a === 1) { this.seg(x0, Y[a], Z[b], x1, Y[a], Z[b], rgb); this.seg(X[b], Y[a], z0, X[b], Y[a], z1, rgb); }
      this.seg(X[a], y0, Z[b], X[a], y1, Z[b], rgb);
    }
  };
  Lin.prototype.mesh = function (material) {
    if (!this.n) return null;
    var g = new THREE.BufferGeometry(), m;
    g.setAttribute('position', new THREE.BufferAttribute(concat(this.p, this.n, Float32Array), 3));
    g.setAttribute('color', new THREE.BufferAttribute(concat(this.c, this.n, Float32Array), 3));
    g.computeBoundingSphere();
    m = new THREE.LineSegments(g, material); m.matrixAutoUpdate = false;
    this.p = this.c = null;
    return m;
  };

  function buildItem(o) {
    var s = o.spec, dm = s.dims_mm, root = null, b, ok;
    try { root = TW.build(s); } catch (e) { root = null; }
    if (!root) { try { root = TW.build({ twin_id: s.twin_id, archetype: 'generic_box', dims_mm: dm }); } catch (e2) { root = null; } }
    o.root = root;
    o.fallback = !root || !!root.userData.fallback;
    o.arch = root ? root.userData.archetype : 'none';
    b = root && root.userData.bounds;
    ok = b && b.min && b.max && [0, 1, 2].every(function (k) { return isFinite(b.min[k]) && isFinite(b.max[k]) && b.max[k] > b.min[k]; });
    o.b = ok ? { min: b.min.slice(), max: b.max.slice() } : { min: [-dm.w / 2000, 0, -dm.d / 2000], max: [dm.w / 2000, dm.h / 1000, dm.d / 2000] };
    o.w = o.b.max[0] - o.b.min[0]; o.d = o.b.max[2] - o.b.min[2]; o.h = o.b.max[1] - o.b.min[1];
    o.floor = dm.h > 1300 || dm.d > 1150 || FLOOR_ARCH[s.archetype] === 1;
    o.sw = o.w + (o.floor ? FGAP : GAP);
    o.tris = root ? root.userData.tris : 0;
  }

  /* 1 aisle wrapped into bench runs no longer than L */
  function layAisle(list, L) {
    var total = 0, runs = [], cur = null, n, target, depth = 0, width = 0;
    list.forEach(function (o) { total += o.sw; });
    n = Math.max(1, Math.ceil(total / L)); target = total / n;
    list.forEach(function (o) {
      if (!cur || cur.len + o.sw > L || (cur.len + o.sw * 0.5 > target && runs.length < n)) { cur = { items: [], len: 0, benchD: 0, depth: 0 }; runs.push(cur); }
      cur.items.push(o); cur.len += o.sw;
    });
    runs.forEach(function (r, k) {
      var fd = 0, top = 0;
      r.items.forEach(function (o) {
        if (o.floor) fd = Math.max(fd, o.d + 0.3); else r.benchD = Math.max(r.benchD, o.d + 0.14);
        top = Math.max(top, (o.floor ? 0 : BENCH_H) + o.h);
      });
      if (r.benchD) r.benchD = Math.max(BENCH_D, r.benchD);
      r.depth = Math.max(r.benchD, fd, 0.5);
      r.top = top;
      r.clear = Math.max(0, (top - SEE_Y) / CLEAR_TAN - (k ? WALK : WALK + AISLE_GAP));
      depth += r.clear + r.depth + (k ? WALK : 0); width = Math.max(width, r.len);
    });
    return { runs: runs, depth: depth, width: width };
  }
  /* choose the number of columns and the run length so the hall is close to 3:2 in plan */
  function planHall(groups) {
    var best = null, C, L, lays, total, k, splits, cols, W_, D_, used, score, a, b;
    function colDepth(lays, i0, i1) { var d = 0, i; for (i = i0; i < i1; i++) d += lays[i].depth + (i > i0 ? WALK + AISLE_GAP : 0); return d; }
    function colWidth(lays, i0, i1) { var w = 0, i; for (i = i0; i < i1; i++) w = Math.max(w, lays[i].width); return w + LABEL_W; }
    for (L = 7; L <= 44; L += 0.5) {
      lays = groups.map(function (g) { return layAisle(g.items, L); });
      for (C = 1; C <= Math.min(4, groups.length); C++) {
        /* contiguous split into C columns with the smallest tallest column */
        splits = null;
        (function rec(start, left, acc) {
          var i, d, m;
          if (left === 1) {
            d = colDepth(lays, start, lays.length); m = Math.max(acc.max, d);
            if (!splits || m < splits.max) splits = { cuts: acc.cuts.concat([lays.length]), max: m };
            return;
          }
          for (i = start + 1; i <= lays.length - (left - 1); i++) {
            d = colDepth(lays, start, i);
            if (splits && d >= splits.max) break;
            rec(i, left - 1, { cuts: acc.cuts.concat([i]), max: Math.max(acc.max, d) });
          }
        })(0, C, { cuts: [], max: 0 });
        if (!splits) continue;
        cols = []; W_ = 0; D_ = 0; used = 0; a = 0;
        for (k = 0; k < C; k++) {
          b = splits.cuts[k];
          cols.push({ i0: a, i1: b, w: colWidth(lays, a, b), d: colDepth(lays, a, b) });
          W_ += cols[k].w + (k ? COL_GAP : 0); D_ = Math.max(D_, cols[k].d);
          a = b;
        }
        lays.forEach(function (l) { used += (l.width + LABEL_W) * (l.depth + WALK); });
        total = W_ * D_;
        /* close to 3:2, then few columns and long runs, then little empty floor */
        score = Math.max(0, Math.abs(Math.log((W_ / D_) / 1.5)) - 0.07) * 3 + 0.09 * C + 0.5 * (1 - Math.min(1, used / total));
        if (!best || score < best.score) best = { score: score, lays: lays, cols: cols, W: W_, D: D_, L: L };
      }
    }
    return best;
  }

  function shadowTexture() {
    var n = 64, c = doc.createElement('canvas'), ctx, img, x, y, u, v, r, a, i, t;
    c.width = c.height = n; ctx = c.getContext('2d'); img = ctx.createImageData(n, n);
    for (y = 0; y < n; y++) for (x = 0; x < n; x++) {
      u = Math.max(0, Math.abs((x + 0.5) / n * 2 - 1) - 0.5) / 0.5; v = Math.max(0, Math.abs((y + 0.5) / n * 2 - 1) - 0.5) / 0.5;
      r = Math.min(1, Math.sqrt(u * u + v * v)); a = 1 - r; a = a * a * (3 - 2 * a);
      i = (y * n + x) * 4; img.data[i] = 34; img.data[i + 1] = 44; img.data[i + 2] = 56; img.data[i + 3] = Math.round(a * 255 * 0.17);
    }
    ctx.putImageData(img, 0, 0);
    t = new THREE.CanvasTexture(c);
    return t;
  }
  /* a soft patch on a horizontal rectangle, as 9 quads so the fade keeps its width on long benches */
  function shadowPatch(S_, x0, z0, x1, z1, y, m) {
    var xs = [x0 - m, x0 + m, x1 - m, x1 + m], zs = [z0 - m, z0 + m, z1 - m, z1 + m], us = [0, 0.25, 0.75, 1], i, j, base = S_.p.length / 3;
    if (xs[2] < xs[1]) xs[1] = xs[2] = (x0 + x1) / 2;
    if (zs[2] < zs[1]) zs[1] = zs[2] = (z0 + z1) / 2;
    for (j = 0; j < 4; j++) for (i = 0; i < 4; i++) { S_.p.push(xs[i], y, zs[j]); S_.uv.push(us[i], us[j]); }
    for (j = 0; j < 3; j++) for (i = 0; i < 3; i++) {
      var a = base + j * 4 + i, b = a + 1, c = a + 4, d = c + 1;
      S_.i.push(a, c, b, b, c, d);
    }
  }

  function wrapWords(text, max) {
    var words = str(text).split(/\s+/), lines = [], cur = '';
    words.forEach(function (w) {
      if (cur && (cur + ' ' + w).length > max) { lines.push(cur); cur = w; } else cur = cur ? cur + ' ' + w : w;
    });
    if (cur) lines.push(cur);
    return lines;
  }
  /* the aisle name, lying flat on the floor at the head of the aisle */
  function aisleLabel(a, small) {
    var pxm = small ? 110 : 190, wm = LABEL_W - 0.6, lines = wrapWords(a.name, 19), lh = 0.42, fs = 0.3;
    var hm = (lines.length + 1) * lh + 0.25, c = doc.createElement('canvas'), ctx, tex, geo, mesh, i, y, font, tw;
    c.width = Math.round(wm * pxm); c.height = Math.round(hm * pxm);
    ctx = c.getContext('2d');
    font = '"Helvetica Neue", Helvetica, Arial, sans-serif';
    ctx.textBaseline = 'alphabetic'; ctx.textAlign = 'right';
    for (i = 0; i < lines.length; i++) {
      y = (0.36 + i * lh) * pxm;
      ctx.font = '300 ' + Math.round(fs * pxm) + 'px ' + font; ctx.fillStyle = '#1d2321';
      ctx.fillText(lines[i], c.width - 2, y);
      if (i === 0) {
        tw = ctx.measureText(lines[i]).width;
        ctx.font = '400 ' + Math.round(fs * 0.62 * pxm) + 'px ' + font; ctx.fillStyle = '#2f6f6a';
        ctx.fillText(a.no, c.width - 2 - tw - 0.14 * pxm, y - 0.09 * pxm);
      }
    }
    ctx.font = '300 ' + Math.round(fs * 0.72 * pxm) + 'px ' + font; ctx.fillStyle = '#6b7672';
    ctx.fillText(plural(a.items.length, 'instrument'), c.width - 2, (0.36 + lines.length * lh - 0.05) * pxm);
    tex = new THREE.CanvasTexture(c);
    tex.anisotropy = Math.min(8, HALL.viewer.renderer.capabilities.getMaxAnisotropy() || 1);
    geo = new THREE.PlaneGeometry(wm, hm); geo.rotateX(-Math.PI / 2);
    mesh = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: false }));
    mesh.position.set(a.x0 + LABEL_W - 0.4 - wm / 2, 0.004, a.z0 + hm / 2);
    mesh.renderOrder = -1;
    mesh.userData.rect = [a.x0 + LABEL_W - 0.4 - wm, a.z0, a.x0 + LABEL_W - 0.4, a.z0 + hm];
    HALL.floorLabels.push(mesh);
    return mesh;
  }

  function initHall(done) {
    var canvas = $('hallc'), stage = $('stage'), viewer, items, i = 0, t0 = Date.now();
    if (Q.nowebgl || !W.THREE || !W.TW || !W.TW.Viewer || !W.TW.build || !W.TW.arch || !W.TW.arch.generic_box) {
      hallFail(W.THREE ? '' : 'The hall could not load its 3D library.'); done(); return;
    }
    try { viewer = new TW.Viewer(canvas, { grid: false, shadows: false }); }
    catch (e) { hallFail(); done(); return; }
    HALL.viewer = viewer; HALL.ok = true;
    items = INST.map(function (it) { return { inst: it, spec: specFor(it) }; });
    HALL.items = items;
    items.forEach(function (o) { HALL.byId[o.inst.id] = o; });
    (function step() {
      var s0 = Date.now();
      try {
        while (i < items.length && Date.now() - s0 < 20) { buildItem(items[i]); i++; }
      } catch (e) { hallFail('The hall could not be drawn.'); done(); return; }
      hallMsg('Drawing ' + i + ' of ' + items.length + ' instruments.');
      if (i < items.length) { W.setTimeout(step, 0); return; }
      try { assembleHall(); }
      catch (e2) { if (W.console) W.console.error(e2); hallFail('The hall could not be drawn.'); done(); return; }
      HALL.buildMs = Date.now() - t0;
      hallMsg('');
      done();
    })();
    void stage;
  }

  function assembleHall() {
    var viewer = HALL.viewer, scene = viewer.scene, items = HALL.items, groups, plan, x, z, fur = new Geo(3), furL = new Lin();
    var SH = { p: [], uv: [], i: [] }, tp = [], tc = [], ti = [], lp = [], lcol = [], benchRGB = TW.rgb('#fdfdfd'), benchEdge = TW.rgb('#b4bcb8'), zoneRGB = TW.rgb('#d5dad7');
    var small = isNarrow(), tris = 0, n = 0;
    HALL.fallback = count(items, function (o) { return o.fallback; });
    groups = CATS.map(function (c, k) {
      /* inside an aisle: by maker, then model. The few floor-standing stores taller than 2.5 m go last, shortest
         first, so they stand in the front run of their aisle and do not hide the aisle behind it. */
      var list = items.filter(function (o) { return o.inst.category === c; }), tall = list.filter(function (o) { return o.floor && o.h > TALL; });
      tall.sort(function (a, b) { return a.h - b.h || a.inst._order - b.inst._order; });
      return { key: c, name: catName(c), no: aisleNo(c), items: list.filter(function (o) { return !(o.floor && o.h > TALL); }).concat(tall), k: k };
    }).filter(function (g) { return g.items.length > 0; });
    plan = planHall(groups);
    HALL.aisles = groups; HALL.plan = plan;
    HALL.lineMat = new THREE.LineBasicMaterial({ vertexColors: true, transparent: true, opacity: 1 });
    x = -plan.W / 2;
    plan.cols.forEach(function (col) {
      z = -plan.D / 2;
      for (var gi = col.i0; gi < col.i1; gi++) {
        var g = groups[gi], lay = plan.lays[gi], solid = new Geo(3), glass = new Geo(4), lines = new Lin(), rz = z;
        g.x0 = x; g.z0 = z;
        g.box = { min: [x + LABEL_W, 0, z], max: [x + LABEL_W + lay.width, 0.9, z + lay.depth] };
        lay.runs.forEach(function (run, rk) {
          var cx = x + LABEL_W, seg = null;
          rz += run.clear || 0;
          function closeSeg() {
            if (!seg) return;
            fur.addBox(seg.x0, 0, rz, seg.x1, BENCH_H, rz + run.benchD, benchRGB, true);
            furL.boxEdges(seg.x0, 0, rz, seg.x1, BENCH_H, rz + run.benchD, benchEdge, false);
            shadowPatch(SH, seg.x0, rz, seg.x1, rz + run.benchD, 0.002, 0.16);
            seg = null;
          }
          run.items.forEach(function (o) {
            var gap = o.floor ? FGAP : GAP, y0 = o.floor ? 0 : BENCH_H, px = cx + gap / 2 - o.b.min[0], pz = rz + (o.floor ? 0.02 : 0.07) - o.b.min[2];
            var tx0, tx1, tz0, tz1, ty, base, m;
            o.pos = [px, y0 + 0.002, pz];
            o.min = [px + o.b.min[0], y0, pz + o.b.min[2]]; o.max = [px + o.b.max[0], y0 + o.b.max[1], pz + o.b.max[2]];
            o.aisle = g; o.index = n++;
            g.box.max[1] = Math.max(g.box.max[1], o.max[1]);
            if (o.floor) closeSeg(); else if (!seg) seg = { x0: cx, x1: cx + o.sw }; else seg.x1 = cx + o.sw;
            /* tile: the slot on the bench top, or a floor rectangle that reaches out in front */
            if (o.floor) { tx0 = cx + 0.05; tx1 = cx + o.sw - 0.05; tz0 = rz - 0.02; tz1 = Math.max(rz + o.d + 0.42, rz + 0.8); ty = 0.0016; }
            else { tx0 = cx + 0.012; tx1 = cx + o.sw - 0.012; tz0 = rz + 0.012; tz1 = rz + run.benchD - 0.012; ty = BENCH_H + 0.0012; }
            o.tile = [tx0, tz0, tx1, tz1, ty];
            base = tp.length / 3;
            tp.push(tx0, ty, tz0, tx0, ty, tz1, tx1, ty, tz1, tx1, ty, tz0);
            /* the front edge strip: clay when a failure is documented for 1 operation */
            tp.push(tx0, ty + 0.0006, tz1 - 0.07, tx0, ty + 0.0006, tz1, tx1, ty + 0.0006, tz1, tx1, ty + 0.0006, tz1 - 0.07);
            for (m = 0; m < 8; m++) tc.push(1, 1, 1);
            ti.push(base, base + 1, base + 2, base, base + 2, base + 3, base + 4, base + 5, base + 6, base + 4, base + 6, base + 7);
            lp.push(tx0, ty + 0.001, tz0, tx0, ty + 0.001, tz1, tx0, ty + 0.001, tz1, tx1, ty + 0.001, tz1, tx1, ty + 0.001, tz1, tx1, ty + 0.001, tz0, tx1, ty + 0.001, tz0, tx0, ty + 0.001, tz0);
            for (m = 0; m < 8; m++) lcol.push(0.8, 0.8, 0.8);
            /* contact shadow under the instrument */
            m = Math.min(0.14, 0.2 * Math.min(o.w, o.d) + 0.02);
            shadowPatch(SH, o.min[0], o.min[2], o.max[0], o.max[2], y0 + 0.0026, m);
            /* merge the drawing, in its rest pose */
            if (o.root) {
              o.root.updateMatrixWorld(true);
              o.root.traverse(function (obj) {
                var kind = obj.userData && obj.userData.tw;
                if (!kind || !obj.geometry || !obj.geometry.attributes.position) return;
                if (kind === 'line') lines.addLines(obj.geometry, obj.matrixWorld, px, o.pos[1], pz);
                else if (obj.geometry.index) (kind === 'glass' ? glass : solid).addMesh(obj.geometry, obj.matrixWorld, px, o.pos[1], pz);
              });
              tris += o.tris;
              o.root = null;
            }
            cx += o.sw;
          });
          closeSeg();
          rz += run.depth + WALK;
        });
        /* a hairline on the floor around the aisle and its label, so the label reads as part of it */
        g.zone = [x + 0.1, z - 0.3, x + LABEL_W + lay.width + 0.2, z + lay.depth + 0.5];
        furL.seg(g.zone[0], 0.003, g.zone[1], g.zone[2], 0.003, g.zone[1], zoneRGB); furL.seg(g.zone[2], 0.003, g.zone[1], g.zone[2], 0.003, g.zone[3], zoneRGB);
        furL.seg(g.zone[2], 0.003, g.zone[3], g.zone[0], 0.003, g.zone[3], zoneRGB); furL.seg(g.zone[0], 0.003, g.zone[3], g.zone[0], 0.003, g.zone[1], zoneRGB);
        var ms = solid.mesh(TW.mat.solid), mg = glass.mesh(TW.mat.glass), ml = lines.mesh(HALL.lineMat);
        if (ms) scene.add(ms);
        if (ml) { ml.renderOrder = 1; scene.add(ml); }
        if (mg) { mg.renderOrder = 2; scene.add(mg); }
        scene.add(aisleLabel(g, small));
        z += lay.depth + WALK + AISLE_GAP;
      }
      x += col.w + COL_GAP;
    });
    HALL.tris = tris;
    HALL.box = { min: [-plan.W / 2, 0, -plan.D / 2], max: [plan.W / 2, 1.2, plan.D / 2] };

    var mf = fur.mesh(TW.mat.solid), mfl = furL.mesh(new THREE.LineBasicMaterial({ vertexColors: true }));
    if (mf) scene.add(mf);
    if (mfl) { mfl.renderOrder = 1; scene.add(mfl); }

    var sg = new THREE.BufferGeometry(), sm;
    sg.setAttribute('position', new THREE.BufferAttribute(new Float32Array(SH.p), 3));
    sg.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(SH.uv), 2));
    sg.setIndex(new THREE.BufferAttribute(new Uint32Array(SH.i), 1));
    sm = new THREE.Mesh(sg, new THREE.MeshBasicMaterial({ map: shadowTexture(), transparent: true, depthWrite: false }));
    sm.renderOrder = 0; sm.matrixAutoUpdate = false; sm.frustumCulled = false;
    scene.add(sm);

    var tg = new THREE.BufferGeometry(), lg = new THREE.BufferGeometry();
    tg.setAttribute('position', new THREE.BufferAttribute(new Float32Array(tp), 3));
    tg.setAttribute('color', new THREE.BufferAttribute(new Float32Array(tc), 3));
    tg.setIndex(new THREE.BufferAttribute(new Uint32Array(ti), 1));
    HALL.tiles = new THREE.Mesh(tg, new THREE.MeshBasicMaterial({ vertexColors: true, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1 }));
    HALL.tiles.matrixAutoUpdate = false; HALL.tiles.frustumCulled = false;
    lg.setAttribute('position', new THREE.BufferAttribute(new Float32Array(lp), 3));
    lg.setAttribute('color', new THREE.BufferAttribute(new Float32Array(lcol), 3));
    HALL.tileLines = new THREE.LineSegments(lg, new THREE.LineBasicMaterial({ vertexColors: true }));
    HALL.tileLines.matrixAutoUpdate = false; HALL.tileLines.frustumCulled = false; HALL.tileLines.renderOrder = 1;
    scene.add(HALL.tiles, HALL.tileLines);

    /* the selection mark: an accent outline around the instrument and its tile */
    var selG = new THREE.BufferGeometry();
    selG.setAttribute('position', new THREE.BufferAttribute(new Float32Array(32 * 3 * 2), 3));
    HALL.selMark = new THREE.LineSegments(selG, new THREE.LineBasicMaterial({ color: 0x2f6f6a, depthTest: false, transparent: true }));
    HALL.selMark.frustumCulled = false; HALL.selMark.renderOrder = 5; HALL.selMark.visible = false;
    scene.add(HALL.selMark);

    paintTiles();
    wireHall();
    goHome(false);
    viewer.start();
    W.__hall = { instruments: items.length, triangles: tris, plain_boxes: HALL.fallback, width_m: Math.round(plan.W * 10) / 10, depth_m: Math.round(plan.D * 10) / 10 };
  }

  function paintTiles() {
    if (!HALL.tiles) return;
    var m = S.measure, col = HALL.tiles.geometry.attributes.color.array, lc = HALL.tileLines.geometry.attributes.color.array, clay = TW.rgb(TINT.f);
    HALL.items.forEach(function (o) {
      var L = lv(m, o.inst[m]), rgb = TW.rgb(TINT[L.cls] || TINT.n), e = TW.rgb(TINT_EDGE[L.cls] || TINT_EDGE.n), k = o.index * 24, j;
      var strip = (m === 'hardware' && o.inst.hardware_failure && L.cls !== 'f') ? clay : rgb;
      for (j = 0; j < 12; j += 3) { col[k + j] = rgb[0]; col[k + j + 1] = rgb[1]; col[k + j + 2] = rgb[2]; }
      for (j = 12; j < 24; j += 3) { col[k + j] = strip[0]; col[k + j + 1] = strip[1]; col[k + j + 2] = strip[2]; }
      for (j = 0; j < 24; j += 3) { lc[k + j] = e[0]; lc[k + j + 1] = e[1]; lc[k + j + 2] = e[2]; }
    });
    HALL.tiles.geometry.attributes.color.needsUpdate = true;
    HALL.tileLines.geometry.attributes.color.needsUpdate = true;
    HALL.viewer.dirty = true;
  }

  function renderLegend() {
    var box = clear($('legend')), m = MEASURE[S.measure], seen = {}, extra;
    add(box, el('span', 'grey', m.label + ':'));
    function item(L) {
      var k = el('span', 'k'), sw = el('span', 'sw'), n = count(INST, function (i) { return (str(i[m.key]) || 'none_found') === L.id; });
      sw.style.background = TINT[L.cls] || TINT.n; sw.style.borderColor = TINT_EDGE[L.cls] || TINT_EDGE.n;
      add(box, add(k, sw, L.word + ' ', el('b', null, num(n))));
      if (m.key === 'backend' && L.id === 'none_found' && count(INST, isPassive)) add(k, ' (' + num(count(INST, isPassive)) + ' passive)');
      seen[L.id] = 1;
    }
    m.levels.forEach(function (l) { item(LV[m.key][l[0]]); });
    INST.forEach(function (i) { var id = str(i[m.key]) || 'none_found'; if (!seen[id]) item(lv(m.key, id)); });
    if (m.key === 'hardware') {
      extra = count(INST, function (i) { return i.hardware_failure && i.hardware !== 'documented_failure'; });
      if (extra) {
        var k = el('span', 'k'), sw = el('span', 'sw');
        sw.style.background = 'linear-gradient(0deg, ' + TINT.f + ' 35%, #fff 35%)'; sw.style.borderColor = TINT_EDGE.n;
        add(box, add(k, sw, 'clay edge: a failure is also documented ', el('b', null, num(extra))));
      }
    }
  }
  function renderColourBy() {
    var box = $('colourby');
    MEASURES.forEach(function (m) {
      var b = el('button', null, m.label);
      b.type = 'button'; b.setAttribute('role', 'radio'); b.setAttribute('data-k', m.key);
      b.setAttribute('aria-checked', m.key === S.measure ? 'true' : 'false');
      b.addEventListener('click', function () { setMeasure(m.key); });
      add(box, b);
    });
    listeners.measure.push(function (k) {
      Array.prototype.forEach.call(box.querySelectorAll('button'), function (b) { b.setAttribute('aria-checked', b.getAttribute('data-k') === k ? 'true' : 'false'); });
      renderLegend(); paintTiles();
    });
    renderLegend();
  }

  /* camera */
  var proxy = null;
  function frameBox(min, max, o) {
    var v = HALL.viewer;
    if (!proxy) proxy = new THREE.Object3D();
    proxy.userData.bounds = { min: min, max: max };
    v.frame([proxy], { az: o.az, el: o.el, pad: o.pad || 1.05, fit: 'rest', glide: !!o.glide && !RM });
  }
  /* HALL.refit repeats the last camera move when the canvas changes size, until the reader moves the camera */
  function remember(fn) { var v = HALL.viewer; HALL.refit = fn; HALL.fitW = v._w; HALL.fitH = v._h; }
  /* the elevation at which nothing tall stands between the camera and the box [min, max]: looks at every item in
     front of the box (toward the camera) and raises the view until the sight line to the front edge clears its top */
  function clearEl(min, max, azDeg, elDeg) {
    var az = azDeg * DEG, hx = Math.sin(az), hz = Math.cos(az), lx = Math.cos(az), lz = -Math.sin(az), need = Math.tan(elDeg * DEG);
    function span(mn, mx, ax, az_) {
      var a = mn[0] * ax + mn[2] * az_, b = mx[0] * ax + mn[2] * az_, c = mn[0] * ax + mx[2] * az_, d = mx[0] * ax + mx[2] * az_;
      return [Math.min(a, b, c, d), Math.max(a, b, c, d)];
    }
    var th = span(min, max, hx, hz), tl = span(min, max, lx, lz), y0 = Math.max(0, min[1]) + 0.3;
    HALL.items.forEach(function (o) {
      var oh, ol, gap;
      if (!o.min || o.max[1] < 1.7) return;
      oh = span(o.min, o.max, hx, hz); ol = span(o.min, o.max, lx, lz);
      if (ol[1] < tl[0] || ol[0] > tl[1]) return;            /* not in the line of sight */
      if (oh[0] < th[1] - 0.05) return;                      /* beside or behind the box, or inside it */
      gap = Math.max(0.5, oh[0] - th[1] + 0.4);
      if (gap > 14) return;
      need = Math.max(need, (o.max[1] - y0) / gap);
    });
    return Math.min(64, Math.atan(need) / DEG);
  }
  function goHome(glide) {
    var v = HALL.viewer, portrait, b = HALL.box;
    v.resize();
    portrait = v.camera.aspect < 1;
    frameBox(b.min, b.max, { az: (Q.az !== undefined ? parseFloat(Q.az) : (portrait ? -66 : HOME_AZ)) * DEG, el: (Q.el !== undefined ? parseFloat(Q.el) : (portrait ? 42 : HOME_EL)) * DEG, pad: 1.0, glide: glide });
    HALL.homeDist = v.goal.dist;
    remember(function () { goHome(false); });
    pressAisle(null);
  }
  function flyToAisle(g, jump) {
    var v = HALL.viewer, portrait, az, el, min, max;
    v.resize();
    portrait = v.camera.aspect < 1;
    /* on a tall narrow canvas the aisle is seen along its length, so it still fills the frame */
    az = portrait ? -68 : -18;
    min = [g.x0 + (portrait ? LABEL_W - 1.6 : 0.4), 0, g.box.min[2]]; max = g.box.max;
    el = clearEl([g.box.min[0], 0, g.box.min[2]], g.box.max, az, portrait ? 36 : 34);
    frameBox(min, max, { az: az * DEG, el: el * DEG, pad: 1.04, glide: !jump });
    remember(function () { flyToAisle(g, true); });
    pressAisle(g.key);
  }
  function flyToItem(o, jump) {
    var mx = Math.max(1.5, o.w * 0.9), top = Math.max(o.max[1] + 0.2, o.min[1] + 0.7), el;
    HALL.viewer.resize();
    el = clearEl(o.min, o.max, -26, 30);
    frameBox([o.min[0] - mx, Math.max(0, o.min[1] - 0.5), o.min[2] - 0.25], [o.max[0] + mx, top, o.max[2] + 0.35], { az: -26 * DEG, el: el * DEG, pad: 1.06, glide: !jump });
    remember(function () { flyToItem(o, true); });
    pressAisle(null);
  }
  function pressAisle(key) {
    HALL.pressed = key;
    Array.prototype.forEach.call($('aisles').querySelectorAll('button'), function (b) { b.setAttribute('aria-pressed', b.getAttribute('data-k') === key ? 'true' : 'false'); });
  }
  function renderAisles() {
    var box = clear($('aisles'));
    CATS.forEach(function (c) {
      var n = count(INST, function (i) { return i.category === c; }), b;
      if (!n) return;
      b = el('button'); b.type = 'button'; b.setAttribute('data-k', c); b.setAttribute('aria-pressed', 'false');
      b.title = plural(n, 'instrument');
      add(b, el('span', 'n', aisleNo(c)), catName(c));
      b.addEventListener('click', function () {
        var g = null;
        HALL.aisles.forEach(function (a) { if (a.key === c) g = a; });
        if (HALL.ok && g) flyToAisle(g);
      });
      add(box, b);
    });
  }

  function markSelection() {
    var o = HALL.byId[S.sel], a, k = 0, t, X, Y, Z, i, j, y;
    if (!HALL.ok || !HALL.selMark) return;
    if (!o || !o.min) { HALL.selMark.visible = false; HALL.viewer.dirty = true; return; }
    a = HALL.selMark.geometry.attributes.position.array;
    function seg(ax, ay, az, bx, by, bz) { a[k++] = ax; a[k++] = ay; a[k++] = az; a[k++] = bx; a[k++] = by; a[k++] = bz; }
    X = [o.min[0] - 0.012, o.max[0] + 0.012]; Y = [o.min[1], o.max[1] + 0.012]; Z = [o.min[2] - 0.012, o.max[2] + 0.012];
    for (i = 0; i < 2; i++) for (j = 0; j < 2; j++) {
      seg(X[0], Y[i], Z[j], X[1], Y[i], Z[j]); seg(X[j], Y[i], Z[0], X[j], Y[i], Z[1]); seg(X[i], Y[0], Z[j], X[i], Y[1], Z[j]);
    }
    t = o.tile; y = t[4] + 0.002;
    seg(t[0], y, t[1], t[0], y, t[3]); seg(t[0], y, t[3], t[2], y, t[3]); seg(t[2], y, t[3], t[2], y, t[1]); seg(t[2], y, t[1], t[0], y, t[1]);
    HALL.selMark.geometry.setDrawRange(0, k / 3);
    HALL.selMark.geometry.attributes.position.needsUpdate = true;
    HALL.selMark.visible = true;
    HALL.viewer.dirty = true;
  }

  /* picking with bounding boxes: the instrument first, then its tile */
  var pickRay = null, pickBox = null, pickHit = null, pickV = null;
  function pickAt(cx, cy) {
    var v = HALL.viewer, rect = v.canvas.getBoundingClientRect(), best = null, bd = Infinity, pass, i, o, d, pad;
    if (!pickRay) { pickRay = new THREE.Raycaster(); pickBox = new THREE.Box3(); pickHit = new THREE.Vector3(); pickV = new THREE.Vector2(); }
    pickV.set((cx - rect.left) / rect.width * 2 - 1, -((cy - rect.top) / rect.height * 2 - 1));
    v.camera.updateMatrixWorld(true);
    pickRay.setFromCamera(pickV, v.camera);
    for (pass = 0; pass < 2 && !best; pass++) {
      for (i = 0; i < HALL.items.length; i++) {
        o = HALL.items[i];
        if (!o.min) continue;
        if (pass === 0) {
          pad = Math.max(0, (0.1 - Math.min(o.w, o.d, o.h)) / 2) + 0.01;
          pickBox.min.set(o.min[0] - pad, o.min[1], o.min[2] - pad); pickBox.max.set(o.max[0] + pad, o.max[1] + pad, o.max[2] + pad);
        } else {
          pickBox.min.set(o.tile[0], o.tile[4] - 0.02, o.tile[1]); pickBox.max.set(o.tile[2], o.tile[4] + 0.01, o.tile[3]);
        }
        if (pickRay.ray.intersectBox(pickBox, pickHit)) { d = pickHit.distanceTo(pickRay.ray.origin); if (d < bd) { bd = d; best = o; } }
      }
    }
    return best;
  }

  /* HTML name labels. They appear once the view is close enough to tell instruments apart (pixels per metre, not
     distance), for the instruments inside the view, the largest on screen first. Small ones are left to hover or tap. */
  var LABN = 24, LAB_PPM = 17, labs = [], labV = null, labCam = null, labCtx = null, labW = {};
  /* the width of a label as the browser draws it (11 px Helvetica Neue Light), measured once per text */
  function labWidth(text) {
    if (labW[text] !== undefined) return labW[text];
    if (labCtx === null) { try { labCtx = doc.createElement('canvas').getContext('2d'); labCtx.font = '300 11px "Helvetica Neue", Helvetica, Arial, sans-serif'; } catch (e) { labCtx = false; } }
    labW[text] = labCtx ? Math.ceil(labCtx.measureText(text).width) + 4 : text.length * 6.2 + 4;
    return labW[text];
  }
  /* the screen box of a lettering on the floor, so a name label never lies on it */
  function floorBox(m, w, h) {
    var r = m.userData.rect, x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9, k, sx, sy;
    if (!r || !m.visible) return null;
    for (k = 0; k < 4; k++) {
      labV.set(k & 1 ? r[2] : r[0], 0, k & 2 ? r[3] : r[1]).project(HALL.viewer.camera);
      if (labV.z > 1 || labV.z < -1) return null;
      sx = (labV.x + 1) / 2 * w; sy = (1 - labV.y) / 2 * h;
      x0 = Math.min(x0, sx); x1 = Math.max(x1, sx); y0 = Math.min(y0, sy); y1 = Math.max(y1, sy);
    }
    return (x1 < 0 || x0 > w || y1 < 0 || y0 > h) ? null : [x0, y0, x1, y1];
  }
  function hits(r, list, pad) {
    for (var k = 0; k < list.length; k++) { var p = list[k]; if (r[0] < p[2] + pad && r[2] > p[0] - pad && r[1] < p[3] + pad && r[3] > p[1] - pad) return true; }
    return false;
  }
  function updateLabels() {
    var v = HALL.viewer, stage = $('stage'), w = stage.clientWidth, h = stage.clientHeight, cam = v.camera, used = 0, placed = [], cand = [], i, o, sel = HALL.byId[S.sel];
    var max = isNarrow() ? 14 : LABN, zoomBox = [w - 46, 0, w, 84], d2, size, order;
    if (!labV) { labV = new THREE.Vector3(); labCam = new THREE.Vector3(); }
    if (!labs.length) for (i = 0; i < LABN; i++) { var d = el('div', 'lab'); stage.appendChild(d); labs.push(d); }
    function place(o, isSel) {
      var sx, sy, text, tw, r, L;
      labV.set((o.min[0] + o.max[0]) / 2, o.max[1], (o.min[2] + o.max[2]) / 2).project(cam);
      if (labV.z > 1 || labV.z < -1) return;
      sx = (labV.x + 1) / 2 * w; sy = (1 - labV.y) / 2 * h;
      if (sx < 20 || sx > w - 20 || sy < 26 || sy > h - 4) return;
      text = str(o.inst.model) || o.inst._name;
      /* a long name is cut at a word, so it does not run into its neighbours */
      if (text.length > 24) text = text.slice(0, 23).replace(/\s+\S*$/, '').replace(/[\s,;:(-]+$/, '') + ' ...';
      tw = labWidth(text);
      r = [sx - tw / 2 - 8, sy - 28, sx + tw / 2 + 8, sy - 3];
      if (r[0] < 2 || r[2] > w - 2) return;
      if (!isSel && (hits(r, placed, 2) || hits(r, [zoomBox], 0))) return;
      if (used >= max) return;
      placed.push(r);
      L = labs[used++];
      if (L._t !== text) { L.textContent = text; L._t = text; }
      L.className = isSel ? 'lab sel' : 'lab';
      L.style.display = 'block';
      L.style.transform = 'translate(' + Math.round(sx) + 'px,' + Math.round(sy - 9) + 'px) translate(-50%,-100%)';
    }
    if (sel && sel.min) place(sel, true);
    HALL.floorLabels.forEach(function (m) { var fb = floorBox(m, w, h); if (fb) placed.push(fb); });
    if (HALL.ppm > LAB_PPM) {
      labCam.copy(cam.position);
      for (i = 0; i < HALL.items.length; i++) {
        o = HALL.items[i];
        if (!o.min || o === sel) continue;
        labV.set((o.min[0] + o.max[0]) / 2, o.max[1], (o.min[2] + o.max[2]) / 2);
        d2 = labV.distanceToSquared(labCam);
        labV.project(cam);
        if (labV.z > 1 || labV.z < -1 || labV.x < -1 || labV.x > 1 || labV.y < -1 || labV.y > 1) continue;
        size = Math.max(o.w, o.h, o.d * 0.7);
        cand.push([size * size / d2, o]);
      }
      cand.sort(function (a, b) { return b[0] - a[0]; });
      for (i = 0; i < cand.length && i < 140 && used < max; i++) place(cand[i][1], false);
    }
    for (i = used; i < LABN; i++) if (labs[i].style.display !== 'none') labs[i].style.display = 'none';
    /* aisle numbers (and names when there is room) while the floor lettering is too small to read. A label never
       covers another label or the zoom buttons and never crosses the edge of the stage: it falls back from the
       full name to the bare number, and from the number to nothing. */
    order = HALL.aisles.slice().sort(function (a, b) { return (b.key === HALL.pressed) - (a.key === HALL.pressed); });
    order.forEach(function (g) {
      var a = g.lab, x1, y1, x0, show = HALL.labelFade > 0.02, pressed = g.key === HALL.pressed, full = null, bare, lines;
      if (!a) {
        a = g.lab = el('button', 'alab'); a.type = 'button'; a.tabIndex = -1;
        a.title = g.name + ', ' + plural(g.items.length, 'instrument');
        add(a, el('span', 'no', g.no), el('span', 'nm', g.name), el('span', 'ct', plural(g.items.length, 'instrument')));
        a.addEventListener('click', function () { flyToAisle(g); });
        stage.appendChild(a);
      }
      if (show) {
        labV.set(g.x0 + LABEL_W - 0.7, 0, g.z0 + 0.35).project(cam);
        x1 = (labV.x + 1) / 2 * w; y1 = (1 - labV.y) / 2 * h;
        if (labV.z > 1 || labV.z < -1) show = false;
        else { labV.set(g.x0 + 0.2, 0, g.z0 + 0.35).project(cam); x0 = (labV.x + 1) / 2 * w; }
      }
      if (show) {
        if (pressed) { x1 = clamp(x1, 124, w - 50); y1 = clamp(y1, 12, h - 70); }
        lines = Math.ceil(g.name.length / 17);
        bare = [x1 - 15, y1 - 6, x1 + 1, y1 + 6];
        if (pressed || x1 - x0 > 112) full = [x1 - 116, y1 - 8, x1 + 2, y1 + 22 + lines * 14];
        if (full && (full[0] < 0 || full[3] > h || full[1] < 0 || full[2] > w || hits(full, placed, pressed ? 2 : 20) || hits(full, [zoomBox], 0))) full = null;
        if (!full && (bare[0] < 0 || bare[3] > h || bare[1] < 0 || bare[2] > w || hits(bare, placed, 0) || hits(bare, [zoomBox], 0))) show = false;
      }
      if (!show) { if (a.style.display !== 'none') a.style.display = 'none'; return; }
      placed.push(full || bare);
      a.className = full ? 'alab full' : 'alab';
      a.style.display = 'block';
      a.style.opacity = HALL.labelFade.toFixed(2);
      a.style.transform = 'translate(' + Math.round(x1) + 'px,' + Math.round(y1 - 8) + 'px) translate(-100%,0)';
    });
  }

  function wireHall() {
    var v = HALL.viewer, canvas = v.canvas, stage = $('stage'), tip = $('tip'), engaged = !!Q.engage, base = v.render, hoverId = null, raf = 0, last = null;
    var armOnly = false, noteT = 0, note = $('stagenote');
    /* a short line in the corner of the hall, for 3 seconds */
    function say(text) {
      note.textContent = text; note.hidden = false;
      W.clearTimeout(noteT); if (!Q.shot) noteT = W.setTimeout(function () { note.hidden = true; }, 3000);
    }
    var b = HALL.box;
    /* every frame: keep the camera inside the hall, quiet the hairlines when far away, move the labels */
    v.render = function () {
      var g = v.goal, c = v.cur, ppm, fade, maxD = (HALL.homeDist || 60) * 1.7;
      if (g.el < 0.07) g.el = 0.07;
      if (c.el < 0.07) c.el = 0.07;
      g.dist = clamp(g.dist, 0.45, maxD); c.dist = clamp(c.dist, 0.3, maxD * 1.05);
      g.target.x = clamp(g.target.x, b.min[0] - 2, b.max[0] + 2); g.target.z = clamp(g.target.z, b.min[2] - 2, b.max[2] + 2); g.target.y = clamp(g.target.y, 0, 3);
      /* still on the first frame and the canvas changed size: fit the whole hall again */
      v.resize();
      if (HALL.refit && (v._w !== HALL.fitW || v._h !== HALL.fitH)) HALL.refit();
      ppm = (v._h || 600) / (2 * c.dist * Math.tan(v.camera.fov * DEG / 2));
      HALL.ppm = ppm;
      HALL.lineMat.opacity = clamp(0.34 + ppm / 70, 0.4, 1);
      /* aisle names: HTML labels while the floor lettering is too small to read, floor lettering once it is large enough.
         A switch with 2 thresholds and a short fade in time, so the 2 never rest on top of each other. */
      if (HALL.floorOn === undefined) { HALL.floorOn = ppm > 44; HALL.fadeT = HALL.floorOn ? 1 : 0; }
      if (ppm > 44) HALL.floorOn = true; else if (ppm < 37) HALL.floorOn = false;
      fade = HALL.floorOn ? 1 : 0;
      if (RM || Q.shot || Math.abs(fade - HALL.fadeT) < 0.02) HALL.fadeT = fade;
      else { HALL.fadeT += (fade - HALL.fadeT) * 0.22; v.dirty = true; }
      fade = HALL.fadeT;
      HALL.floorLabels.forEach(function (m) { m.material.opacity = fade; m.visible = fade > 0.01; });
      HALL.labelFade = 1 - fade;
      base.call(v);
      updateLabels();
      return v;
    };
    $('zoom').hidden = false;

    /* the wheel zooms only after a click in the hall (or with a pinch), so the page still scrolls past it.
       Zoom goes toward the point under the pointer. */
    stage.addEventListener('wheel', function (e) {
      if (e.target !== canvas) return;
      if (!(engaged || e.ctrlKey || e.metaKey)) { e.stopPropagation(); return; }
      HALL.refit = null;
      var k = Math.exp((e.deltaMode === 1 ? e.deltaY * 30 : e.deltaY) * 0.0012), rect = canvas.getBoundingClientRect(), ray, t, p;
      if (!pickRay) pickAt(e.clientX, e.clientY);
      pickV.set((e.clientX - rect.left) / rect.width * 2 - 1, -((e.clientY - rect.top) / rect.height * 2 - 1));
      v.camera.updateMatrixWorld(true); pickRay.setFromCamera(pickV, v.camera);
      ray = pickRay.ray;
      if (Math.abs(ray.direction.y) > 1e-4) {
        t = (BENCH_H - ray.origin.y) / ray.direction.y;
        if (t > 0 && t < 500) { p = ray.at(t, pickHit); v.goal.target.x += (p.x - v.goal.target.x) * (1 - k); v.goal.target.z += (p.z - v.goal.target.z) * (1 - k); }
      }
    }, true);
    /* The first click in the hall only turns the wheel zoom on: it selects nothing. The zoom then stays on until the
       page itself scrolls, so coming back to the hall does not cost another click. Touch needs no such step. */
    canvas.addEventListener('pointerdown', function (e) {
      armOnly = e.pointerType !== 'touch' && !engaged;
      if (e.pointerType !== 'touch') engaged = true;
      HALL.refit = null; canvas.classList.add('drag'); hideTip();
    });
    canvas.addEventListener('pointerleave', function () { hideTip(); });
    W.addEventListener('scroll', function () { engaged = false; }, { passive: true });
    function hideTip() { tip.style.display = 'none'; hoverId = null; canvas.classList.remove('pick'); }
    canvas.addEventListener('pointerup', function (e) {
      canvas.classList.remove('drag');
      if (v.lastDragDistance > 6) { armOnly = false; return; }
      if (armOnly) { armOnly = false; say('Scroll now zooms the hall. Click an instrument to select it.'); return; }
      var o = pickAt(e.clientX, e.clientY);
      note.hidden = true;
      if (o) select(o.inst.id, { from: 'hall' });
    });
    canvas.addEventListener('dblclick', function (e) { var o = pickAt(e.clientX, e.clientY); if (o) { note.hidden = true; select(o.inst.id, { from: 'hall' }); flyToItem(o); } });
    canvas.addEventListener('pointermove', function (e) {
      if (e.pointerType === 'touch' || e.buttons) return;
      last = { x: e.clientX, y: e.clientY };
      if (raf) return;
      raf = W.requestAnimationFrame(function () {
        raf = 0;
        var o = pickAt(last.x, last.y), rect = stage.getBoundingClientRect(), x, y, L;
        if (!o) { hideTip(); return; }
        canvas.classList.add('pick');
        if (hoverId !== o.inst.id) {
          hoverId = o.inst.id; L = lv(S.measure, o.inst[S.measure]);
          clear(tip); add(tip, o.inst._name, el('small', null, MEASURE[S.measure].label + ': ' + L.word));
        }
        tip.style.display = 'block';
        x = last.x - rect.left + 14; y = last.y - rect.top + 16;
        if (x + tip.offsetWidth > rect.width - 4) x = last.x - rect.left - tip.offsetWidth - 10;
        if (y + tip.offsetHeight > rect.height - 4) y = last.y - rect.top - tip.offsetHeight - 10;
        tip.style.left = Math.max(0, x) + 'px'; tip.style.top = Math.max(0, y) + 'px';
      });
    });
    canvas.addEventListener('keydown', function (e) {
      var g = v.goal, used = true;
      if (e.key === 'ArrowLeft') g.az += 0.14; else if (e.key === 'ArrowRight') g.az -= 0.14;
      else if (e.key === 'ArrowUp') g.el = clamp(g.el + 0.08, 0.07, 1.55); else if (e.key === 'ArrowDown') g.el = clamp(g.el - 0.08, 0.07, 1.55);
      else if (e.key === '+' || e.key === '=') g.dist *= 0.8; else if (e.key === '-' || e.key === '_') g.dist /= 0.8;
      else if (e.key === 'Home' || e.key === '0') goHome(true); else if (e.key === 'Escape') { engaged = false; canvas.blur(); }
      else used = false;
      if (used) { e.preventDefault(); v.dirty = true; if (e.key !== 'Home' && e.key !== '0') HALL.refit = null; }
    });
    $('zin').addEventListener('click', function () { v.goal.dist *= 0.72; v.dirty = true; HALL.refit = null; });
    $('zout').addEventListener('click', function () { v.goal.dist /= 0.72; v.dirty = true; HALL.refit = null; });
    $('reset').addEventListener('click', function () { goHome(true); });
    W.addEventListener('resize', function () { v.dirty = true; });
    listeners.select.push(function (it, o) {
      markSelection();
      if (o.fly && HALL.byId[it.id] && HALL.byId[it.id].min) flyToItem(HALL.byId[it.id]);
    });
    markSelection();
  }

  /* the search box above the hall */
  function wireFind() {
    var input = $('find'), list = $('find-list'), cur = [], active = -1;
    function close() { list.className = ''; input.setAttribute('aria-expanded', 'false'); active = -1; }
    function show() {
      var q = lower(input.value).split(/\s+/).filter(Boolean), out = [];
      clear(list);
      if (!q.length) { close(); return; }
      INST.forEach(function (it) {
        var s = it._search, nm = lower(it._name), i, score = 0;
        for (i = 0; i < q.length; i++) if (s.indexOf(q[i]) < 0) return;
        if (nm.indexOf(q.join(' ')) === 0) score = 3; else if (lower(it.model).indexOf(q[0]) === 0) score = 2; else if (nm.indexOf(q[0]) >= 0) score = 1;
        out.push([score, it]);
      });
      out.sort(function (a, b) { return b[0] - a[0] || a[1]._order - b[1]._order; });
      cur = out.slice(0, 8).map(function (x) { return x[1]; });
      if (!cur.length) add(list, el('li', 'none', 'No instrument matches.'));
      cur.forEach(function (it, i) {
        var li = el('li'); li.setAttribute('role', 'option'); li.id = 'find-o' + i; li.setAttribute('aria-selected', 'false');
        add(li, it._name, el('small', null, str(it.device_type) + (it.device_type ? ', ' : '') + catName(it.category)));
        li.addEventListener('mousedown', function (e) { e.preventDefault(); pick(it); });
        add(list, li);
      });
      if (out.length > cur.length) add(list, el('li', 'none', num(out.length - cur.length) + ' more. Keep typing.'));
      list.className = 'on'; input.setAttribute('aria-expanded', 'true'); active = -1;
    }
    function mark() {
      Array.prototype.forEach.call(list.querySelectorAll('li[role="option"]'), function (li, i) { li.setAttribute('aria-selected', i === active ? 'true' : 'false'); });
      if (active >= 0) input.setAttribute('aria-activedescendant', 'find-o' + active); else input.removeAttribute('aria-activedescendant');
    }
    function pick(it) { input.value = it._name; close(); select(it.id, { fly: true, from: 'find' }); }
    input.addEventListener('input', show);
    input.addEventListener('focus', function () { if (input.value) show(); });
    input.addEventListener('blur', function () { W.setTimeout(close, 120); });
    input.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowDown') { if (cur.length) { active = (active + 1) % cur.length; mark(); } e.preventDefault(); }
      else if (e.key === 'ArrowUp') { if (cur.length) { active = (active - 1 + cur.length) % cur.length; mark(); } e.preventDefault(); }
      else if (e.key === 'Enter') { if (cur.length) pick(cur[Math.max(0, active)]); e.preventDefault(); }
      else if (e.key === 'Escape') close();
    });
  }

  /* ------------------------------------------------------------------ the detail panel */
  var MINI = { viewer: null, root: null, playing: !RM, ok: false, visible: true };
  function disposeRoot(root) {
    root.traverse(function (o) { if (o.geometry && !(o.userData && o.userData.twShadow)) o.geometry.dispose(); });
  }
  function initMini() {
    var box = $('mini'), c = $('minic'), btn = $('mini-play'), base;
    if (!HALL.ok) { box.hidden = true; return; }
    try { MINI.viewer = new TW.Viewer(c, { grid: false }); MINI.ok = true; }
    catch (e) { box.hidden = true; return; }
    /* when the small canvas changes size, fit the drawing again */
    base = MINI.viewer.render;
    MINI.viewer.render = function () {
      var v = MINI.viewer;
      v.resize();
      if (MINI.root && MINI.frameOpts && (v._w !== MINI.fw || v._h !== MINI.fh)) { v.frame(MINI.root, MINI.frameOpts); MINI.fw = v._w; MINI.fh = v._h; }
      return base.call(v);
    };
    /* the page and the panel scroll past the drawing: only a pinch zooms it */
    box.addEventListener('wheel', function (e) { if (!(e.ctrlKey || e.metaKey)) e.stopPropagation(); }, true);
    btn.textContent = MINI.playing ? 'Pause' : 'Play';
    btn.addEventListener('click', function () {
      MINI.playing = !MINI.playing;
      btn.textContent = MINI.playing ? 'Pause' : 'Play';
      MINI.viewer.active = MINI.playing && MINI.root && !MINI.root.userData.fallback ? [MINI.root] : [];
    });
    if (W.IntersectionObserver) {
      new W.IntersectionObserver(function (es) {
        MINI.visible = es[es.length - 1].isIntersecting;
        if (MINI.visible) MINI.viewer.start(); else MINI.viewer.stop();
      }, { threshold: 0.01 }).observe(c);
    }
    doc.addEventListener('visibilitychange', function () {
      if (doc.hidden) MINI.viewer.stop(); else if (MINI.visible) MINI.viewer.start();
    });
    MINI.viewer.start();
  }
  function showMini(it) {
    var v = MINI.viewer, spec = specFor(it), root = null, note = $('mini-note'), btn = $('mini-play'), plain;
    if (!MINI.ok) return;
    if (MINI.root) { v.remove(MINI.root); disposeRoot(MINI.root); MINI.root = null; }
    try { root = TW.build(spec); } catch (e) { root = null; }
    if (!root) { try { root = TW.build({ twin_id: spec.twin_id, archetype: 'generic_box', dims_mm: spec.dims_mm }); } catch (e2) { root = null; } }
    note.textContent = '';
    if (!root) { note.textContent = 'No drawing for this instrument.'; v.dirty = true; return; }
    MINI.root = root;
    v.add(root, 0, 0);
    plain = !!root.userData.fallback;
    /* a real shape is framed on the space its loop sweeps, so the picture does not jump while it plays; a plain
       box has no real motion to show, so it is framed on the box itself, centred, and stands still */
    MINI.frameOpts = plain ? { view: 'iso', pad: 1.24, fit: 'rest' } : { view: 'iso', pad: 1.14 };
    v.frame(root, MINI.frameOpts);
    MINI.fw = v._w; MINI.fh = v._h;
    v.time = 0;
    btn.hidden = plain || !root.userData.animate;
    if (plain) { v.active = []; v.setTime(0); }
    else if (Q.t !== undefined) { v.active = []; v.setTime(parseFloat(Q.t) || 0); }
    else v.active = MINI.playing ? [root] : [];
    if (root.userData.fallback) note.textContent = 'Plain box: this shape is not drawn yet.';
    else if (spec.no_dims) note.textContent = 'Placeholder size.';
    v.dirty = true;
  }

  function fact(dl, k, v) { if (v === null || v === undefined || v === '') return; add(dl, el('dt', null, k), add(el('dd'), v)); }
  function sizeLine(it) {
    var p = it.physical, f = doc.createDocumentFragment(), st;
    if (!p || !(p.w_mm > 0 && p.d_mm > 0 && p.h_mm > 0)) { add(f, 'No size found. The drawing uses a 500 mm placeholder.'); return f; }
    st = str(p.dims_status) === 'published' ? 'published' : 'estimated';
    add(f, num(p.w_mm) + ' x ' + num(p.d_mm) + ' x ' + num(p.h_mm) + ' mm (W x D x H), ' + st);
    if (safeUrl(p.dims_source_url)) add(f, '. Source: ', link(p.dims_source_url, host(p.dims_source_url)));
    else if (st === 'published') add(f, '. No source link recorded');
    return f;
  }
  var VERIFY = { confirmed: 'confirmed by an independent check', corrected: 'corrected by an independent check', unconfirmed: 'could not be confirmed by the independent check', not_checked: 'not checked independently' };
  function tagText(parts) { return parts.filter(Boolean).join(', '); }

  /* short words for a source link: the pull request or issue number when the address has one, else the host */
  function srcWords(url) {
    var m = /github\.com\/[^\/]+\/([^\/]+)\/(pull|issues)\/(\d+)/i.exec(str(url));
    if (m) return (m[2].toLowerCase() === 'pull' ? 'pull request ' : 'issue ') + m[3] + ' of ' + m[1];
    m = /github\.com\/([^\/?#]+)\/([^\/?#]+)(?:\/(?:blob|tree)\/[^\/]+\/([^?#]+))?/i.exec(str(url));
    if (m) return 'github.com/' + m[1] + '/' + m[2] + (m[3] ? ' ' + m[3].split('/').pop() : '');
    return host(url) || 'link';
  }
  /* text with bare web addresses: each address becomes a link that shows its short name, as on the Sources line */
  var URL_RE = /https?:\/\/[^\s<>"']+/g;
  function rich(t) {
    var s0 = str(t), f, last = 0, m, u, tail;
    if (!s0 || s0.search(URL_RE) < 0) return s0;
    f = el('span'); URL_RE.lastIndex = 0;
    while ((m = URL_RE.exec(s0))) {
      u = m[0]; tail = /[.,;:)\]]+$/.exec(u); if (tail) u = u.slice(0, -tail[0].length);
      if (m.index > last) add(f, s0.slice(last, m.index));
      add(f, link(u, srcWords(u)));
      last = m.index + u.length;
    }
    if (last < s0.length) add(f, s0.slice(last));
    return f;
  }
  function ownTag(url) { return isOwn(url) ? el('span', 'tag own', "author's repository") : null; }
  /* who controls a simulator that a counted row rests on (x.mk, set when the data was assembled) */
  var MK_TAG = {
    own_closed: ["maker's own, closed", "The instrument's maker ships this simulator and its source is not public. It can be compared against the hardware, but not changed."],
    own_public: ["maker's own, public source", "The instrument's maker ships this simulator and publishes its source."],
    own: ["maker's own", "The instrument's maker ships this simulator."],
    via_closed: ['runs on closed vendor software', 'The simulation happens inside closed vendor software. It can be compared against the hardware, but not changed.']
  };
  function makerTag(x) { var m = x && MK_TAG[str(x.mk)], s; if (!m) return null; s = el('span', 'tag bymaker', m[0]); s.title = m[1]; return s; }

  function lineCommand(r) {
    var b = r.backend, dd = el('dd'), level = str(b.level) || 'none_found', yes = CAN_COMMAND[level] === 1, drivers = (b.drivers || []).filter(function (d) { return d && str(d.name); }), ul;
    var lead = { open_driver: 'Yes, through an open driver.', vendor_sdk: 'Yes, through the vendor SDK.', vendor_remote_api: 'Yes, through the vendor remote API.',
      vendor_software_only: 'No. Only through the vendor software.', none_found: 'No. No backend found.' }[level];
    add(dd, el('span', 'v', lead || ('Unclear: ' + lv('backend', b.level).word + '.')));
    if (str(b.interface)) add(dd, ' Interface: ' + sentence(b.interface));
    if (yes && !drivers.length) add(dd, ' No driver is named in this row.');
    else if (yes && !drivers.some(function (d) { return safeUrl(d.url); })) add(dd, ' No driver link is recorded in this row.');
    if (drivers.length) {
      /* tools listed on a row an agent cannot command are file parsers, viewers or vendor programs: say so */
      if (!yes && lead) add(dd, el('div', 'sublead', 'Listed tools (they do not command this operation):'));
      ul = el('ul');
      drivers.forEach(function (d) {
        var lic = str(d.license), kind = str(d.kind).replace(/_/g, ' ');
        add(ul, add(el('li'), link(d.url, d.name), ' ', el('span', 'tag', tagText([kind, /^(noassertion|none|unknown|null)$/i.test(lic) ? '' : lic])), ' ', ownTag(d.url)));
      });
      add(dd, ul);
    }
    return dd;
  }
  var MODEL_KEYS = [['command_logging', 'logging'], ['device_state', 'state'], ['motion', 'motion'], ['timing', 'timing'], ['measurement_output', 'measurement'], ['failure_behavior', 'failures']];
  function lineSim(r) {
    var t = r.twin, dd = el('dd'), level = str(t.level) || 'none_found', sims = (t.simulators || []).filter(function (s) { return s && str(s.name); }), ul, marks, flagged;
    var lead = { same_commands: 'Yes. A simulator runs the same commands as the driver.', separate_simulator: 'Only in a separate simulator. It does not take the driver commands.',
      vendor_simulator: 'Only in the vendor simulator.', visual_model_only: 'No. Only a visual model exists.', none_found: 'No simulator found.' }[level];
    flagged = count(sims, function (x) { return x.runs_same_commands === true; });
    /* the row level is lower than 1 of its own simulator entries says: keep the lower level and say so */
    if (r._twinFlag && level === 'separate_simulator') lead = 'Only in a separate simulator.';
    add(dd, el('span', 'v', lead || ('Unclear: ' + lv('twin', level).word + '.')));
    if (r._twinFlag) add(dd, ' Level recorded: ' + lv('twin', level).word + '. ' + plural(flagged, 'listed simulator is', 'listed simulators are') + ' marked as taking the same commands. See the simulation notes below.');
    if (sims.length) {
      if (level === 'none_found') add(dd, el('div', 'sublead', 'Listed, but not a simulator of this operation:'));
      ul = el('ul');
      sims.forEach(function (x) {
        add(ul, add(el('li'), link(x.url, x.name), ' ', el('span', 'tag', x.runs_same_commands === true ? 'same commands' : 'not the same commands'), ' ', ownTag(x.url), ' ', makerTag(x)));
      });
      add(dd, ul);
    }
    if (level !== 'none_found' && t.models) {
      marks = el('div', 'marks');
      add(marks, el('span', null, 'Models:'));
      MODEL_KEYS.forEach(function (k) {
        var v = str(t.models[k[0]]) || 'unknown', cls = v === 'yes' || v === 'partial' || v === 'no' ? v : 'unknown', m = el('span', 'mark ' + cls);
        m.title = k[1] + ': ' + cls;
        add(m, el('span', 'mk ' + cls), k[1], el('span', 'vh', ': ' + cls));
        add(marks, m);
      });
      add(dd, marks);
    }
    return dd;
  }
  function sameModel(r, tested) {
    var a = lower(r.model).replace(/[^a-z0-9]/g, ''), b = lower(tested).replace(/[^a-z0-9]/g, '');
    return !b || !a || b.indexOf(a) >= 0 || a.indexOf(b) >= 0;
  }
  function lineHardware(r) {
    var h = r.hardware, dd = el('dd'), level = str(h.level) || 'none_found', items = (h.items || []).filter(function (x) { return x && (str(x.observed) || str(x.operation)); }), ul;
    var lead = { outcome_measured: 'Outcome measured.', command_accepted: 'Command accepted. The result was not checked independently.',
      vendor_claim_only: 'Vendor claim only.', documented_failure: 'Documented failure.', none_found: 'No public evidence found.' }[level];
    add(dd, el('span', 'v' + (level === 'documented_failure' ? ' fail' : ''), lead || (lv('hardware', level).word + '.')));
    if (items.length) {
      if (level === 'none_found') add(dd, el('div', 'sublead', 'Listed, not counted as evidence:'));
      ul = el('ul');
      items.forEach(function (x) {
        var li = el('li'), head = str(x.operation), src = str(x.source_type), tested = str(x.model_tested);
        var noModel = /^(none|not named|unknown)/i.test(tested), other = !noModel && !sameModel(r, tested);
        if (head) add(li, el('span', 'v', head + (tested && !noModel ? ' on ' + tested : '') + '. '));
        if (noModel) add(li, 'No tested model is recorded. ');
        add(li, sentence(x.observed), ' ');
        if (str(x.independent_measurement) === 'yes') add(li, el('span', 'tag', other ? 'independently measured, on another model' : 'independently measured'), ' ');
        if (safeUrl(x.evidence_url)) add(li, el('span', 'srcl', 'Source: '), link(x.evidence_url, srcWords(x.evidence_url)), src ? ' (' + src + ')' : '', ' ', ownTag(x.evidence_url));
        add(ul, li);
      });
      add(dd, ul);
    }
    return dd;
  }
  function lineCompare(r) {
    var s = r.sim_to_real, dd = el('dd'), c = r._s2r || 'none_found', raw = r._s2rRaw || c, pred = str(s.sim_predicted), real = str(s.real_observed), vs, p;
    if (c === 'yes') add(dd, el('span', 'v', 'Compared.'));
    else if (c === 'partial') add(dd, el('span', 'v', 'Partly compared.'));
    else if (raw === 'yes' || raw === 'partial') {
      /* the row says compared, but it has no hardware record: never shown stronger than the data */
      add(dd, el('span', 'v', 'Not compared against a hardware run.'), ' The row records a ' + (raw === 'yes' ? 'full' : 'partial') + ' comparison, but no hardware test is on record for this operation, so it is not counted.');
      if (str(s.notes)) add(dd, add(el('div', 'gapline'), 'Note: ', rich(sentence(human(s.notes)))));
      return dd;
    } else add(dd, el('span', 'v', 'Not compared in any public source found.'));
    if (c === 'yes' || c === 'partial') {
      /* both sides side by side, only where a comparison exists */
      if (pred && real) {
        vs = el('div', 'vs');
        add(vs, add(el('div'), el('span', 'lbl', 'Sim predicted'), sentence(pred)), add(el('div'), el('span', 'lbl', 'The instrument did'), sentence(real)));
        add(dd, vs);
      } else if (pred) add(dd, el('div', 'gapline', 'Sim predicted: ' + sentence(pred)));
      else if (real) add(dd, el('div', 'gapline', 'The instrument did: ' + sentence(real)));
      p = el('div', 'gapline');
      if (str(s.gap)) add(p, 'Gap: ' + sentence(s.gap) + ' ');
      else add(p, 'No measured gap is published. ');
      if (safeUrl(s.evidence_url)) add(p, el('span', 'srcl', 'Source: '), link(s.evidence_url, srcWords(s.evidence_url)), ' ', ownTag(s.evidence_url));
      add(dd, p);
    } else if (pred) add(dd, el('div', 'gapline', 'The simulator returns: ' + sentence(pred)));
    return dd;
  }
  function moreBlock(r) {
    var d = el('details', 'more'), dl = el('dl'), b = r.backend, p = r.plr, src;
    add(d, el('summary', null, 'Commands, readback and notes'));
    function row(k, v) { if (v) add(dl, el('dt', null, k), add(el('dd'), v)); }
    if ((b.commands || []).length) row('Commands', el('code', null, b.commands.join(', ')));
    if ((b.readback || []).length) row('Reads back', b.readback.join('; '));
    row('Backend notes', rich(human(b.notes)));
    row('Simulation notes', rich(human(r.twin.notes)));
    row('Comparison notes', rich(human(r.sim_to_real.notes)));
    row('PyLabRobot', rich(tagText([lv('plr', p.status).word, str(p.api), human(p.notes)])));
    row('Independent check', rich(tagText([VERIFY[str(r.verified)] || VERIFY.not_checked]) + (str(r.verify_note) ? '. ' + sentence(human(r.verify_note)) : '')));
    row('Confidence of this row', str(r.confidence));
    if ((r.sources || []).length) {
      src = el('span');
      r.sources.forEach(function (u, i) { if (!safeUrl(u)) return; if (src.firstChild) add(src, ', '); add(src, link(u, srcWords(u))); if (isOwn(u)) add(src, ' ', ownTag(u)); });
      row('Sources', src);
    }
    add(d, dl);
    return d;
  }

  /* can an agent drive it: the answer for 1 instrument, from the inventory's levels and, where there is one, its closer read */
  function driveBlock(it) {
    var b = el('div', 'drive'), d = DOSS[it.id], can = CAN_COMMAND[it.backend] === 1, tw = it.twin === 'same_commands', a, drv = null, iface = '', nCan, ft, sm, tier, opOk, opUnk, via, open;
    var VIA = { open_driver: 'An open driver takes an agent\'s calls.', vendor_sdk: 'The maker\'s SDK takes an agent\'s calls.', vendor_remote_api: 'The maker documents a remote API an agent can call.' };
    var LISTED = { open_driver: 'an open driver', vendor_sdk: 'the maker\'s SDK', vendor_remote_api: 'the maker\'s remote API' }, noDrv;
    function line(label, text, extra) { if (str(text) || extra) add(b, add(el('p'), el('span', 'sev', label), str(text), extra || null)); }
    it._rows.forEach(function (r) {
      (r.backend.drivers || []).forEach(function (x) { if (!drv && x && safeUrl(x.url) && str(x.kind) !== 'vendor' && CAN_COMMAND[str(r.backend.level)] === 1) drv = x; });
      if (!iface && str(r.backend.interface)) iface = str(r.backend.interface);
    });
    if (!drv) it._rows.forEach(function (r) { (r.backend.drivers || []).forEach(function (x) { if (!drv && x && safeUrl(x.url)) drv = x; }); });
    nCan = count(it._rows, function (r) { return CAN_COMMAND[str(r.backend.level)] === 1; });
    via = VIA[it.backend] || '';
    /* the closer read, when there is one, overrides the inventory's count of a twin (strict) */
    sm = d ? gSame(d) : '';
    opOk = d && d.pass === 2 ? count(d.operations || [], function (o) { return str(o.backend_1a) === 'yes' && str(o.twin_1b) === 'yes'; }) > 0 : null;
    opUnk = d && d.pass === 2 && count(d.operations || [], function (o) { return str(o.twin_1b) === 'unknown'; }) > 0;
    noDrv = !!d && (/^\s*none\b/i.test(str((d.backend || {}).driver)) || (d.pass === 2 && (d.operations || []).length > 0 && !count(d.operations, function (o) { return str(o.backend_1a) === 'yes'; })));
    if (isPassive(it)) a = 'Nothing to drive. It is passive, with no electronics. The instrument that moves it has the driver and the twin.';
    else if (can && noDrv) a = 'Not shown yet. The inventory lists ' + (LISTED[it.backend] || 'a backend') + ' for it, but the closer read found no public driver call an agent could send.';
    else if (can && tw && d && (sm === 'no' || sm === 'none_exists' || sm === 'unknown' || opOk === false)) {
      a = 'In part. ' + via + ' A twin is listed for it, but ' +
        (sm === 'no' ? 'the closer read found that it does not take the driver\'s calls' : sm === 'none_exists' ? 'the closer read found no twin that takes the driver\'s calls' :
          sm === 'unknown' ? 'a second reader could not confirm that it takes the driver\'s calls' :
            opUnk ? 'the closer read could not confirm an operation that both the driver and the twin take' : 'the closer read found no operation that both the driver and the twin take') +
        ', so rehearsal in software is not shown yet.';
    } else if (can && tw) a = 'Yes, as read from the code. ' + via + ' A twin takes the same calls for at least 1 operation. Nothing was run for this report.';
    else if (can) a = 'In part. ' + via + ' No twin takes the same calls, so nothing can be rehearsed in software yet.';
    else if (it.backend === 'vendor_software_only') a = 'Not yet. It runs only through its maker\'s software, so a driver has to be written.';
    else if (isNoInterface(it)) a = 'Not directly. It has no computer interface, so an agent can reach it only through another instrument, a switched outlet or a robot.';
    else a = 'Not yet. No public driver was found, so the interface has to be reverse engineered.';
    add(b, el('div', 'q', 'Can an agent drive it?'), el('div', 'a', a));
    open = drv && (str(drv.kind) === 'open_source' || str(drv.kind) === 'community');
    if (drv) line(isPassive(it) ? 'Labware definition' : !can ? 'Software' : open ? 'Driver' : 'Maker interface', '', add(el('span'), link(drv.url, str(drv.name) || 'code'), ' ', ownTag(drv.url)));
    else line('Driver', 'none found');
    line('Interface', iface);
    if (it._rows.length && !isPassive(it)) line('Operations', can && noDrv ? 'The inventory lists ' + num(nCan) + ' of ' + num(it._rows.length) + ' as callable. The closer read could not confirm a public call.' :
      num(nCan) + ' of ' + num(it._rows.length) + ' can be called by an agent');
    if (d) {
      tier = str((d.twin || {}).tier);
      line('Twin, read closely', (sm === 'yes' ? 'It takes all of the driver\'s calls' : sm === 'partly' ? 'It takes part of the driver\'s calls' : sm === 'no' ? 'It does not take the driver\'s calls' :
        sm === 'unknown' ? 'A second reader could not confirm which of the driver\'s calls it takes' : 'No twin was found') + (TIER_WORDS[tier] && (sm === 'yes' || sm === 'partly') ? ', and it can ' + TIER_WORDS[tier] : '') + '.');
      if (ownOnly(it, 'backend')) add(b, el('p', 'grey', 'The 2 lines below come from the author\'s own public repository. They are not independent of this report.'));
      if ((d.fixed || []).length) add(b, el('p', 'grey', 'The first reader wrote the 2 lines below before a second reader\'s check changed ' + plural(d.fixed.length, 'value') + ' for this instrument. The changes are listed in the closer read.'));
      line('Today', d.today); line('First fix', d.first_fix);
    }
    add(b, el('div', 'q', 'Benchmark test'));
    ft = d && d.first_test;
    if (ft && str(ft.operation)) {
      add(b, el('p', null, str(ft.operation)));
      if (str(ft.call)) add(b, el('div', 'call', str(ft.call)));
      line('Pass when', ft.expect);
      /* a second reader's verdict on the test itself is shown with the test */
      ((d.verify || {}).other || []).forEach(function (c) {
        if (!/^first_test\b/.test(str(c.field))) return;
        if (str(c.verdict) === 'wrong' && str(c.correction)) line('Corrected', str(c.correction));
        else if (str(c.verdict) === 'unproven') line('Not confirmed', str(c.claim));
      });
      line('Status', 'Proposed. Not run in a twin or on hardware.');
    } else add(b, el('p', 'grey', isPassive(it) ? 'None: it has nothing to drive.' : isNoInterface(it) ? 'None: it has no computer interface.' : d ? 'The closer read proposed no test.' : can && tw ? 'Not written yet: this instrument has not been read closely.' : can ? 'Needs a twin first.' : 'Needs a driver first.'));
    if (d) add(b, gapEntry(d, { title: 'The closer read', panel: true }));
    return b;
  }
  function renderDetail(it) {
    var box = clear($('detail')), rows = it._rows, f = el('dl', 'facts'), lvls = el('dl', 'd-levels'), p = it.physical || {}, h, reg, pl, rlKeys = {}, rlList = [], unk = [], seen = {}, ul, idx;
    add(box, el('h3', 'd-name', str(it.model) || it._name));
    add(box, el('p', 'd-sub', tagText([str(it.manufacturer), str(it.device_type)])));
    fact(f, 'Maker', str(it.manufacturer));
    fact(f, 'Type', str(it.device_type));
    fact(f, 'Aisle', aisleNo(it.category) + ' ' + catName(it.category));
    fact(f, 'Outer size', sizeLine(it));
    if (p.weight_kg > 0) fact(f, 'Weight', num(p.weight_kg) + ' kg');
    fact(f, 'Model family', str(it.model_family));
    add(box, f);
    /* an entry whose own description says it is software: say so, it is still counted as 1 instrument */
    if (/^software\b/i.test(str(p.appearance))) add(box, el('p', 'grey swnote', 'This entry is software, not a device. It is counted as 1 of the ' + num(INST.length) + ' instruments; the drawing shows the hardware it runs on or drives.'));
    add(box, driveBlock(it));

    pl = doc.createDocumentFragment();
    add(pl, chip('plr', it.plr));
    reg = (it.plr_registry_ids || []).filter(Boolean);
    if (reg.length) add(pl, ' ', el('span', 'tag', 'registry: ' + reg.join(', ')));
    if (safeUrl(it.plr_pr)) add(pl, ' ', link(it.plr_pr, 'open pull request'));
    fact(lvls, 'PyLabRobot', pl);
    fact(lvls, 'Backend', chip('backend', it.backend));
    fact(lvls, 'Simulation', chip('twin', it.twin));
    h = doc.createDocumentFragment(); add(h, chip('hardware', it.hardware));
    if (it.hardware_failure && it.hardware !== 'documented_failure') add(h, chip('hardware', 'documented_failure'));
    fact(lvls, 'Hardware', h);
    fact(lvls, 'Sim against real', chip('s2r', it.s2r));
    add(box, lvls);
    if (rows.length > 1) {
      add(box, el('p', 'tag', 'Best level across its ' + rows.length + ' operations. Each operation is below.'));
      /* a short index: 1 line per operation, each jumps to its block */
      idx = el('ol', 'opindex');
      rows.forEach(function (r, i) {
        var b = el('button', null, str(r.operation) || 'all operations'); b.type = 'button';
        b.addEventListener('click', function () { showOp(r.id, true); });
        add(idx, add(el('li'), el('span', 'n', String(i + 1)), b));
      });
      add(box, idx);
    }

    h = el('h4', 'd-h'); add(h, el('span', null, rows.length === 1 ? '1 operation' : rows.length + ' operations'));
    add(box, h);
    if (!rows.length) add(box, el('p', 'grey', 'No operation rows for this instrument.'));
    rows.forEach(function (r, i) {
      var s = el('section', 'op'), four = el('dl', 'four'), h5 = el('h5');
      s.id = 'op-' + r.id;
      if (rows.length > 1) add(h5, el('span', 'opn', 'Operation ' + (i + 1) + ' of ' + rows.length));
      add(h5, str(r.operation) || 'all operations');
      add(four, el('dt', null, 'Agent can command'), lineCommand(r));
      add(four, el('dt', null, 'Runs in simulation'), lineSim(r));
      add(four, el('dt', null, 'Hardware test'), lineHardware(r));
      add(four, el('dt', null, 'Simulation against hardware'), lineCompare(r));
      add(box, add(s, h5, four, moreBlock(r)));
    });

    /* for an RL policy: 1 block when every operation says the same, else 1 per operation */
    rows.forEach(function (r) {
      var k = [str(r.rl.observe), str(r.rl.act), str(r.rl.score), str(r.rl.to_build)].join('|');
      if (k === '|||') return;
      if (rlKeys[k]) { rlKeys[k].ops.push(str(r.operation)); return; }
      rlKeys[k] = { rl: r.rl, ops: [str(r.operation)] }; rlList.push(rlKeys[k]);
    });
    add(box, el('h4', 'd-h', 'For an RL policy'));
    if (!rlList.length) add(box, el('p', 'grey', 'Nothing recorded.'));
    rlList.forEach(function (x) {
      var dl = el('dl', 'rl');
      if (rlList.length > 1) add(box, el('p', 'rl-op', x.ops.join('; ')));
      fact(dl, 'Observe', str(x.rl.observe) || 'not recorded');
      fact(dl, 'Act', str(x.rl.act) || 'not recorded');
      fact(dl, 'Score', str(x.rl.score) || 'not recorded');
      fact(dl, 'Missing', str(x.rl.to_build) || 'not recorded');
      add(box, dl);
    });

    rows.forEach(function (r) { (r.unknowns || []).forEach(function (u) { u = sentence(human(u).replace(/^[a-z]/, function (c) { return c.toUpperCase(); })); if (u && !seen[u]) { seen[u] = 1; unk.push(u); } }); });
    add(box, el('h4', 'd-h', 'Unknowns'));
    if (unk.length) { ul = el('ul', 'plainlist'); unk.forEach(function (u) { add(ul, add(el('li'), rich(u))); }); add(box, ul); }
    else add(box, el('p', 'grey', 'None recorded.'));

    add(box, el('p', 'd-foot', 'The 3D model is a drawing sized from the dimensions above. It is not a simulator. This entry was ' + (VERIFY[str(it.verified)] || VERIFY.not_checked) + '.'));
    h = el('p', 'd-back'); var a = el('a', null, 'Back to the table'); a.href = '#inventory'; add(h, a); add(box, h);

    $('peek-name').textContent = it._name;
    $('peek-sub').textContent = tagText([lv('backend', it.backend).word === 'none found' ? 'no backend found' : lv('backend', it.backend).word, str(it.device_type)]);
    $('panel-body').scrollTop = 0;
    panelMore();
  }
  /* bring 1 operation block to the top of the panel and mark it */
  function showOp(rowId, smooth) {
    var body = $('panel-body'), t = rowId ? doc.getElementById('op-' + rowId) : null, back = $('p-back'), y;
    Array.prototype.forEach.call($('detail').querySelectorAll('.op.target'), function (e) { e.classList.remove('target'); });
    if (!t) return;
    t.classList.add('target');
    y = t.getBoundingClientRect().top - body.getBoundingClientRect().top + body.scrollTop - (back.hidden ? 0 : back.offsetHeight) + 1;
    if (smooth && !RM && !Q.shot && body.scrollTo) body.scrollTo({ top: y, behavior: 'smooth' }); else body.scrollTop = y;
    panelMore();
  }
  /* a white fade at the bottom edge while the panel holds more below */
  function panelMore() {
    var body = $('panel-body');
    $('panel').classList.toggle('more', body.scrollTop + body.clientHeight < body.scrollHeight - 6);
  }

  function wirePanel() {
    var panel = $('panel'), peek = $('peek'), act = $('peek-act');
    function setOpen(on) {
      panel.classList.toggle('open', !!on);
      peek.setAttribute('aria-expanded', on ? 'true' : 'false');
      act.textContent = on ? 'Close' : 'Details';
      /* closed again while neither the hall nor the table is on screen: the sheet steps aside */
      if (!on && vis && !(vis.hall || vis.inventory)) panel.classList.add('away');
    }
    peek.addEventListener('click', function () { setOpen(!panel.classList.contains('open')); });
    doc.addEventListener('keydown', function (e) { if (e.key === 'Escape' && panel.classList.contains('open')) setOpen(false); });
    /* on a phone the sheet steps aside while neither the hall nor the table is on screen */
    if (W.IntersectionObserver) {
      var vis = {}, io = new W.IntersectionObserver(function (es) {
        es.forEach(function (e) { vis[e.target.id] = e.isIntersecting; });
        var on = vis.hall || vis.inventory;
        panel.classList.toggle('away', !on && !panel.classList.contains('open'));
      }, { threshold: 0 });
      io.observe($('hall')); io.observe($('inventory'));
    }
    $('panel-body').addEventListener('scroll', panelMore, { passive: true });
    $('panel-body').addEventListener('toggle', function () { W.setTimeout(panelMore, 0); }, true);
    W.addEventListener('resize', panelMore);
    listeners.select.push(function (it, o) {
      if (o.changed || !$('detail').firstChild) { renderDetail(it); showMini(it); }
      /* a table row opens its own operation, and the way back to the table stays in view */
      $('p-back').hidden = o.from !== 'table';
      if (o.row) showOp(o.row, !o.changed);
      else { showOp(null); if (!o.changed && o.from !== 'hall') $('panel-body').scrollTop = 0; }
      panelMore();
      if (isNarrow()) { if (o.open) setOpen(true); }
      else if ((o.from === 'table' || o.from === 'list') && !Q.shot) {
        $('hall').scrollIntoView({ behavior: RM ? 'auto' : 'smooth', block: 'start' });
      }
    });
    if (Q.shot) panel.style.transition = 'none';
    if (Q.sheet === 'open') setOpen(true);
  }

  /* a white fade on the right edge of a box that scrolls sideways, while more lies to the right */
  function fadeX(outer, scroller) {
    function upd() { outer.classList.toggle('more', scroller.scrollLeft + scroller.clientWidth < scroller.scrollWidth - 2); }
    scroller.addEventListener('scroll', upd, { passive: true });
    W.addEventListener('resize', upd);
    W.setTimeout(upd, 0);
    outer._upd = upd;
    return outer;
  }

  /* ------------------------------------------------------------------ the inventory table: 1 row per inventory row,
     drawn as a window of fixed-height rows over the filtered and sorted list */
  var TB = { view: [], sort: null, dir: 1, q: '', f: { cat: '', plr: '', backend: '', twin: '', hardware: '', s2r: '' }, rh: 62, first: -1, last: -1 };
  var COLS = [
    { k: 'inst', w: 196, label: 'Instrument', text: function (r) { return lower(str(r.model) + ' ' + str(r.manufacturer)); } },
    { k: 'cat', w: 124, label: 'Category', num: function (r) { var i = catIndex[r.category]; return i === undefined ? 999 : i; } },
    { k: 'op', w: 190, label: 'Operation', text: function (r) { return lower(r.operation); } },
    { k: 'plr', w: 124, label: 'PyLabRobot', level: 'plr', val: function (r) { return r.plr.status; } },
    { k: 'backend', w: 136, label: 'Backend', level: 'backend', val: function (r) { return r.backend.level; } },
    { k: 'twin', w: 158, label: 'Simulation', level: 'twin', val: function (r) { return r.twin.level; } },
    { k: 'hardware', w: 132, label: 'Hardware evidence', level: 'hardware', val: function (r) { return r.hardware.level; } },
    { k: 's2r', w: 92, label: 'Sim against real', level: 's2r', val: function (r) { return r._s2r; } },
    { k: 'rl', w: 188, label: 'Missing for RL', text: function (r) { return lower(r.rl.to_build); } }
  ];
  var COL = {};
  COLS.forEach(function (c) { COL[c.k] = c; });
  /* the columns as drawn. On a phone the instrument column stays in place while the rest scrolls sideways, the 5
     level chips come straight after it, the operation is also printed under the name, and the category is left
     to its filter. */
  var VIEWCOLS = COLS;
  function viewCols() {
    if (!isNarrow()) return COLS;
    return ['inst', 'plr', 'backend', 'twin', 'hardware', 's2r', 'op', 'rl'].map(function (k) { var c = Object.create(COL[k]); if (k === 'inst') c.w = 150; return c; });
  }
  function levelOf(c, r) { return str(c.val(r)) || 'none_found'; }

  function applyTable() {
    var q = lower(TB.q).split(/\s+/).filter(Boolean), f = TB.f, c = TB.sort ? COL[TB.sort] : null, dir = TB.dir, insts = {}, n = 0, cnt = $('tcount'), any;
    TB.view = ROWS.filter(function (r) {
      var i;
      if (f.cat && r.category !== f.cat) return false;
      if (f.plr && levelOf(COL.plr, r) !== f.plr) return false;
      if (f.backend && levelOf(COL.backend, r) !== f.backend) return false;
      if (f.twin && levelOf(COL.twin, r) !== f.twin) return false;
      if (f.hardware && levelOf(COL.hardware, r) !== f.hardware) return false;
      if (f.s2r && levelOf(COL.s2r, r) !== f.s2r) return false;
      for (i = 0; i < q.length; i++) if (r._search.indexOf(q[i]) < 0) return false;
      return true;
    });
    TB.view.sort(function (a, b) {
      var d = 0;
      if (c) {
        if (c.level) d = lv(c.level, levelOf(c, a)).rank - lv(c.level, levelOf(c, b)).rank;
        else if (c.num) d = c.num(a) - c.num(b);
        else d = cmp(c.text(a), c.text(b));
        d *= dir;
      }
      return d || a._key - b._key;
    });
    TB.view.forEach(function (r) { if (!insts[r.inst]) { insts[r.inst] = 1; n++; } });
    any = TB.q || f.cat || f.plr || f.backend || f.twin || f.hardware || f.s2r;
    cnt.textContent = (any ? 'Showing ' + num(TB.view.length) + ' of ' + plural(ROWS.length, 'row') : plural(ROWS.length, 'row')) + ', ' + plural(n, 'instrument');
    $('tclear').hidden = !any;
    Array.prototype.forEach.call($('inv-head').children, function (th) {
      var k = th.getAttribute('data-k');
      /* a level column sorts strongest first on the first click: that is a descending order, and is labelled so */
      th.setAttribute('aria-sort', TB.sort === k ? ((TB.dir > 0) !== !!COL[k].level ? 'ascending' : 'descending') : 'none');
    });
    TB.first = TB.last = -1;
    $('tablewrap').scrollTop = 0;
    drawRows();
  }

  function rowEl(r) {
    var tr = el('tr', 'r' + (r.inst === S.sel ? ' sel' : '') + (r.id === S.row ? ' cur' : '')), td, d, b, mk;
    function cell(cls) { td = el('td', cls); d = el('div'); add(tr, add(td, d)); return d; }
    VIEWCOLS.forEach(function (c) {
      if (c.k === 'inst') {
        d = cell('c-inst');
        b = el('button', 'rowbtn', str(r.model) || r._name); b.type = 'button'; b.title = r._name + '. ' + (str(r.operation) || 'all operations') + '. Show in the hall.';
        mk = el('span', 'mk2', str(r.manufacturer));
        if (r._own) { mk.title = "This row cites a repository of the author's own account."; add(mk, el('span', 'ownmk', " (author's repository cited)")); }
        add(d, b, mk, el('span', 'mk2 dt', str(r.device_type)), el('span', 'mk2 opx', str(r.operation) || 'all operations'));
        d.style.display = 'block';
      } else if (c.k === 'cat') add(cell(), catName(r.category));
      else if (c.k === 'op') { d = cell(); d.textContent = str(r.operation); d.title = str(r.operation); }
      else if (c.k === 'rl') { d = cell(); d.textContent = str(r.rl.to_build) || 'not recorded'; d.title = str(r.rl.to_build); }
      else add(cell('lv'), chip(c.level, levelOf(c, r)));
    });
    tr._row = r;
    return tr;
  }
  function drawRows(force) {
    var wrap = $('tablewrap'), body = $('inv-body'), n = TB.view.length, rh = TB.rh, head = 36, first, last, i, sp, tr, td, frag;
    if (!n) {
      clear(body); tr = el('tr', 'empty'); td = el('td', null, 'No row matches these filters.'); td.colSpan = VIEWCOLS.length; add(body, add(tr, td));
      TB.first = TB.last = -1; return;
    }
    first = Math.max(0, Math.floor((wrap.scrollTop - head) / rh) - 6);
    last = Math.min(n, Math.ceil((wrap.scrollTop + wrap.clientHeight) / rh) + 6);
    if (!force && first === TB.first && last === TB.last) return;
    TB.first = first; TB.last = last;
    frag = doc.createDocumentFragment();
    function spacer(h) { sp = el('tr', 'sp'); td = el('td'); td.colSpan = VIEWCOLS.length; td.style.height = h + 'px'; add(frag, add(sp, td)); }
    if (first > 0) spacer(first * rh);
    for (i = first; i < last; i++) add(frag, rowEl(TB.view[i]));
    if (last < n) spacer((n - last) * rh);
    clear(body); body.appendChild(frag);
  }

  function renderTable() {
    var head = clear($('inv-head')), filt = clear($('tfilters')), wrap = $('tablewrap'), body = $('inv-body'), q, lab, raf = 0, clearBtn, probe, total = 0;
    VIEWCOLS = viewCols();
    VIEWCOLS.forEach(function (c) { total += c.w; });
    $('inv').style.minWidth = total + 'px';
    VIEWCOLS.forEach(function (c) {
      var th = el('th', 'c-' + c.k), b = el('button'); b.type = 'button';
      th.style.width = c.w + 'px';
      th.setAttribute('scope', 'col'); th.setAttribute('data-k', c.k); th.setAttribute('aria-sort', 'none');
      add(b, c.label, el('span', 'ar'));
      b.addEventListener('click', function () {
        if (TB.sort === c.k) { if (TB.dir === 1) TB.dir = -1; else { TB.sort = null; TB.dir = 1; } }
        else { TB.sort = c.k; TB.dir = 1; }
        applyTable();
      });
      add(head, add(th, b));
    });
    lab = el('label', 'q'); add(lab, el('span', 'vh', 'Search the table'));
    q = el('input'); q.type = 'search'; q.id = 'tq'; q.placeholder = 'Search maker, model, operation'; q.autocomplete = 'off'; q.spellcheck = false;
    q.addEventListener('input', function () { TB.q = q.value; applyTable(); });
    add(filt, add(lab, q));
    function sel(key, label, options) {
      var l = el('label'), s = el('select'); s.id = 'tf-' + key;
      add(s, new Option('all', ''));
      options.forEach(function (o) { add(s, new Option(o[1], o[0])); });
      s.addEventListener('change', function () { TB.f[key] = s.value; applyTable(); });
      add(filt, add(l, label, s));
    }
    sel('cat', 'Category', CATS.map(function (c) { return [c, catName(c)]; }).filter(function (o) { return count(ROWS, function (r) { return r.category === o[0]; }) > 0; }));
    ['plr', 'backend', 'twin', 'hardware', 's2r'].forEach(function (k) {
      var c = COL[k], seen = {}, opts = [];
      MEASURE[k].levels.forEach(function (l) { seen[l[0]] = 1; opts.push([l[0], l[1]]); });
      ROWS.forEach(function (r) { var v = levelOf(c, r); if (!seen[v]) { seen[v] = 1; opts.push([v, lv(k, v).word]); } });
      sel(k, c.label, opts);
    });
    clearBtn = el('button', 'textbtn', 'Clear filters'); clearBtn.type = 'button'; clearBtn.id = 'tclear'; clearBtn.hidden = true;
    clearBtn.addEventListener('click', function () {
      TB.q = ''; q.value = '';
      Object.keys(TB.f).forEach(function (k) { TB.f[k] = ''; $('tf-' + k).value = ''; });
      applyTable();
    });
    add(filt, clearBtn, add(el('span', 'tcount'), ''));
    filt.lastChild.id = 'tcount'; filt.lastChild.setAttribute('aria-live', 'polite');

    wrap.addEventListener('scroll', function () {
      if (raf) return;
      raf = W.requestAnimationFrame(function () { raf = 0; drawRows(); });
    }, { passive: true });
    W.addEventListener('resize', function () { drawRows(true); });
    body.addEventListener('click', function (e) {
      var t = e.target;
      while (t && t !== body && !t._row) t = t.parentNode;
      if (t && t._row && t._row._inst) select(t._row.inst, { fly: true, from: 'table', open: true, row: t._row.id });
    });
    listeners.select.push(function () { drawRows(true); });
    fadeX($('tw-outer'), wrap);
    applyTable();
    /* measure the real row height once, in case the browser lays the row out taller than planned */
    probe = body.querySelector('tr.r');
    if (probe && probe.offsetHeight && Math.abs(probe.offsetHeight - TB.rh) > 0.5) { TB.rh = probe.offsetHeight; drawRows(true); }
  }

  /* ------------------------------------------------------------------ the lower sections */
  function instButton(it, text, rowId) {
    var b = el('button', 'instlink', text || it._name); b.type = 'button';
    b.addEventListener('click', function () { select(it.id, { fly: true, from: 'list', open: true, row: rowId || null }); });
    return b;
  }
  function smallTable(headers, rows, total) {
    var t = el('table', 'small'), thead = el('thead'), tb = el('tbody'), tr = el('tr'), w = el('div', 'scrollx'), narrow = isNarrow();
    /* a header may be [long words, short words]: the short ones are used on a phone */
    headers.forEach(function (h) {
      var th = el('th', null, Array.isArray(h) ? h[narrow ? 1 : 0] : h); th.setAttribute('scope', 'col');
      if (Array.isArray(h) && narrow) th.title = h[0];
      add(tr, th);
    });
    add(thead, tr);
    if (narrow && headers.some(function (h) { return Array.isArray(h); })) t.className += ' fit';
    rows.concat(total ? [total] : []).forEach(function (r, i) {
      var x = el('tr', total && i === rows.length ? 'total' : null);
      r.forEach(function (c) { add(x, add(el('td'), typeof c === 'number' ? num(c) : c)); });
      add(tb, x);
    });
    add(w, add(t, thead, tb));
    return fadeX(add(el('div', 'fadewrap' + (/\bfit\b/.test(t.className) ? ' fit' : '')), w), w);
  }




  var GLOSSARY = [
    ['backend', 'open_driver', 'Open-source code talks to the device.'],
    ['backend', 'vendor_sdk', 'A library or API from the maker to program against.'],
    ['backend', 'vendor_remote_api', 'A documented automation interface, such as SiLA, OPC UA, REST or COM.'],
    ['backend', 'vendor_software_only', 'Only through the maker\'s own software. An agent cannot command it directly.'],
    ['twin', 'same_commands', 'A simulator accepts the same driver calls the hardware backend accepts, with no instrument attached. It may be the maker\'s own.'],
    ['twin', 'separate_simulator', 'A simulator exists but takes other calls than the driver.'],
    ['twin', 'vendor_simulator', 'The simulation mode of the maker\'s software. It counts as running the same commands only when it takes the same driver calls with no instrument attached.'],
    ['twin', 'visual_model_only', 'A 3D or visual model with no behavior.'],
    ['hardware', 'outcome_measured', 'The physical result was checked by something independent: a balance, a dye plate, a camera, a standard or a second instrument.'],
    ['hardware', 'command_accepted', 'Someone reports that the driver ran on real hardware. The result was not checked independently.'],
    ['hardware', 'vendor_claim_only', 'The only evidence is the maker\'s specification, brochure or application note.'],
    ['hardware', 'documented_failure', 'A public report that the operation failed or misbehaved on hardware through this backend.'],
    ['s2r', 'yes', 'A public source compares what the simulator predicted with what the instrument did, on a row that has a hardware record.'],
    ['s2r', 'partial', 'A comparison exists for part of the operation, or without a measured gap.'],
    ['plr', 'source_only', 'Code is in the PyLabRobot repository but the device is not in its registry. Full, mostly, basic and wip are copied from the registry.']
  ];
  var SHARE_GLOSS = {
    vendor_sdk: 'A library or API from the maker to program against.',
    vendor_software_only: 'Only through the maker\'s own software. An agent cannot command it directly.',
    vendor_simulator: 'The simulation mode of the maker\'s software. It counts as running the same commands only when it takes the same driver calls with no instrument attached.',
    vendor_claim_only: 'The only evidence is the maker\'s specification, brochure or application note.'
  };
  function humanKey(k) { return str(k).replace(/_/g, ' ').replace(/^./, function (c) { return c.toUpperCase(); }); }
  function andList(parts) { return parts.length < 2 ? parts.join('') : parts.slice(0, -1).join(', ') + ' and ' + parts[parts.length - 1]; }
  function cap(t) { return t.replace(/^./, function (c) { return c.toUpperCase(); }); }
  function names(list, max) {
    var n = list.slice(0, max).map(function (it) { return it._name; }).join(', ');
    return n + (list.length > max ? ' and ' + num(list.length - max) + ' more' : '');
  }
  /* Gap to real: the prompt, the strict ladder and the reading passes (D.real, written when the data was assembled).
     Every number is computed here or at that step; nothing is typed in. */
  var REAL_STEP = ['mapped', 'with a backend an agent can command', 'and a twin that runs the same commands', 'and an outcome measured independently on hardware', 'and the twin compared against hardware', 'and the gap within tolerance'];
  var REAL_LEVEL = ['0', '1a', '1b', '2a', '2b', '2c'];
  var RUNS_AS = { open_code_local: 'open code', echo_only: 'echo only', needs_vendor_software: 'needs vendor software', needs_instrument: 'needs the instrument', not_public: 'not public', none_exists: 'none' };
  var REAL_RUN = { trace_and_outcome: 'trace and result', trace_only: 'trace only', outcome_only: 'result only', claim_only: 'claim only', none_found: 'none found' };
  var GAP_STATUS = { measured: 'measured in full', partly_measured: 'twin values set against real numbers for part of it', not_measured: 'not measured', no_twin: 'no twin to compare' };
  var POLICY = { calibration: 'calibration', parameter_tuning: 'parameter tuning', adaptive_control: 'adaptive control', scheduling_recovery: 'scheduling and recovery', decision: 'assay decisions', not_yet: 'nothing yet' };
  var POLICY_ORDER = ['calibration', 'parameter_tuning', 'adaptive_control', 'scheduling_recovery', 'decision', 'not_yet'];
  var LEARNED = { adaptive_control: 1, scheduling_recovery: 1, decision: 1 };
  var CHECKED = { confirmed: 'confirmed by a second reader', unproven: 'not confirmed by the second reader', wrong: 'corrected by the second reader', review: 'confirmed, then corrected' };
  var CHECK_ITEM = { connect_reconnect: 'Connects and reconnects', init_homing: 'Initializes and homes', documented_commands: 'Covers the documented commands', error_codes_read_back: 'Reads error codes back',
    recovery_without_power_cycle: 'Recovers without a power cycle', calibration_teaching: 'Handles calibration or teaching', labware_liquid_definitions: 'Has labware and liquid definitions',
    alongside_other_devices: 'Runs alongside other devices', test_run_exact_match: 'Has a test run on this exact model' };
  var CHECK_ORDER = ['connect_reconnect', 'init_homing', 'documented_commands', 'error_codes_read_back', 'recovery_without_power_cycle', 'calibration_teaching', 'labware_liquid_definitions', 'alongside_other_devices', 'test_run_exact_match'];
  var TIER_WORDS = { echo: 'log the call and return a fixed reply', state: 'track device state', physics: 'predict the measured outcome' };
  var V2_STEP = ['read in this pass', 'with the call in a driver at a pinned commit', 'and the same call runs with no instrument attached', 'and an independent measurement of the outcome on hardware', 'and the gap measured on held-out runs', 'and the gap within tolerance'];
  var YN = { yes: 'yes', no: 'no', unknown: 'unknown', partly: 'partly', none_exists: 'no twin', no_run: 'no run', not_applicable: 'not applicable' };
  var TARGETS = { yes: 'the code targets this model', sibling_only: 'the code targets a sibling model', family_generic: 'the code targets the model family without telling this model apart', unclear: 'unclear' };
  /* helpers shared by the Gap to real section and the instrument panel */
  function gName(it) { return lower(str(it.model)).indexOf(lower(str(it.manufacturer)) + ' ') === 0 ? str(it.model) : it._name; }
  function gSrc(url, text) { return str(url).indexOf('http') === 0 ? add(el('span'), ' ', link(url, text || 'source'), ' ', ownTag(url)) : null; }
  function gChk(x) { return x && CHECKED[str(x.check)] ? el('span', 'chk', CHECKED[str(x.check)]) : null; }
  function gDead(x) { return str(x.check) === 'wrong' || str(x.check) === 'review'; }
  function gBlockers(d) { return count(d.missing_to_real || [], function (x) { return x.severity === 'blocker' && !gDead(x); }); }
  function gSame(d) { return str((d.twin || {}).accepts_same_calls); }
  function gSameWord(d) { var k = gSame(d); return k === 'unknown' ? 'not confirmed' : (YN[k] || 'unknown'); }
  var TEST_WORDS = { backend_1a: '1a backend', twin_1b: '1b twin', outcome_2a: '2a outcome', gap_2b: '2b gap', within_2c: '2c in tolerance', tier: 'twin tier', call: 'call', operation: 'name' };
  var FIELD_WORDS = { 'twin.tier': 'Twin tier', 'twin.accepts_same_calls': 'Twin takes the same calls', 'twin.url': 'Twin link', 'twin.how_it_runs': 'How the twin runs', 'exact_model.firmware': 'Firmware',
    'exact_model.hardware_revision': 'Hardware revision', 'exact_model.code_targets_this_model': 'What the code targets', 'run_record.public_real_run': 'Public real run', 'run_record.independent_outcome': 'Independent outcome',
    'run_record.raw_files': 'Raw files', 'sim_to_real.status': 'Sim-to-real status', 'twin.entry_point': 'Twin entry point', 'twin.name': 'Twin name', 'first_test.call': 'Test call', 'first_test.expect': 'Test pass condition',
    'first_test.operation': 'Test operation' };
  function fieldWords(f) {
    var m = /^operations\[(\d+)\]\.(\w+)$/.exec(str(f));
    if (m) return 'Operation ' + (parseInt(m[1], 10) + 1) + ', ' + (TEST_WORDS[m[2]] || m[2].replace(/_/g, ' '));
    m = /^operations\[(\d+)\]$/.exec(str(f));
    if (m) return 'Operation ' + (parseInt(m[1], 10) + 1);
    return FIELD_WORDS[str(f)] || cap(str(f).replace(/[._]/g, ' '));
  }
  function valueWords(v) { v = str(v); return v === 'unknown' ? 'not confirmed' : v.indexOf('http') === 0 ? v : v.replace(/_/g, ' '); }
  /* 1 collapsible entry per instrument; a v2 dossier adds the operation by operation lines */
  function gapEntry(d, o) {
    var it = instById[str(d.inst)], det = el('details', 'cat gap'), s = el('summary'), built = false, nb = gBlockers(d), v2 = str(d.prompt_version) === 'v2', tw0 = d.twin || {}, okT, twTxt;
    o = o || {};
    if (v2) {
      okT = (d.operations || []).filter(function (q) { return str(q.twin_1b) === 'yes'; }).map(function (q) { return str(q.tier); });
      twTxt = okT.length ? (okT.indexOf('physics') >= 0 ? 'physics' : okT.indexOf('state') >= 0 ? 'state' : 'echo') + ' tier, same calls ' + gSameWord(d) :
        gSame(d) === 'unknown' || (d.operations || []).some(function (q) { return str(q.twin_1b) === 'unknown'; }) ? 'not confirmed for any operation' : 'takes none of the operations';
    } else twTxt = RUNS_AS[str(tw0.how_it_runs)] || 'unknown';
    add(s, el('span', 'nm', o.title || gName(it)), el('span', 'ct', (isPassive(it) ? 'passive, moved by its host\'s calls; ' : isPassiveCallable(it) ? 'passive, a place on the deck in the maker\'s API; ' : '') + 'twin: ' + twTxt +
      ', real run: ' + (REAL_RUN[str((d.run_record || {}).public_real_run)] || 'unknown') + ', ' + plural(nb, 'blocker')));
    add(det, s);
    det.addEventListener('toggle', function () {
      var b, ul, m, tw = d.twin || {}, be = d.backend || {}, sr = d.sim_to_real || {}, bp = d.bridge_policy || {}, rr = d.run_record || {}, ft = d.first_test || {}, em = d.exact_model || {}, v = d.verify;
      if (!det.open || built) return;
      built = true; b = el('div', 'gapbody');
      function h(t) { add(b, el('h4', null, t)); }
      function line(label, text, extra) { if (str(text)) add(b, add(el('p'), el('span', 'sev', label), str(text), extra || null)); }
      function fixed(li, q) { if (gDead(q) && str(q.correction)) add(li, el('div', 'chk', (str(q.check) === 'review' ? 'Review: ' : 'Second reader: ') + str(q.correction))); }
      add(b, add(el('p'), instButton(it, 'Show in the 3D hall')));
      line('Today', d.today); line('First fix', d.first_fix);
      if (v2 && (d.operations || []).length) {
        h('Operation by operation');
        ul = el('ul', 'plainlist');
        d.operations.forEach(function (o) {
          var li = el('li');
          add(li, str(o.operation), gSrc(o.evidence_url));
          if (str(o.call)) add(li, el('div', 'call', str(o.call)));
          add(li, el('div', 'lvline', '1a backend ' + (YN[str(o.backend_1a)] || 'unknown') + ', 1b twin ' + (YN[str(o.twin_1b)] || 'unknown') + (str(o.tier) && str(o.tier) !== 'none' ? ' (' + str(o.tier) + ')' : '') +
            ', 2a outcome ' + (YN[str(o.outcome_2a)] || 'unknown') + ', 2b gap ' + (YN[str(o.gap_2b)] || 'unknown') + ', 2c in tolerance ' + (YN[str(o.within_2c)] || 'unknown')));
          if (str(o.note)) add(li, el('div', 'chk', str(o.note)));
          (o.checks || []).forEach(function (c) {
            add(li, el('div', 'chk', 'Second reader' + (str(c.test) ? ' on ' + (TEST_WORDS[str(c.test)] || str(c.test).replace(/_/g, ' ')) : '') + ': ' + (({ confirmed: 'confirmed', wrong: 'corrected', unproven: 'not confirmed' })[str(c.verdict)] || str(c.verdict)) + (str(c.correction) ? '. ' + str(c.correction) : '')));
          });
          add(ul, li);
        });
        add(b, ul);
      }
      h('Missing between the code and a working instrument');
      ul = el('ul', 'plainlist');
      (d.missing_to_real || []).forEach(function (q) {
        var li = el('li');
        add(li, el('span', 'sev ' + (gDead(q) ? '' : str(q.severity)), str(q.severity)), str(q.item), gSrc(q.evidence_url), gChk(q));
        fixed(li, q); add(ul, li);
      });
      add(b, ul);
      h('Backend');
      line('Driver', be.driver, gSrc(be.url, 'code'));
      line('Exact model', (TARGETS[str(em.code_targets_this_model)] || 'unclear') + (str(em.note) ? '. ' + str(em.note) : ''));
      if (v2) { line('Hardware revision', em.hardware_revision); line('Firmware', em.firmware); line('Vendor software', em.vendor_software); line('Options', em.installed_options); }
      line('Covers', (be.commands_covered || []).slice(0, 15).join(', '));
      line('Not covered', (be.not_covered || []).join('; '));
      line('Errors', be.errors_handled); line('Setup', be.setup_needed);
      if (v2 && (be.checklist || []).length) {
        ul = el('ul', 'plainlist');
        be.checklist.forEach(function (c) { add(ul, add(el('li'), el('span', 'sev', YN[str(c.status)] || 'unknown'), (CHECK_ITEM[str(c.item)] || str(c.item).replace(/_/g, ' ')) + (str(c.note) ? '. ' + str(c.note) : ''), gSrc(c.url))); });
        add(b, add(el('p'), el('span', 'sev', 'Checklist')), ul);
      }
      h('Digital twin');
      line('Twin', tw.name, gSrc(tw.url, 'code'));
      if (v2) line('Tier', str(tw.tier) === 'none' ? 'none' : str(tw.tier) === 'unknown' ? 'not confirmed by the second reader' : str(tw.tier) + (TIER_WORDS[str(tw.tier)] ? ': it can ' + TIER_WORDS[str(tw.tier)] : ''));
      line('Runs as', (RUNS_AS[str(tw.how_it_runs)] || 'unknown') + '; same calls: ' + gSameWord(d) + (str(tw.entry_point) ? '; start: ' + str(tw.entry_point) : ''));
      m = tw.models || {};
      line('Models', ['command_logging', 'device_state', 'motion', 'timing', 'measurement_output', 'failure_behavior'].map(function (k) { return k.replace(/_/g, ' ') + ' ' + (str(m[k]) || 'unknown'); }).join(', '));
      line('Note', tw.note);
      h('What is run');
      line('Real run', (REAL_RUN[str(rr.public_real_run)] || 'unknown') + (str(rr.what) ? '. ' + str(rr.what) : ''), gSrc(rr.url));
      if (v2) { line('Independent outcome', (YN[str(rr.independent_outcome)] || 'unknown') + (str(rr.method) ? '. ' + str(rr.method) : '')); line('Raw files', YN[str(rr.raw_files)] || 'unknown'); }
      line('First test', ft.operation); line('Call', ft.call); line('Expect', ft.expect);
      if (v2 && (d.bench_failures || []).length) {
        h('Ways it fails at the bench');
        ul = el('ul', 'plainlist');
        d.bench_failures.forEach(function (q) { add(ul, add(el('li'), str(q.failure).replace(/[.\s]+$/, '') + '. Driver reports it: ' + (YN[str(q.driver_reports)] || 'unknown') + '. Twin reproduces it: ' + (YN[str(q.twin_reproduces)] || 'unknown') + '.', gSrc(q.url))); });
        add(b, ul);
      }
      h('Sim-to-real gap');
      line('Status', GAP_STATUS[str(sr.status)] || 'unknown');
      if ((sr.numbers || []).length) {
        ul = el('ul', 'plainlist');
        sr.numbers.forEach(function (q) {
          var li = el('li');
          add(li, el('span', 'sev', str(q.dimension)), str(q.what) + '. Twin, as read: ' + str(q.sim) + '. Instrument, as reported: ' + str(q.real), gSrc(q.url), gChk(q));
          fixed(li, q); add(ul, li);
        });
        add(b, ul);
      }
      if (v2 && str(sr.held_out) && str(sr.held_out) !== 'not_applicable') line('Held-out runs', YN[str(sr.held_out)] || 'unknown');
      line('Unmeasured', sr.biggest_unmeasured);
      if ((sr.next_real_runs || []).length) { ul = el('ul', 'plainlist'); sr.next_real_runs.forEach(function (q) { add(ul, el('li', null, str(q))); }); add(b, add(el('p'), el('span', 'sev', 'Real runs that would measure it'))); add(b, ul); }
      h('How to bridge it');
      line('Kind', POLICY[str(bp.type)] || 'unknown'); if (v2) line('Twin revision', bp.twin_revision);
      line('Observes', bp.observes); line(str(bp.type) === 'calibration' ? 'Chooses' : 'Controls', bp.controls); line('Reward', bp.reward);
      line('Real data', bp.real_data_needed); if (v2) line('Envelope', bp.envelope); line('First needs', bp.prerequisite); line('Why', bp.why);
      if (v) {
        h('Second reader');
        line('Verdict', (({ sound: 'sound', needs_fixes: 'needs fixes', unreliable: 'unreliable' })[str(v.overall)] || str(v.overall).replace(/_/g, ' ') || 'not stated') + (!SHARE && str(v.note) ? '. ' + str(v.note) : ''));
        if ((v.other || []).length) {
          ul = el('ul', 'plainlist');
          v.other.forEach(function (c) { add(ul, add(el('li'), el('span', 'sev', ({ confirmed: 'confirmed', wrong: 'corrected', unproven: 'not confirmed' })[str(c.verdict)] || str(c.verdict)), str(c.claim).replace(/[.\s]+$/, '') + (str(c.correction) ? '. ' + str(c.correction) : ''), gSrc(c.url))); });
          add(b, ul);
        }
        if ((d.fixed || []).length) {
          ul = el('ul', 'plainlist');
          d.fixed.forEach(function (f) { add(ul, el('li', null, fieldWords(f.field) + ': ' + valueWords(f.from) + ' changed to ' + valueWords(f.to) + '.')); });
          add(b, add(el('p'), el('span', 'sev', 'Changed after these checks')), ul);
        }
      } else if (v2) { h('Second reader'); line('Verdict', 'This entry was not checked by a second reader.'); }
      if ((d.unknowns || []).length) { h('Unknown'); ul = el('ul', 'plainlist'); d.unknowns.forEach(function (q) { add(ul, el('li', null, str(q))); }); add(b, ul); }
      add(det, b);
    });
    return det;
  }
  function renderReal() {
    var RB = D.real, box, ds, ds1, ds2, p, g, list, ck, tot, by = {}, live, tt, rs, cats, trCats, dsCats, nCal, nTune, nNot, nLearned, nYes, nPart, nEcho, nFull, nNo, nNoTwin, nUnk, V2, ops2, t, lvl = '';
    if (!RB || !$('real')) return;
    box = clear($('real-body')); $('real').hidden = false;
    ds = (RB.dossiers || []).filter(function (d) { return d && instById[str(d.inst)]; });
    ds1 = ds.filter(function (d) { return d.pass !== 2; }); ds2 = ds.filter(function (d) { return d.pass === 2; });
    rs = RB.inst_steps || []; V2 = RB.v2 || {};
    ops2 = []; ds2.forEach(function (d) { (d.operations || []).forEach(function (o) { ops2.push(o); }); });
    function para(t) { add(box, el('p', null, t)); }
    var nameOf = gName, src = gSrc, dead = gDead, blockers = gBlockers, same = gSame, entry = gapEntry;
    function buttons(to, its) { its.forEach(function (it, i) { if (i) add(to, i === its.length - 1 ? ' and ' : ', '); add(to, instButton(it, nameOf(it))); }); }
    function tallyOf(set, fn) { var o = {}; set.forEach(function (d) { var k = str(fn(d)); o[k] = (o[k] || 0) + 1; }); return o; }
    function spell(o, names, order) { var known = order.filter(function (k) { return o[k]; }), rest = 0; Object.keys(o).forEach(function (k) { if (order.indexOf(k) < 0) rest += o[k]; });
      return andList(known.map(function (k) { return num(o[k]) + ' ' + names[k]; }).concat(rest ? [num(rest) + ' not stated'] : [])); }
    function gapNums(d) { return count((d.sim_to_real || {}).numbers || [], function (x) { return !dead(x); }); }
    function kind(d) { return str((d.bridge_policy || {}).type); }
    function catsOf(its) { var o = {}; its.forEach(function (it) { if (it) o[str(it.category)] = 1; }); return Object.keys(o).length; }
    function named(v) { v = lower(v); return !!v && v.indexOf('unknown') !== 0 && v.indexOf('not stated') !== 0 && v.indexOf('none') !== 0 && v !== 'n/a'; }

    if (SHARE) para('The closer read asks the same 6 things of ' + plural(ds.length, 'instrument') + ': a backend, a digital twin, what is run, what is missing on a real bench, the sim-to-real gap and how to bridge it. ' +
      (ds2.length ? num(ds1.length) + ' were read with the first version of the prompt and ' + num(ds2.length) + ' with the second.' : 'All were read with the first version of the prompt.'));
    else para('The prompt asks the same 6 things of every instrument: a backend, a digital twin, what is run, what is missing on a real bench, the sim-to-real gap and how to bridge it. Below: the prompt, where the ' +
      num(INST.length) + ' mapped instruments stand by the inventory\'s own levels, and ' + (ds2.length ? '2 reading passes on ' + plural(ds.length, 'instrument') + ': ' + num(ds1.length) +
        ' with the first version of the prompt and ' + num(ds2.length) + ' with the second.' : 'a first reading pass on ' + plural(ds.length, 'instrument') + ', done with the first version of the prompt.'));

    nCal = count(ds, function (d) { return kind(d) === 'calibration'; }); nTune = count(ds, function (d) { return kind(d) === 'parameter_tuning'; });
    nNot = count(ds, function (d) { return kind(d) === 'not_yet'; }); nLearned = count(ds, function (d) { return LEARNED[kind(d)] === 1; });
    nYes = count(ds, function (d) { return same(d) === 'yes'; }); nPart = count(ds, function (d) { return same(d) === 'partly'; });
    nEcho = count(ds, function (d) { return (same(d) === 'yes' || same(d) === 'partly') && (str((d.twin || {}).how_it_runs) === 'echo_only' || str((d.twin || {}).tier) === 'echo'); });
    nNo = count(ds, function (d) { return same(d) === 'no'; }); nNoTwin = count(ds, function (d) { return same(d) === 'none_exists'; }); nUnk = count(ds, function (d) { return same(d) === 'unknown'; });
    nFull = count(ds, function (d) { return str((d.sim_to_real || {}).status) === 'measured'; });
    if (ds.length && rs.length >= 5) {
      add(box, el('h3', 'sub', 'What it shows so far'));
      g = el('ol', 'plainlist');
      /* the instruments read closely and the instruments at the same-commands step are different sets, even when the 2 counts are equal */
      var stepRead = count(ds, function (d) { var i = instById[str(d.inst)]; return i.twin === 'same_commands' && CAN_COMMAND[i.backend] === 1; });
      lvl = 'By the inventory\'s own levels, where each step also needs every earlier one: ' + num(rs[0]) + ' mapped. ' + num(rs[1]) + ' with a backend an agent can command. ' + num(rs[2]) +
        ' with a twin that runs the same commands' + (stepRead !== ds.length || stepRead !== rs[2] ? ', not the same set as the ' + num(ds.length) + ' read closely' : '') + '. ' + num(rs[3]) + ' with an outcome measured independently. ' + num(rs[4]) + ' with the twin compared against hardware. 0 with the gap within tolerance. ' +
        ((RB.row_full || []).length ? plural(RB.row_full.length, 'single operation holds', 'single operations hold') : 'No single operation holds') + ' all of these parts.';
      if (!SHARE) add(g, el('li', null, lvl));
      add(g, el('li', null, 'Across all ' + plural(ds.length, 'instrument') + ' read closely, not only those the inventory lists with a twin, the twin takes all of the driver\'s calls for ' + num(nYes) + ' and part of them for ' + num(nPart) +
        (nNo ? ', and none for ' + num(nNo) : '') + '.' +
        (SHARE && nPart === closerTally().yes && rs.length >= 3 ? ' This ' + num(nPart) + ' is not the ' + num(nPart) + ' at the top of the page: those are the instruments of the inventory\'s ' + num(rs[2]) + ' where the closer read agrees.' : '') +
        (nNoTwin ? ' ' + plural(nNoTwin, 'has', 'have') + ' no twin.' : '') + (nUnk ? ' For ' + num(nUnk) + ', a second reader could not confirm the answer.' : '') +
        ' ' + num(nEcho) + ' of the ' + num(nYes + nPart) + ' twins that take calls only echo them: they log the call and return a canned reply, with little or no device state behind it. ' + (nFull ? plural(nFull, 'sim-to-real gap was', 'sim-to-real gaps were') : 'No sim-to-real gap was') +
        ' measured in full. Nothing was run: these are readings of code and documents.'));
      if (ds2.length && (V2.row_steps || []).length >= 4) {
        add(g, el('li', null, 'By the pass tests of the prompt, operation by operation, on the ' + num(ds2.length) + ' instruments of the second pass: ' + plural(V2.row_steps[0], 'operation') + '. ' +
          num(V2.row_steps[1]) + ' have the call in a public driver. ' + num(V2.row_steps[2]) + ' of those ' + num(V2.row_steps[1]) + ' operations also have a twin that takes that call with no instrument attached. ' +
          (V2.row_steps[3] ? num(V2.row_steps[3]) : 'None') + ' also ' + (V2.row_steps[3] === 1 ? 'has' : 'have') + ' an outcome measured independently on hardware.'));
      }
      add(g, el('li', null, 'For ' + num(nCal) + ' of ' + num(ds.length) + ', the way to bridge the gap is calibration, which fits the twin to real runs. ' +
        (nLearned ? 'For ' + num(nLearned) + ' it is a learned control policy.' : 'No reader named a learned control policy as the first method.')));
      add(box, g);
    }

    g = el('div', 'promptbox');
    (((RB.prompt || {}).paragraphs) || []).forEach(function (t) { str(t).split('\n').forEach(function (line) { if (str(line)) add(g, el('p', null, str(line))); }); });
    if (SHARE) { p = el('details', 'fold'); add(p, el('summary', null, 'The prompt the readers followed, with its levels and pass tests'), g); add(box, p); }
    else { add(box, el('h3', 'sub', 'The prompt')); add(box, g); }

    var realRoot = box, stack;
    if (SHARE) { box = foldInto(realRoot, 'Where the instruments stand, step by step'); if (lvl) para(lvl); }
    else add(box, el('h3', 'sub', 'Where the instruments stand'));
    para('Each step keeps only the instruments that also passed every step before it. At instrument level each step may pass on a different operation. The grey line counts single operations, where every step must pass on the same one.');
    para('The counts use the levels the inventory recorded, set against the level names of the prompt. A comparison counts there even when it covers part of an operation or gives no number, and nothing asked for held-out runs or a tolerance. Against the pass tests in the prompt they are upper bounds.');
    g = el('div', 'steps');
    rs.concat([0]).slice(0, 6).forEach(function (v, i) {
      var rw = RB.row_steps || [];
      add(g, add(el('div'), el('div', 'lv', ['mapped', 'backend', 'twin', 'outcome', 'compared, any form', 'in tolerance'][i]), el('div', 'n', num(v)), el('div', 't', REAL_STEP[i]), el('div', 'o', plural(i < rw.length ? rw[i] : 0, 'operation'))));
    });
    add(box, g);
    list = (RB.inst_full || []).map(function (id) { return instById[str(id)]; }).filter(Boolean);
    p = el('p');
    if (list.length) {
      add(p, 'By the inventory\'s levels, ' + plural(list.length, 'instrument reaches', 'instruments reach') + ' the comparison step: '); buttons(p, list); add(p, '. ');
      list.forEach(function (it) {
        var out, cmp, d;
        if ((RB.row_full || []).some(function (id) { return rowById[id] && rowById[id].inst === it.id; })) return;
        out = it._rows.filter(function (r) { return str(r.hardware.level) === 'outcome_measured'; })[0];
        cmp = it._rows.filter(function (r) { var s = str((r.sim_to_real || {}).compared); return s === 'partial' || s === 'yes'; })[0];
        if (out && cmp) add(p, (list.length === 1 ? 'It' : nameOf(it)) + ' gets there only across different operations: the measured outcome is on "' + str(out.operation) + '" and the comparison on "' + str(cmp.operation) + '". ');
        d = ds.filter(function (x) { return str(x.inst) === it.id; })[0];
        if (d && !gapNums(d)) add(p, 'The closer read below found no gap numbers for it. ');
      });
    } else add(p, 'No instrument reaches the comparison step. ');
    add(p, 'The inventory records no tolerance for any instrument, so the last step is 0. The RL environment and the policy, levels 3 and 4, start from there.');
    add(box, p);
    p = el('p');
    add(p, (SHARE ? 'Counted part by part instead, each on its own: ' : 'The funnel at the top of the page counts each part on its own: ') + num(count(INST, function (it) { return it.twin === 'same_commands'; })) + ' with a same-commands twin, ' +
      num(count(INST, function (it) { return it.hardware === 'outcome_measured'; })) + ' with an outcome measured and ' + num(count(INST, function (it) { return it.s2r === 'yes' || it.s2r === 'partial'; })) +
      ' with any published comparison with hardware.' + (SHARE ? ' In the chain above, each step also needs every earlier one.' : ' Here each step also needs every earlier one.'));
    list = INST.filter(function (it) { return it.twin === 'same_commands' && !CAN_COMMAND[it.backend]; });
    if (list.length) { add(p, ' ' + plural(list.length, 'instrument with a twin has', 'instruments with a twin have') + ' no backend of ' + (list.length === 1 ? 'its' : 'their') + ' own: '); buttons(p, list); add(p, '.'); }
    add(box, p);
    tt = RB.twin_tiers;
    if (tt && tt.n) {
      para('What those twins model, by the inventory\'s own fields, over the ' + plural(tt.n, 'operation') + ' with a same-commands twin: ' + num((tt.tiers || {}).echo || 0) + ' track no state and model no physics. ' +
        num((tt.tiers || {}).state || 0) + ' track device state only. ' + num((tt.tiers || {}).physics || 0) + ' are marked partial or full for motion, timing or measurement. In full: ' +
        num((tt.full || {}).motion || 0) + ' for motion, ' + num((tt.full || {}).timing || 0) + ' for timing and ' + num((tt.full || {}).measurement_output || 0) + ' for measurement.');
    }
    (function () {
      /* the closer read, both passes together, against the inventory's own count of same-commands twins */
      var all = INST.filter(function (it) { return it.twin === 'same_commands'; }), sc = ds.filter(function (d) { var i = instById[str(d.inst)]; return i.twin === 'same_commands' && CAN_COMMAND[i.backend] === 1; }),
        cmp = ds.filter(function (d) { var s = instById[str(d.inst)].s2r; return s === 'partial' || s === 'yes'; }), o = tallyOf(sc, same), rest,
        step = all.filter(function (it) { return CAN_COMMAND[it.backend] === 1; }), un = step.filter(function (it) { return !DOSS[it.id]; });
      if (!sc.length) return;
      rest = sc.length - (o.yes || 0) - (o.partly || 0) - (o.no || 0) - (o.unknown || 0);
      para('The closer read is stricter than the inventory. The inventory counts ' + plural(all.length, 'instrument') + ' with a same-commands twin, as soon as 1 operation passes, and ' + num(step.length) +
        ' of them also have a backend an agent can command. The reading ' + (ds2.length ? 'passes have' : 'pass has') + ' covered ' + num(sc.length) + ' of those ' + num(step.length) + '.' +
        (un.length ? ' The other ' + num(un.length) + (un.length === 1 ? ' was' : ' were') + ' not read closely' + addedWhy(un.length, count(un, isAdded)) + '.' : '') + ' Read against the driver\'s whole call list, the twin takes all of the calls for ' + num(o.yes || 0) + ', part of them for ' + num(o.partly || 0) +
        (o.no ? ' and none of them for ' + num(o.no) : '') + (rest ? ' (' + num(rest) + ' other)' : '') + '.' + (o.unknown ? ' For the other ' + num(o.unknown) + ', the second reader could not confirm the answer.' : '') +
        (cmp.length ? ' Of the ' + num(cmp.length) + ' read instruments the inventory marks as compared with hardware, the closer read found numbers to set against each other for ' + num(count(cmp, function (d) { return gapNums(d) > 0; })) + '.' : ''));
    }());

    if (!ds.length) return;

    box = realRoot;
    if (ds1.length) {
      add(box, el('h3', 'sub', 'First reading pass, with v1 of the prompt'));
      if (SHARE) box = foldInto(realRoot, 'How this pass was read, and its counts');
      para('This pass used the first version of the prompt. It read each instrument as a whole. It did not ask for a twin tier, and it did not grade whether a result was measured independently.');
      cats = catsOf(INST); list = (RB.tranche || []).map(function (id) { return instById[str(id)]; }).filter(Boolean); trCats = catsOf(list);
      dsCats = catsOf(ds1.map(function (d) { return instById[str(d.inst)]; }));
      p = el('p');
      add(p, plural(list.length, 'instrument was', 'instruments were') + ' picked' + (trCats === cats ? ', at least 1 from each of the ' + num(cats) + ' categories' : ', from ' + num(trCats) + ' of the ' + num(cats) + ' categories') +
        ', and ' + num(ds1.length) + (ds1.length === 1 ? ' was' : ' were') + ' read. ');
      (RB.skipped || []).forEach(function (sk) { var it = instById[str(sk.id)]; if (it && (RB.tranche || []).indexOf(sk.id) >= 0) add(p, 'The ' + nameOf(it) + ' was not read: ' + str(sk.why) + '. '); });
      if (dsCats < trCats) add(p, 'So ' + plural(dsCats, 'category is', 'categories are') + ' covered.');
      add(box, p);
      ck = RB.checks || {}; tot = (ck.confirmed || 0) + (ck.wrong || 0) + (ck.unproven || 0);
      para('Each was read from its public code and documents by 1 reader. A second reader then re-opened the sources for the claims that matter most' +
        (tot ? ': ' + num(tot) + ' checked, ' + num(ck.confirmed || 0) + ' confirmed, ' + num(ck.wrong || 0) + ' corrected and ' + num(ck.unproven || 0) + ' not confirmed' : '') + '.' +
        (RB.overrides ? ' ' + num(RB.overrides) + ' of the confirmed items ' + (RB.overrides === 1 ? 'was' : 'were') + ' corrected afterwards, when the report was compiled.' : '') + ' Nobody ran any code, twin or instrument, so every line below is a reading.');
      by = tallyOf(ds1, function (d) { return (d.twin || {}).how_it_runs; });
      para('Twin, as its reader classed it: ' + spell(by, { open_code_local: 'open code that does more than echo the call', echo_only: 'echo only', needs_vendor_software: 'inside vendor software', needs_instrument: 'only with the instrument', not_public: 'not public', none_exists: 'none' },
        ['open_code_local', 'echo_only', 'needs_vendor_software', 'needs_instrument', 'not_public', 'none_exists']) + '.');
      by = tallyOf(ds1, same);
      para('The twin takes the same calls as the driver: ' + spell(by, { yes: 'yes', partly: 'partly', no: 'no', none_exists: 'no twin', unknown: 'not confirmed' }, ['yes', 'partly', 'no', 'none_exists', 'unknown']) + '.');
      by = tallyOf(ds1, function (d) { return (d.exact_model || {}).code_targets_this_model; });
      para('The code targets: ' + spell(by, { yes: 'this exact model', family_generic: 'the model family without telling this model apart', sibling_only: 'a sibling model', unclear: 'unclear' }, ['yes', 'family_generic', 'sibling_only', 'unclear']) + '.');
      by = tallyOf(ds1, function (d) { return (d.run_record || {}).public_real_run; });
      para('Public record of a real run on this model, as far as the source says: ' + spell(by, { trace_and_outcome: 'with a command trace and a reported result', trace_only: 'with the trace only', outcome_only: 'with a reported result only', claim_only: 'with a claim only', none_found: 'with none found' },
        ['trace_and_outcome', 'trace_only', 'outcome_only', 'claim_only', 'none_found']) + '. A reported result is what the source says happened. This pass did not grade whether it was measured independently.');
      by = tallyOf(ds1, function (d) { return (d.sim_to_real || {}).status; });
      para('Sim-to-real gap: ' + spell(by, { measured: 'measured in full', partly_measured: 'where the reader could set twin values against real numbers', not_measured: 'with nothing to compare', no_twin: 'with no twin' },
        ['measured', 'partly_measured', 'not_measured', 'no_twin']) + '. Nobody ran a twin in this pass: a twin value is read from its code or taken from its author\'s own run.');
      para(num(count(ds1, function (d) { return blockers(d) > 0; })) + ' of ' + num(ds1.length) + ' have at least 1 blocker between the public code and a working instrument. A blocker is the reader\'s judgment that the code as it stands cannot reach a working instrument without that item. Severity was not made uniform across readers.');
      box = realRoot;
      g = el('div'); ds1.forEach(function (d) { add(g, entry(d)); }); add(SHARE ? foldInto(box, 'The ' + plural(ds1.length, 'instrument') + ' of this pass') : box, g);
    }

    if (ds2.length) {
      add(box, el('h3', 'sub', 'Second reading pass, with v2 of the prompt'));
      if (SHARE) box = foldInto(realRoot, 'How this pass was read, and its counts');
      list = (RB.tranche2 || []).map(function (id) { return instById[str(id)]; }).filter(Boolean);
      p = el('p');
      add(p, 'This pass took every instrument the inventory counted with a same-commands twin on 8 Dec 2026 that the first pass had not read: ' + num(list.length) + ' instruments in ' + plural(catsOf(list), 'category', 'categories') + (ds2.length === list.length ? '. ' : ', of which ' + num(ds2.length) + (ds2.length === 1 ? ' was' : ' were') + ' read. ') +
        'It used the second version of the prompt, which asks operation by operation and adds the twin tier, the exact match, an independent measurement and the ways a run fails at the bench. ');
      (RB.skipped || []).forEach(function (sk) { var it = instById[str(sk.id)]; if (it && (RB.tranche2 || []).indexOf(sk.id) >= 0) add(p, 'The ' + nameOf(it) + ' was not read: ' + str(sk.why) + '. '); });
      add(box, p);
      ck = RB.checks2 || {}; tot = (ck.confirmed || 0) + (ck.wrong || 0) + (ck.unproven || 0);
      t = count(ds2, function (d) { return !!d.verify; });
      para('1 reader, an AI agent, read each instrument from its public code and documents. A second reader, a separate agent, then re-opened the sources for up to 7 claims on ' + (t === ds2.length ? 'each' : num(t) + ' of them') +
        (tot ? ': ' + num(tot) + ' checked, ' + num(ck.confirmed || 0) + ' confirmed, ' + num(ck.wrong || 0) + ' corrected and ' + num(ck.unproven || 0) + ' not confirmed' : '') + '. Where a correction split 1 operation into 2 rows, both rows show the check.' +
        (V2.fixed ? ' ' + plural(V2.fixed, 'value was', 'values were') + ' changed after those verdicts: to the corrected value where the second reader showed one, and to unknown where a yes could not be confirmed.' : '') +
        ' Nobody ran any code, twin or instrument, so every line below is a reading.');
      if ((V2.inst_steps || []).length >= 6) {
        g = el('div', 'steps');
        V2.inst_steps.slice(0, 6).forEach(function (v, i) {
          add(g, add(el('div'), el('div', 'lv', i ? 'level ' + REAL_LEVEL[i] : 'second pass'), el('div', 'n', num(v)), el('div', 't', V2_STEP[i]), el('div', 'o', plural((V2.row_steps || [])[i] || 0, 'operation'))));
        });
        add(box, g);
        para('These counts use the pass tests of the prompt. Every step must pass on the same operation, and an instrument counts at a step when 1 of its operations does. A yes is a reading of the code: nobody started a twin.' +
          (V2.unknown_1b ? ' For ' + plural(V2.unknown_1b, 'more operation', 'more operations') + ' with a backend, it is not confirmed that the twin takes the call: the first reader could not tell without running it, or a second reader could not confirm it.' : ''));
        t = V2.tiers || {};
        para('Of the ' + plural((V2.row_steps || [])[2] || 0, 'operation') + ' whose twin takes the call: ' + num(t.echo || 0) + ' only ' + TIER_WORDS.echo + ', ' + num(t.state || 0) + ' ' + TIER_WORDS.state + ', and ' +
          num(t.physics || 0) + ' ' + TIER_WORDS.physics + '.' + (t.unknown ? ' For ' + num(t.unknown) + ' more, a second reader could not confirm the tier.' : '') +
          ' By the prompt an echo stops at level 1b: running a sequence in it checks nothing.');
      }
      by = tallyOf(ds2, function (d) { var h = str((d.twin || {}).how_it_runs); return h === 'echo_only' ? 'open_code_local' : h; });
      para('How the twin runs: ' + spell(by, { open_code_local: 'as open code on a laptop', needs_vendor_software: 'inside vendor software', needs_instrument: 'only with the instrument', not_public: 'not public', none_exists: 'none' },
        ['open_code_local', 'needs_vendor_software', 'needs_instrument', 'not_public', 'none_exists']) + '. By the tier its reader gave the twin as a whole, ' +
        num(count(ds2, function (d) { return str((d.twin || {}).tier) === 'echo'; })) + ' of the ' + num(ds2.length) + ' only echo the call' +
        (count(ds2, function (d) { return str((d.twin || {}).tier) === 'unknown'; }) ? ', and for ' + num(count(ds2, function (d) { return str((d.twin || {}).tier) === 'unknown'; })) + ' a second reader could not confirm the tier' : '') + '.');
      by = tallyOf(ds2, function (d) { return (d.exact_model || {}).code_targets_this_model; });
      para('Exact match. The code targets: ' + spell(by, { yes: 'this exact model', family_generic: 'the model family without telling this model apart', sibling_only: 'a sibling model', unclear: 'unclear' }, ['yes', 'family_generic', 'sibling_only', 'unclear']) +
        '. A firmware version is named for ' + num(count(ds2, function (d) { return named((d.exact_model || {}).firmware); })) + ' of ' + num(ds2.length) + ' and a hardware revision for ' +
        num(count(ds2, function (d) { return named((d.exact_model || {}).hardware_revision); })) + '.');
      by = tallyOf(ds2, function (d) { return (d.run_record || {}).public_real_run; });
      t = tallyOf(ds2, function (d) { return (d.run_record || {}).independent_outcome; });
      para('Public record of a real run: ' + spell(by, { trace_and_outcome: 'with a command trace and a reported result', trace_only: 'with the trace only', outcome_only: 'with a reported result only', claim_only: 'with a claim only', none_found: 'with none found' },
        ['trace_and_outcome', 'trace_only', 'outcome_only', 'claim_only', 'none_found']) + '. The result was measured by something other than the instrument itself for ' + num(t.yes || 0) + ' of ' + num(ds2.length) +
        ', and raw files are public for ' + num(count(ds2, function (d) { return str((d.run_record || {}).raw_files) === 'yes'; })) + '.');
      (function () {
        var rows = [], fails = [], rep = 0, twn = 0;
        CHECK_ORDER.forEach(function (k) {
          var y = 0, n = 0, u = 0;
          ds2.forEach(function (d) { (((d.backend || {}).checklist) || []).forEach(function (c) { if (str(c.item) !== k) return; if (str(c.status) === 'yes') y++; else if (str(c.status) === 'no') n++; else u++; }); });
          rows.push([CHECK_ITEM[k], y, n, u]);
        });
        add(box, el('p', null, 'The backend checklist of the prompt, 1 line per item, counted over the ' + num(ds2.length) + ' drivers:'));
        add(box, smallTable(['The driver', 'Yes', 'No', 'Unknown'], rows));
        ds2.forEach(function (d) { (d.bench_failures || []).forEach(function (q) { fails.push(q); if (str(q.driver_reports) === 'yes') rep++; if (str(q.twin_reproduces) === 'yes') twn++; }); });
        if (fails.length) para('Readers listed ' + plural(fails.length, 'way', 'ways') + ' a run fails at the bench. The driver reports ' + num(rep) + ' of them, and the twin reproduces ' + num(twn) + '.');
      }());
      by = tallyOf(ds2, function (d) { return (d.sim_to_real || {}).status; });
      para('Sim-to-real gap: ' + spell(by, { measured: 'measured in full', partly_measured: 'where the reader could set twin values against real numbers', not_measured: 'with nothing to compare', no_twin: 'with no twin' },
        ['measured', 'partly_measured', 'not_measured', 'no_twin']) + '. ' + num(count(ds2, function (d) { return blockers(d) > 0; })) + ' of ' + num(ds2.length) + ' have at least 1 blocker between the public code and a working instrument.');
      box = realRoot;
      if (SHARE) { add(box, el('p', 'secnote', 'The ' + plural(ds2.length, 'instrument') + ' of this pass, by category. Open a category, then an instrument.')); stack = el('div', 'foldrows'); add(box, stack); }
      CATS.forEach(function (c) {
        var set = ds2.filter(function (d) { return instById[str(d.inst)].category === c; });
        if (!set.length) return;
        if (SHARE) { g = el('div'); set.forEach(function (d) { add(g, entry(d)); }); add(foldInto(stack, catName(c) + ' (' + num(set.length) + ')', 'row'), g); return; }
        add(box, el('h4', 'catline', catName(c) + ' (' + num(set.length) + ')'));
        g = el('div'); set.forEach(function (d) { add(g, entry(d)); }); add(box, g);
      });
    }

    add(box, el('h3', 'sub', 'How the sim-to-real gap would be bridged'));
    para('Each reader named the kind of method that would close the sim-to-real gap once the driver and the twin work. For ' + num(nCal) + ' of ' + num(ds.length) +
      ' it is calibration: fitting the twin to real runs, where the only choice is which real run to do next.' +
      (nTune ? ' For ' + num(nTune) + ' it is tuning the instrument\'s settings against a measured outcome.' : '') + (nNot ? ' ' + plural(nNot, 'has', 'have') + ' nothing yet.' : '') +
      (nLearned ? ' For ' + num(nLearned) + ' it is a learned control policy, the kind that acts step by step.' : ' No reader named a learned control policy, the kind that acts step by step, as the first method.'));
    g = el('ul', 'plainlist');
    POLICY_ORDER.forEach(function (k) {
      var its = ds.filter(function (d) { return kind(d) === k; }).map(function (d) { return instById[str(d.inst)]; }), li;
      if (!its.length) return;
      li = el('li'); add(li, POLICY[k].charAt(0).toUpperCase() + POLICY[k].slice(1) + ' (' + num(its.length) + ')');
      if (its.length <= 12) { add(li, ': '); buttons(li, its); add(li, '.'); }
      else {
        var per = CATS.map(function (c) { return [c, count(its, function (it) { return it.category === c; })]; }).filter(function (x) { return x[1] > 0; }).sort(function (x, y) { return y[1] - x[1]; });
        add(li, ', in ' + plural(per.length, 'category', 'categories') + '. Most are in ' + andList(per.slice(0, 3).map(function (x) { return lowerFirst(catName(x[0])) + ' (' + num(x[1]) + ')'; })) + '.');
      }
      add(g, li);
    });
    add(box, g);

  }
  /* what an agent can drive today: the answer in 1 paragraph and 1 table by category, all computed from the inventory */
  /* a passive item has nothing to drive: no electronics and no interface of its own */
  function isPassive(it) { return it.backend === 'none_found' && it._rows.some(function (r) { return /^none \((passive|unpowered|no electronics)/i.test(str(r.backend.interface)); }); }
  /* a device with no data port at all: there is no interface to work out, and an agent reaches it only through another instrument, a switched outlet or a robot */
  function isNoInterface(it) {
    return it.backend === 'none_found' && !isPassive(it) && it._rows.some(function (r) { return str(r.backend.level) === 'none_found' && str(r.backend.interface).indexOf('none (no computer interface: ') === 0; });
  }
  /* a shared copy keeps long text 1 tap away: a folded block that takes the content added to it */
  function foldInto(box, title, cls) { var d = el('details', 'fold' + (cls ? ' ' + cls : '')), b = el('div', 'foldbody'); add(d, el('summary', null, title), b); add(box, d); return b; }
  function isPassiveCallable(it) { return CAN_COMMAND[it.backend] === 1 && /^passive\b/i.test(str(it.device_type)); }
  function renderAnswer() {
    var sec = $('answer'), box, rows = [], tot = [0, 0, 0, 0, 0], nCan, nTw, nSoft, nNone, own, sc, o, rs, RB = D.real || {}, ds = Object.keys(DOSS).map(function (k) { return DOSS[k]; }), pas, full, it, d, split, nums, t, sa, ct = closerTally(), pasCall, into, s5, noIf, nOff, nIn;
    function can(x) { return CAN_COMMAND[x.backend] === 1; }
    function lv(k) { return count(INST, function (x) { return x.backend === k; }); }
    if (!sec || !$('answer-body')) return;
    box = clear($('answer-body')); sec.hidden = false;
    nCan = count(INST, can); nTw = count(INST, function (x) { return can(x) && x.twin === 'same_commands'; });
    nSoft = lv('vendor_software_only'); pas = INST.filter(isPassive); noIf = INST.filter(isNoInterface); nNone = INST.length - nCan - nSoft - pas.length - noIf.length;
    into = box;
    if (SHARE) {
      t = el('ul', 'plainlist wide');
      add(t, el('li', null, 'An agent can call ' + num(nCan) + ' of the ' + num(INST.length) + ' instruments: ' + num(lv('open_driver')) + ' through an open driver, ' + num(lv('vendor_sdk')) + ' through the maker\'s SDK and ' +
        num(lv('vendor_remote_api')) + ' through the maker\'s remote API.'));
      add(t, el('li', null, num(nTw) + ' of those are listed with a software twin that takes the same calls for at least 1 operation. A stricter read of ' + plural(ds.length, 'instrument') + ', the closer read, agrees for ' + num(ct.yes) + ' of the ' + num(nTw - ct.unread) +
        (ct.unread ? ' it read' : '') + (ct.echo ? ', and ' + num(ct.echo) + ' of those ' + num(ct.yes) + ' twins only echo the call: they log it and return a canned reply' : '') + '.' +
        (ct.unread ? ' ' + unreadLine(ct, nTw) : '') + (ct.noDrv ? ' Among the instruments it read, it could not confirm a public driver call for ' + num(ct.noDrv) + '.' : '')));
      add(t, el('li', null, 'The other ' + num(INST.length - nCan) + ' have no driver an agent can call: ' + num(nSoft) + ' run only through their maker\'s software, for ' + num(nNone) + ' nothing public was found' +
        (noIf.length ? (pas.length ? ', ' : ' and ') + num(noIf.length) + (noIf.length === 1 ? ' has' : ' have') + ' no computer interface' : '') +
        (pas.length ? ' and ' + num(pas.length) + (pas.length === 1 ? ' is' : ' are') + ' passive, with nothing to drive' : '') + '.'));
      s5 = RB.inst_steps || [];
      if (s5.length >= 5) add(t, el('li', null, 'On hardware, ' + num(s5[3]) + ' of the ' + num(s5[2]) + ' are listed with an outcome measured independently' +
        (ct.hwGraded ? ', and the closer read confirmed ' + (ct.hwYes ? num(ct.hwYes) : 'none') + ' of the ' + num(ct.hwGraded) + ' it graded' : '') + '. None has a sim-to-real gap within a stated tolerance.'));
      add(box, t);
      into = foldInto(box, 'The detail behind these counts');
    }
    add(into, el('p', null, 'An agent can call ' + num(nCan) + ' of the ' + num(INST.length) + ' instruments today: ' + num(lv('open_driver')) + ' through an open driver, ' + num(lv('vendor_sdk')) +
      ' through the maker\'s SDK and ' + num(lv('vendor_remote_api')) + ' through the maker\'s remote API.' +
      (ct.noDrv ? ' That is the inventory\'s count: for ' + num(ct.noDrv) + ' of them, the closer read could not confirm a public driver call.' : '')));
    add(into, el('p', null, 'For ' + num(nTw) + ' of those, the inventory lists a software twin that takes the same calls for at least 1 operation, so those calls could run with no instrument attached. The closer read agrees for ' + num(ct.yes) +
      (ct.unread ? ' of the ' + num(nTw - ct.unread) + ' it read' : '') +
      (ct.echo ? ', and ' + num(ct.echo) + ' of those twins only echo the call: they log it and return a canned reply, with little or no device state behind it, so they check nothing about the instrument' : '') +
      '.' + (ct.unread ? ' ' + unreadLine(ct, nTw) : '') + ' Nobody ran any of them for this report.'));
    t = el('p');
    add(t, 'The other ' + num(INST.length - nCan) + ' have no driver an agent can call. ' + num(nSoft) + ' run only through their maker\'s software. For ' + num(nNone) + ' nothing public was found, so the interface has to be reverse engineered.');
    if (noIf.length) {
      add(t, ' ' + (noIf.length === 1 ? '1 has' : num(noIf.length) + ' have') + ' no computer interface, so an agent can reach ' + (noIf.length === 1 ? 'it' : 'them') + ' only through another instrument, a switched outlet or a robot: ');
      noIf.forEach(function (x, i) { if (i) add(t, ', '); add(t, instButton(x, gName(x))); }); add(t, '.');
    }
    if (pas.length) { add(t, ' ' + (pas.length === 1 ? '1 is' : num(pas.length) + ' are') + ' passive, with nothing to drive: '); pas.forEach(function (x, i) { if (i) add(t, ', '); add(t, instButton(x, gName(x))); }); add(t, '.'); }
    pasCall = INST.filter(isPassiveCallable);
    if (pasCall.length) {
      add(t, ' ' + (pasCall.length === 1 ? '1 more passive item is' : num(pasCall.length) + ' more passive items are') + ' counted as callable, because the maker\'s API represents ' +
        (pasCall.length === 1 ? 'it' : 'them') + ' as a place on the deck, though nothing on the device can be driven: ');
      pasCall.forEach(function (x, i) { if (i) add(t, ', '); add(t, instButton(x, gName(x))); }); add(t, '.');
    }
    add(into, t);
    sc = ds.filter(function (x) { var i = instById[str(x.inst)]; return i && i.twin === 'same_commands' && can(i); });
    if (sc.length) {
      o = {}; sc.forEach(function (x) { var k = gSame(x); o[k] = (o[k] || 0) + 1; });
      nOff = ds.length - sc.length; nIn = (o.yes || 0) + (o.partly || 0);
      /* 2 different sets: the instruments read closely, and the instruments at the same-commands step; name each count for what it counts */
      add(into, el('p', null, 'The closer read covers ' + plural(ds.length, 'instrument') +
        (nOff ? ': ' + (sc.length === nTw ? 'all ' : num(sc.length) + ' of ') + 'the ' + num(nTw) + ' that an agent can call with a twin that takes the same calls, and ' + num(nOff) + ' others' :
          sc.length === nTw ? ', including all ' + num(nTw) + ' of those' : ', all of them among the ' + num(nTw) + ' with a twin that takes the same calls') + '. ' +
        (ct.unread ? 'Of the ' + num(nTw) + ' that an agent can call with that twin, ' + num(ct.unread) + (ct.unread === 1 ? ' was' : ' were') + ' not read closely' + addedWhy(ct.unread, ct.unreadNew) + '. ' : '') +
        (nOff || ct.unread ? 'For the ' + num(sc.length) + ' of them that it read, set' : 'Read') + ' against each driver\'s whole call list, the twin takes all of the calls for ' +
        num(o.yes || 0) + ', part of them for ' + num(o.partly || 0) + (o.no || o.none_exists ? ' and none of them for ' + num((o.no || 0) + (o.none_exists || 0)) : '') + '.' +
        (o.unknown ? ' For the other ' + num(o.unknown) + ', a second reader could not confirm the answer.' : '') +
        (sc.length === nTw - ct.unread && nIn > ct.yes ? ' Of the ' + num(nIn) + ' where it takes all or part of them, ' + num(nIn - ct.yes) +
          ' have no operation, among those read closely, whose driver call the twin also takes. That leaves ' + num(ct.yes) + '.' : '')));
    }
    rs = RB.inst_steps || [];
    if (rs.length >= 5) {
      full = (RB.inst_full || []).map(function (id) { return instById[str(id)]; }).filter(Boolean);
      t = 'On hardware, the inventory lists a physical outcome that was measured independently for ' + num(rs[3]) + ' of the ' + num(rs[2]) + '. ' +
        (ct.hwGraded ? 'That is an upper bound: the closer read graded ' + num(ct.hwGraded) + ' of them operation by operation and confirmed an independent measurement for ' + (ct.hwYes ? num(ct.hwYes) : 'none') + '. ' : '');
      if (rs[4] === 1 && full.length === 1) {
        it = full[0]; d = DOSS[it.id];
        split = !(RB.row_full || []).some(function (id) { return rowById[id] && rowById[id].inst === it.id; });
        nums = d ? count((d.sim_to_real || {}).numbers || [], function (x) { return !gDead(x); }) : -1;
        t += 'Of those ' + num(rs[3]) + ', only the ' + gName(it) + ' also has a published comparison of twin and instrument' + (split ? ', but on a different operation from its measured outcome' : '') +
          (nums === 0 ? (split ? ', and' : ', but') + ' the closer read found no numbers to set against each other' : '') + '. ';
      } else t += (rs[4] ? plural(rs[4], 'has', 'have') : 'None has') + ' a published comparison of twin and instrument. ';
      add(into, el('p', null, t + 'None has a gap within a stated tolerance.'));
    }
    own = count(INST, function (x) { return ownOnly(x, 'backend'); });
    if (own) add(into, el('p', null, 'For ' + plural(own, 'instrument') + ', the only driver an agent can call is in the author\'s own public repositories. Those links are marked.'));
    CATS.forEach(function (c) {
      var its = INST.filter(function (x) { return x.category === c; }), r;
      if (!its.length) return;
      r = [its.length, count(its, can), count(its, function (x) { return can(x) && x.twin === 'same_commands'; }), count(its, function (x) { return x.backend === 'vendor_software_only'; })];
      r.push(r[0] - r[1] - r[3]);
      r.forEach(function (v, i) { tot[i] += v; });
      rows.push([isNarrow() ? aisleNo(c) + ' ' + shortCat(c) : aisleNo(c) + ' ' + catName(c)].concat(r));
    });
    add(box, smallTable([['Category', 'Category'], ['Instruments', 'All'], ['Agent can call', 'Call'], ['Twin takes the same calls', 'Twin'], ['Maker software only', 'Maker'], ['Nothing public', 'None']], rows, ['All'].concat(tot)));
    add(box, el('p', 'fnote', (isNarrow() ? 'All: instruments. Call: an agent can call it. Twin: a twin takes the same calls. Maker: maker software only. None: nothing public. ' : '') +
      'Counted by instrument. "Twin takes the same calls" also needs a backend an agent can call, and holds as soon as 1 operation passes.' +
      (pas.length ? ' The passive ' + (pas.length === 1 ? 'item is' : 'items are') + ' counted under "Nothing public".' : '') +
      (noIf.length ? ' So ' + (noIf.length === 1 ? 'is the instrument' : 'are the ' + num(noIf.length) + ' instruments') + ' with no computer interface.' : '') + ' Click any instrument in the hall or the table for its driver, its operations and its test.'));
    /* the 2-line answer under the title of a shared copy */
    sa = $('shortanswer');
    if (SHARE && sa) {
      sa.textContent = 'This report maps ' + num(INST.length) + ' of them from public code and documents. Nothing was run.';
      sa.hidden = false;
    }
  }
  /* the benchmark draft in the proposal format of the OpenRSI Index (D.real.benchmark) */
  function renderBenchmark() {
    var B = (D.real || {}).benchmark, pool = ((D.real || {}).v2 || {}).pool || {}, box, t, tb, sec = '', ol, det, tally = {}, order = [], plrSc, vals, pasPool, bRoot;
    if (!B || !$('benchmark')) return;
    // 2 counts the draft quotes are taken from the rows, so they cannot go stale
    plrSc = ROWS.filter(function (r) { var st = str((r.plr || {}).status); return st && st !== 'not_in_plr' && str((r.twin || {}).level) === 'same_commands'; });
    vals = { plr_twin_ops: num(plrSc.length), plr_fail_full: num(count(plrSc, function (r) { return str(((r.twin || {}).models || {}).failure_behavior) === 'yes'; })),
      plr_fail_part: num(count(plrSc, function (r) { return str(((r.twin || {}).models || {}).failure_behavior) === 'partial'; })) };
    function fill(x) { return str(x).replace(/\{(\w+)\}/g, function (m, k) { return vals[k] !== undefined ? vals[k] : m; }); }
    box = clear($('benchmark-body')); $('benchmark').hidden = false;
    add(box, el('p', 'status', str(B.status)));
    bRoot = box;
    (B.lede || []).forEach(function (x, i) { if (SHARE && i === 2) box = foldInto(bRoot, 'What it covers, and the task pool today'); add(box, el('p', null, fill(x))); });
    if (SHARE && box === bRoot) box = foldInto(bRoot, 'What it covers, and the task pool today');
    if (pool.ops) {
      /* the passive items in the pool, by the pool's own rule (tools/assemble.py) */
      pasPool = Object.keys(DOSS).map(function (k) { return DOSS[k]; }).filter(function (d) {
        var it = instById[str(d.inst)];
        return d.pass === 2 && it && (isPassive(it) || isPassiveCallable(it)) && str((d.twin || {}).how_it_runs) === 'open_code_local' &&
          (d.operations || []).some(function (o) { return str(o.backend_1a) === 'yes' && str(o.twin_1b) === 'yes' && (str(o.tier) === 'state' || str(o.tier) === 'physics'); });
      }).map(function (d) { return gName(instById[str(d.inst)]); });
      add(box, el('p', null, 'The task pool today, from the second pass of the closer read (under Gap to real): ' + plural(pool.ops, 'operation') + ' on ' + plural(pool.inst, 'instrument') +
        ' have the call in a public driver and an open twin that takes that call and tracks device state. For ' + num(pool.plr_ops || 0) + ' of them, on ' + plural(pool.plr_inst || 0, 'instrument') +
        ', that driver is PyLabRobot\'s.' + (pool.plr_pr_inst ? ' On ' + num(pool.plr_pr_inst) + ' of those instruments (' + plural(pool.plr_pr_ops || 0, 'operation') + ') it sits in an open pull request, not merged, so at the pinned commit the PyLabRobot pool is ' +
          plural((pool.plr_ops || 0) - (pool.plr_pr_ops || 0), 'operation') + ' on ' + plural((pool.plr_inst || 0) - (pool.plr_pr_inst || 0), 'instrument') + '.' : '') +
        (pasPool.length ? ' ' + num(pasPool.length) + ' of the ' + num(pool.inst) + ' instruments ' + (pasPool.length === 1 ? 'is' : 'are') + ' passive (' + andList(pasPool) + '): the operation is a plate move made by the host\'s calls.' : '') +
        ' These are readings of the code: nobody started a twin.'));
    }
    add(box, el('p', null, fill(B.card)));
    box = bRoot;
    t = el('table', 'prop'); tb = el('tbody');
    (B.rows || []).forEach(function (r) {
      var th;
      if (str(r[0]) !== sec) { sec = str(r[0]); th = el('th', null, sec); th.colSpan = 2; th.setAttribute('scope', 'colgroup'); add(tb, add(el('tr', 'sec'), th)); }
      add(tb, add(el('tr'), el('td', 'f', str(r[1])), add(el('td'), rich(fill(r[2])))));
    });
    det = el('details', 'fold'); det.open = !SHARE;
    add(det, el('summary', null, 'The proposal, in the Index\'s own ' + plural((B.rows || []).length, 'field')), add(t, tb));
    add(box, det);
    (B.gates || []).forEach(function (r) { var k = str(r[1]); if (!tally[k]) { tally[k] = 0; order.push(k); } tally[k] += 1; });
    t = el('table', 'prop'); tb = el('tbody');
    (B.gates || []).forEach(function (r) { add(tb, add(el('tr'), el('td', 'f', str(r[0])), el('td', 's', str(r[1])), el('td', null, fill(r[2])))); });
    det = el('details', 'fold'); det.open = !SHARE;
    add(det, el('summary', null, 'Against the ' + num((B.gates || []).length) + ' review gates: ' + order.map(function (k) { return num(tally[k]) + ' ' + k; }).join(', ')),
      el('p', null, fill(B.gates_note)), add(t, tb));
    add(box, det);
    if ((B.principles || []).length) {
      if (SHARE) box = foldInto(bRoot, (str(B.principles_title) || 'Principles') + ' (' + num(B.principles.length) + ')');
      else add(box, el('h3', 'sub', str(B.principles_title) || 'Principles'));
      add(box, add(el('p', 'secnote'), fill(B.principles_note), safeUrl(B.principles_url) ? ' ' : null, safeUrl(B.principles_url) ? link(B.principles_url, 'The conversation') : null, safeUrl(B.principles_url) ? '.' : null));
      ol = el('ul', 'plainlist wide');
      B.principles.forEach(function (x) { add(ol, add(el('li'), el('span', 'pl-lead', str(x[0]) + ' '), fill(x[1]))); });
      add(box, ol);
      box = bRoot;
    }
    add(box, el('h3', 'sub', 'Open choices'));
    ol = el('ol', 'plainlist'); (B.open || []).forEach(function (x) { add(ol, el('li', null, fill(x))); }); add(box, ol);
    add(box, el('h3', 'sub', str(B.next_title) || 'What comes next'));
    ol = el('ol', 'plainlist'); (B.next || []).forEach(function (x) { add(ol, el('li', null, fill(x))); }); add(box, ol);
  }
  /* lab worlds: workflow layouts of the drawn models (js/worlds.js, data/worlds/). The section stays hidden without them. */
  var WORLDS = { handle: null, tried: false };
  function renderWorlds() {
    var sec = $('worlds'), box = $('worlds-body');
    if (!sec || !box || WORLDS.tried || !W.LabWorlds || typeof W.LabWorlds.mount !== 'function') return;
    WORLDS.tried = true;
    getJson('data/worlds/index.json').then(function (list) {
      if (!Array.isArray(list) || !list.length) return;
      sec.hidden = false;
      WORLDS.handle = W.LabWorlds.mount(box, { specs: INST.map(specFor), instruments: INST, base: 'data/worlds/',
        onSelect: function (id) { if (instById[id]) select(id, { fly: true, from: 'list', open: true }); } });
    }).catch(function (e) { if (W.console) W.console.error(e); });
  }
  /* share mode: the limits in a few lines */
  function renderShareLimits() {
    var box = clear($('limits-body')), ch = META.checks || {}, RB = D.real || {}, ds = (RB.dossiers || []).filter(function (d) { return d && instById[str(d.inst)]; }), ul = el('ul', 'plainlist wide'),
      checked = (ch.rows_confirmed || 0) + (ch.rows_corrected || 0) + (ch.rows_unconfirmed || 0), pub = count(INST, function (it) { return str(specFor(it).dims_status) === 'published'; }),
      c1 = RB.checks || {}, c2 = RB.checks2 || {}, tot = function (c) { return (c.confirmed || 0) + (c.wrong || 0) + (c.unproven || 0); }, own = GUARD.ownInst,
      nVer = count(ds, function (d) { return !!d.verify; }), dl, det, fam, over, s3, nAdd,
      turned = count(INST, function (it) { var s = specFor(it); return s.dims_corrected === true && str(s.dims_status) !== 'published' && str((it.physical || {}).dims_status) === 'published'; });
    $('limits').hidden = false;
    function li(t) { add(ul, el('li', null, t)); }
    li('Everything here was read from public code and documents' + (META.generated ? ', up to ' + META.generated : '') + '. Nobody installed or ran any third-party code, a twin or an instrument, so every level is a reading and not a test result.');
    li('The readers were AI agents working under the author\'s rules. The closer read used the prompt shown under Gap to real, and each second reader was a separate agent that went back to the sources.');
    if (ch.rows > 0) li('A second, independent reader rechecked ' + (checked === ch.rows ? 'all ' + num(ch.rows) + ' rows' : num(checked) + ' of the ' + num(ch.rows) + ' rows') + ' against the sources: ' + num(ch.rows_confirmed || 0) +
      ' confirmed, ' + num(ch.rows_corrected || 0) + ' corrected and ' + num(ch.rows_unconfirmed || 0) + ' not confirmed. The table shows the corrected values, and a row that could not be confirmed says so.');
    li('Open web search was limited while the rows were first mapped, on 8 Dec 2026. Most rows rely on GitHub, maker pages, the PyLabRobot source and paper databases, and "none found" means not found there. It does not mean that none exists.');
    nAdd = count(INST, isAdded);
    if (nAdd) li(plural(nAdd, 'instrument was', 'instruments were') + ' added on 10 Dec 2026. ' + (nAdd === 1 ? 'It was read by 2 readers and was not run. It has no closer read of its driver or simulator' :
      'Each was read by 2 readers and none was run. None of them has a closer read of their drivers or simulators') + ', so "none found" there is weak evidence.');
    if (ds.length) li(plural(ds.length, 'instrument was', 'instruments were') + ' read closely. A second reader re-opened the sources for ' + num(tot(c1) + tot(c2)) + ' claims on ' + (nVer === ds.length ? 'all of them' : num(nVer) + ' of them') + ': ' +
      num((c1.confirmed || 0) + (c2.confirmed || 0)) + ' confirmed, ' + num((c1.wrong || 0) + (c2.wrong || 0)) + ' corrected and ' + num((c1.unproven || 0) + (c2.unproven || 0)) + ' not confirmed.' +
      (RB.overrides ? ' ' + num(RB.overrides) + ' of the confirmed items ' + (RB.overrides === 1 ? 'was' : 'were') + ' corrected afterwards, when the report was compiled.' : '') +
      (ds.length - nVer ? ' The other ' + num(ds.length - nVer) + ' have no second reader yet.' : '') + ' The other claims in a closer read were not checked.');
    (RB.skipped || []).forEach(function (sk) {
      var it = instById[str(sk.id)], alone;
      if (!it) return;
      alone = !count(ds, function (d) { return instById[str(d.inst)].category === it.category; });
      li('The ' + gName(it) + ' was picked for the closer read but not read: ' + str(sk.why) + '.' + (alone ? ' No other instrument in its category, ' + catName(it.category) + ', was read closely.' : ''));
    });
    li('The 3D models are drawings. ' + num(pub) + ' are sized from published dimensions' + (turned ? ', ' + num(turned) + ' from published dimensions with the axes reordered,' : '') + ' and ' + num(INST.length - pub - turned) +
      ' from estimates. The motion in the lab worlds is drawn too. None of it is a simulation.');
    if (own) li(plural(own, 'instrument cites', 'instruments cite') + ' the author\'s own public repositories. Those links are marked, since they are not independent of this report.');
    /* a family entry that sits next to its own models is counted twice at every step that it and 1 of its models both pass */
    fam = [['opentrons-magnetic-module', 'opentrons-magnetic-module-gen1', 'opentrons-magnetic-module-gen2'], ['inheco-mtc-stc-control-box', 'inheco-multi-tec-control-mtc', 'inheco-single-tec-control-stc'],
      ['inheco-single-plate-incubator-mp-dwp', 'inheco-single-plate-incubator-mp', 'inheco-single-plate-incubator-dwp']];
    s3 = RB.inst_steps || [];
    if (s3.length >= 3 && fam.every(function (f) { return f.every(function (id) { return !!instById[id]; }); })) {
      over = [function () { return true; }, function (x) { return CAN_COMMAND[x.backend] === 1; }, function (x) { return CAN_COMMAND[x.backend] === 1 && x.twin === 'same_commands'; }].map(function (pass) {
        return count(fam, function (f) { return pass(instById[f[0]]) && (pass(instById[f[1]]) || pass(instById[f[2]])); });
      });
      li('Most entries are 1 maker and model. A few are a product family or control software. ' + num(fam.length) + ' of them are a product family listed next to 2 of its own models (Opentrons Magnetic Module, Inheco MTC and STC control box, Inheco Single Plate Incubator), so ' +
        (over[0] === over[1] ? 'the counts ' + num(s3[0]) + ' and ' + num(s3[1]) + ' each include ' + plural(over[0], 'extra entry', 'extra entries') :
          num(s3[0]) + ' includes ' + plural(over[0], 'extra entry', 'extra entries') + ' and ' + num(s3[1]) + ' includes ' + num(over[1])) + (over[2] ? ', and ' + num(s3[2]) + ' includes ' + num(over[2]) : '') + '.');
    }
    li('The benchmark is a draft. It has not been submitted, and no task in it has been run.');
    add(box, ul);
    /* what each level means, folded away */
    det = el('details', 'fold'); dl = el('dl', 'kv');
    GLOSSARY.forEach(function (g) {
      var m = MEASURE[g[0]], l = LV[g[0]] && LV[g[0]][g[1]], txt = SHARE_GLOSS[g[1]] || g[2];
      add(dl, el('dt', null, (m ? m.col + ': ' : '') + (l ? l.word : humanKey(g[1]).toLowerCase())), el('dd', null, txt));
    });
    add(det, el('summary', null, 'What each level in the table means'), dl);
    add(box, det);
  }

  /* ------------------------------------------------------------------ start */
  function applyTestParams() {
    var m, g = null, v = HALL.viewer;
    if (Q.aisle && HALL.ok) { HALL.aisles.forEach(function (a) { if (a.key === Q.aisle) g = a; }); if (g) flyToAisle(g); }
    if (Q.zoom && HALL.ok && parseFloat(Q.zoom) > 0) { v.goal.dist /= parseFloat(Q.zoom); v.dirty = true; }
    if (Q.q) { $('tq').value = Q.q; TB.q = Q.q; }
    if (Q.sort) { m = Q.sort.split(':'); if (COL[m[0]]) { TB.sort = m[0]; TB.dir = ((m[1] === 'desc') !== !!COL[m[0]].level) ? -1 : 1; } }
    if (Q.f) Q.f.split(',').forEach(function (kv) { var p = kv.split(':'); if (TB.f[p[0]] !== undefined && $('tf-' + p[0])) { TB.f[p[0]] = p[1] || ''; $('tf-' + p[0]).value = p[1] || ''; } });
    if (Q.q || Q.sort || Q.f) applyTable();
    if (Q.tscroll) { $('tablewrap').scrollTop = parseFloat(Q.tscroll) || 0; drawRows(true); }
    if (Q.tx) { $('tablewrap').scrollLeft = parseFloat(Q.tx) || 0; }
    if (Q.row && rowById[Q.row]) select(rowById[Q.row].inst, { fly: HALL.ok, from: Q.from === 'table' ? 'table' : 'list', open: Q.sheet === 'open', row: Q.row });
    if (Q.bench && HALL.ok) {
      /* load test: draw the hall some frames, waiting for the GPU each time; the result goes to window.__hall */
      var gl = v.renderer.getContext(), px = new Uint8Array(4), n = parseInt(Q.bench, 10) || 30, now = function () { return W.performance && W.performance.now ? W.performance.now() : Date.now(); }, t0 = now(), i;
      for (i = 0; i < n; i++) { v.goal.az += 0.01; v.cur.az = v.goal.az; v.render(); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); }
      W.__hall.ms_per_frame = Math.round((now() - t0) / n * 10) / 10;
      W.__hall.draw_calls = v.renderer.info.render.calls;
      W.__hall.build_ms = HALL.buildMs;
      if (W.console) W.console.log('BENCH ' + JSON.stringify(W.__hall) + ' FUNNEL ' + JSON.stringify(W.__funnel) + ' ARCHERR ' + JSON.stringify((W.TW && W.TW.archErrors) || []));
    }
    if (Q.click && HALL.ok && W.PointerEvent) {
      /* test only: clicks in the hall at x,y pixels from the corner of the canvas, several separated by ; */
      W.setTimeout(function () {
        v.render();
        Q.click.split(';').forEach(function (xy) {
          var p = xy.split(','), r = v.canvas.getBoundingClientRect(), o = { bubbles: true, clientX: r.left + parseFloat(p[0]), clientY: r.top + parseFloat(p[1]), pointerId: 1, pointerType: 'mouse', button: 0 };
          v.canvas.dispatchEvent(new W.PointerEvent('pointerdown', o)); v.canvas.dispatchEvent(new W.PointerEvent('pointerup', o));
        });
      }, parseFloat(Q.cd) || 400);
    }
    if (Q.pscroll) $('panel-body').scrollTop = parseFloat(Q.pscroll) || 0;
    if (Q.find) { $('find').value = Q.find; $('find').focus(); $('find').dispatchEvent(new W.Event('input')); }
    if (Q.open) Array.prototype.forEach.call(doc.querySelectorAll('details.cat'), function (d, i) { if (i < (parseInt(Q.open, 10) || 1)) d.open = true; });
      if (Q.folds) Array.prototype.forEach.call(doc.querySelectorAll('details.fold'), function (d) { d.open = true; });
    /* test only: gopen=<n>,<n> opens those entries of the Gap to real section, counted from 0 */
    if (Q.gopen) Q.gopen.split(',').forEach(function (k) { var d = doc.querySelectorAll('#real details.gap')[parseInt(k, 10)]; if (d) d.open = true; });
    if (Q.scroll && $(Q.scroll)) W.setTimeout(function () {
      /* headless screenshots ignore the scroll position, so under shot=<W>x<H> the page is shifted up instead */
      if (Q.shot) doc.body.style.marginTop = -Math.round($(Q.scroll).getBoundingClientRect().top + W.pageYOffset + (parseFloat(Q.dy) || 0)) + 'px';
      else { $(Q.scroll).scrollIntoView({ behavior: 'auto', block: 'start' }); if (Q.dy) W.scrollBy(0, parseFloat(Q.dy) || 0); }
    }, 50);
  }
  function fail(msg) {
    var e = $('loaderr'); e.hidden = false; e.textContent = msg;
    hallMsg('');
    $('hall').hidden = true; $('inventory').hidden = true;
  }
  function start(inv, tw) {
    var def;
    prepare(inv, tw);
    if (!INST.length) { fail('The inventory file holds no instruments.'); return; }
    if (MEASURE[Q.colour || Q.color]) S.measure = Q.colour || Q.color;
    def = instById[Q.inst] || (rowById[Q.row] && instById[rowById[Q.row].inst]) || defaultInstrument() || INST[0];
    S.sel = def.id;
    renderHeader(); renderFunnel(); renderColourBy(); renderAisles(); wireFind();
    wirePanel(); renderDetail(def);
    renderTable();
    renderAnswer(); renderBenchmark();
    renderReal();
    renderShareLimits();
    hallMsg('Drawing ' + num(INST.length) + ' instruments.');
    W.setTimeout(function () {
      initHall(function () {
        initMini();
        if (MINI.ok) showMini(def);
        if (HALL.ok && Q.inst && HALL.byId[def.id] && HALL.byId[def.id].min) flyToItem(HALL.byId[def.id]);
        renderReal();
        renderShareLimits();
        renderWorlds();
        applyTestParams();
        W.__ready = true;
      });
    }, 0);
  }
  function getJson(url) {
    return W.fetch(url).then(function (r) { if (!r.ok) throw new Error(url + ' ' + r.status); return r.json(); });
  }
  function boot() {
    if (!W.fetch || !W.Promise) { fail('This browser is too old to load the inventory.'); return; }
    Promise.all([getJson('data/inventory.json'), getJson('data/twins.json').catch(function () { return { specs: [] }; })])
      .then(function (res) { start(res[0], res[1]); })
      .catch(function (e) { if (W.console) W.console.error(e); fail(W.location && W.location.protocol === 'file:' ? 'The inventory data could not be loaded from disk. Serve this folder with a web server, as the README says.' : 'The inventory data could not be loaded. Reload the page to try again.'); });
  }
  if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', boot); else boot();
})();
