// Liquid handler with a 54 track deck and 8 independent channels. Housing 1664 x 795 x 903 mm, the loading tray adds 120 mm at the front.
// Layout numbers are in metres in the instrument's own frame: x right, y up, z to the front, origin under the middle of the housing.
import { THREE, M, paint, sheet, glow, slab, rbox, rrect, poly, move, cyl, lathe, ring, vent, screw, decal, label, put, group, rig, hinge, anchor, tube, deg } from 'kit';
import { tip } from 'labware';

const W = 1.664, D = 0.795, H = 0.903, F = D / 2, X = W / 2, BASE = 0.018;
const DECK = 0.100, NEST = 0.186, PITCH = 0.0225, T0 = -27 * PITCH;                       // deck surface, plate nests, track grid
const trackX = (t) => T0 + (t - 1) * PITCH;                                               // left edge of track t (1 to 54)
const Z0 = -0.200, Z1 = 0.297, NZ = [0, 1, 2, 3, 4].map((k) => Z1 - 0.0515 - (4 - k) * 0.096); // carrier ends, nest centres back to front
const TIP_OVER = 0.008, TIP_ADD = 0.0505 - TIP_OVER;                                      // coupler overlap and what a tip adds below it
const UP = 0.3347;                                                                        // coupler end when a channel is fully raised
const WASTE = { x: 0.638, z: -0.015, y: 0.205 };

/* ---------------------------------------------------------------- local helpers */
const add = (p, g, m) => { const o = new THREE.Mesh(g, m); o.castShadow = o.receiveShadow = true; p.add(o); return o; };
const q5 = (v) => Math.round(v * 1e5) / 1e5;
// rounded box from its limits
const bb = (p, x0, x1, y0, y1, z0, z1, mat, r = 0.0008, seg = 1) => put(p, rbox(q5(x1 - x0), q5(y1 - y0), q5(z1 - z0), r, mat, seg), (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2);

// Box with base at y = 0: own radius for the upright corners (rc), the top edge (rt) and the bottom edge (rb)
function softBox(w, h, d, mat, { rc = 0.01, rt = 0.01, rb = 0.001, n = 6, s = 6 } = {}) {
  const P = [], N = [], I = [], R = [], L = 4 * (n + 1);
  for (let k = 0; k <= 2; k++) { const a = k / 2 * Math.PI / 2; R.push([rb * (1 - Math.sin(a)), rb * (1 - Math.cos(a)), Math.sin(a), -Math.cos(a)]); }
  for (let k = 0; k <= s; k++) { const a = k / s * Math.PI / 2; R.push([rt * (1 - Math.cos(a)), h - rt + rt * Math.sin(a), Math.cos(a), Math.sin(a)]); }
  const loop = (inset, y, nr, ny) => { const r = Math.max(0, rc - inset), cx = w / 2 - Math.max(rc, inset), cz = d / 2 - Math.max(rc, inset), b = P.length / 3; for (let q = 0; q < 4; q++) for (let j = 0; j <= n; j++) { const a = (q + j / n) * Math.PI / 2, c = Math.cos(a), e = Math.sin(a), sx = q === 0 || q === 3 ? 1 : -1, sz = q < 2 ? 1 : -1; P.push(sx * cx + r * c, y, sz * cz + r * e); N.push(c * nr, ny, e * nr); } return b; };
  const ids = R.map((r) => loop(...r));
  for (let k = 0; k < ids.length - 1; k++) for (let j = 0; j < L; j++) { const a = ids[k] + j, b = ids[k + 1] + j, c = ids[k + 1] + (j + 1) % L, e = ids[k] + (j + 1) % L; I.push(a, b, c, a, c, e); }
  const t = loop(R.at(-1)[0], h, 0, 1), u = loop(R[0][0], 0, 0, -1); for (let j = 1; j < L - 1; j++) I.push(t, t + j + 1, t + j, u, u + j, u + j + 1);
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(N, 3)); g.setIndex(I);
  const o = new THREE.Mesh(g, mat); o.castShadow = o.receiveShadow = true; return o;
}

// Strip outline along x with one tooth (y1 > y0) or groove (y1 < y0) on every track line
function comb(x0, x1, yb, y0, y1, w, wt) {
  const o = [[x0, yb], [x1, yb], [x1, y0]]; for (let t = 55; t >= 1; t--) { const c = trackX(t); o.push([c + w / 2, y0], [c + wt / 2, y1], [c - wt / 2, y1], [c - w / 2, y0]); } o.push([x0, y0]); return o;
}

// Bake the fixed opaque meshes under root into one mesh per material. Moving groups, print and clear sheets stay separate.
function fuse(root, shadow = true) {
  root.updateMatrixWorld(true);
  const inv = root.matrixWorld.clone().invert(), bins = new Map(), m = new THREE.Matrix4(), nm = new THREE.Matrix3(), v = new THREE.Vector3();
  const walk = (o) => { for (const c of o.children.slice()) if (!c.userData.dyn) walk(c); if (o !== root && o.isMesh && !o.isInstancedMesh && /opaque|emit/.test(o.material.userData.pt?.kind)) { if (!bins.has(o.material)) bins.set(o.material, []); bins.get(o.material).push(o); } };
  walk(root);
  for (const [mat, list] of bins) {
    let nv = 0, ni = 0, a = 0, b = 0; for (const o of list) { nv += o.geometry.attributes.position.count; ni += o.geometry.index.count; }
    const P = new Float32Array(nv * 3), N = new Float32Array(nv * 3), I = new Uint32Array(ni);
    for (const o of list) {
      m.multiplyMatrices(inv, o.matrixWorld); nm.getNormalMatrix(m);
      const s = m.determinant() < 0 ? 1 : 0, p = o.geometry.attributes.position, n = o.geometry.attributes.normal, ix = o.geometry.index.array;
      for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i).applyMatrix4(m).toArray(P, (a + i) * 3); v.fromBufferAttribute(n, i).applyMatrix3(nm).normalize().toArray(N, (a + i) * 3); }
      for (let i = 0; i < ix.length; i += 3) { I[b + i] = ix[i] + a; I[b + i + 1] = ix[i + 1 + s] + a; I[b + i + 2] = ix[i + 2 - s] + a; }
      a += p.count; b += ix.length; o.removeFromParent();
    }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(P, 3)); g.setAttribute('normal', new THREE.BufferAttribute(N, 3)); g.setIndex(new THREE.BufferAttribute(I, 1));
    const o = add(root, g, mat); o.name = mat.name.includes('|') ? 'fused' : mat.name; o.castShadow = shadow;
  }
  const prune = (o) => { for (const c of o.children.slice()) { prune(c); if (c.isGroup && !c.children.length && !c.userData.dyn) c.removeFromParent(); } }; prune(root);
  return root;
}

const navy = () => paint('#1c2c69', { r: 0.34, coat: 0.5, coatR: 0.06, name: 'navy' });
const anthracite = () => paint('#34353c', { r: 0.4, grain: 0.3, name: 'anthracite' });
const stainless = () => paint('#c6c9cb', { r: 0.26, m: 1, brush: 'x', name: 'stainless' });
const pcb = () => paint('#1b5145', { r: 0.4, coat: 0.35, name: 'pcb' });
const smoked = () => sheet('#a2a7ac', { r: 0.03, opacity: 0.34, name: 'smokedCover' });

