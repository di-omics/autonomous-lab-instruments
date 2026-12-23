// Automated plate incubator, floor standing, 760 x 760 x 1230 mm. White cabinet, grey grip edge, grey control column,
// robot gate in the right side wall with the plate at 1.000 m, and a lit chamber with ten plate stackers behind it.
// Parts: gate, shovel, carousel, and door (the front user door, for a look inside).
import { M, paint, glow, slab, rbox, rrect, move, cyl, screw, label, screen, put, group, rig, slide, hinge, anchor, tube } from 'kit';
import { panel, tray, bake } from '_sheetmetal';

const rc = (x0, x1, y0, y1, r = 0) => move(rrect(x1 - x0, y1 - y0, r), (x0 + x1) / 2, (y0 + y1) / 2);
const box = (p, x, y, z, r, mat, seg = 2) => put(p, rbox(+(x[1] - x[0]).toFixed(5), +(y[1] - y[0]).toFixed(5), +(z[1] - z[0]).toFixed(5), r, mat, seg), (x[0] + x[1]) / 2, (y[0] + y[1]) / 2, (z[0] + z[1]) / 2);

// three calm trend curves, dark background
function trends(x, W, H) {
  const bg = x.createLinearGradient(0, 0, 0, H); bg.addColorStop(0, '#0e1822'); bg.addColorStop(1, '#0a1119'); x.fillStyle = bg; x.fillRect(0, 0, W, H);
  const ch = [['°C', (u) => 0.60 - 0.34 * Math.exp(-u * 5.5) + 0.035 * Math.sin(u * 6.5 + 1)], ['% rH', (u) => 0.42 + 0.17 * u + 0.05 * Math.sin(u * 5 + 0.4) + 0.02 * Math.sin(u * 11)], ['% CO₂', (u) => 0.62 - 0.22 * Math.exp(-((u - 0.34) ** 2) / 0.012) * 0.8 + 0.02 * Math.sin(u * 8)]];
  const x0 = 13, x1 = W - 6, ph = 41, gap = 10.5;
  ch.forEach(([name, f], i) => {
    const y0 = 9.5 + i * (ph + gap), y1 = y0 + ph; x.strokeStyle = 'rgba(180,215,235,.13)'; x.lineWidth = 0.22;
    for (let k = 0; k <= 4; k++) { const y = y0 + ph * k / 4; x.beginPath(); x.moveTo(x0, y); x.lineTo(x1, y); x.stroke(); }
    for (let k = 0; k <= 6; k++) { const a = x0 + (x1 - x0) * k / 6; x.beginPath(); x.moveTo(a, y0); x.lineTo(a, y1); x.stroke(); }
    x.beginPath(); for (let k = 0; k <= 90; k++) { const u = k / 90, a = x0 + (x1 - x0) * u, b = y1 - f(u) * ph; k ? x.lineTo(a, b) : x.moveTo(a, b); }
    x.strokeStyle = '#9be6ff'; x.lineWidth = 0.85; x.lineJoin = 'round'; x.stroke(); x.lineTo(x1, y1); x.lineTo(x0, y1); x.closePath();
    const gr = x.createLinearGradient(0, y0 + ph * 0.3, 0, y1); gr.addColorStop(0, 'rgba(86,196,238,.78)'); gr.addColorStop(1, 'rgba(86,196,238,.30)'); x.fillStyle = gr; x.fill();
    x.fillStyle = '#b9cbd6'; x.font = '4.1px "Helvetica Neue", Helvetica, Arial'; x.textAlign = 'left'; x.fillText(name, x0, y0 - 4);
  });
  for (let i = 0; i < 3; i++) { x.fillStyle = i ? 'rgba(170,200,215,.28)' : '#8fdcf7'; x.beginPath(); x.roundRect(W / 2 - 17 + i * 12, H - 9.2, 9, 2.2, 1.1); x.fill(); }
}

