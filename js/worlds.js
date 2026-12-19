/* worlds.js - Lab worlds: small 3D scenes of a lab workflow, laid out from what arrives to what leaves, built
   from the drawn instrument models (twins.js, global TW) at 1 scale. 1 plate moves from station to station, step
   by step. The models are DRAWINGS and the motion is DRAWN: nothing here is a simulation or a recorded
   run, and nothing in this file or in a world file may call it one.

   Plain browser JavaScript, no modules. Needs THREE and TW (with TW.Viewer) loaded first.
   window.LabWorlds = { mount: function (container, ctx) { return handle; } }
     ctx = { specs: [twin specs from twins.json], instruments: [instrument objects from inventory.json],
             base: 'data/worlds/', onSelect: function (instrumentId) {} }
     handle = { dispose(), setWorld(key), goto(stepIndex [, progress 0..1]), play(), pause(), worlds() }
   The module fetches base + 'index.json' (an array of world file names, in tab order) and each world file, and
   nothing else. A file that is missing or does not parse is skipped without an error.

   ---------------------------------------------------------------- WORLD FILE FORMAT (JSON, plain ASCII)
   {
     "key": "assay",                       unique, used by setWorld(key) and by the query world=
     "title": "Plate assay cell",          2 to 4 words: the tab
     "lede": "1 sentence.",                shown under the tabs
     "in": "what arrives", "out": "what leaves", "waste": "what is thrown away",
     "stations": [                         at most 10; each id must have a closer-read entry AND a spec in twins.json
       { "id": "<instrument id>",
         "role": "2 or 3 words",
         "x": 0.0, "z": 0.0,               metres on the floor; the room's front faces +z (toward the camera)
         "ry": 0.0,                        radians; 0 = the instrument's front faces +z, PI/2 = faces +x, -PI/2 = -x
         "dock": { "at": [x, y, z],        OPTIONAL (strongly advised): where the plate sits at this station, as
                   "part": "drawer" }      the bottom centre of the plate in the INSTRUMENT's own frame (metres,
                                           x across its width, y up, z toward its front) at the open pose t = 3 s.
                                           With "part" (a moving part named in the archetype's TW.doc parts) the
                                           plate rides that part (a drawer, a carrier, a shaker stage, a gripper
                                           item); without it the plate sits still at that point (a nest, a shelf).
                                           Default: in front of the instrument on the floor.
         "front": [x, y, z],               OPTIONAL: the hand-off point in front of the station (instrument frame).
                                           Default: [dock x, dock y, front edge of the closed instrument + 0.06].
         "features": { "stacker": false } } OPTIONAL: leave out an optional accessory module the cell does not use.
                                           Only these keys and values are read: stacker false, injector "none",
                                           monitor_arm "none", towers 0, stations "none" or false (either one
                                           leaves the nests out, whatever the archetype), loader false, plate
                                           "none" (a deck module's own plate). Nothing else of a spec can be
                                           changed from a world file. The world's mover needs none of this: the
                                           module hides its nests and the item it holds, and keeps the item part
                                           so the plate can ride it.
     ],
     "mover": "<instrument id>" or null,   a plate mover that is also listed in stations. It carries the plate
                                           between 2 other stations only when both their docks lie within its
                                           published reach (spec features.reach_mm, measured on the floor from
                                           its first joint); any other move is drawn as a plain low arc, by hand
     "view": { "az": 0, "el": 30 },        OPTIONAL camera angles in degrees (az 0 = straight at the room's front,
                                           positive = from the right; default az 30, el 26); "pad" OPTIONAL (1.04).
                                           On a portrait canvas (width / height under 1.3) el is raised to 60 and
                                           pad to 1.1, unless "narrow": { "az", "el", "pad" } gives that view.
     "steps": [                            6 to 10
       { "station": "<instrument id>",     one of the stations
         "op": "the operation, at most 6 words",
         "call": "...",                    COPIED verbatim from that instrument's closer-read entry
                                           (real.dossiers in data/inventory.json): either a name listed in
                                           backend.commands_covered, or 1 statement of first_test.call or of an
                                           operations[].call (the text between '; ' or ' / ' separators). Never
                                           invent or edit a call. If none fits, choose another step.
         "call_from": "first_test.call",   the field it was copied from: "first_test.call",
                                           "backend.commands_covered" or "operations[<n>].call"
         "twin": "1 short sentence",       what that instrument's software twin does with the call, built only from
                                           the entry's twin fields (how_it_runs, accepts_same_calls, tier, models,
                                           note).
         "seconds": 6,                     drawn duration of the step when playing
         "plate": false }                  OPTIONAL: this step handles something other than the plate (a tube
                                           rack, say): the plate token is hidden, and the next step that shows it
                                           brings it in fresh from the front
     ]
   }
   Lidded plates are drawn without lids (deck layout letter L becomes P, plate 'lidded' becomes 'plate').
   A plate path is short: put consecutive stations near each other.

   ---------------------------------------------------------------- DRAWN MOTION
   Everything depends only on (step index, progress p in 0..1), never on wall-clock state, so goto(n, p)
   always gives the same picture. In a step whose station differs from the previous step's:
     p 0.00-0.08  the plate leaves the previous dock for that station's front point
     p 0.08-0.34  it travels to this station's front; the previous station plays the closing half of its loop
                  (t 6 s to 12 s). When the mover can reach both docks it carries the plate: it reaches for it
                  during p 0-0.08, the plate rides its gripper at the middle of the travel, and it goes back to
                  rest by p 0.5 (its own pick and place loop, run left to right or right to left). A step at
                  the mover itself: it grips and lifts the plate and holds it; in the next step it lets go and
                  the plate goes from its gripper straight to the next station's front
     p 0.34-0.44  it goes onto this station's dock
     p 0.00-1.00  this station plays its own loop from t 0 to t 6 s (open by p 0.34, held open to the end)
   In a step at the same station as the previous step, the station plays 1 full loop (t 6 s to 18 s): it closes
   on the plate and opens again. Every other station rests closed (t = 0). goto(n) without p shows p = 0.5
   (p = 0.9 for a repeat at the same station): the station open, the plate on its dock.

*/
(function (global) {
  'use strict';

  var CAPTION = 'Drawn motion. The calls are read from public drivers. Nothing here is a simulation or a recorded run.';
  var NOTE = 'Each twin line is read from public code; nothing was run for this page.';
  var MAX_STATIONS = 10;
  var SETTLE = 0.5, SETTLE_SAME = 0.9;
  /* phases of a step at a new station */
  var P_LEAVE = 0.08, P_ARRIVE = 0.34, P_DOCK = 0.44;

  var CSS = [
    '.lw-root{font-family:"Helvetica Neue",Helvetica,Arial,sans-serif;font-weight:300;color:var(--ink,#2f363d);outline:none;-webkit-font-smoothing:antialiased}',
    '.lw-root:focus-visible{outline:1px solid var(--hair,#e3e6e9);outline-offset:4px}',
    '.lw-tabs{display:flex;flex-wrap:wrap;gap:4px 24px;border-bottom:1px solid var(--hair,#e3e6e9)}',
    '.lw-tab{background:none;border:0;border-bottom:1px solid transparent;margin:0 0 -1px 0;padding:8px 0 9px;font:inherit;font-size:14px;color:var(--grey,#8a939c);cursor:pointer}',
    '.lw-tab:hover{color:var(--ink,#2f363d)}',
    '.lw-tab[aria-selected="true"]{color:var(--ink,#2f363d);border-bottom-color:var(--ink,#2f363d)}',
    '.lw-lede{font-size:14px;line-height:1.45;color:var(--grey,#8a939c);margin:12px 0 4px}',
    '.lw-stage{position:relative;height:62vh;min-height:240px;margin:0}',
    '.lw-stage canvas{display:block;width:100%;height:100%;outline:none;cursor:grab}',
    '.lw-now{position:absolute;left:0;top:8px;font-size:13px;line-height:1.4;color:var(--grey,#8a939c);pointer-events:none;max-width:70%}',
    '.lw-now b{font-weight:300;color:var(--ink,#2f363d)}',
    '.lw-cap{font-size:12px;line-height:1.45;color:var(--grey,#8a939c);margin:6px 0 12px}',
    '.lw-ctl{display:flex;align-items:center;gap:8px;flex-wrap:wrap}',
    '.lw-btn{font:inherit;font-size:13px;color:var(--ink,#2f363d);background:transparent;border:1px solid var(--hair,#e3e6e9);border-radius:2px;padding:5px 14px;cursor:pointer}',
    '.lw-btn:hover{border-color:var(--grey,#8a939c)}',
    '.lw-pos{font-size:13px;color:var(--grey,#8a939c);margin-left:8px}',
    '.lw-io{font-size:13px;line-height:1.5;color:var(--grey,#8a939c);margin:20px 0 8px}',
    '.lw-io span{margin-right:18px;display:inline-block}',
    '.lw-io i{font-style:normal;color:var(--ink,#2f363d)}',
    '.lw-steps{list-style:none;margin:0;padding:0;border-top:1px solid var(--hair,#e3e6e9)}',
    '.lw-step{display:grid;grid-template-columns:30px 1fr;padding:10px 10px 11px 10px;border-bottom:1px solid var(--hair,#e3e6e9);cursor:pointer;outline:none}',
    '.lw-step:hover .lw-s-inst,.lw-step:focus-visible .lw-s-inst{text-decoration:underline;text-decoration-thickness:1px;text-underline-offset:3px;text-decoration-color:var(--hair,#e3e6e9)}',
    '.lw-step.lw-cur{box-shadow:inset 1px 0 0 var(--accent,#6c8fb5)}',
    '.lw-step.lw-cur .lw-s-n{color:var(--accent,#6c8fb5)}',
    '.lw-step.lw-hl{background:#f7f8f9}',
    '.lw-s-n{font-size:13px;color:var(--grey,#8a939c);padding-top:1px}',
    '.lw-s-inst{font-size:14px}',
    '.lw-s-op{font-size:14px;color:var(--grey,#8a939c);margin-left:10px}',
    '.lw-s-call{display:block;font-family:ui-monospace,"SF Mono",Menlo,Consolas,monospace;font-size:12px;line-height:1.5;color:var(--ink,#2f363d);white-space:pre-wrap;word-break:break-word;margin-top:4px}',
    '.lw-s-twin{font-size:12.5px;line-height:1.45;color:var(--grey,#8a939c);margin-top:2px}',
    '.lw-note{font-size:12px;color:var(--grey,#8a939c);margin:10px 0 0}',
    '.lw-nogl{font-size:13px;color:var(--grey,#8a939c);margin:14px 0}',
    '@media (max-width:640px){.lw-stage{height:52vh}.lw-s-op{display:block;margin-left:0}.lw-now{max-width:100%}}'
  ].join('\n');

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = String(text);
    return e;
  }
  function clamp(x, a, b) { return x < a ? a : (x > b ? b : x); }
  function seg(t, a, b) { return clamp((t - a) / (b - a), 0, 1); }
  function smooth(u) { u = clamp(u, 0, 1); return u * u * (3 - 2 * u); }

  function hasWebGL() {
    if (!global.THREE || !global.TW || !global.TW.Viewer || !global.TW.build) return false;
    try {
      var c = document.createElement('canvas');
      return !!(global.WebGLRenderingContext && (c.getContext('webgl') || c.getContext('experimental-webgl')));
    } catch (e) { return false; }
  }

  /* optional accessory modules a world may leave out, and the value that leaves each one out */
  var ACCESSORY_OFF = { stacker: [false], injector: ['none'], monitor_arm: ['none'], towers: [0], stations: ['none', false],
    loader: [false], plate: ['none'] };

  /* a copy of the spec with every lidded plate turned into a plain plate, and the accessories the station
     leaves out (station.features, accessory keys only) */
  function cleanSpec(spec, over) {
    var s = JSON.parse(JSON.stringify(spec)), f = s.features || {}, k;
    if (over) for (k in over) {
      if (!over.hasOwnProperty(k) || !ACCESSORY_OFF.hasOwnProperty(k) || ACCESSORY_OFF[k].indexOf(over[k]) < 0) continue;
      /* nests: the arm archetype leaves them out with false, the plate movers with 'none' */
      if (k === 'stations') f[k] = s.archetype === 'six_axis_arm' ? false : 'none';
      else f[k] = over[k];
    }
    for (k in f) {
      if (!f.hasOwnProperty(k)) continue;
      if (f[k] === 'lidded') f[k] = 'plate';
      if (k === 'layout' || k === 'chamber_layout') {
        if (Array.isArray(f[k])) f[k] = f[k].map(function (r) { return String(r).replace(/L/g, 'P'); });
        else if (typeof f[k] === 'string') f[k] = f[k].replace(/L/g, 'P');
      }
    }
    s.features = f;
    return s;
  }

  function displayName(id, specById, instById) {
    var o = instById[id] || specById[id] || {};
    var m = String(o.model || '').replace(/\s*\([^)]*\)\s*$/, ''), mk = String(o.manufacturer || '');
    if (mk && m.toLowerCase().indexOf(mk.toLowerCase() + ' ') === 0) m = m.slice(mk.length + 1);   /* "Hamilton Hamilton ..." */
    return (mk + ' ' + m).trim() || id;
  }

  function getJSON(url) {
    return fetch(url).then(function (r) {
      if (r.ok === false && r.status !== 0) throw new Error('HTTP ' + r.status);
      return r.json();
    });
  }

  /* ------------------------------------------------------------------ mount */
  function mount(container, ctx) {
    ctx = ctx || {};
    var base = ctx.base || 'data/worlds/';
    var specById = {}, instById = {};
    (ctx.specs || []).forEach(function (s) { if (s && s.twin_id) specById[s.twin_id] = s; });
    (ctx.instruments || []).forEach(function (i) { if (i && i.id) instById[i.id] = i; });
    var gl = hasWebGL();

    var S = {
      worlds: [], world: null, step: 0, p: SETTLE, playing: false, stepUntil: null,
      viewer: null, scene: null, visible: false, disposed: false, raf: 0, last: 0, hl: null
    };

    /* ---- DOM ---- */
    var style = el('style'); style.textContent = CSS;
    var root = el('div', 'lw-root'); root.tabIndex = 0;
    var tabs = el('div', 'lw-tabs'); tabs.setAttribute('role', 'tablist');
    var lede = el('p', 'lw-lede');
    var stage = el('div', 'lw-stage');
    var now = el('div', 'lw-now');
    var cap = el('p', 'lw-cap', CAPTION);
    var ctl = el('div', 'lw-ctl');
    var bPlay = el('button', 'lw-btn', 'Play'), bStep = el('button', 'lw-btn', 'Step'), bReset = el('button', 'lw-btn', 'Reset');
    var pos = el('span', 'lw-pos');
    [bPlay, bStep, bReset].forEach(function (b) { b.type = 'button'; ctl.appendChild(b); });
    ctl.appendChild(pos);
    var io = el('div', 'lw-io');
    var list = el('ol', 'lw-steps');
    var note = el('p', 'lw-note', NOTE);
    var nogl = el('p', 'lw-nogl', 'The 3D view needs WebGL.');
    stage.appendChild(now);
    root.appendChild(tabs); root.appendChild(lede);
    if (gl) { root.appendChild(stage); root.appendChild(cap); root.appendChild(ctl); }
    else root.appendChild(nogl);
    root.appendChild(io); root.appendChild(list); root.appendChild(note);
    container.appendChild(style);
    container.appendChild(root);

    /* ---- the plate token: a bare SBS plate in a pale tint of the accent ---- */
    function accentHex() {
      var v = '';
      try { v = global.getComputedStyle(container).getPropertyValue('--accent').trim(); } catch (e) { v = ''; }
      return /^#[0-9a-fA-F]{6}$/.test(v) ? v : '#6c8fb5';
    }
    function buildToken() {
      var TW = global.TW, acc = accentHex();
      var k = TW.begin({ twin_id: 'lw-plate', dims_mm: { w: 130.5, d: 88, h: 15.4 } }, 'lw_plate');
      var w = 0.1305, d = 0.088, h = 0.0154;
      k.box(w, h, d, 0, 0, 0, TW.mix(acc, '#ffffff', 0.38), { edge: TW.mix(acc, '#000000', 0.25) });
      TW.grid(k, 0.108, 0.072, 0, h + 0.0002, 0, 12, 8, TW.mix(acc, '#ffffff', 0.7));
      var g = k.done({});
      g.matrixAutoUpdate = false;
      return g;
    }

    /* ---- scene for 1 world ---- */
    /* the mover's first joint on the floor (world x, z) and its published reach in metres, or null */
    function moverAxis(info) {
      var THREE = global.THREE, parts = info.root.userData.parts || {}, names = ['j1', 'lift', 'turret'], i, o = null;
      for (i = 0; i < names.length && !o; i++) if (parts[names[i]]) o = parts[names[i]];
      var f = (specById[info.st.id] || {}).features || {}, reach = +f.reach_mm > 0 ? f.reach_mm / 1000 : 0;
      if (!reach) return null;
      var v = o ? new THREE.Vector3().setFromMatrixPosition(o.matrixWorld) : info.root.position.clone();
      return { x: v.x, z: v.z, reach: reach };
    }
    function addStation(sc, st, world) {
      var THREE = global.THREE, TW = global.TW, viewer = sc.viewer;
      var spec = specById[st.id];
      if (!spec) return;
      var r = TW.build(cleanSpec(spec, st.features));
      var ud = r.userData, b = ud.bounds;
      if (st.id === world.mover) {
        /* the mover's own nests and the item it holds are not part of this world: hide them, but keep the item
           part, whose pose the plate rides */
        /* the kit shows every part group again at each pose, so hide what is drawn in them, not the groups */
        ['stations', 'item'].forEach(function (nm) {
          var g = ud.parts && ud.parts[nm];
          if (g) g.traverse(function (o) { if (o !== g && !(o.userData && o.userData.home)) o.visible = false; });
        });
      }
      viewer.add(r, +st.x || 0, +st.z || 0, +st.ry || 0);
      r.updateMatrixWorld(true);
      var info = { st: st, root: r, part: null, rel: null, at: null, front: null };
      var dock = st.dock || {};
      var at = Array.isArray(dock.at) ? dock.at.map(Number) : [0, 0, b.max[2] + 0.12];
      info.at = new THREE.Vector3(at[0], at[1], at[2]);
      var fr = Array.isArray(st.front) ? st.front.map(Number) : [at[0], at[1], b.max[2] + 0.06];
      info.front = new THREE.Vector3(fr[0], fr[1], fr[2]);
      /* the dock in the world at the open pose t = 3 s (for the reach test) */
      info.dockW = r.localToWorld(info.at.clone());
      if (dock.part && ud.parts && ud.parts[dock.part] && ud.animate) {
        /* the plate's pose relative to that part, measured once at the open pose t = 3 s */
        ud.animate(3); r.updateMatrixWorld(true);
        var part = ud.parts[dock.part];
        var mPlate = new THREE.Matrix4().makeTranslation(at[0], at[1], at[2]).premultiply(r.matrixWorld);
        info.part = part;
        info.rel = new THREE.Matrix4().copy(part.matrixWorld).invert().multiply(mPlate);
        ud.animate(0); r.updateMatrixWorld(true);
      }
      /* a hairline outline on the floor round the footprint: accent for the current station, grey for a
         station picked in 3D */
      var m = 0.05, x0 = b.min[0] - m, x1 = b.max[0] + m, z0 = b.min[2] - m, z1 = b.max[2] + m;
      var g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([x0, 0.003, z0, x1, 0.003, z0, x1, 0.003, z1, x0, 0.003, z1]), 3));
      info.mark = new THREE.LineLoop(g, sc.matCur);
      info.mark.visible = false;
      info.mark.position.copy(r.position); info.mark.rotation.y = r.rotation.y;
      viewer.scene.add(info.mark);
      sc.byId[st.id] = info;
      sc.roots.push(r);
    }
    function buildScene(world) {
      var TW = global.TW, THREE = global.THREE;
      var canvas = el('canvas');
      stage.insertBefore(canvas, now);
      var viewer;
      try { viewer = new TW.Viewer(canvas, { grid: 0.5, scrollSafe: true }); }
      catch (e) { if (canvas.parentNode) canvas.parentNode.removeChild(canvas); e.noGL = true; throw e; }
      var sc = { viewer: viewer, canvas: canvas, byId: {}, roots: [], token: null, dockMarks: null, axis: null, fit: null };
      try {
        sc.token = buildToken();
        sc.matCur = new THREE.LineBasicMaterial({ color: new THREE.Color(accentHex()) });
        sc.matSel = new THREE.LineBasicMaterial({ color: new THREE.Color('#a7afb7') });
        world.stations.forEach(function (st) {
          /* 1 station that fails to build is left out; the rest of the world still draws */
          try { addStation(sc, st, world); } catch (e) { /* skip this station */ }
        });
        if (!sc.roots.length) throw new Error('no station could be drawn');
        if (world.mover && sc.byId[world.mover]) sc.axis = moverAxis(sc.byId[world.mover]);
        viewer.scene.add(sc.token);
        frameScene(sc, world);
        if (S.dockMarks) addDockMarks(sc);
      } catch (e) {
        try { viewer.dispose(); } catch (e2) { /* already gone */ }
        if (canvas.parentNode) canvas.parentNode.removeChild(canvas);
        throw e;
      }
      canvas.addEventListener('pointerup', function (e) {
        if (viewer.lastDragDistance > 5) return;
        var hit = viewer.pick(e.clientX, e.clientY), id = null, k;
        for (k in sc.byId) if (sc.byId[k].root === hit) id = k;
        highlight(id);
        if (id && typeof ctx.onSelect === 'function') { try { ctx.onSelect(id); } catch (err) { /* the page's handler */ } }
      });
      return sc;
    }

    /* fit the whole world; on a narrow (portrait) canvas look down more steeply so the floor fills the height */
    function frameScene(sc, world) {
      var v = world.view || {}, DEG = Math.PI / 180, c = sc.canvas;
      var narrow = c.clientWidth && c.clientHeight && c.clientWidth / c.clientHeight < 1.3;
      if (narrow && v.narrow) v = { az: v.narrow.az === undefined ? v.az : v.narrow.az, el: v.narrow.el, pad: v.narrow.pad || v.pad, set: true };
      var el = v.el === undefined ? 26 : +v.el, pad = +v.pad || 1.04;
      if (narrow && !v.set) { el = Math.max(el, 60); pad = Math.max(pad, 1.1); }
      sc.viewer.frame(sc.roots, { az: (v.az === undefined ? 30 : +v.az) * DEG, el: el * DEG, fit: 'reach', pad: pad });
      sc.fit = goalKey(sc.viewer);
      sc.fitW = c.clientWidth; sc.fitH = c.clientHeight;
    }
    function goalKey(viewer) {
      var g = viewer.goal || {}, t = g.target || { x: 0, y: 0, z: 0 };
      return [g.az, g.el, g.dist, t.x, t.y, t.z].map(function (x) { return Math.round((+x || 0) * 1e5); }).join(',');
    }
    /* refit after the canvas changes size, unless the reader has turned or zoomed the view since the last fit */
    var resizeRaf = 0;
    function onResize() {
      if (resizeRaf) return;
      resizeRaf = global.requestAnimationFrame(function () {
        resizeRaf = 0;
        var sc = S.scene;
        if (!sc) return;
        var c = sc.canvas;
        if (!c.clientWidth || !c.clientHeight || (c.clientWidth === sc.fitW && c.clientHeight === sc.fitH)) return;
        if (goalKey(sc.viewer) !== sc.fit) return;
        frameScene(sc, S.world); render();
      });
    }
    global.addEventListener('resize', onResize);

    /* authors' aid: hairline crosses at every dock (accent) and front point (grey) */
    function addDockMarks(sc) {
      var THREE = global.THREE, pts = [], cols = [], k, info, m, q;
      function cross(v, c) {
        var s = 0.04;
        [[s, 0, 0], [0, s, 0], [0, 0, s]].forEach(function (a) {
          pts.push(v.x - a[0], v.y - a[1], v.z - a[2], v.x + a[0], v.y + a[1], v.z + a[2]);
          cols.push(c[0], c[1], c[2], c[0], c[1], c[2]);
        });
      }
      for (k in sc.byId) {
        info = sc.byId[k];
        info.root.userData.animate && info.root.userData.animate(3);
        info.root.updateMatrixWorld(true);
        m = dockMatrix(info); q = new THREE.Vector3().setFromMatrixPosition(m);
        cross(q, [0.85, 0.2, 0.2]);
        cross(info.root.localToWorld(info.front.clone()), [0.4, 0.4, 0.4]);
        info.root.userData.animate && info.root.userData.animate(0);
      }
      var g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(pts), 3));
      g.setAttribute('color', new THREE.BufferAttribute(new Float32Array(cols), 3));
      sc.dockMarks = new THREE.LineSegments(g, new THREE.LineBasicMaterial({ vertexColors: true, depthTest: false }));
      sc.dockMarks.renderOrder = 9;
      sc.viewer.scene.add(sc.dockMarks);
    }

    function disposeScene() {
      var sc = S.scene;
      if (!sc) return;
      try {
        if (sc.token) { sc.viewer.scene.remove(sc.token); global.TW.dispose(sc.token); }
        Object.keys(sc.byId).forEach(function (k) { var mk = sc.byId[k].mark; sc.viewer.scene.remove(mk); mk.geometry.dispose(); });
        sc.matCur.dispose(); sc.matSel.dispose();
        if (sc.dockMarks) { sc.viewer.scene.remove(sc.dockMarks); sc.dockMarks.geometry.dispose(); sc.dockMarks.material.dispose(); }
        sc.viewer.dispose();
      } catch (e) { /* already gone */ }
      if (sc.canvas.parentNode) sc.canvas.parentNode.removeChild(sc.canvas);
      S.scene = null;
    }

    /* ---- pose: a pure function of (step, p) ---- */
    function dockMatrix(info) {
      var THREE = global.THREE;
      if (info.part) { info.part.updateMatrixWorld(true); return new THREE.Matrix4().multiplyMatrices(info.part.matrixWorld, info.rel); }
      return new THREE.Matrix4().makeTranslation(info.at.x, info.at.y, info.at.z).premultiply(info.root.matrixWorld);
    }
    function frontMatrix(info) {
      var THREE = global.THREE;
      return new THREE.Matrix4().makeTranslation(info.front.x, info.front.y, info.front.z).premultiply(info.root.matrixWorld);
    }
    function arrivalMatrix(info) {
      var THREE = global.THREE;
      var f = info.front.clone(); f.z += 0.4;
      return new THREE.Matrix4().makeTranslation(f.x, f.y, f.z).premultiply(info.root.matrixWorld);
    }
    function decomp(m) { var p = new global.THREE.Vector3(), q = new global.THREE.Quaternion(), s = new global.THREE.Vector3(); m.decompose(p, q, s); return { p: p, q: q }; }
    function lerpPose(a, b, u) { return { p: a.p.clone().lerp(b.p, u), q: a.q.clone().slerp(b.q, u) }; }

    /* the station the plate was last at before step n (null if the plate comes in fresh), and whether step n
       shows the plate at all */
    function shows(st) { return !!st && st.plate !== false; }
    function prevPlateStation(world, n) {
      return n > 0 && shows(world.steps[n - 1]) ? world.steps[n - 1].station : null;
    }
    /* does the mover carry the plate from station a to station b? Only when it can reach both docks. Returns
       0 (no), 1 (its loop left to right) or -1 (right to left) */
    function carryDir(sc, world, a, b) {
      var mv = world.mover, ax = sc.axis;
      if (!mv || !ax || !a || !b || a === b || a === mv || b === mv || !sc.byId[a] || !sc.byId[b]) return 0;
      var pa = sc.byId[a].dockW, pb = sc.byId[b].dockW, tol = 0.02;
      function dist(p) { return Math.sqrt((p.x - ax.x) * (p.x - ax.x) + (p.z - ax.z) * (p.z - ax.z)); }
      if (dist(pa) > ax.reach + tol || dist(pb) > ax.reach + tol) return 0;
      var root = sc.byId[mv].root, la = root.worldToLocal(pa.clone()), lb = root.worldToLocal(pb.clone());
      return Math.atan2(la.x, la.z) <= Math.atan2(lb.x, lb.z) ? 1 : -1;
    }
    /* the mover's loop phase u (0..1) while it carries: reach for the plate (p 0 to P_LEAVE), hold it on the
       travel (P_LEAVE to P_ARRIVE: grip at u 0.19, release at 0.39 of its own loop), go back to rest by p 0.5.
       Right to left runs the 2nd half of its loop (grip at 0.66, release at 0.86). */
    function carryPhase(dir, p) {
      var k = dir < 0 ? [0.53, 0.66, 0.86, 1.0] : [0.03, 0.19, 0.39, 0.5];
      if (p < P_LEAVE) return k[0] + (k[1] - k[0]) * smooth(p / P_LEAVE);
      if (p < P_ARRIVE) return k[1] + (k[2] - k[1]) * seg(p, P_LEAVE, P_ARRIVE);
      return k[2] + (k[3] - k[2]) * smooth(seg(p, P_ARRIVE, 0.5));
    }

    /* a step at the mover itself: it reaches, grips and lifts the plate (its loop from u 0 to U_HOLD) and holds
       it there; the next step lowers and lets go (U_HOLD to 0.5) while the plate goes on to the next station */
    var U_HOLD = 0.3;
    function stationTimes(sc, world, n, p) {
      var steps = world.steps, cur = steps[n].station, prev = n > 0 ? steps[n - 1].station : null, t = {};
      var mv = world.mover;
      if (prev === cur) {
        t[cur] = cur === mv ? 12 * U_HOLD : 6 + 12 * p;
      } else {
        if (cur === mv) t[cur] = 12 * U_HOLD * smooth(seg(p, 0, 0.5));
        else t[cur] = p < P_ARRIVE ? 2.4 * smooth(p / P_ARRIVE) : 2.4 + 3.6 * (p - P_ARRIVE) / (1 - P_ARRIVE);
        if (prev === mv) t[prev] = 12 * (U_HOLD + (0.5 - U_HOLD) * smooth(seg(p, 0, 0.5)));
        else if (prev) t[prev] = 6 + 6 * smooth(seg(p, P_LEAVE, 0.5));
        var dir = shows(steps[n]) ? carryDir(sc, world, prevPlateStation(world, n), cur) : 0;
        if (dir) t[world.mover] = 12 * carryPhase(dir, p);
      }
      return t;
    }

    function pose() {
      var sc = S.scene, world = S.world;
      if (!sc || !world || !world.steps.length) return;
      var n = clamp(S.step, 0, world.steps.length - 1), p = clamp(S.p, 0, 1);
      var times = stationTimes(sc, world, n, p), id, info;
      for (id in sc.byId) {
        info = sc.byId[id];
        sc.viewer.setTime(times[id] !== undefined ? times[id] : 0, [info.root]);
        info.root.updateMatrixWorld(true);
      }
      var steps = world.steps, curId = steps[n].station, prevId = prevPlateStation(world, n);
      var cur = sc.byId[curId], prev = prevId ? sc.byId[prevId] : null, P;
      for (id in sc.byId) {
        info = sc.byId[id];
        info.mark.visible = id === curId || id === S.hl;
        info.mark.material = id === curId ? sc.matCur : sc.matSel;
      }
      if (!cur || !shows(steps[n])) { sc.token.visible = false; sc.viewer.dirty = true; return; }
      sc.token.visible = true;
      var dCur = decomp(dockMatrix(cur));
      if (prevId === curId) {
        P = dCur;
      } else {
        var fCur = decomp(frontMatrix(cur));
        if (p >= P_DOCK) P = dCur;
        else if (p >= P_ARRIVE) P = lerpPose(fCur, dCur, smooth(seg(p, P_ARRIVE, P_DOCK)));
        else {
          var start, fPrev;
          if (prev && prevId === world.mover) {
            /* the plate leaves the mover's gripper straight for this station's front */
            P = lerpPose(decomp(dockMatrix(prev)), fCur, smooth(seg(p, 0.12, P_ARRIVE)));
            sc.token.matrix.compose(P.p, P.q, new global.THREE.Vector3(1, 1, 1));
            sc.token.matrixWorldNeedsUpdate = true;
            sc.viewer.dirty = true;
            return;
          }
          if (prev) {
            fPrev = decomp(frontMatrix(prev));
            start = p < P_LEAVE ? lerpPose(decomp(dockMatrix(prev)), fPrev, smooth(p / P_LEAVE)) : fPrev;
          } else { fPrev = decomp(arrivalMatrix(cur)); start = fPrev; }
          if (p < P_LEAVE) P = start;
          else {
            var u = seg(p, P_LEAVE, P_ARRIVE), dir = prev ? carryDir(sc, world, prevId, curId) : 0;
            if (dir) {
              /* the plate rides the mover's gripper at the middle of the travel */
              var M = decomp(dockMatrix(sc.byId[world.mover]));
              P = u < 0.5 ? lerpPose(fPrev, M, smooth(u * 2)) : lerpPose(M, fCur, smooth(u * 2 - 1));
            } else {
              P = lerpPose(fPrev, fCur, smooth(u));
              P.p.y += Math.sin(Math.PI * u) * 0.08;
            }
          }
        }
      }
      sc.token.matrix.compose(P.p, P.q, new global.THREE.Vector3(1, 1, 1));
      sc.token.matrixWorldNeedsUpdate = true;
      sc.viewer.dirty = true;
    }

    /* for layout checks only: where every dock is, and how far it lies from the mover's first joint */
    function geo() {
      var sc = S.scene, out = { world: S.world && S.world.key, axis: sc && sc.axis, stations: [] };
      if (!sc) return out;
      Object.keys(sc.byId).forEach(function (k) {
        var info = sc.byId[k], d = info.dockW, b = info.root.userData.bounds, r = info.root;
        var corners = [[b.min[0], b.min[2]], [b.max[0], b.min[2]], [b.max[0], b.max[2]], [b.min[0], b.max[2]]].map(function (c) {
          var v = r.localToWorld(new global.THREE.Vector3(c[0], 0, c[1])); return [+v.x.toFixed(3), +v.z.toFixed(3)];
        });
        out.stations.push({ id: k, dock: [+d.x.toFixed(3), +d.y.toFixed(3), +d.z.toFixed(3)], foot: corners,
          dist: sc.axis ? +Math.sqrt(Math.pow(d.x - sc.axis.x, 2) + Math.pow(d.z - sc.axis.z, 2)).toFixed(3) : null });
      });
      return out;
    }

    function render() {
      pose();
      if (S.scene) S.scene.viewer.render();
      updateUI();
    }

    /* ---- UI ---- */
    function updateUI() {
      var w = S.world;
      if (!w) return;
      var n = S.step, st = w.steps[n];
      bPlay.textContent = S.playing ? 'Pause' : 'Play';
      pos.textContent = w.steps.length ? 'Step ' + (n + 1) + ' of ' + w.steps.length : '';
      now.innerHTML = '';
      if (st) {
        var a = el('b', null, displayName(st.station, specById, instById));
        now.appendChild(a); now.appendChild(document.createTextNode('  ' + st.op));
      }
      var items = list.children, i;
      for (i = 0; i < items.length; i++) {
        items[i].classList.toggle('lw-cur', i === n);
        if (i === n) items[i].setAttribute('aria-current', 'step'); else items[i].removeAttribute('aria-current');
        items[i].classList.toggle('lw-hl', !!S.hl && items[i].getAttribute('data-station') === S.hl);
      }
    }
    function highlight(id) { S.hl = id; render(); }

    function renderTabs() {
      tabs.innerHTML = '';
      S.worlds.forEach(function (w) {
        var b = el('button', 'lw-tab', w.title);
        b.type = 'button'; b.setAttribute('role', 'tab');
        b.setAttribute('aria-selected', S.world && S.world.key === w.key ? 'true' : 'false');
        b.addEventListener('click', function () { handle.setWorld(w.key); var on = tabs.querySelector('[aria-selected="true"]'); if (on) on.focus({ preventScroll: true }); });
        tabs.appendChild(b);
      });
    }

    function renderWorldText() {
      var w = S.world;
      lede.textContent = w ? (w.lede || '') : '';
      io.innerHTML = '';
      list.innerHTML = '';
      if (!w) return;
      [['In', w['in']], ['Out', w.out], ['Waste', w.waste]].forEach(function (pair) {
        if (!pair[1]) return;
        var s = el('span'); s.appendChild(document.createTextNode(pair[0] + '  ')); s.appendChild(el('i', null, pair[1]));
        io.appendChild(s);
      });
      w.steps.forEach(function (st, i) {
        var li = el('li', 'lw-step');
        li.tabIndex = 0; li.setAttribute('role', 'button'); li.setAttribute('data-station', st.station);
        li.appendChild(el('span', 'lw-s-n', i + 1));
        var body = el('div');
        var top = el('div');
        top.appendChild(el('span', 'lw-s-inst', displayName(st.station, specById, instById)));
        top.appendChild(el('span', 'lw-s-op', st.op));
        body.appendChild(top);
        body.appendChild(el('code', 'lw-s-call', st.call));
        if (st.twin) body.appendChild(el('div', 'lw-s-twin', st.twin));
        li.appendChild(body);
        li.addEventListener('click', function () { handle.pause(); handle.goto(i); });
        li.addEventListener('keydown', function (e) {
          if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); e.stopPropagation(); handle.pause(); handle.goto(i); }
        });
        list.appendChild(li);
      });
    }

    function settleOf(n) {
      var w = S.world;
      return n > 0 && w.steps[n - 1].station === w.steps[n].station ? SETTLE_SAME : SETTLE;
    }

    /* ---- lifecycle: the viewer lives only while the container is visible ---- */
    function canRun() { return gl && S.visible && !document.hidden && !S.disposed; }
    function ensureScene() {
      if (!canRun() || S.scene || !S.world) return;
      if (S.world.noScene) { showNoGL(S.world); return; }
      try { S.scene = buildScene(S.world); }
      catch (e) {
        /* only a viewer that cannot start means no WebGL at all; anything else costs only this world its 3D */
        S.scene = null;
        if (e && e.noGL) gl = false; else S.world.noScene = true;
        showNoGL(S.world);
        return;
      }
      showStage();
      S.scene.viewer.start();
      render();
    }
    function showNoGL(w) {
      nogl.textContent = gl ? 'The 3D view of this world could not be drawn.' : 'The 3D view needs WebGL.';
      if (stage.parentNode) { root.removeChild(stage); root.removeChild(cap); root.removeChild(ctl); }
      if (!nogl.parentNode) root.insertBefore(nogl, io);
    }
    function showStage() {
      if (!gl || stage.parentNode) return;
      if (nogl.parentNode) root.removeChild(nogl);
      root.insertBefore(stage, io); root.insertBefore(cap, io); root.insertBefore(ctl, io);
    }
    function syncRun() {
      if (canRun()) {
        ensureScene();
        if (S.scene) S.scene.viewer.start();
        if (S.playing) loop();
      } else {
        if (S.scene) S.scene.viewer.stop();
        if (S.raf) { global.cancelAnimationFrame(S.raf); S.raf = 0; }
      }
    }
    function loop() {
      if (S.raf || !S.playing) return;
      S.last = 0;
      S.raf = global.requestAnimationFrame(tick);
    }
    function tick(tNow) {
      S.raf = 0;
      if (!S.playing || !canRun()) return;
      var dt = S.last ? Math.min(0.1, (tNow - S.last) / 1000) : 0;
      S.last = tNow;
      var w = S.world, st = w && w.steps[S.step];
      if (!st) { S.playing = false; updateUI(); return; }
      var secs = Math.max(1, +st.seconds || 6);
      S.p += dt / secs;
      if (S.stepUntil !== null && S.p >= S.stepUntil) { S.p = S.stepUntil; S.stepUntil = null; S.playing = false; }
      else if (S.p >= 1) {
        if (S.step < w.steps.length - 1) { S.step++; S.p -= 1; }
        else { S.p = 1; S.playing = false; }
      }
      render();
      if (S.playing) S.raf = global.requestAnimationFrame(tick);
    }

    var ioObs = null;
    if ('IntersectionObserver' in global) {
      ioObs = new global.IntersectionObserver(function (entries) {
        S.visible = entries.some(function (e) { return e.isIntersecting; });
        syncRun();
      });
      ioObs.observe(root);
    } else { S.visible = true; }
    function onVis() { syncRun(); }
    document.addEventListener('visibilitychange', onVis);

    /* ---- controls ---- */
    bPlay.addEventListener('click', function () { if (S.playing) handle.pause(); else handle.play(); });
    bStep.addEventListener('click', function () { stepOn(); });
    bReset.addEventListener('click', function () { if (!S.world || !S.world.steps.length) return; handle.pause(); S.step = 0; S.p = 0; render(); });
    function stepOn() {
      var w = S.world;
      if (!w || !w.steps.length) return;
      handle.pause();
      if (S.p < settleOf(S.step) - 1e-6) { S.stepUntil = settleOf(S.step); }
      else if (S.step < w.steps.length - 1) { S.step++; S.p = 0; S.stepUntil = settleOf(S.step); }
      else return;
      S.playing = true; render(); loop();
    }
    function onKey(e) {
      var tag = e.target && e.target.tagName;
      if (tag === 'BUTTON' || tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
      if (e.key === ' ' || e.key === 'Spacebar') { e.preventDefault(); if (S.playing) handle.pause(); else handle.play(); }
      else if (e.key === 'ArrowRight') { e.preventDefault(); stepOn(); }
    }
    container.addEventListener('keydown', onKey);

    /* ---- handle ---- */
    var handle = {
      worlds: function () { return S.worlds.map(function (w) { return { key: w.key, title: w.title }; }); },
      setWorld: function (key) {
        var w = null;
        S.worlds.forEach(function (x) { if (x.key === key) w = x; });
        if (!w || w === S.world) return;
        handle.pause();
        disposeScene();
        S.world = w; S.step = 0; S.p = settleOf(0); S.hl = null;
        renderTabs(); renderWorldText();
        ensureScene();
        updateUI();
      },
      goto: function (n, p) {
        var w = S.world;
        if (!w || !w.steps.length) return;
        S.step = clamp(n | 0, 0, w.steps.length - 1);
        S.p = (p === undefined || p === null || isNaN(+p)) ? settleOf(S.step) : clamp(+p, 0, 1);
        S.stepUntil = null;
        render();
      },
      play: function () {
        var w = S.world;
        if (!w || !w.steps.length) return;
        if (S.step >= w.steps.length - 1 && S.p >= 1) { S.step = 0; S.p = 0; }
        S.stepUntil = null; S.playing = true; updateUI(); loop();
      },
      pause: function () {
        S.playing = false; S.stepUntil = null;
        if (S.raf) { global.cancelAnimationFrame(S.raf); S.raf = 0; }
        updateUI();
      },
      dispose: function () {
        if (S.disposed) return;
        handle.pause();
        S.disposed = true;
        if (ioObs) ioObs.disconnect();
        document.removeEventListener('visibilitychange', onVis);
        global.removeEventListener('resize', onResize);
        if (resizeRaf) { global.cancelAnimationFrame(resizeRaf); resizeRaf = 0; }
        container.removeEventListener('keydown', onKey);
        disposeScene();
        if (root.parentNode) root.parentNode.removeChild(root);
        if (style.parentNode) style.parentNode.removeChild(style);
      },
      /* for layout checks only: draw a cross at every dock and front point */
      _dockMarks: function (on) { S.dockMarks = !!on; },
      /* for layout checks only: dock positions and their distance from the mover */
      _geo: function () { return geo(); },
      ready: null
    };

    /* ---- load the worlds ---- */
    handle.ready = getJSON(base + 'index.json').then(function (names) {
      if (!Array.isArray(names)) names = [];
      return Promise.all(names.map(function (n) {
        return getJSON(base + n).then(function (w) { return w; }, function () { return null; });
      }));
    }, function () { return []; }).then(function (ws) {
      S.worlds = ws.filter(function (w) {
        return w && w.key && Array.isArray(w.stations) && Array.isArray(w.steps);
      }).map(function (w) {
        var ok = {};
        w.stations = w.stations.filter(function (s) { return s && specById[s.id]; }).slice(0, MAX_STATIONS);
        w.stations.forEach(function (s) { ok[s.id] = true; });
        w.steps = w.steps.filter(function (s) { return s && ok[s.station]; });
        if (w.mover && !ok[w.mover]) w.mover = null;
        return w;
      }).filter(function (w) { return w.stations.length && w.steps.length; });
      if (S.disposed) return handle;
      renderTabs();
      if (S.worlds.length) handle.setWorld(S.worlds[0].key);
      return handle;
    });

    return handle;
  }

  global.LabWorlds = { mount: mount };
})(this);