/* ---------------------------------------------------------------- housing */
function housing(g) {
  const s = group('housing'), top = group('top'); g.add(s); g.add(top); // the roof group casts no raster shadow, so the deck stays bright in the web page
  bb(s, -0.816, 0.816, 0.024, 0.0935, -0.384, 0.343, M.charcoal, 0.002);                                   // chassis below the deck
  bb(s, -0.7285, 0.7285, 0.024, 0.0905, 0.3445, 0.3535, anthracite(), 0.0015, 2);                          // dark apron under the loading tray
  for (const sx of [-1, 1]) {
    const px = (a, b) => sx > 0 ? [a, b] : [-b, -a];
    // front pillar, aluminium inner strip, grey posts behind the seams
    put(s, slab({ outline: poly([[sx * 0.754, 0.331, 0.002], [sx * X, 0.331, 0.002], [sx * X, F, 0.016], [sx * 0.754, F, 0.0045]]), depth: 0.774 - BASE, bevel: 0.0014, axis: 'y', mat: M.white }), 0, BASE, 0);
    bb(s, ...px(0.7305, 0.7525), BASE + 0.002, 0.7745, 0.346, 0.3838, M.aluY, 0.0012, 2);
    for (const y of [0.048, 0.132, 0.205, 0.46, 0.73]) put(s, screw(0.0028), sx * 0.7415, y, 0.384);
    bb(s, ...px(0.7990, 0.8205), 0.026, 0.866, 0.302, 0.345, M.grey1, 0.001);
    bb(s, ...px(0.7990, 0.8205), 0.026, 0.866, -0.372, -0.332, M.grey1, 0.001);
    bb(s, ...px(0.8194, 0.8212), 0.1018, 0.3660, -0.3312, 0.3012, M.whiteMatte, 0.0005);
    // side wall: closed panel below, window frame above
    const xs = sx > 0 ? X - 0.010 : -X;
    put(s, slab({ outline: poly([[-0.346, BASE, 0.002], [0.3295, BASE, 0.002], [0.3295, 0.3345, 0.002], [-0.346, 0.3345, 0.002]]), holes: [move(rrect(0.142, 0.064, 0.002), -0.225, 0.12), move(rrect(0.060, 0.030, 0.001), -0.085, 0.236)], depth: 0.010, bevel: 0.0015, bseg: 2, axis: 'x', mat: M.white }), xs, 0, 0);
    const win = (o) => poly([[-0.312 - o, 0.371 - o, 0.013 + o], [0.293 + o, 0.371 - o, 0.013 + o], [0.293 + o, 0.836 + o, 0.013 + o], [-0.312 - o, 0.836 + o, 0.013 + o]]);
    put(s, slab({ outline: poly([[-0.346, 0.336, 0.002], [0.3295, 0.336, 0.002], [0.3295, 0.868, 0.002], [-0.346, 0.868, 0.002]]), holes: [win(0)], depth: 0.010, bevel: 0.0015, axis: 'x', mat: M.white }), xs, 0, 0);
    put(s, slab({ outline: win(-0.0004), holes: [win(-0.0052)], depth: 0.0052, bevel: 0.0008, axis: 'x', mat: M.rubber }), xs + 0.0024, 0, 0);
    put(s, slab({ outline: win(-0.0030), depth: 0.0024, bevel: 0, axis: 'x', mat: M.clear, back: false }), xs + 0.0038, 0, 0);
    // rear post
    put(s, slab({ outline: poly([[sx * 0.782, -F, 0.0045], [sx * X, -F, 0.016], [sx * X, -0.3475, 0.002], [sx * 0.782, -0.3475, 0.002]]), depth: 0.868 - BASE, bevel: 0.0014, axis: 'y', mat: M.white }), 0, BASE, 0);
    // service plate, vent and screws on the lower side panel
    const sv = vent(0.15, 0.072, { cols: 2, rows: 7, slotH: 0.0040, mat: M.white, t: 0.0018 }); put(s, sv, sx * (X + 0.0012), 0.12, -0.225, 0, sx * Math.PI / 2, 0);
    const pl = group('plate'); put(s, pl, sx * (X + 0.0006), 0.236, -0.085, 0, sx * Math.PI / 2, 0);
    put(pl, slab({ outline: rrect(0.072, 0.044, 0.003), holes: [move(rrect(0.022, 0.024, 0.002), -0.017, 0), move(rrect(0.022, 0.024, 0.002), 0.017, 0)], depth: 0.0016, bevel: 0.0004, bseg: 2, mat: M.grey2 }), 0, 0, -0.0004); put(pl, rbox(0.064, 0.034, 0.001, 0, M.void), 0, 0, -0.0080);
    for (const dx of [-0.017, 0.017]) put(pl, rbox(0.016, 0.013, 0.0070, 0.0005, M.black, 1), dx, 0, -0.0035);
    for (const [y, z] of [[0.04, 0.300], [0.312, 0.300], [0.04, -0.326], [0.312, -0.326]]) put(s, screw(0.0032), sx * (X + 0.0001), y, z, 0, sx * Math.PI / 2, 0);
  }
  // header with the navy band, thin white line and the model name
  put(top, slab({ outline: poly([[-X, 0.331, 0.002], [X, 0.331, 0.002], [X, 0.3942, 0.015], [-X, 0.3942, 0.015]]), depth: 0.868 - 0.7755, bevel: 0.0014, axis: 'y', mat: M.white }), 0, 0.7755, 0);
  put(top, slab({ outline: rrect(1.632, 0.0885, 0.0025), depth: 0.0030, bevel: 0.0008, mat: navy() }), 0, 0.8218, F - 0.0030);
  bb(top, -0.790, 0.300, 0.7895, 0.7912, F - 0.001, F + 0.0005, M.whiteGloss, 0.0002);
  put(top, label('Microlab STAR', { size: 0.0225, color: '#f1f3f6', weight: 500, align: 'left', px: 10 }), -0.7925, 0.8235, F + 0.0005);
  for (const x of [-0.38, 0.12, 0.62]) put(top, screw(0.0026), x, 0.859, F + 0.0001);
  // roof with soft shoulders, rear wall, bright inner lining
  put(top, softBox(W, 0.0323, D, M.whiteGloss, { rc: 0.016, rt: 0.0215, rb: 0.0012, n: 7, s: 8 }), 0, 0.8695, 0);
  put(top, slab({ outline: rrect(1.586, 0.700, 0.010), depth: 0.0017, bevel: 0.0006, bseg: 2, axis: 'y', mat: M.white }), 0, 0.9013, -0.012); for (const x of [-0.776, 0, 0.776]) for (const z of [-0.345, 0.321]) put(top, screw(0.0030), x, H + 0.0000, z, -Math.PI / 2, 0, 0);
  put(s, slab({ outline: move(rrect(1.561, 0.868 - BASE, 0.0015), 0, (0.868 + BASE) / 2), holes: [-0.45, 0.45].map((x) => move(rrect(0.292, 0.152, 0.002), x, 0.62)), depth: 0.0087, bevel: 0.0012, bseg: 1, mat: M.grey1 }), 0, 0, -0.3955);
  for (const [a, b] of [[-0.7985, -0.4208], [-0.4192, 0.4192], [0.4208, 0.7985]]) bb(s, a, b, 0.163, 0.8665, -0.3846, -0.3824, M.whiteMatte, 0.0006);
  for (const x of [-0.434, -0.405, 0.405, 0.434]) for (const y of [0.46]) put(s, screw(0.0026), x, y, -0.3823);
  // light bars under the roof
  for (const [z, w] of [[0.304, 1.42], [-0.085, 1.42]]) {
    put(top, slab({ outline: poly([[-0.024, 0.0, 0.001], [-0.0165, -0.0150, 0.002], [0.0165, -0.0150, 0.002], [0.024, 0.0, 0.001]]), depth: w, bevel: 0.001, bseg: 1, axis: 'x', mat: M.aluSatin }), -w / 2, 0.8690, z);
    put(top, rbox(w - 0.03, 0.0012, 0.0250, 0, glow('#ffffff', 6, { name: 'lightBar' })), 0, 0.8531, z);
  }
  // rear: vents, sockets and cables
  for (const x of [-0.45, 0.45]) put(s, vent(0.30, 0.16, { cols: 2, rows: 8, slotH: 0.0075, mat: M.grey1 }), x, 0.62, -0.3967, 0, Math.PI, 0);
  bb(s, 0.34, 0.60, 0.052, 0.112, -0.3985, -0.3950, M.grey3, 0.001, 2);
  for (const [x, w] of [[0.385, 0.030], [0.45, 0.024], [0.50, 0.018], [0.545, 0.018]]) bb(s, x - w / 2, x + w / 2, 0.071, 0.093, -0.4005, -0.3975, M.black, 0.0008);
  put(s, tube([[0.385, 0.082, -0.399], [0.385, 0.080, -0.430], [0.392, 0.040, -0.452], [0.43, 0.0078, -0.470], [0.52, 0.0048, -0.478]], 0.0042, M.rubber, { sides: 8 }));
  put(s, tube([[0.45, 0.082, -0.399], [0.45, 0.078, -0.424], [0.455, 0.036, -0.440], [0.48, 0.0060, -0.452], [0.56, 0.0030, -0.462]], 0.0026, M.grey3, { sides: 8 }));
  // power switch low on the left pillar
  bb(s, -0.8035, -0.7825, 0.158, 0.188, F - 0.001, F + 0.0012, M.black, 0.0008, 2); bb(s, -0.7995, -0.7865, 0.163, 0.183, F + 0.0008, F + 0.0026, glow('#35c97a', 0.9, { name: 'powerOn' }), 0.0007, 2);
  // levelling feet
  for (const x of [-0.76, -0.02, 0.76]) for (const z of [-0.33, 0.29]) { put(s, lathe([[0, 0.0002], [0.0175, 0.0002], [0.0175, 0.0055], [0.0150, 0.0078], [0, 0.0078]], M.rubber, 20), x, 0, z); put(s, cyl(0.0105, 0.006, M.steel, { seg: 6 }), x, 0.0078, z); put(s, cyl(0.0055, 0.014, M.steel, { seg: 12, bevel: 0 }), x, 0.0115, z); }
  return s;
}