// red seven segment readout, three rows, the lowest quarter stays dark as on the real unit
function readout(x, W, H) {
  const bg = x.createLinearGradient(0, 0, 0, H); bg.addColorStop(0, '#2a0709'); bg.addColorStop(0.72, '#230608'); bg.addColorStop(1, '#100405'); x.fillStyle = bg; x.fillRect(0, 0, W, H);
  const on = { '-':'g', 0: 'abcdef', 1: 'bc', 2: 'abged', 3: 'abgcd', 4: 'fgbc', 5: 'afgcd', 6: 'afgedc', 7: 'abc', 8: 'abcdefg', 9: 'abcdfg' }, w = 12.2, h = 23, t = 3.3;
  const S = { a: [0, 0, 1], d: [0, h, 1], g: [0, h / 2, 1], f: [0, 0, 0], b: [w, 0, 0], e: [0, h / 2, 0], c: [w, h / 2, 0] };
  const digit = (n, X, Y) => {
    for (const s of on[n]) { const [a, b, hz] = S[s], L = hz ? w : h / 2, g = 0.75; x.save(); x.translate(X + a, Y + b); if (!hz) x.rotate(Math.PI / 2); x.beginPath(); x.moveTo(g, 0); x.lineTo(g + t / 2, -t / 2); x.lineTo(L - g - t / 2, -t / 2); x.lineTo(L - g, 0); x.lineTo(L - g - t / 2, t / 2); x.lineTo(g + t / 2, t / 2); x.closePath(); x.fill(); x.restore(); }
  };
  x.save(); x.transform(1, 0, -0.075, 1, 4.2, 0); x.shadowColor = '#ff1c1c'; x.shadowBlur = 15; x.fillStyle = '#ff5a50';
  ['--', '--', '--'].forEach((s, r) => { const Y = 11 + r * 41.5; let X = W - 20; for (const c of [...s].reverse()) { if (c === '.') { x.beginPath(); x.arc(X + w + 2.2, Y + h + 0.2, 1.7, 0, 7); x.fill(); X -= 1.6; } else { digit(c, X, Y); X -= w + 7.4; } } });
  x.restore();
}

