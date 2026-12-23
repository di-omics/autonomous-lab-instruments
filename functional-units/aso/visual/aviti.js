// Benchtop sequencer, 955 x 724 x 749 mm. Black centre column that stands proud, silver side columns, perforated sides.
// build({ side: 'right' | 'left' }) picks the column whose reagent bay opens. Right is the default.
import { THREE, M, paint, glow, slab, rbox, rrect, poly, move, circle, cyl, ring, vent, screw, label, decal, screen, put, group, rig, slide, hinge, anchor, tube, deg } from 'kit';

const W = 0.9515, D = 0.724, H = 0.749; // skin to skin; screw heads bring the width to 955
const zR = -D / 2, zS = 0.256, zW = 0.332, zD = 0.34, zT = D / 2; // rear, silver front, window frame, black door, screen block
const yB = 0.014, yS = 0.255, yT = 0.672, B = 0.2;               // underside, seam between upper and lower fronts, silver top, half width of the black column
const IN = 0.0032; // lower silver doors stop this far inside the skin line
const roofS = (z) => yT - (z < 0.13 ? (z - 0.13) ** 2 / 3.58 : 0);    // silver top falls away to the rear
const roofB = (z) => H - (z - 0.155) ** 2 / 4.4;                      // black roof, one long arc
const curve = (f, a, b, n, dy = 0) => Array.from({ length: n + 1 }, (_, i) => { const z = a + (b - a) * i / n; return [z, f(z) + dy]; });

// panel with its face at zf, outline in world x, y
const face = (g, x0, x1, y0, y1, zf, t, mat, { r = 0.002, bevel = 0.0013, bseg = 3, holes = [], outline = null } = {}) =>
  put(g, slab({ outline: outline ?? move(rrect(x1 - x0, y1 - y0, r), (x0 + x1) / 2, (y0 + y1) / 2), holes, depth: t, bevel, bseg, mat }), 0, 0, zf - t);