/* ---------------------------------------------------------------- deck, rails, loading tray */
function deck(g) {
  const s = group('deck'); g.add(s);
  put(s, slab({ outline: comb(-0.735, 0.735, DECK - 0.0042, DECK, DECK - 0.0013, 0.0019, 0.0019), depth: 0.545, bevel: 0, axis: 'z', mat: M.alu }), 0, 0, -0.2225); // real grooves
  for (const sx of [-1, 1]) bb(s, sx > 0 ? 0.7365 : -0.8205, sx > 0 ? 0.8205 : -0.7365, 0.0945, 0.1012, -0.384, 0.3285, M.grey1, 0.001);
  // toothed black rails, front and back
  const rail = () => slab({ outline: comb(-0.6215, 0.6215, 0, 0.0040, 0.0118, 0.0072, 0.0046), depth: 0.013, bevel: 0.0005, bseg: 1, axis: 'z', mat: M.black });
  put(s, rail(), 0, DECK + 0.0004, 0.3040); put(s, rail(), 0, DECK + 0.0004, -0.2165);
  // raised step behind the deck with the lower guide slot of the arm
  const ST = stainless(); bb(s, -0.735, 0.735, 0.1004, 0.1190, -0.2845, -0.2235, ST, 0.0008); bb(s, -0.735, 0.735, 0.1268, 0.1580, -0.2845, -0.2235, ST, 0.0016, 2); bb(s, -0.733, 0.733, 0.1180, 0.1280, -0.2845, -0.2300, M.void, 0);
  bb(s, -0.735, 0.735, 0.1004, 0.1580, -0.3812, -0.3235, M.grey1, 0.0016, 2); bb(s, -0.735, 0.735, 0.0990, 0.1060, -0.3235, -0.2845, M.void, 0);
  bb(s, -0.735, 0.735, 0.1515, 0.1572, -0.2862, -0.2848, M.rubber, 0.0004); bb(s, -0.735, 0.735, 0.1515, 0.1572, -0.3232, -0.3218, M.rubber, 0.0004);
  for (const sx of [-1, 1]) bb(s, sx > 0 ? 0.7365 : -0.7975, sx > 0 ? 0.7975 : -0.7365, 0.1016, 0.1620, -0.3812, -0.2235, M.grey1, 0.0016, 2);
  // loading tray: two halves, folded front lip, small cut-outs, one row of bent up guide fins
  for (const sx of [-1, 1]) {
    const x0 = sx > 0 ? 0.0005 : -0.7120, cut = []; for (const x of [0.18, 0.43, 0.63]) for (const [dx, z] of [[0, 0.030], [0.030, 0.092]]) cut.push(move(rrect(0.020, 0.0075, 0.001), sx * (x + dx), 0.345 + z));
    put(s, slab({ outline: move(rrect(0.7115, 0.1895, 0.0005), x0 + 0.35575, 0.41875), holes: cut, depth: 0.0016, bevel: 0, axis: 'y', mat: ST }), 0, 0.0970, 0);
    put(s, slab({ outline: poly([[0.5135, 0.0970], [0.5159, 0.0970, 0.0012], [0.5159, 0.0790], [0.5175, 0.0790], [0.5175, 0.0986, 0.0032], [0.5135, 0.0986]]), depth: 0.7115, bevel: 0, axis: 'x', mat: ST }), x0, 0, 0);
  }
  put(s, slab({ outline: comb(-0.612, 0.612, 0.0972, 0.0979, 0.1042, 0.0016, 0.0012), depth: 0.015, bevel: 0.0002, bseg: 1, axis: 'z', mat: ST }), 0, 0, 0.4700);
  for (const x of [-0.55, 0, 0.55]) { put(s, slab({ outline: poly([[0.354, 0.040, 0.004], [0.370, 0.040, 0.004], [0.500, 0.088, 0.003], [0.500, 0.0962], [0.354, 0.0962]]), depth: 0.005, bevel: 0.0008, bseg: 1, axis: 'x', mat: M.charcoal }), x - 0.0025, 0, 0); } // brackets
  return s;
}