export function build({ light = 1 } = {}) {
  const g = rig(group('stx220')), b = group('cabinet');
  const shell = M.white, doorW = paint('#eff0f0', { r: 0.36, coat: 0.25, coatR: 0.14, grain: 0.15, name: 'stxDoor' }), colG = paint('#d1d3d4', { r: 0.4, grain: 0.25, name: 'stxColumn' }), grip = paint('#a2a4a6', { r: 0.4, grain: 0.25, name: 'stxGrip' }), baseG = paint('#989b9d', { r: 0.42, grain: 0.3, name: 'stxBase' });
  const inox = paint('#c4c7c9', { r: 0.27, m: 1, brush: 'y', name: 'stxInox' }), inoxX = paint('#cbcdcf', { r: 0.24, m: 1, brush: 'x', name: 'stxInoxX' }), liner = paint('#f3f1ec', { r: 0.55, name: 'stxLiner' }), cap = paint('#d3d6d8', { r: 0.36, name: 'stxScrew' });
  liner.emissive.set('#fff0dc'); liner.emissiveIntensity = 0.3 * light; // lit walls also where no light is traced
  // planes: carcass front edge, door face, column face, seam between lower cabinet and door, door top
  const ZS = 0.2845, ZD = 0.348, ZF = 0.38, ZB = 0.2877, Y0 = 0.0735, YS = 0.3755, YD = 0.3805, YP = 1.2105, YT = 1.2185, X = 0.38;
  // robot gate: centre along z, plate height above the floor, opening
  const zg = 0.2, yp = 1.0, gz = [zg - 0.062, zg + 0.062], gy = [0.982, 1.062], grow = (d, r) => rc(gz[0] - d, gz[1] + d, gy[0] - d, gy[1] + d, r);

  /* base frame on levelling feet */
  for (const x of [-0.325, 0.325]) for (const z of [-0.285, 0.296]) { put(b, cyl(0.024, 0.0085, M.charcoal, { bevel: 0.002, seg: 28 }), x, 0, z); put(b, cyl(0.0065, 0.026, M.steel, { seg: 14, bevel: 0 }), x, 0.007, z); put(b, cyl(0.011, 0.005, M.steel, { seg: 6, bevel: 0.0006 }), x, 0.009, z); }
  put(b, slab({ outline: rc(-0.372, 0.372, -0.332, 0.341, 0.003), holes: [rc(-0.342, 0.342, -0.302, 0.311)], depth: 0.0595, bevel: 0.0018, axis: 'y', mat: baseG }), 0, 0.013, 0);
  box(b, [-0.372, 0.372], [0.0735, 0.0755], [-0.374, 0.286], 0, M.grey2);

  /* inner chassis and dark strips just behind every seam. The chamber inside stays hollow */
  const wall = [0.076, 1.2092];
  box(b, [-0.3715, -0.351], wall, [-0.3715, 0.279], 0, M.charcoal); box(b, [-0.351, 0.351], wall, [-0.3715, -0.351], 0, M.charcoal);
  put(b, panel(rc(-0.3715, 0.279, ...wall), [grow(0.002, 0.004)], 0.0205, { front: 0, hole: 0 }, M.charcoal, 'x'), 0.351, 0, 0);
  box(b, [-0.351, 0.351], [1.187, 1.2092], [-0.351, 0.279], 0, M.charcoal); box(b, [-0.351, 0.351], [0.37, 0.404], [-0.351, 0.279], 0, M.charcoal); box(b, [-0.351, 0.351], [0.076, 0.37], [0.255, 0.284], 0, M.black);
  box(b, [-0.3783, 0.3783], [0.3765, 0.3795], [-0.3783, 0.2835], 0, M.void); box(b, [-0.3783, 0.3783], [1.2094, 1.2138], [-0.3783, 0.2825], 0, M.void);
  box(b, [-0.3735, 0.3725], [0.3745, 0.3788], [0.288, ZD - 0.0045], 0, M.void); box(b, [0.209, 0.3445], [0.3745, 0.3788], [ZD - 0.006, ZF - 0.005], 0, M.void);

  /* skins: sides, rear, top cap */
  const low = rc(-0.3785, ZS, Y0, 0.3768, 0.0015), up = rc(-0.3785, ZS, 0.3792, YP, 0.0015);
  put(b, slab({ outline: low, depth: 0.008, bevel: 0.001, axis: 'x', mat: shell }), -X, 0, 0); put(b, slab({ outline: low, depth: 0.008, bevel: 0.001, axis: 'x', mat: shell }), X - 0.008, 0, 0);
  put(b, slab({ outline: up, depth: 0.008, bevel: 0.001, axis: 'x', mat: shell }), -X, 0, 0); put(b, panel(up, [grow(0.002, 0.004)], 0.008, { front: 0.001, hole: 0 }, shell, 'x'), X - 0.008, 0, 0);
  put(b, slab({ outline: rc(-0.3705, 0.3705, 0.3792, YP, 0.0015), depth: 0.0075, bevel: 0.001, mat: shell }), 0, 0, -X);
  box(b, [-X, X], [1.2125, 1.2275], [-X, ZS], 0.0022, shell, 3);
  // fridge style hinge plate over the door's top right corner
  put(b, slab({ outline: rc(0.304, 0.3796, 0.232, 0.3335, [0.003, 0.003, 0.012, 0.004]), depth: 0.0026, bevel: 0.0007, axis: 'y', mat: shell }), 0, 1.2277, 0); for (const [x, z] of [[0.322, 0.25], [0.362, 0.25]]) { const q = screw(0.0038, cap); put(b, q, x, 1.2303, z, -Math.PI / 2, 0, 0); }
  put(b, cyl(0.0065, 0.0096, inox), 0.3655, 1.2184, 0.318); put(b, cyl(0.0048, 0.0018, inox), 0.3655, 1.2302, 0.318);

  /* lower front: folded sheet with 214 slots, inside them a dark plenum with cooling fins */
  const slots = [], pitch = 0.009, sx0 = -0.2835, sy0 = 0.1235, slot = (x, y) => { const w = 0.00245, h = 0.0148, c = 0.0011; return [[x - w + c, y - h], [x + w - c, y - h], [x + w, y - h + c], [x + w, y + h - c], [x + w - c, y + h], [x - w + c, y + h], [x - w, y + h - c], [x - w, y - h + c]]; };
  for (let r = 0; r < 6; r++) for (let c = 0; c < (r < 2 ? 33 : 37); c++) slots.push(slot(sx0 + c * pitch, sy0 + r * 0.0355));
  put(b, tray({ outline: rc(-0.3777, 0.3765, Y0, YS), inner: rc(-0.3747, 0.3735, Y0 + 0.003, YS - 0.003), holes: slots, depth: ZD - ZB, t: 0.0026, front: 0.002, hole: 0, bands: [0, 1, 2, 3, 4].map((r) => sy0 + (r + 0.5) * 0.0355), mat: shell }), 0, 0, ZB);
  for (let i = 0; i < 24; i++) box(b, [-0.297, 0.062], [0.1035 + i * 0.009, 0.1042 + i * 0.009], [0.306, 0.322], 0, M.grey3);
  for (const [x, y] of [[-0.353, 0.311], [-0.353, 0.1035], [0.0085, 0.0965], [0.3635, 0.329], [0.3635, 0.1285]]) { put(b, cyl(0.0071, 0.0028, cap, { axis: 'z', bevel: 0.0013, seg: 20 }), x, y, ZD - 0.0002); put(b, cyl(0.0024, 0.0003, M.grey2, { axis: 'z', seg: 6, bevel: 0 }), x, y, ZD + 0.0025); }
  // key switch beside the two short slot rows
  put(b, rbox(0.0175, 0.034, 0.0022, 0.0009, M.aluSatin, 2), 0.0345, 0.1425, ZD + 0.0009); put(b, rbox(0.0098, 0.0185, 0.005, 0.0012, M.black, 2), 0.0345, 0.1425, ZD + 0.003); put(b, rbox(0.0012, 0.006, 0.0006, 0.0002, M.white, 1), 0.0345, 0.1465, ZD + 0.0055);

  /* control column: the same drafted profile above and below the seam */
  const prof = (z0) => { const r = 0.0035, n = 4, o = [[0.2035, z0], [0.3495, z0]], arc = (cx, cz, a0, a1) => { for (let k = 0; k <= n; k++) { const a = a0 + (a1 - a0) * k / n; o.push([cx + r * Math.cos(a), cz + r * Math.sin(a)]); } }; arc(0.3478 - r, ZF - r, 0.06, Math.PI / 2); arc(0.2112 + r, ZF - r, Math.PI / 2, Math.PI - 0.24); return o; };
  put(b, slab({ outline: prof(ZD + 0.0004), depth: YS - Y0, bevel: 0.0011, axis: 'y', mat: colG }), 0, Y0, 0);
  const kx = 0.2585, ky = 0.3205; // three push buttons and the red readout
  for (const [x, w, m, lit] of [[kx - 0.0245, 0.0215, paint('#2c8f45', { r: 0.25, coat: 0.8 }), 1], [kx + 0.0015, 0.0185, paint('#93474a', { r: 0.28, coat: 0.8 }), 0], [kx + 0.0255, 0.0165, paint('#16171a', { r: 0.25, coat: 0.8 }), 0]]) {
    put(b, rbox(w + 0.0022, 0.0222, 0.0024, 0.0008, M.black, 2), x, ky, ZF + 0.0006); put(b, rbox(w - 0.0016, 0.0184, 0.005, 0.0014, m, 2), x, ky, ZF + 0.0022);
    if (lit) put(b, rbox(0.0105, 0.0105, 0.0008, 0.0003, glow('#86ff8f', 1.5), 1), x, ky, ZF + 0.0048);
  }
  put(b, rbox(0.0745, 0.1785, 0.0024, 0.001, M.black, 2), kx, 0.2085, ZF + 0.0004); put(b, rbox(0.0715, 0.1755, 0.0034, 0.0009, M.blackGloss, 2), kx, 0.2085, ZF + 0.0012);
  put(b, screen(0.0675, 0.1715, readout, { level: 1.2, px: 8, name: 'readout' }), kx, 0.2085, ZF + 0.0034);

  /* front door, hinged at the right: white panel, full height grip, column with the touch screen */
  const d = group('doorLeaf');
  put(d, slab({ outline: rc(-0.3462, 0.3765, ZB, ZD, 0.0025), depth: YT - YD, bevel: 0.0022, axis: 'y', mat: doorW }), 0, YD, 0);
  put(d, slab({ outline: rc(-0.3777, -0.3472, ZB, ZD + 0.0006, [0.002, 0.0008, 0.0012, 0.0045]), depth: YT - YD, bevel: 0.0022, axis: 'y', mat: grip }), 0, YD, 0);
  put(d, slab({ outline: prof(ZD + 0.0004), depth: YT - YD - 0.0004, bevel: 0.0011, axis: 'y', mat: colG }), 0, YD, 0);
  const tx = 0.2768, ty = 1.0265; // touch screen
  put(d, rbox(0.1146, 0.1906, 0.0024, 0.0012, M.black, 2), tx, ty, ZF + 0.0003); put(d, rbox(0.1118, 0.1878, 0.0038, 0.0013, M.blackGloss), tx, ty, ZF + 0.0012);
  put(d, screen(0.1, 0.172, trends, { level: 1, px: 8, name: 'trends' }), tx, ty + 0.0015, ZF + 0.0036);
  put(d, cyl(0.0016, 0.0005, M.black, { axis: 'z' }), 0.3408, 1.028, ZF + 0.0001);
  put(d, label('STX220', { size: 0.0215, color: '#43474c', weight: 500, align: 'left', track: 0.02 }), -0.327, 1.12, ZD + 0.0005);
  // its inner side: seal and pan
  put(d, slab({ outline: rc(-0.364, 0.364, 0.392, 1.2, 0.008), holes: [rc(-0.346, 0.346, 0.41, 1.182, 0.005)], depth: 0.0029, bevel: 0.0008, bseg: 2, mat: M.rubber }), 0, 0, ZS + 0.0002); box(d, [-0.336, 0.336], [0.421, 1.171], [0.2826, 0.2885], 0.0022, inoxX);
  const dr = group('door'), dm = bake(d); dm.position.set(-0.3655, 0, -0.318); dr.add(dm); put(g, dr, 0.3655, 0, 0.318); hinge(g, 'door', dr, 'y', 0, 112 * Math.PI / 180);

  /* chamber: front frame, inner glass door, liner, soft warm light on the walls that face away from the gate */
  const IF = 0.2775;
  put(b, slab({ outline: rc(-0.3718, 0.3718, 0.3798, 1.2092), holes: [rc(-0.341, 0.341, 0.4155, 1.1765, 0.01)], depth: 0.0048, bevel: 0.0008, bseg: 2, mat: shell }), 0, 0, 0.2792);
  put(b, slab({ outline: rc(-0.3385, 0.3385, 0.418, 1.174, 0.008), holes: [rc(-0.3225, 0.3225, 0.434, 1.158, 0.006)], depth: 0.004, bevel: 0.0008, bseg: 2, mat: M.grey1 }), 0, 0, 0.2772); const pane = box(b, [-0.327, 0.327], [0.43, 1.162], [0.2786, 0.2794], 0, M.clear); pane.castShadow = false;
  box(b, [-0.3318, -0.327], [0.76, 0.83], [0.281, 0.2822], 0.0005, M.darkSteel);
  box(b, [-0.351, -0.349], [0.404, 1.187], [-0.349, IF], 0, liner); box(b, [-0.351, 0.351], [0.404, 1.187], [-0.351, -0.349], 0, liner); box(b, [-0.349, 0.349], [0.404, 0.4065], [-0.349, IF], 0, liner); box(b, [-0.349, 0.349], [1.185, 1.187], [-0.349, IF], 0, liner);
  put(b, panel(rc(-0.349, IF, 0.4065, 1.185), [grow(0, 0.003)], 0.002, { front: 0, hole: 0 }, liner, 'x'), 0.349, 0, 0);
  const warm = glow('#fff1dd', 2 * light); // lamp panels, all on faces that look away from the gate
  put(b, panel(rc(-0.31, 0.268, 0.44, 1.17, 0.004), [grow(0.01, 0.004)], 0.001, { front: 0, hole: 0 }, warm, 'x'), 0.3472, 0, 0); box(b, [-0.3482, -0.3472], [0.45, 1.165], [0.02, 0.255], 0, warm); box(b, [-0.31, 0.33], [1.1835, 1.1845], [-0.3, 0.265], 0, warm);

  /* robot gate in the right wall: sleeve, seal, housing that the door drops into, stainless frame */
  put(b, slab({ outline: grow(0.0015, 0.0042), holes: [grow(0, 0.003)], depth: 0.0345, bevel: 0.0004, bseg: 1, axis: 'x', mat: liner }), 0.349, 0, 0);
  put(b, slab({ outline: grow(0.0055, 0.006), holes: [grow(0.0003, 0.003)], depth: 0.0015, bevel: 0.0005, bseg: 1, axis: 'x', mat: M.rubber }), 0.3835, 0, 0);
  const hz = [0.1235, 0.2765], hy = [0.688, 1.098], hx = 0.3816, hd = 0.0205, fx = hx + hd;
  put(b, slab({ outline: rc(hz[0] + 0.003, hz[1] - 0.003, hy[0] + 0.003, hy[1] - 0.003, 0.005), holes: [rc(hz[0] + 0.008, hz[1] - 0.008, hy[0] + 0.008, hy[1] - 0.008, 0.003)], depth: 0.002, bevel: 0, axis: 'x', mat: M.rubber }), 0.3799, 0, 0);
  put(b, tray({ outline: rc(...hz, ...hy, 0.0075), inner: rc(hz[0] + 0.0025, hz[1] - 0.0025, hy[0] + 0.0025, hy[1] - 0.0025, 0.005), holes: [grow(0.0016, 0.004)], depth: hd, t: 0.004, front: 0.003, hole: 0.0003, mat: shell, axis: 'x' }), hx, 0, 0);
  put(b, slab({ outline: grow(0.0015, 0.0042), holes: [grow(0, 0.003)], depth: fx - 0.3926, bevel: 0.0004, bseg: 1, axis: 'x', mat: inoxX }), 0.3926, 0, 0);
  put(b, slab({ outline: grow(0.0088, 0.0055), holes: [grow(0, 0.003)], depth: 0.0056, bevel: 0.001, axis: 'x', mat: inox }), fx - 0.0004, 0, 0);
  for (const z of [gz[0] - 0.0044, gz[1] + 0.0044]) for (const y of [gy[0] - 0.0044, gy[1] + 0.0044]) put(b, screw(0.0023, M.steel), fx + 0.0052, y, z, 0, Math.PI / 2, 0);
  put(b, slab({ outline: rc(zg - 0.06, zg + 0.06, 0.708, 0.93, 0.004), depth: 0.0016, bevel: 0.0006, bseg: 2, axis: 'x', mat: shell }), fx + 0.0003, 0, 0);
  for (const z of [zg - 0.053, zg + 0.053]) for (const y of [0.715, 0.923]) put(b, screw(0.0024, M.steel), fx + 0.0019, y, z, 0, Math.PI / 2, 0);
  put(b, cyl(0.0034, 0.0016, M.black, { axis: 'x' }), fx - 0.0002, 0.9515, zg + 0.05); put(b, cyl(0.0022, 0.0021, glow('#8fe36a', 2), { axis: 'x' }), fx - 0.0002, 0.9515, zg + 0.05);

  /* handler inside: beam with rail under the shovel, two guide posts of the lift */
  box(b, [-0.085, 0.338], [0.932, 0.9605], [0.214, 0.246], 0.0015, M.aluSatin); box(b, [-0.07, 0.334], [0.9605, 0.9665], [0.2235, 0.2355], 0.0006, M.steel, 1); box(b, [-0.145, -0.06], [0.915, 0.985], [0.213, 0.257], 0.003, M.anodBlack);
  for (const x of [-0.125, -0.085]) put(b, cyl(0.0065, 0.775, M.steel, { seg: 16, bevel: 0 }), x, 0.408, 0.243);

  /* rear: vent, service plate with power inlet and gas fittings, hoses that run down and under the cabinet */
  const rs = []; for (let r = 0; r < 5; r++) for (let c = 0; c < 22; c++) rs.push(slot(0.31 - c * 0.0095, 0.152 + r * 0.0375));
  put(b, panel(rc(-0.3705, 0.3705, Y0, 0.3768), rs, 0.0025, { front: 0.001, hole: 0, capBack: false, bands: [0, 1, 2, 3].map((r) => 0.152 + (r + 0.5) * 0.0375) }, shell), 0, 0, -0.3775, 0, Math.PI, 0);
  box(b, [0.0, 0.3], [0.115, 0.325], [-0.3822, -0.3802], 0.0008, M.grey1); box(b, [0.218, 0.268], [0.205, 0.235], [-0.389, -0.381], 0.002, M.black); box(b, [0.224, 0.262], [0.209, 0.231], [-0.4, -0.387], 0.003, M.rubber);
  for (const [x, y] of [[0.15, 0.25], [0.15, 0.205], [0.095, 0.228]]) { put(b, cyl(0.0085, 0.006, M.brass, { axis: 'z', seg: 6, bevel: 0.0006 }), x, y, -0.388); put(b, cyl(0.005, 0.018, M.brass, { axis: 'z', seg: 14 }), x, y, -0.4); }
  box(b, [0.03, 0.062], [0.222, 0.234], [-0.3865, -0.381], 0.001, M.steel); const hose = paint('#dfe7ea', { r: 0.3, coat: 0.4, name: 'stxHose' });
  for (const [x, y, r, m] of [[0.243, 0.22, 0.004, M.rubber], [0.15, 0.25, 0.0032, hose], [0.095, 0.228, 0.0032, hose]]) put(b, tube([[x, y, -0.397], [x, y - 0.004, -0.41], [x, y - 0.03, -0.416], [x, 0.06, -0.414], [x, 0.016, -0.404], [x, 0.0062, -0.375], [x, 0.006, -0.33], [x, 0.006, -0.2]], r, m, { seg: 34, sides: 8 }));
  g.add(bake(b));

  /* stacker tower: ten open cassettes, 22 levels, level 18 is the transfer height */
  const c = group('carousel'), cas = group('cassettes'), y1 = yp - 17 * 0.0305, r0 = 0.142, steel = paint('#d9d9d6', { r: 0.36, m: 0.45, name: 'stxStacker' }), lidG = paint('#85898d', { r: 0.45, name: 'stxStackerCap' });
  steel.emissive.set('#fff0dc'); steel.emissiveIntensity = 0.26 * light;
  const inside = [paint('#f2f1ee', { r: 0.34, coat: 0.4, coatR: 0.1, name: 'stxPlate' }), paint('#e5e7e6', { r: 0.4, coat: 0.3, coatR: 0.15, name: 'stxPlateClear' }), paint('#17181a', { r: 0.32, coat: 0.5, name: 'stxPlateBlack' })]; for (const q of [0, 1]) { inside[q].emissive.set('#fff0dc'); inside[q].emissiveIntensity = 0.3 * light; }
  let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  for (let k = 0; k < 10; k++) {
    const s = group(), a = (k / 10 + 1 / 360) * 2 * Math.PI; // cassette 9 looks at the gate
    put(cas, s, 0, 0, 0, 0, a, 0);
    box(s, [r0, r0 + 0.001], [0.463, 1.158], [-0.0455, 0.0455], 0, steel); for (const q of [-1, 1]) { put(s, rbox(0.022, 0.695, 0.001, 0, steel), r0 + 0.118, 0.8105, q * 0.0452); put(s, rbox(0.03, 0.695, 0.001, 0, steel), r0 + 0.016, 0.8105, q * 0.0452); put(s, rbox(0.0035, 0.695, 0.0026, 0, steel), r0 + 0.1292, 0.8105, q * 0.0445); }
    for (let l = 0; l < 22; l++) for (const q of [-1, 1]) put(s, rbox(0.126, 0.0048, 0.0058, 0, steel), r0 + 0.064, y1 + l * 0.0305 - 0.0026, q * 0.0418);
    box(s, [r0, r0 + 0.13], [0.46, 0.463], [-0.0455, 0.0455], 0, steel); box(s, [r0 + 0.002, r0 + 0.131], [1.158, 1.163], [-0.044, 0.044], 0.0012, lidG, 1); box(s, [r0 + 0.05, r0 + 0.105], [1.163, 1.1755], [-0.009, 0.009], 0.002, lidG, 1);
    for (let l = 0; l < 22; l++) { const v = rnd(), t = rnd(); if (k === 9 ? l === 17 : v < 0.16) continue; const m = inside[t < 0.7 ? 0 : t < 0.9 ? 1 : 2]; put(s, rbox(0.1278, 0.0026, 0.0855, 0, m), 0.2075, y1 + l * 0.0305 + 0.0016, 0); put(s, rbox(0.1246, 0.0116, 0.0822, 0, m), 0.2075, y1 + l * 0.0305 + 0.0087, 0); }
  }
  put(cas, cyl(0.2685, 0.006, steel, { bevel: 0, seg: 48 }), 0, 0.4535, 0); put(cas, cyl(0.05, 0.044, M.darkSteel, { bevel: 0, seg: 32 }), 0, 0.4085, 0); put(cas, cyl(0.034, 0.7, steel, { bevel: 0, seg: 28 }), 0, 0.458, 0); put(cas, cyl(0.12, 0.004, steel, { bevel: 0, seg: 40 }), 0, 1.1535, 0);
  c.add(bake(cas)); put(g, c, -0.03, 0, -0.066); hinge(g, 'carousel', c, 'y', 0, Math.PI * 2);

  /* sliding gate door, drops into the housing */
  const gp = group('gatePlate'), gt = group('gate'); box(gp, [0, 0.004], [-0.0435, 0.0435], [-0.0645, 0.0645], 0.0007, inox); for (const y of [-0.022, 0.022]) box(gp, [0.0032, 0.0056], [y - 0.003, y + 0.003], [-0.05, 0.05], 0.0011, inox);
  gt.add(bake(gp)); put(g, gt, 0.3858, (gy[0] + gy[1]) / 2, zg); slide(g, 'gate', gt, 'y', 0, -0.0885);

  /* plate shovel: thin stainless tongue on a lower arm. Both short plate ends stay free */
  const sh = group('tongue');
  put(sh, slab({ outline: rrect(0.112, 0.079, 0.007), holes: [move(rrect(0.034, 0.044, 0.006), -0.027, -0.004), move(rrect(0.034, 0.044, 0.006), 0.027, -0.004)], depth: 0.0027, bevel: 0.0005, axis: 'y', mat: inoxX }), 0, -0.003, 0);
  for (const x of [-0.034, 0.034]) for (const q of [-1, 1]) { put(sh, rbox(0.011, 0.0027, 0.011, 0.0005, inoxX, 1), x, -0.00165, q * 0.0406); put(sh, rbox(0.011, 0.0058, 0.0016, 0.0005, inoxX, 2), x, -0.0001, q * 0.0453); }
  box(sh, [-0.285, 0.036], [-0.0145, -0.0105], [0.017, 0.041], 0.0009, inoxX); for (const x of [-0.021, 0.021]) { put(sh, cyl(0.0052, 0.0082, M.steel, { seg: 20, bevel: 0.0004 }), x, -0.0109, 0.029); put(sh, cyl(0.0032, 0.0004, M.steel, { bevel: 0, seg: 16 }), x, -0.0004, 0.0305); }
  box(sh, [-0.296, -0.246], [-0.0335, -0.0144], [0.0145, 0.0435], 0.002, M.anodBlack);
  const sv = group('shovel'); sv.add(bake(sh)); put(g, sv, 0.255, yp, zg); slide(g, 'shovel', sv, 'x', 0, 0.3); anchor(g, 'plate', sv, 0, 0, 0);
  return g;
}