// body that runs from x0 to x1, outline in world z, y
const run = (g, x0, x1, outline, mat, { bevel = 0.001, bseg = 2, holes = [] } = {}) => put(g, slab({ outline, holes, depth: x1 - x0, bevel, bseg, axis: 'x', mat }), x0, 0, 0);
// plain box between two corners
const box = (g, x0, x1, y0, y1, z0, z1, mat, r = 0) => put(g, rbox(+(x1 - x0).toFixed(5), +(y1 - y0).toFixed(5), +(z1 - z0).toFixed(5), r, mat, r ? 2 : 0), (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2);
// single thin sheet
const pane = (w, h, mat) => { const o = new THREE.Mesh(new THREE.PlaneGeometry(w, h), mat); o.castShadow = false; o.receiveShadow = true; return o; };

// round push latch, face toward +z
function latch(dark = false) {
  const o = group('latch'), m = dark ? paint('#6d7176', { r: 0.18, m: 1 }) : M.steel;
  put(o, ring(0.0138, 0.0093, 0.0042, m, { bevel: 0.0019, seg: 44 }), 0, 0, 0, Math.PI / 2);
  put(o, cyl(0.0088, 0.0066, m, { axis: 'z', bevel: 0.0021, seg: 40 }), 0, 0, 0);
  put(o, rbox(0.0015, 0.0062, 0.0004, 0, M.void), 0, 0, 0.0067);
  return o;
}

// Lower door: front skin, a rear layer with a finger notch in one side edge
function doorSkin(g, x0, x1, y0, y1, zf, mat, notch, dark) {
  face(g, x0, x1, y0, y1, zf, 0.0078, mat, { r: 0.002, bevel: 0.0013 });
  const n = 0.009, a = y1 - 0.114, b = y1 - 0.04, z = zf - 0.0079, o = notch > 0
    ? [[x0, y0, 0.002], [x1, y0, 0.002], [x1, a, 0.001], [x1 - n, a + 0.006, 0.004], [x1 - n, b - 0.006, 0.004], [x1, b, 0.001], [x1, y1, 0.002], [x0, y1, 0.002]]
    : [[x0, y0, 0.002], [x1, y0, 0.002], [x1, y1, 0.002], [x0, y1, 0.002], [x0, b, 0.001], [x0 + n, b - 0.006, 0.004], [x0 + n, a + 0.006, 0.004], [x0, a, 0.001]];
  face(g, 0, 0, 0, 0, z, 0.006, mat, { outline: poly(o), bevel: 0.0004, bseg: 1 });
  put(g, latch(dark), (x0 + x1) / 2, y1 - 0.0215, zf + 0.0001);
}

// fine staggered holes on the side panels, drawn once and used on both sides
let perfPrint = null;
const PW = 0.546, PH = 0.606, pz0 = 0.2165, py1 = 0.6415;
function perforation(mirror) {
  if (!perfPrint) perfPrint = decal(PW, PH, (x, w, h) => {
    const R = 1.26, p = 4.7, q = p * 0.866, cols = Math.floor((w - 4) / q);
    for (const pass of [0, 1]) {
      x.beginPath();
      for (let j = 0; j <= cols; j++) for (let i = 0; i <= h / p; i++) {
        const u = 2.2 + j * q, v = 2.2 + (i + (j & 1) / 2) * p; if (v > h - 1.8) continue;
        const z = pz0 - u / 1000, y = py1 - v / 1000; if (y > roofS(z) - 0.0055 - (0.016 + 0.014 * (z - zR) / (zS - zR))) continue;
        if (pass) { x.moveTo(u + R * Math.cos(0.5), v + R * Math.sin(0.5)); x.arc(u, v, R, 0.5, Math.PI - 0.5); } else { x.moveTo(u + R, v); x.arc(u, v, R, 0, 7); }
      }
      if (pass) { x.strokeStyle = 'rgba(214,218,221,0.75)'; x.lineWidth = 0.3; x.stroke(); } else { x.fillStyle = '#141518'; x.fill(); }
    }
  }, { px: 3.8, r: 0.6 });
  const o = perfPrint.clone(); if (mirror) { const t = o.geometry = o.geometry.clone(), uv = t.attributes.uv; for (let i = 0; i < uv.count; i++) uv.setX(i, 1 - uv.getX(i)); }
  return o;
}

// calm two-sided run screen
function ui(x, w, h) {
  const bg = x.createLinearGradient(0, 0, 0, h); bg.addColorStop(0, '#0b0e10'); bg.addColorStop(1, '#050607'); x.fillStyle = bg; x.fillRect(0, 0, w, h);
  x.lineCap = 'round';
  for (const [cx, name, word, f] of [[w * 0.29, 'A', 'Ready', 1], [w * 0.71, 'B', 'Running', 0.62]]) {
    x.lineWidth = 2.6; x.strokeStyle = '#20282b'; x.beginPath(); x.arc(cx, h * 0.45, 50, 0, 2 * Math.PI); x.stroke();
    x.strokeStyle = f === 1 ? '#8ee8bd' : '#e9f2ef'; x.beginPath(); x.arc(cx, h * 0.45, 50, -Math.PI / 2, -Math.PI / 2 + 2 * Math.PI * f * 0.9999); x.stroke();
    x.textAlign = 'center'; x.fillStyle = '#f0f5f3'; x.font = '300 36px "Helvetica Neue", Helvetica, Arial'; x.fillText(name, cx, h * 0.45 + 1.5);
    x.fillStyle = '#93a09d'; x.font = '400 10.5px "Helvetica Neue", Helvetica, Arial'; x.fillText(word, cx, h * 0.45 + 70);
  }
  x.fillStyle = '#1b2225'; x.fillRect(w / 2 - 0.3, h * 0.2, 0.6, h * 0.56);
  x.fillStyle = '#2a3337'; x.beginPath(); x.roundRect(w / 2 - 16, h - 14, 32, 2.2, 1.1); x.fill();
}

// bench cable pass-through, so that the cord has an honest end
function grommet(g, x, z, r = 0.02) { put(g, ring(r, r - 0.0055, 0.0024, M.charcoal, { seg: 36 }), x, 0, z); put(g, cyl(r - 0.0053, 0.0012, M.black, { bevel: 0, seg: 36 }), x, 0, z); }

// plate nest with finger gaps at both short ends
function nest(g, mat, w = 0.152, d = 0.106) {
  const a = 0.018, n = 0.0165, o = [];
  for (const [x, z, r] of [[-w / 2, -d / 2, 0.005], [w / 2, -d / 2, 0.005], [w / 2, -a, 0.003], [w / 2 - n, -a, 0.003], [w / 2 - n, a, 0.003], [w / 2, a, 0.003], [w / 2, d / 2, 0.005], [-w / 2, d / 2, 0.005], [-w / 2, a, 0.003], [-w / 2 + n, a, 0.003], [-w / 2 + n, -a, 0.003], [-w / 2, -a, 0.003]]) o.push([x, z, r]);
  put(g, slab({ outline: poly(o), holes: [rrect(0.086, 0.052, 0.006)], depth: 0.005, bevel: 0.0007, axis: 'y', mat }), 0, -0.005, 0);
  const ax = 0.0646, az = 0.0435, t = 0.0024, l = 0.013;
  for (const sx of [-1, 1]) for (const sz of [-1, 1]) put(g, slab({ outline: poly([[ax - l, az], [ax, az], [ax, az - l], [ax + t, az - l], [ax + t, az + t, 0.002], [ax - l, az + t]].map(([x, z, r]) => [sx * x, sz * z, r])), depth: 0.0068, bevel: 0.0005, bseg: 1, axis: 'y', mat: M.anodBlack }), 0, -0.0002, 0);
}

export function build({ side = 'right' } = {}) {
  const g = rig(group('aviti')), S = side === 'left' ? -1 : 1;
  const silver = paint('#ced2d5', { r: 0.34, m: 0.88, brush: 'x', name: 'avitiSilver' }), silverSide = paint('#c6cacd', { r: 0.4, m: 0.88, brush: 'z', name: 'avitiSide' });
  const blk = paint('#141517', { r: 0.38, grain: 0.22, name: 'avitiBlack' }), blk2 = paint('#1b1c1e', { r: 0.44, grain: 0.3, name: 'avitiBlack2' });

  // feet and base plate
  for (const s of [-1, 1]) { for (const z of [zS - 0.05, zR + 0.05]) put(g, cyl(0.019, 0.0125, M.rubber), s * (W / 2 - 0.05), 0, z); put(g, cyl(0.019, 0.0125, M.rubber), s * 0.14, 0, zW - 0.045); }
  box(g, -W / 2 + 0.008, W / 2 - 0.008, 0.0115, 0.0165, zR + 0.008, zS - 0.052, M.black);
  box(g, -B + 0.006, B - 0.006, 0.0115, 0.0165, zS - 0.06, zD - 0.02, M.black);

  /* ---- silver side columns */
  for (const s of [-1, 1]) {
    const X = (a, b) => s > 0 ? [a, b] : [-b, -a], [x0, x1] = X(B + 0.0015, W / 2), open = s === S;
    // dark chassis behind the skins
    run(g, ...X(0.2055, 0.4705), [[zR + 0.0065, 0.262], [0.238, 0.262], [0.238, roofS(0.238) - 0.0085], ...curve(roofS, 0.13, zR + 0.0065, 8, -0.0085)], M.black, { bevel: 0 });
    if (!open) box(g, ...X(0.2055, 0.4705), 0.018, 0.262, zR + 0.0065, 0.238, M.black);
    else { box(g, ...X(0.2055, 0.4705), 0.018, 0.262, zR + 0.0065, -0.082, M.black); for (const q of [[0.2055, 0.2085], [0.4675, 0.4705]]) run(g, ...X(...q), [[-0.083, 0.018], [0.196, 0.018], [0.196, 0.0585], [0.236, 0.0585], [0.236, 0.262], [-0.083, 0.262]], M.black, { bevel: 0 }); } // low front corner is cut away: the door's lower edge swings through it
    // curved top sheet, side panel under it
    run(g, x0, x1, poly([...curve(roofS, zR, 0.13, 14, -0.0042), [zS, yT - 0.0042], [zS, yT, 0.0026], ...curve(roofS, 0.13, zR, 14)]), silver, { bevel: 0.0018, bseg: 3 });
    const xo = s > 0 ? [W / 2 - 0.0026, W / 2] : [-W / 2, -W / 2 + 0.0026];
    run(g, ...xo, [[zR + 0.0035, yB], [0.2402, yB], [0.2402, yT - 0.0056], ...curve(roofS, 0.13, zR + 0.0035, 14, -0.0056)], silverSide, { bevel: 0.0008 });
    put(g, perforation(s < 0), s * (W / 2 + 0.0004), py1 - PH / 2, pz0 - PW / 2, 0, s * Math.PI / 2, 0);
    for (const [y, z] of [[0.026, 0.2275], [0.026, zR + 0.016], [0.646, 0.2275], [roofS(zR) - 0.022, zR + 0.016]]) put(g, screw(0.0028, M.darkSteel), s * (W / 2 + 0.0001), y, z, 0, s * Math.PI / 2, 0);
    put(g, rbox(0.0016, 0.0125, 0.0105, 0.0006, M.black, 1), s * (W / 2 + 0.0008), 0.604, 0.004);
    // tall upper front with a tapered light slit
    const xc = s * 0.247, a = 0.451, b = 0.623;
    face(g, x0, x1, yS + 0.0007, yT - 0.0056, zS, 0.0142, silver, { holes: [poly([[xc - 0.0029, a, 0.0026], [xc + 0.0029, a, 0.0026], [xc + 0.0011, b, 0.001], [xc - 0.0011, b, 0.001]])] });
    put(g, screen(0.0064, b - a + 0.002, (c, w, h) => { const q = c.createLinearGradient(0, 0, 0, h); q.addColorStop(0, '#04140d'); q.addColorStop(0.18, '#0c3d29'); q.addColorStop(0.5, '#46c795'); q.addColorStop(0.8, '#a9f7d2'); q.addColorStop(1, '#e2fff1'); c.fillStyle = q; c.fillRect(0, 0, w, h); }, { level: 2.4, px: 4, name: 'slit' }), xc, (a + b) / 2, zS - 0.0016);
    // lower door, fixed on the far side
    if (!open) doorSkin(g, ...X(B + 0.0015, W / 2 - IN), yB, yS - 0.0007, zS, silver, s, false);
    // fixed corner strip beside the door, so that the door can swing clear of the side panel; cut back where the finger notch is
    for (const [ya, yb] of [[yB, yS - 0.1147], [yS - 0.0407, yS - 0.0007]]) box(g, ...X(W / 2 - 0.0026, W / 2), ya, yb, 0.2409, 0.2557, silver, 0.0007);
    box(g, ...X(W / 2 - 0.0024, W / 2 - 0.0007), yB + 0.001, yS - 0.002, 0.2385, 0.2415, M.black);
    // inner black frame behind the door
    if (!open) face(g, ...X(0.206, 0.473), 0.05, 0.2535, 0.2396, 0.004, M.black, { bevel: 0 });
  }

  /* ---- reagent bay: frame, white liner, rails, sippers */
  const xb = S * 0.3395, bay = group('bay'); put(g, bay, xb, 0, 0);
  const oy0 = 0.059, oy1 = 0.224, ow = 0.086, zf = 0.2396;
  face(bay, -0.1335, 0.1335, 0.0535, 0.2535, zf, 0.005, blk2, { r: 0.001, bevel: 0.0005, bseg: 1, holes: [move(rrect(ow * 2, oy1 - oy0, 0.009), 0, (oy0 + oy1) / 2), ...[-1, 1].map((s) => move(rrect(0.0046, 0.082, 0.0016), s * 0.1085, 0.0958)), move(circle(0.0062), 0, 0.2395), move(rrect(0.024, 0.0095, 0.001), S * -0.094, 0.2425)] });
  // soft gasket around the opening
  put(bay, slab({ outline: rrect(ow * 2 + 0.011, oy1 - oy0 + 0.011, 0.0135), holes: [rrect(ow * 2 + 0.004, oy1 - oy0 + 0.004, 0.011)], depth: 0.0011, bevel: 0.0005, bseg: 2, mat: M.rubber }), 0, (oy0 + oy1) / 2, zf);
  put(bay, cyl(0.0032, 0.003, M.steel, { axis: 'z' }), 0, 0.2395, zf - 0.0045); put(bay, rbox(0.0092, 0.003, 0.002, 0.0006, M.psWhite, 1), S * -0.094, 0.2425, zf - 0.0062); put(bay, cyl(0.0048, 0.0012, M.black, { axis: 'z' }), S * 0.09, 0.2405, zf);
  const wall = paint('#e6e9ea', { r: 0.4, coat: 0.4, name: 'avitiLiner' }), zb = -0.076;
  box(bay, -ow - 0.002, ow + 0.002, oy0 - 0.0035, oy0 - 0.0005, zb, zf - 0.0052, wall); box(bay, -ow - 0.002, ow + 0.002, oy1 + 0.0005, oy1 + 0.0035, zb, zf - 0.0052, wall);
  for (const s of [-1, 1]) box(bay, s * (ow + 0.002) - 0.0015, s * (ow + 0.002) + 0.0015, oy0 - 0.0005, oy1 + 0.0005, zb, zf - 0.0052, wall);
  box(bay, -ow - 0.002, ow + 0.002, oy0 - 0.0005, oy1 + 0.0005, zb - 0.002, zb, wall);
  put(bay, rbox(0.13, 0.0022, 0.005, 0.0006, glow('#f4fbff', 3.2), 1), 0, oy1 - 0.0012, zf - 0.016);
  for (const s of [-1, 1]) { put(bay, rbox(0.009, 0.0065, 0.296, 0.0008, M.steel, 1), s * 0.058, oy0 + 0.0031, 0.078); put(bay, rbox(0.014, 0.007, 0.03, 0.001, M.darkSteel, 1), s * 0.058, oy0 + 0.0036, 0.215); }
  // sipper head above the cartridge
  put(bay, rbox(0.142, 0.036, 0.09, 0.004, M.grey1), 0, oy1 - 0.0195, 0.138); put(bay, rbox(0.118, 0.008, 0.066, 0.0015, M.grey3), 0, oy1 - 0.0412, 0.138);
  for (let i = 0; i < 10; i++) put(bay, cyl(0.0011, 0.034, M.steel, { bevel: 0, seg: 10 }), -0.045 + (i % 5) * 0.0225, oy1 - 0.0785, i < 5 ? 0.124 : 0.152);

  // tray on two arms, 200 mm of travel
  const tray = group('tray'), ty = 0.0835; put(g, tray, xb, ty, 0.171);
  nest(tray, M.aluSatin);
  for (const s of [-1, 1]) { put(tray, rbox(0.0105, 0.0085, 0.262, 0.001, M.anodBlack, 1), s * 0.058, -0.0095, -0.087); put(tray, rbox(0.004, 0.0034, 0.25, 0.0008, M.steel, 1), s * 0.0655, -0.0095, -0.088); }
  put(tray, rbox(0.06, 0.0095, 0.0065, 0.0024, M.anodBlack), 0, -0.0062, 0.0552);
  slide(g, 'tray', tray, 'z', 0, 0.2); anchor(g, 'load', tray, 0, 0.0002, 0);

  // the door drops down on a hinge line above its lower edge, like an oven door
  const door = group('door'), yp = 0.052, zp = 0.2412; put(g, door, 0, yp, zp);
  const dw = group('doorBody'); put(door, dw, 0, -yp, -zp);
  const [dx0, dx1] = S > 0 ? [B + 0.0015, W / 2 - IN] : [-W / 2 + IN, -B - 0.0015];
  doorSkin(dw, dx0, dx1, yB, yS - 0.0007, zS, silver, S, false);
  // black inner pan with slots and a catch
  put(dw, slab({ outline: move(rrect(0.254, 0.188, 0.004), xb, 0.1535), holes: [[-0.07, 0.228], [0, 0.231], [0.06, 0.228]].map(([x, y], i) => move(rrect(i === 1 ? 0.016 : 0.01, 0.0036, 0.0016), xb + x, y)), depth: 0.0011, bevel: 0.0004, bseg: 1, mat: blk2 }), 0, 0, 0.2409);
  const cat = slab({ outline: rrect(0.016, 0.0125, 0.002), holes: [rrect(0.0118, 0.0083, 0.0012)], depth: 0.0022, bevel: 0.0005, bseg: 1, axis: 'y', mat: M.steel }); put(dw, cat, xb - S * 0.094, 0.2412, 0.2348);
  for (const s of [-1, 1]) { // curved stays run through slots in the frame
    const ro = 0.079, ri = 0.067, n = 16, o = []; for (let i = 0; i <= n; i++) { const a = 1.66 * i / n; o.push([-ro * Math.sin(a), ro * Math.cos(a)]); } for (let i = n; i >= 0; i--) { const a = 1.66 * i / n; o.push([-ri * Math.sin(a), ri * Math.cos(a)]); }
    put(door, slab({ outline: o, depth: 0.0022, bevel: 0.0004, bseg: 1, axis: 'x', mat: M.darkSteel }), xb + s * 0.1085 - 0.0011, 0, 0);
  }
  hinge(g, 'door', door, 'x', 0, deg(95));

  /* ---- black centre column */
  const cx = B - 0.006;
  box(g, -cx, cx, 0.018, 0.284, zR + 0.0065, 0.317, M.black);
  run(g, -cx, cx, [[zR + 0.0065, 0.28], [0.128, 0.28], [0.128, 0.48], [0.345, 0.48], [0.345, roofB(0.345) - 0.02], ...curve(roofB, 0.24, zR + 0.0065, 8, -0.012)], M.black, { bevel: 0 });
  // side covers in front of the silver, roof cap above it
  for (const s of [-1, 1]) run(g, ...(s > 0 ? [B - 0.003, B] : [-B, -B + 0.003]), [[0.2, yB], [0.3172, yB], [0.3172, 0.6548], [0.2, 0.6548]], blk2, { bevel: 0.0009 });
  run(g, -B, B, poly([[zR, 0.585], [0.24, 0.585], [0.24, 0.6562], [0.3172, 0.6562], [0.3172, roofB(0.3172), 0.001], ...curve(roofB, 0.3, zR + 0.004, 24), [zR, roofB(zR), 0.004]]), blk2, { bevel: 0.0035, bseg: 4 });
  // screen block, 30 mm proud of the window below
  const sy0 = 0.4685, sy1 = 0.7405, sc = (sy0 + sy1) / 2;
  face(g, -B, B, sy0, sy1, zT, 0.0434, blk, { r: 0.0035, bevel: 0.0026, bseg: 4, holes: [move(rrect(0.368, 0.238, 0.0085), 0, sc)] });
  put(g, screen(0.3685, 0.2385, ui, { level: 0.95, px: 5, name: 'ui' }), 0, sc, zT - 0.0022);
  // window frame with smoked glass, instrument name below
  const wy0 = 0.3035, wy1 = 0.4605, wc = (wy0 + wy1) / 2;
  face(g, -B, B, yS + 0.0007, sy0 - 0.0014, zW, 0.0134, blk, { r: 0.002, bevel: 0.0014, holes: [move(rrect(0.312, wy1 - wy0, [0.011, 0.011, 0.004, 0.004]), 0, wc)] });
  put(g, pane(0.3118, wy1 - wy0 - 0.0002, M.smokeDark), 0, wc, zW - 0.0032);
  put(g, label('AVITI', { size: 0.0222, color: '#cfd2d4', weight: 400, track: 0.11 }), 0.0012, 0.2795, zW + 0.0004);
  // flow cell stages behind the glass
  const ch = group('chamber'); put(g, ch, 0, 0, 0); const lin = paint('#dfe3e5', { r: 0.5, name: 'avitiChamber' });
  box(ch, -0.168, 0.168, 0.2975, 0.3005, 0.13, 0.3182, lin); box(ch, -0.168, 0.168, 0.466, 0.469, 0.13, 0.3182, lin); box(ch, -0.168, 0.168, 0.3005, 0.466, 0.1295, 0.132, lin); for (const s of [-1, 1]) box(ch, s * 0.168 - 0.0015, s * 0.168 + 0.0015, 0.2975, 0.469, 0.13, 0.3182, lin);
  put(ch, rbox(0.25, 0.128, 0.02, 0.01, M.white), 0, 0.402, 0.143); put(ch, rbox(0.29, 0.003, 0.008, 0.001, glow('#eefaff', 4), 1), 0, 0.4635, 0.306);
  put(ch, rbox(0.204, 0.046, 0.11, 0.006, M.black), 0, 0.3235, 0.235);
  for (const s of [-1, 1]) box(g, s * 0.182 - 0.0115, s * 0.182 + 0.0115, 0.283, 0.481, 0.127, 0.317, M.black); // keeps the side seams dark
  for (const s of [-1, 1]) { const st = group('stage'); put(ch, st, s * 0.049, 0.3465, 0.244);
    put(st, rbox(0.09, 0.007, 0.094, 0.0018, M.aluSatin), 0, 0.0035, 0); put(st, rbox(0.036, 0.003, 0.058, 0.0012, M.black, 1), 0, 0.0078, -0.004); put(st, rbox(0.026, 0.0012, 0.044, 0.0005, M.blackGloss, 1), 0, 0.0096, -0.004);
    for (const q of [-1, 1]) put(st, rbox(0.016, 0.005, 0.02, 0.0014, M.steel), q * 0.032, 0.0092, 0.028); put(st, rbox(0.04, 0.034, 0.004, 0.002, M.grey1), 0, -0.018, 0.0492); }
  // black lower door
  doorSkin(g, -B, B, yB, yS - 0.0007, zD, blk, 1, true);
  face(g, -B + 0.001, B - 0.001, yB + 0.001, yS - 0.0015, 0.3254, 0.0066, M.black, { bevel: 0 });

  /* ---- rear: service panel, two fan grilles, mains inlet and cable */
  const ry = roofS(zR) - 0.0062, rk = roofB(zR) - 0.0055;
  put(g, slab({ outline: poly([[-W / 2 + 0.002, yB], [W / 2 - 0.002, yB], [W / 2 - 0.002, ry], [B, ry], [B, 0.5835], [-B, 0.5835], [-B, ry], [-W / 2 + 0.002, ry]], 0.001), holes: [-0.3, 0.3].map((x) => move(rrect(0.194, 0.194, 0.002), x, 0.42)), depth: 0.0026, bevel: 0.0007, bseg: 1, mat: M.grey3 }), 0, 0, zR + 0.0002);
  for (const x of [-0.3, 0.3]) { const v = vent(0.2, 0.2, { cols: 2, rows: 18, slotH: 0.0056, mat: M.grey3 }); put(g, v, x, 0.42, zR - 0.0016, 0, Math.PI, 0); }
  put(g, rbox(0.05, 0.03, 0.004, 0.002, M.black), 0.14, 0.09, zR - 0.0015); put(g, rbox(0.026, 0.021, 0.018, 0.003, M.rubber), 0.14, 0.09, zR - 0.0115); for (const x of [0.05, 0.075]) put(g, rbox(0.017, 0.0145, 0.003, 0.001, M.steel, 1), x, 0.09, zR - 0.001);
  put(g, cyl(0.0062, 0.014, M.rubber), 0.14, 0.0665, zR - 0.0125); put(g, tube([[0.14, 0.078, zR - 0.0125], [0.14, 0.064, zR - 0.013], [0.14, 0.04, zR - 0.0215], [0.14, 0.016, zR - 0.0278], [0.14, 0.0005, zR - 0.028]], 0.0042, M.rubber), 0, 0, 0); grommet(g, 0.14, zR - 0.028); // angled plug: the cord stays within 50 mm of the back
  return g;
}