/* ---------------------------------------------------------------- carriers (origin on the deck, z as in the instrument) */
const barcode = (() => { let m; return () => (m ??= decal(0.026, 0.0090, (c, w, h) => { c.fillStyle = '#f4f4f2'; c.fillRect(0, 0, w, h); c.fillStyle = '#17181a'; let x = 1.8, k = 0; const b = [3, 1, 2, 1, 1, 3, 1, 2, 2, 1, 1, 1, 3, 2, 1, 1, 2, 3, 1, 1, 2, 1, 3, 1, 1, 2, 1, 1, 3, 1]; while (x < w - 2.2 && k < b.length) { c.fillRect(x, 1.4, b[k] * 0.26, h - 2.8); x += b[k] * 0.26 + 0.42; k++; } }, { px: 16 })).clone(); })();

function carrierFront(c, half) {
  put(c, slab({ outline: rrect(2 * half, 0.0764, 0.004), holes: [move(rrect(0.064, 0.033, 0.004), 0, -0.0135)], depth: 0.0125, bevel: 0.0012, bseg: 2, mat: M.anodBlack }), 0, 0.0433, Z1 - 0.0125);
  bb(c, -0.042, 0.042, 0.008, 0.054, Z1 - 0.036, Z1 - 0.035, M.void, 0);
  // slim handle on two posts, small round window, label
  put(c, cyl(0.0035, 0.092, M.aluSatin, { axis: 'x', seg: 16, bevel: 0.0008 }), -0.046, 0.0670, Z1 + 0.0120); for (const x of [-0.038, 0.038]) put(c, cyl(0.0024, 0.0130, M.aluSatin, { axis: 'z', seg: 10, bevel: 0 }), x, 0.0670, Z1 - 0.0005);
  const w = group(); put(c, w, half - 0.0105, 0.0670, Z1 - 0.0002, Math.PI / 2, 0, 0); put(w, ring(0.0064, 0.0046, 0.0014, M.aluSatin, { seg: 22 })); put(w, cyl(0.0046, 0.0006, M.blackGloss, { seg: 18, bevel: 0 }));
  put(c, barcode(), -half + 0.0190, 0.0530, Z1 + 0.0004);
}

function carrier() {
  const c = group('carrier'), h = 0.0672, L = Z1 - 0.0125;
  bb(c, -h, h, 0.0006, 0.0044, Z0, L, M.aluSatin, 0.0006);
  const wins = NZ.map((z) => move(rrect(0.074, 0.046, 0.009), z, 0.0440)), wall = poly([[Z0, 0.0046, 0.001], [L - 0.0005, 0.0046, 0.001], [L - 0.0005, 0.0808, 0.001], [Z0, 0.0808, 0.001]]);
  for (const sx of [-1, 1]) put(c, slab({ outline: wall, holes: wins, depth: 0.0030, bevel: 0, axis: 'x', mat: M.aluSatin }), sx > 0 ? h - 0.0030 : -h, 0, 0);
  bb(c, -h + 0.0034, h - 0.0034, 0.0046, 0.0808, Z0, Z0 + 0.006, M.anodBlack, 0.0006);
  // one long black platform with five windows; its top is 0.4 mm below the plate skirt
  const zc = (NZ[0] + NZ[4]) / 2;
  put(c, slab({ outline: move(rrect(2 * h - 0.0004, 0.4795, 0.003), 0, zc), holes: NZ.map((z) => move(rrect(0.104, 0.062, 0.005), 0, z)), depth: 0.0046, bevel: 0.0007, bseg: 1, axis: 'y', mat: M.anodBlack }), 0, 0.0810, 0);
  // corner guides hold the plate; the middle of both short ends stays free for a gripper
  const a = 0.06433, b = 0.04319, t = 0.0023, le = 0.015, sh = 0.0095;
  for (const z of NZ) {
    for (const sx of [-1, 1]) for (const sz of [-1, 1]) put(c, slab({ outline: [[a - le, b], [a, b], [a, b - sh], [a + t, b - sh], [a + t, b + t], [a - le, b + t]].map(([x, y]) => [sx * x, sz * y + z]), depth: 0.0070, bevel: 0.0007, bseg: 1, axis: 'y', mat: M.black }), 0, 0.0853, 0);
    bb(c, -0.0055, 0.0055, 0.0853, 0.0906, z - b - 0.0011, z - b - 0.0004, M.steel, 0); // leaf spring
  }
  carrierFront(c, h);
  return fuse(c);
}

/* ---------------------------------------------------------------- right side of the deck: heater shaker, magnet stand, tip waste */
function modules(g) {
  const s = group('modules'), x = trackX(44) + 3.5 * PITCH, h = 0.0778; g.add(s);
  const c = group('base'); put(s, c, x, DECK, 0);
  bb(c, -h, h, 0.0006, 0.0050, Z0, Z1 - 0.0125, M.aluSatin, 0.0006); for (const sx of [-1, 1]) bb(c, sx > 0 ? h - 0.003 : -h, sx > 0 ? h : -h + 0.003, 0.0052, 0.0230, Z0, Z1 - 0.013, M.aluSatin, 0.0008);
  carrierFront(c, h);
  const pegs = (p, y) => { for (const sx of [-1, 1]) for (const sz of [-1, 1]) { put(p, cyl(0.0032, 0.0092, M.black, { seg: 16, bevel: 0.0012 }), sx * 0.0535, y, sz * 0.0465); } };
  // heater shaker: dark housing, four legs, aluminium plate with a black adapter
  const k = group('heaterShaker'); put(s, k, x, DECK, NZ[1]);
  bb(k, -0.0715, 0.0715, 0.0056, 0.0420, -0.052, 0.052, M.grey3, 0.004, 3); bb(k, -0.0700, 0.0700, 0.0412, 0.0435, -0.0505, 0.0505, M.void, 0); bb(k, -0.0715, 0.0715, 0.0432, 0.0655, -0.052, 0.052, M.charcoal, 0.004, 3);
  for (const sx of [-1, 1]) for (const sz of [-1, 1]) put(k, cyl(0.0060, 0.0085, M.rubber, { seg: 18 }), sx * 0.055, 0.0652, sz * 0.038);
  bb(k, -0.0690, 0.0690, 0.0735, 0.0800, -0.0500, 0.0500, M.aluSatin, 0.0012, 2);
  put(k, slab({ outline: rrect(0.1290, 0.0866, 0.0035), holes: [rrect(0.112, 0.070, 0.003)], depth: 0.0054, bevel: 0.0006, bseg: 2, axis: 'y', mat: M.anodBlack }), 0, 0.0802, 0); bb(k, -0.0552, 0.0552, 0.0798, 0.0848, -0.0342, 0.0342, M.aluSatin, 0.0008, 2); pegs(k, 0.0800);
  put(k, cyl(0.0023, 0.0012, glow('#7fe08a', 1.6, { name: 'shakerOn' }), { axis: 'z', seg: 16 }), 0.054, 0.0545, 0.0517); bb(k, -0.060, -0.030, 0.0530, 0.0560, 0.0514, 0.0524, M.aluSatin, 0.0003);
  put(s, tube([[x + 0.03, DECK + 0.020, NZ[1] - 0.051], [x + 0.03, DECK + 0.018, NZ[1] - 0.068], [x + 0.045, DECK + 0.010, NZ[1] - 0.090], [x + 0.050, DECK + 0.0085, NZ[1] - 0.135], [x + 0.050, DECK + 0.0085, Z0 + 0.004]], 0.0030, M.rubber, { sides: 8 }));
  // magnet stand: bridge, black plate, 96 ring magnets
  const m = group('magnetStand'); put(s, m, x, DECK, NZ[3]);
  put(m, slab({ outline: poly([[-0.0655, 0.0052, 0.001], [-0.0480, 0.0052, 0.001], [-0.0480, 0.0520, 0.006], [0.0480, 0.0520, 0.006], [0.0480, 0.0052, 0.001], [0.0655, 0.0052, 0.001], [0.0655, 0.0640, 0.003], [-0.0655, 0.0640, 0.003]]), depth: 0.0880, bevel: 0.0010, bseg: 2, axis: 'z', mat: M.aluSatin }), 0, 0, -0.0440);
  bb(m, -0.0645, 0.0645, 0.0644, 0.0806, -0.0510, 0.0510, M.anodBlack, 0.0015, 2); pegs(m, 0.0804);
  for (let r = 0; r < 8; r++) for (let q = 0; q < 12; q++) put(m, lathe([[0.0033, 0], [0.0033, 0.0052], [0.0017, 0.0052], [0.0017, 0.0010]], M.steel, 12), (q - 5.5) * 0.009, 0.0804, (r - 3.5) * 0.009);
  // tip waste: stainless chute with a sloped plate inside and an upright splash plate
  const w = group('waste'), S = stainless(); put(s, w, WASTE.x, DECK, WASTE.z);
  put(w, slab({ outline: rrect(0.126, 0.196, 0.008), holes: [rrect(0.1228, 0.1928, 0.0065)], depth: 0.0900, bevel: 0.0004, bseg: 1, axis: 'y', mat: S }), 0, 0.0004, 0);
  put(w, slab({ outline: rrect(0.140, 0.210, 0.011), holes: [rrect(0.1150, 0.1850, 0.006)], depth: 0.0024, bevel: 0.0008, bseg: 2, axis: 'y', mat: S }), 0, 0.0906, 0);
  put(w, rbox(0.1200, 0.0014, 0.1900, 0, S), -0.0050, 0.0480, 0, 0, 0, -0.52); bb(w, -0.061, 0.061, 0.0012, 0.0024, -0.096, 0.096, M.void, 0); bb(w, 0.0445, 0.0610, 0.0024, 0.0205, -0.0960, 0.0960, M.void, 0);
  put(w, slab({ outline: poly([[-0.108, 0.0004, 0.001], [0.108, 0.0004, 0.001], [0.108, 0.168, 0.014], [-0.108, 0.168, 0.014]]), depth: 0.0018, bevel: 0.0005, bseg: 2, axis: 'x', mat: S }), 0.0722, 0, 0);
  for (const z of [-0.088, 0.088]) for (const y of [0.112, 0.150]) put(w, screw(0.0026), 0.0721, y, z, 0, -Math.PI / 2, 0);
  // small tool block in front of the waste: two grip paddles and two teaching needles
  const t = group('tools'); put(s, t, WASTE.x, DECK, 0.188); bb(t, -0.050, 0.050, 0.0006, 0.0340, -0.030, 0.030, M.anodBlack, 0.002, 2); bb(t, -0.054, 0.054, 0.0343, 0.0385, -0.034, 0.034, M.aluSatin, 0.0010, 2);
  for (const z of [-0.018, 0.018]) { put(t, lathe([[0.0042, 0.0380], [0.0042, 0.0520, 0.0004], [0.0034, 0.0524], [0.0029, 0.0524], [0.0027, 0.0440]], M.steel, 18), 0.028, 0, z); put(t, lathe([[0.0040, 0.0380], [0.0040, 0.0600, 0.0004], [0.0034, 0.0604], [0.0029, 0.0604], [0.0027, 0.0520]], M.black, 18), -0.020, 0, z); bb(t, -0.034, -0.006, 0.0392, 0.0520, z - 0.0024, z + 0.0024, M.aluSatin, 0.0008); }
  return s;
}

/* ---------------------------------------------------------------- one channel: the lifting part, y = 0 at the end of the tip coupler */
function lift() {
  const c = group('lift'), A = M.anodBlack;
  // stainless coupler with O-ring and round stop disc; the tip collar ends right under the disc
  put(c, lathe([[0, 0], [0.0016, 0], [0.00236, 0.0007], [0.00236, 0.0019], [0.0020, 0.0020], [0.0020, 0.0035], [0.00236, 0.0036], [0.00236, 0.0080], [0.0041, 0.0083, 0.0002], [0.0041, 0.0104, 0.0003], [0.0030, 0.0108], [0.0030, 0.0134], [0.0038, 0.0138, 0.0002], [0.0038, 0.0190, 0.0003], [0.0033, 0.0194], [0.0033, 0.0930]], M.steel, 20));
  put(c, lathe([[0.0020, 0.0020], [0.00255, 0.0023], [0.00264, 0.00275], [0.00255, 0.0032], [0.0020, 0.0035]], M.rubber, 20));
  put(c, lathe([[0.0033, 0.0305], [0.0038, 0.0305], [0.0038, 0.0330], [0.0033, 0.0330]], A, 18));
  // black sleeve, thin guide rod and the clamp that ties them together
  put(c, lathe([[0.0033, 0.0880], [0.0041, 0.0880, 0.0003], [0.0041, 0.0960, 0.0003], [0.0036, 0.0964], [0.0036, 0.0988], [0.0041, 0.0992], [0.0041, 0.1286], [0.0034, 0.1294], [0.0010, 0.1298]], A, 18));
  put(c, cyl(0.0015, 0.0660, M.steel, { seg: 10, bevel: 0 }), 0.0135, 0.0620, 0);
  put(c, slab({ outline: poly([[-0.0050, 0.0600, 0.002], [0.0165, 0.0600, 0.002], [0.0165, 0.0690, 0.002], [-0.0050, 0.0690, 0.002]]), depth: 0.0084, bevel: 0.0006, bseg: 1, mat: A }), 0, 0, -0.0042); put(c, screw(0.0017), -0.0050, 0.0645, 0, 0, -Math.PI / 2, 0);
  // slim body: black core, aluminium side plates, board in the upper half
  put(c, slab({ outline: poly([[-0.0056, 0.1180, 0.0015], [0.0200, 0.1180, 0.003], [0.0335, 0.1340, 0.003], [0.0335, 0.4550, 0.003], [-0.0110, 0.4550, 0.003], [-0.0215, 0.4430, 0.003], [-0.0215, 0.1580, 0.003], [-0.0056, 0.1380, 0.003]]), depth: 0.0066, bevel: 0.0007, bseg: 2, mat: A }), 0, 0, -0.0033);
  const side = poly([[-0.0165, 0.1640, 0.002], [0.0290, 0.1640, 0.002], [0.0290, 0.3040, 0.002], [0.0100, 0.3040, 0.002], [0.0020, 0.3140, 0.002], [-0.0165, 0.3140, 0.002]]), hol = [move(rrect(0.0240, 0.0300, 0.0015), 0.0095, 0.1900), move(rrect(0.0240, 0.0440, 0.0015), 0.0095, 0.2400)];
  for (const sz of [-1, 1]) {
    put(c, slab({ outline: side, holes: hol, depth: 0.0007, bevel: sz > 0 ? 0.0002 : 0, bseg: 1, mat: M.aluSatin }), 0, 0, sz > 0 ? 0.0033 : -0.0040);
    if (sz > 0) for (const [x, y] of [[-0.0120, 0.1690], [0.0245, 0.1690], [-0.0120, 0.3090], [0.0245, 0.2990]]) put(c, cyl(0.0012, 0.0004, M.darkSteel, { axis: 'z', seg: 8, bevel: 0 }), x, y, 0.0038);
  }
  bb(c, -0.0130, 0.0290, 0.3220, 0.4420, 0.0030, 0.0037, pcb(), 0.0001, 1); const chip = (x, y, w, h, m) => bb(c, x - w / 2, x + w / 2, y - h / 2, y + h / 2, 0.0034, 0.0042, m, 0, 0);
  for (const [x, y, w, h] of [[0.004, 0.345, 0.012, 0.012], [0.018, 0.374, 0.009, 0.009], [-0.002, 0.392, 0.007, 0.011], [0.013, 0.412, 0.016, 0.006], [0.020, 0.336, 0.004, 0.006], [0.0245, 0.350, 0.003, 0.005], [-0.009, 0.362, 0.003, 0.006], [-0.009, 0.373, 0.003, 0.003], [0.005, 0.370, 0.005, 0.003], [0.0245, 0.394, 0.004, 0.008], [-0.009, 0.412, 0.003, 0.006], [0.012, 0.392, 0.006, 0.003]]) chip(x, y, w, h, M.black);
  chip(0.008, 0.4325, 0.028, 0.007, M.whiteMatte); for (const [x, y] of [[-0.009, 0.383], [0.0245, 0.364], [0.014, 0.334], [-0.009, 0.336]]) chip(x, y, 0.003, 0.002, M.aluSatin);
  // aluminium Z rail on the left edge, small plug and status light above it
  bb(c, -0.0236, -0.0212, 0.1660, 0.3960, -0.0019, 0.0019, M.aluSatin, 0.0003); bb(c, -0.0228, -0.0212, 0.4060, 0.4200, -0.0026, 0.0026, M.whiteMatte, 0.0003); bb(c, -0.0222, -0.0212, 0.4275, 0.4300, -0.0012, 0.0012, glow('#7fe08a', 1.4, { name: 'channelOn' }), 0.0002);
  put(c, tube([[-0.0020, 0.4540, 0], [-0.0020, 0.4600, 0], [0.0030, 0.4672, 0], [0.0130, 0.4680, 0], [0.0180, 0.4610, 0], [0.0180, 0.4540, 0]], 0.0016, M.rubber, { sides: 6, seg: 16 }));
  return fuse(c);
}
// the part of a channel that rides on the arm's two rails (arm frame)
function slider() {
  const c = group('slider'); bb(c, 0.0347, 0.0455, 0.4720, 0.6000, -0.0042, 0.0042, M.anodBlack, 0.0010, 2);
  for (const y of [0.487, 0.585]) bb(c, 0.0435, 0.0514, y - 0.0088, y + 0.0088, -0.0040, 0.0040, M.steel, 0.0008);
  bb(c, 0.0360, 0.0450, 0.6000, 0.6180, -0.0034, 0.0034, M.aluSatin, 0.0008); put(c, cyl(0.0026, 0.0050, M.black, { seg: 12 }), 0.0405, 0.6178, 0);
  return fuse(c);
}

/* ---------------------------------------------------------------- cable chain */
const LINK = 0.020513, BEND = 0.032;
function link() {
  const c = group('link'); for (const z of [-0.0130, 0.0106]) put(c, slab({ outline: [[-0.0057, -0.0084], [0.0057, -0.0084], [0.0099, -0.0042], [0.0099, 0.0042], [0.0057, 0.0084], [-0.0057, 0.0084], [-0.0099, 0.0042], [-0.0099, -0.0042]], depth: 0.0024, bevel: 0, mat: M.black }), 0, 0, z);
  for (const s of [-1, 1]) bb(c, -0.0048, 0.0048, s > 0 ? 0.0062 : -0.0078, s > 0 ? 0.0078 : -0.0062, -0.0108, 0.0108, M.black, 0); return fuse(c);
}
// point at length s on a path that runs straight for a, turns back on radius R and returns above itself: [u, v, angle]
const chainAt = (s, a, R) => s < a ? [s, 0, 0] : s < a + Math.PI * R ? [a + R * Math.sin((s - a) / R), R * (1 - Math.cos((s - a) / R)), (s - a) / R] : [a - (s - a - Math.PI * R), 2 * R, Math.PI];

/* ---------------------------------------------------------------- X rail and pipetting arm (x = 0 is the channel axis) */
function pipetting(g) {
  const r = group('xRail'); g.add(r);
  bb(r, -0.798, 0.798, 0.6680, 0.7420, -0.3818, -0.3450, M.alu, 0.0020, 2); for (const y of [0.6850, 0.7250]) bb(r, -0.796, 0.796, y - 0.0048, y + 0.0048, -0.3452, -0.3345, M.steel, 0.0010); bb(r, -0.796, 0.796, 0.7015, 0.7085, -0.3452, -0.3425, M.rubber, 0.0004);
  bb(r, -0.798, -0.7460, 0.6600, 0.7410, -0.3440, -0.3020, M.anodBlack, 0.003, 2); put(r, cyl(0.0200, 0.0420, M.black, { seg: 24 }), -0.7720, 0.6185, -0.3240); // belt drive
  bb(r, -0.798, 0.798, 0.7424, 0.7436, -0.3720, -0.3390, M.aluSatin, 0.0003); bb(r, -0.798, 0.798, 0.7436, 0.7530, -0.3732, -0.3720, M.aluSatin, 0.0003);
  const XF = 0.060, LEN = 40 * LINK, YC = 0.7525, ZC = -0.3550, links = [], lp = link(); bb(r, XF - 0.030, XF + 0.002, 0.7440, 0.7640, -0.3690, -0.3410, M.aluSatin, 0.0012, 2);
  fuse(r);
  for (let i = 0; i < 40; i++) { const o = lp.clone(); o.name = 'link' + i; o.userData.dyn = true; g.add(o); links.push(o); }

  const a = group('arm'); a.userData.dyn = true; g.add(a);
  // carriage, upright plate down to the lower guide, beam that reaches to the front
  bb(a, -0.030, 0.120, 0.6600, 0.7520, -0.3370, -0.3005, M.anodBlack, 0.0030, 2);
  put(a, slab({ outline: poly([[0.034, 0.126, 0.004], [0.120, 0.126, 0.004], [0.120, 0.760, 0.010], [-0.046, 0.760, 0.010], [-0.046, 0.455, 0.010], [0.034, 0.395, 0.020]]), depth: 0.012, bevel: 0.0015, axis: 'z', mat: M.grey1 }), 0, 0, -0.3000);
  for (const [x, y] of [[-0.030, 0.742], [0.104, 0.742], [-0.030, 0.672], [0.104, 0.672], [0.048, 0.200], [0.106, 0.200]]) put(a, screw(0.0034), x, y, -0.2879);
  const bar = poly([[-0.2865, 0.4400, 0.004], [-0.0400, 0.4400, 0.030], [0.0900, 0.4700, 0.030], [0.2560, 0.4700, 0.008], [0.2865, 0.4960, 0.004], [0.2865, 0.5880, 0.004], [0.2640, 0.6120, 0.008], [-0.2865, 0.6120, 0.004]]);
  put(a, slab({ outline: bar, depth: 0.0075, bevel: 0.0012, bseg: 2, axis: 'x', mat: M.charcoal }), 0.0522, 0, 0);
  put(a, slab({ outline: bar, holes: [[-0.235, 0.490, 0.011, 0.044], [-0.205, 0.490, 0.011, 0.044], [-0.110, 0.526, 0.100, 0.078], [0.020, 0.540, 0.100, 0.060], [0.140, 0.541, 0.090, 0.060], [0.238, 0.541, 0.050, 0.060]].map(([z, y, w, h]) => move(rrect(w, h, Math.min(w, h) * 0.22), z, y)), depth: 0.0075, bevel: 0.0012, bseg: 2, axis: 'x', mat: M.charcoal }), 0.1125, 0, 0);
  bb(a, 0.0600, 0.1060, 0.4820, 0.6060, -0.2860, 0.2840, M.black, 0.0010); bb(a, 0.0600, 0.1120, 0.6085, 0.6115, -0.2860, 0.2640, M.aluSatin, 0.0006);
  for (const x of [0.0605, 0.1035]) put(a, slab({ outline: poly([[-0.2878, 0.3150, 0.004], [-0.2790, 0.3150, 0.004], [-0.1500, 0.4420, 0.012], [-0.1500, 0.4830, 0.001], [-0.2878, 0.4830, 0.001]]), depth: 0.0080, bevel: 0.0010, bseg: 2, axis: 'x', mat: M.charcoal }), x, 0, 0);
  // two guide rails and the drive strip for the channels
  for (const y of [0.487, 0.585]) bb(a, 0.0466, 0.0518, y - 0.0044, y + 0.0044, -0.2780, 0.2860, M.steel, 0.0008); bb(a, 0.0490, 0.0518, 0.5320, 0.5400, -0.2780, 0.2860, M.aluSatin, 0.0005);
  for (const y of [0.487, 0.585]) for (let i = 0; i < 14; i++) put(a, cyl(0.0017, 0.0006, M.darkSteel, { axis: 'x', seg: 10, bevel: 0 }), 0.0461, y, -0.2560 + i * 0.0400); // rail screws
  // front plate with brass stand-offs, upper tie rod
  put(a, slab({ outline: poly([[-0.0260, 0.4680, 0.004], [0.1035, 0.4680, 0.004], [0.1225, 0.4870, 0.004], [0.1225, 0.5950, 0.004], [0.1035, 0.6140, 0.004], [-0.0260, 0.6140, 0.004], [-0.0460, 0.5940, 0.004], [-0.0460, 0.4880, 0.004]]), holes: [move(rrect(0.0080, 0.0420, 0.0039), 0.0140, 0.5380), move(rrect(0.0080, 0.0420, 0.0039), 0.0580, 0.5380)], depth: 0.006, bevel: 0.0011, bseg: 2, mat: M.aluSatin }), 0, 0, 0.2872);
  bb(a, 0.004, 0.068, 0.5120, 0.5640, 0.2840, 0.2866, M.black, 0.0006); bb(a, 0.0180, 0.0540, 0.6120, 0.6270, 0.2790, 0.2925, M.black, 0.0012, 2); bb(a, 0.0240, 0.0480, 0.6268, 0.6315, 0.2820, 0.2895, M.grey3, 0.0008);
  for (const [x, y] of [[-0.0320, 0.4870], [-0.0320, 0.5950], [0.1085, 0.4870], [0.1085, 0.5950], [0.0360, 0.4790], [0.0360, 0.6030]]) { const small = x === 0.0360; put(a, cyl(small ? 0.0042 : 0.0060, small ? 0.0040 : 0.0090, M.brass, { axis: 'z', seg: 6 }), x, y, 0.2934); put(a, cyl(0.0024, 0.0014, M.darkSteel, { axis: 'z', seg: 12 }), x, y, small ? 0.2972 : 0.3022); }
  put(a, cyl(0.0038, 0.5740, M.steel, { axis: 'z', seg: 18 }), -0.0320, 0.5950, -0.2880); for (const z of [-0.2878, 0.2790]) put(a, cyl(0.0064, 0.0080, M.anodBlack, { axis: 'z', seg: 18 }), -0.0320, 0.5950, z);
  // cable chain along the beam, end brackets, hoses to the carriage
  const z0 = -0.262, run = 0.300, R2 = 0.024, n2 = 24, zx = 0.0860; for (let i = 0; i < n2; i++) { const [u, v, p] = chainAt((i + 0.5) * LINK, run, R2), o = group(); put(a, o, zx, 0.6210 + v, z0 + u); o.rotation.y = -Math.PI / 2; const k = lp.clone(); k.rotation.z = p; o.add(k); }
  bb(a, zx - 0.0150, zx + 0.0150, 0.6118, 0.6400, z0 - 0.0140, z0 + 0.0010, M.aluSatin, 0.0012, 2);
  const zEnd = z0 + run - (n2 * LINK - run - Math.PI * R2); bb(a, zx - 0.0150, zx + 0.0150, 0.6560, 0.6800, zEnd - 0.0160, zEnd + 0.0010, M.aluSatin, 0.0012, 2); bb(a, zx + 0.0146, zx + 0.0172, 0.6120, 0.6780, zEnd - 0.0160, zEnd + 0.0010, M.aluSatin, 0.0006);
  for (const [dx, r0] of [[-0.008, 0.0030], [0.000, 0.0024], [0.0075, 0.0030]]) put(a, tube([[zx + dx, 0.6250, z0 - 0.012], [zx + dx, 0.6300, z0 - 0.020], [zx + dx * 0.8, 0.6620, -0.2825], [zx + dx * 0.6, 0.7200, -0.2830], [zx + dx * 0.5 - 0.004, 0.7680, -0.2890], [0.0640 + dx, 0.8000, -0.3110], [0.0640 + dx, 0.8160, -0.3330]], r0, M.rubber, { sides: 8, seg: 28 }));
  bb(a, 0.0330, 0.0880, 0.7500, 0.8300, -0.3395, -0.3365, M.aluSatin, 0.0006); bb(a, 0.0330, 0.0880, 0.8268, 0.8296, -0.3680, -0.3380, M.aluSatin, 0.0006); // chain bracket
  fuse(a);

  const lf = lift(), sl = slider(), ch = [];
  for (let i = 0; i < 8; i++) {
    const c = sl.clone(), l = lf.clone(), t = tip(); c.name = 'channel' + i; l.name = 'lift' + i; t.name = 'tip' + i; c.userData.dyn = l.userData.dyn = t.userData.dyn = true; l.add(t); c.add(l); a.add(c); ch.push({ c, l, t });
  }
  const st = { x: WASTE.x, z: ch.map((_, i) => 0.030 + (i - 3.5) * 0.009), y: ch.map(() => UP), tips: ch.map(() => false) };
  // y is the lowest point of a channel: the tip end with a tip, the coupler end without one. Values that are left out stay as they are.
  const set = ({ x, z, y, tips } = {}) => {
    if (x !== undefined) st.x = x; a.position.x = st.x;
    for (let i = 0; i < 8; i++) {
      if (z) st.z[i] = z[i]; if (y) st.y[i] = y[i]; if (tips) st.tips[i] = !!tips[i];
      const { c, l, t } = ch[i], on = st.tips[i]; c.position.z = st.z[i]; l.position.y = st.y[i] + (on ? TIP_ADD : 0);
      t.position.y = on ? TIP_OVER : 0.004; t.scale.setScalar(on ? 1 : 1e-6); // a tip that is off shrinks to a point inside the coupler
    }
    const run1 = (st.x + 0.060 - XF + LEN - Math.PI * BEND) / 2; links.forEach((o, i) => { const [u, v, p] = chainAt((i + 0.5) * LINK, run1, BEND); o.position.set(XF + u, YC + v, ZC); o.rotation.z = p; });
    return st;
  };
  set();
  g.userData.head = { set, state: st, park: () => set({ x: WASTE.x, z: ch.map((_, i) => 0.030 + (i - 3.5) * 0.009), y: ch.map((_, i) => UP - (st.tips[i] ? TIP_ADD : 0)) }), tipLength: TIP_ADD, limits: { xMin: -0.69, xMax: 0.675, yMin: NEST + 0.002, yMax: UP - TIP_ADD, yMaxNoTip: UP, zMin: -0.205, zMax: 0.2775, pitchMin: 0.009 } };
}

/* ---------------------------------------------------------------- front cover, hinged at its top edge */
function cover(g) {
  const c = group('cover'), w = 0.7510, K1 = M.black; put(g, c, 0, 0.7620, 0.3905);
  put(c, cyl(0.0046, 2 * w, K1, { axis: 'x', seg: 18 }), -w, 0, 0); bb(c, -w, w, -0.0185, -0.0010, -0.0040, 0.0040, K1, 0.0012, 2);
  for (const sx of [-1, 1]) bb(c, sx > 0 ? w - 0.0095 : -w, sx > 0 ? w : -w + 0.0095, -0.4800, -0.0150, -0.0036, 0.0036, K1, 0.0012, 2);
  // upper and lower smoked sheet with the fold line and its clips
  for (const [y0, y1] of [[-0.2470, -0.0150], [-0.4830, -0.2495]]) put(c, slab({ outline: move(rrect(2 * w - 0.012, y1 - y0, 0.001), 0, (y0 + y1) / 2), depth: 0.0030, bevel: 0, mat: smoked(), back: false }), 0, 0, -0.0015);
  for (let i = 0; i < 5; i++) { const x = -0.60 + i * 0.30; put(c, slab({ outline: rrect(0.040, 0.026, 0.0085), depth: 0.0046, bevel: 0.0016, bseg: 3, mat: K1 }), x, -0.2483, 0.0019); put(c, slab({ outline: rrect(0.040, 0.026, 0.0085), depth: 0.0030, bevel: 0.0010, bseg: 2, mat: K1 }), x, -0.2483, -0.0049); put(c, cyl(0.0024, 0.0320, M.darkSteel, { axis: 'x', seg: 12 }), x - 0.016, -0.2483, 0.0066); }
  // bottom bar with the track scale, a soft grip edge below
  put(c, slab({ outline: poly([[-0.0042, -0.5230, 0.002], [0.0064, -0.5230, 0.003], [0.0094, -0.5140, 0.002], [0.0060, -0.4760, 0.002], [-0.0042, -0.4760, 0.001]]), depth: 2 * w, bevel: 0.0012, bseg: 2, axis: 'x', mat: K1 }), -w, 0, 0);
  const tilt = Math.atan2(0.0034, 0.0380), scale = decal(1.236, 0.0200, (k, W2, H2) => {
    const x = (t) => W2 / 2 + (t - 28) * 22.5; k.fillStyle = '#e9ebec'; k.textAlign = 'center'; k.font = '500 6.6px "Helvetica Neue", Helvetica, Arial, sans-serif';
    for (let t = 1; t <= 55; t++) k.fillRect(x(t) - 0.22, 3.0, 0.44, t % 5 === 1 ? 14 : 9.5);
    for (let t = 1; t <= 54; t++) { const cx = x(t) + 11.25; if (t === 1 || t % 5 === 0) k.fillText(String(t), cx, 8.0); else { k.beginPath(); k.arc(cx, 8.0, 0.75, 0, 7); k.fill(); } }
  }, { px: 6 }); put(c, scale, 0, -0.4945, 0.0082, -tilt, 0, 0);
  for (const x of [-0.72, -0.36, 0, 0.36, 0.72]) put(c, screw(0.0024), x, -0.0098, 0.0041);
  fuse(c); hinge(g, 'cover', c, 'x', 0, -deg(120));
  // fixed hinge side: dark strip under the header and four knuckles
  const f = group('hingeSide'); g.add(f); bb(f, -0.7530, 0.7530, 0.7600, 0.7752, 0.3620, 0.3820, M.charcoal, 0.001);
  for (const x of [-0.70, -0.24, 0.24, 0.70]) bb(f, x - 0.020, x + 0.020, 0.7665, 0.7752, 0.3800, 0.3930, M.anodBlack, 0.0015, 2);
  return f;
}

export function build() {
  const g = rig(group('star')), fixed = group('fixed'); g.add(fixed);
  housing(fixed); deck(fixed); modules(fixed); const top = fixed.getObjectByName('top'); g.add(top); fuse(top, false);
  const proto = carrier();
  'ABCDEF'.split('').forEach((k, i) => {
    const x = trackX(2 + 7 * i) + 3 * PITCH, c = proto.clone(); c.name = 'carrier' + k; put(g, c, x, DECK, 0);
    NZ.forEach((z, n) => anchor(g, k + n, g, x, NEST, z));
  });
  const mx = trackX(44) + 3.5 * PITCH; anchor(g, 'shaker', g, mx, NEST, NZ[1]); anchor(g, 'magnet', g, mx, NEST, NZ[3]);
  fixed.add(cover(g)); fuse(fixed);
  pipetting(g);
  g.traverse((o) => { if (o.isMesh && o.material.userData.pt?.kind === 'thin') o.castShadow = false; }); // clear sheets let raster light through
  g.userData.deckY = DECK; g.userData.nestY = NEST; g.userData.waste = { ...WASTE };
  return g;
}
