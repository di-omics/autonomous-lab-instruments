// Labware to SBS footprint. Every plate's origin is its bottom centre, long side along x, row A toward -z (away from the viewer).
import { THREE, M, paint, slab, rrect, poly, circle, move, rbox, cyl, lathe, group, put, extrudeGeo, latheGeo } from 'kit';

export const PLATE = { w: 0.12776, d: 0.08548, h: 0.01435, pitch96: 0.009, pitch384: 0.0045 };
const G = new Map(), geo = (k, f) => { if (!G.has(k)) G.set(k, f()); return G.get(k); };
const mesh = (g, m) => { const o = new THREE.Mesh(g, m); o.castShadow = o.receiveShadow = true; return o; };
const up = (g) => { const m = new THREE.Matrix4().set(1, 0, 0, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 0, 1); g.applyMatrix4(m); const a = g.index.array; for (let i = 0; i < a.length; i += 3) { const t = a[i + 1]; a[i + 1] = a[i + 2]; a[i + 2] = t; } return g; };

// well centre in plate space, for 96 (8 x 12) or 384 (16 x 24)
export function wellXZ(n, row, col) { const c = n === 96 ? 12 : 24, r = n === 96 ? 8 : 16, p = n === 96 ? 0.009 : 0.0045; return [(col - (c - 1) / 2) * p, (row - (r - 1) / 2) * p]; }

const outline = (inset, r, notch = 0.004) => { const w = PLATE.w - 2 * inset, d = PLATE.d - 2 * inset; return poly([[-w / 2 + notch, -d / 2, 0.001], [w / 2, -d / 2, r], [w / 2, d / 2, r], [-w / 2 + notch, d / 2, 0.001], [-w / 2, d / 2 - notch, 0.001], [-w / 2, -d / 2 + notch, 0.001]]); };

// A microplate. n 96 | 384. mat = body plastic. wells: true adds an instanced set of liquids you can tint and fill.
// userData.setWell(i, level 0..1, colorHex) with i = row * cols + col.
export function plate({ n = 96, mat = M.psWhite, wells = true, lid = false, depth = null } = {}) {
  const g = group('plate'), H = depth ?? PLATE.h, rows = n === 96 ? 8 : 16, cols = n === 96 ? 12 : 24, wr = n === 96 ? 0.00343 : 0.00168, wd = Math.min(H - 0.0022, n === 96 ? 0.0109 : 0.0115) + (H - PLATE.h > 0 ? H - PLATE.h : 0) * 0.9;
  g.add(mesh(geo(`skirt${H}`, () => up(extrudeGeo(outline(0, 0.0032), [], 0.0026, 0.0004, 2))), mat));
  g.add(mesh(geo(`wall${H}`, () => up(extrudeGeo(outline(0.0016, 0.003), [], H - 0.0040, 0.0003, 1))), mat));
  const deck = geo(`deck${n}`, () => { const hs = []; for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) { const [x, z] = wellXZ(n, r, c); hs.push(move(n === 96 ? circle(wr, 22) : rrect(wr * 2, wr * 2, 0.0005), x, z)); } return up(extrudeGeo(outline(0.0016, 0.003), hs, 0.0014, 0.00022, 1)); });
  // the wall body is solid, so wells are cups that start at the deck top and sit inside a dark well colour
  const body = g.children[1]; body.geometry = geo(`wallopen${n}|${H}`, () => { const hs = []; for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) { const [x, z] = wellXZ(n, r, c); hs.push(move(n === 96 ? circle(wr * 0.985, 22) : rrect(wr * 1.97, wr * 1.97, 0.0005), x, z)); } return up(extrudeGeo(outline(0.0016, 0.003), hs, H - 0.0040, 0, 1)); });
  body.position.y = 0.0026;
  const top = mesh(deck, mat); top.position.y = H - 0.0014; g.add(top);
  const bottom = rbox(PLATE.w - 0.005, 0.0008, PLATE.d - 0.005, 0, mat); put(g, bottom, 0, H - wd - 0.0002, 0);
  if (wells) {
    const lg = geo(`liq${n}`, () => n === 96 ? latheGeo([[wr * 0.97, 0], [wr * 0.97, 0.92, 0.02], [wr * 0.86, 0.985], [0, 0.965]], 18) : up(extrudeGeo(rrect(wr * 1.94, wr * 1.94, 0.0005), [], 1, 0.0002, 1)));
    const im = new THREE.InstancedMesh(lg, M.liquid, rows * cols); im.name = 'wells'; im.userData.wells = n; im.userData.level = new Float32Array(rows * cols); im.userData.rgb = new Uint8Array(rows * cols * 3).fill(255); im.userData.full = new Float32Array(rows * cols * 16); im.frustumCulled = false;
    const col = new THREE.Color(0xffffff), m4 = new THREE.Matrix4(); const y0 = H - wd + 0.0003, full = wd - 0.0005;
    for (let i = 0; i < rows * cols; i++) { im.setColorAt(i, col); const [x, z] = wellXZ(n, Math.floor(i / cols), i % cols); m4.makeScale(1, full, 1); m4.setPosition(x, y0, z); m4.toArray(im.userData.full, i * 16); }
    g.userData.setWell = (i, level, hex) => { const r = Math.floor(i / cols), c = i % cols, [x, z] = wellXZ(n, r, c); im.userData.level[i] = level; m4.makeScale(1, Math.max(1e-6, level * full), 1); if (level <= 0.001) m4.makeScale(1e-6, 1e-6, 1e-6); m4.setPosition(x, y0, z); im.setMatrixAt(i, m4); if (hex !== undefined) { im.setColorAt(i, col.set(hex)); const v = col.getHex(); im.userData.rgb[i * 3] = v >> 16; im.userData.rgb[i * 3 + 1] = (v >> 8) & 255; im.userData.rgb[i * 3 + 2] = v & 255; } im.instanceMatrix.needsUpdate = true; if (im.instanceColor) im.instanceColor.needsUpdate = true; };
    for (let i = 0; i < rows * cols; i++) g.userData.setWell(i, 0);
    g.userData.n = n; g.userData.rows = rows; g.userData.cols = cols; g.add(im);
  }
  if (lid) put(g, plateLid(), 0, H - 0.006, 0);
  g.userData.h = H; return g;
}

// Clear polystyrene lid, sits over the top 8 mm of a plate
export function plateLid(mat = M.clear) { const g = group('lid'); g.add(mesh(geo('lid', () => up(extrudeGeo(outline(-0.0004, 0.0036), [], 0.0082, 0.0006, 2, { back: false }))), mat)); return g; }

// Cheap plate for stacks in hotels and incubators (no wells)
export function stackPlate(mat = M.psWhite) { const g = group('stackPlate'); g.add(mesh(geo('sp0', () => up(extrudeGeo(outline(0, 0.0032), [], 0.0026, 0.0004, 1))), mat)); const b = mesh(geo('sp1', () => up(extrudeGeo(outline(0.0016, 0.003), [], PLATE.h - 0.0026, 0.0004, 1))), mat); b.position.y = 0.0026; g.add(b); return g; }

// Rack of 96 black conductive tips. userData.setTip(i, visible) with i = row * 12 + col
export function tipRack({ body = paint('#2f6f9f', { r: 0.4 }), tips = true } = {}) {
  const g = group('tipRack'), H = 0.046;
  put(g, slab({ outline: outline(0, 0.003), depth: 0.004, bevel: 0.0005, axis: 'y', mat: M.psBlack }), 0, 0, 0);
  g.add(mesh(geo('tr-wall', () => { const o = outline(0.002, 0.003), i = outline(0.0036, 0.002); return up(extrudeGeo(o, [i], H - 0.006, 0.0003, 1)); }), M.psBlack)); g.children[1].position.y = 0.004;
  const deck = mesh(geo('tr-deck', () => { const hs = []; for (let r = 0; r < 8; r++) for (let c = 0; c < 12; c++) { const [x, z] = wellXZ(96, r, c); hs.push(move(circle(0.0036, 18), x, z)); } return up(extrudeGeo(outline(0.0012, 0.003), hs, 0.0022, 0.0003, 1)); }), body); deck.position.y = H - 0.0022; g.add(deck);
  if (tips) {
    const im = new THREE.InstancedMesh(tipGeo(), M.tipBlack, 96); im.name = 'tips'; im.userData.tips = true; im.userData.level = new Float32Array(96); im.userData.full = new Float32Array(96 * 16); im.frustumCulled = false; const m4 = new THREE.Matrix4(); for (let i = 0; i < 96; i++) { const [x, z] = wellXZ(96, Math.floor(i / 12), i % 12); m4.makeTranslation(x, H + 0.0085, z); m4.toArray(im.userData.full, i * 16); }
    g.userData.setTip = (i, on) => { const [x, z] = wellXZ(96, Math.floor(i / 12), i % 12); if (on) m4.makeTranslation(x, H + 0.0085, z); else { m4.makeScale(1e-6, 1e-6, 1e-6); m4.setPosition(x, 0, z); } im.setMatrixAt(i, m4); im.userData.level[i] = on ? 1 : 0; im.instanceMatrix.needsUpdate = true; };
    for (let i = 0; i < 96; i++) g.userData.setTip(i, true); g.add(im);
  }
  g.userData.h = H; return g;
}
// Black conductive tip, origin at its collar top, pointing down (about 50 mm long)
export const tipGeo = () => geo('tip', () => latheGeo([[0.0003, -0.0505], [0.0006, -0.0505], [0.0011, -0.044], [0.0024, -0.018], [0.0031, -0.009], [0.0039, -0.0085], [0.0039, -0.0005, 0.0003], [0.0034, 0, 0.0002], [0.0029, -0.0005], [0.0027, -0.008]], 16));
export const tip = () => mesh(tipGeo(), M.tipBlack);

// Reagent trough, long side along z to suit eight channels. fill 0..1 with a colour
export function trough({ w = 0.019, d = 0.085, h = 0.06, mat = M.ppNatural, color = '#e8b7c4', fill = 0.6 } = {}) {
  const g = group('trough'), o = rrect(w, d, 0.004), i = rrect(w - 0.0024, d - 0.0024, 0.003);
  put(g, slab({ outline: o, holes: [i], depth: h, bevel: 0.0005, axis: 'y', mat }), 0, 0, 0); put(g, slab({ outline: o, depth: 0.0015, bevel: 0.0004, axis: 'y', mat }), 0, 0, 0);
  const l = slab({ outline: i, depth: 1, bevel: 0.0002, bseg: 1, axis: 'y', mat: paint(color, { r: 0.1, coat: 1, coatR: 0.02 }) }); l.scale.y = Math.max(0.001, (h - 0.004) * fill); put(g, l, 0, 0.0014, 0); g.userData.liquid = l; g.userData.setFill = (f) => { l.scale.y = Math.max(0.001, (h - 0.004) * f); }; return g;
}
// Glass media bottle with blue cap, about 250 mL
export function bottle({ r = 0.035, h = 0.12, color = '#d9eef4', fill = 0.6, cap = paint('#2b68b1', { r: 0.4 }) } = {}) {
  const g = group('bottle');
  g.add(lathe([[0, 0.001], [r * 0.9, 0, 0.003], [r, 0.004, 0.003], [r, h * 0.72, 0.012], [r * 0.5, h * 0.9, 0.006], [r * 0.5, h]], M.clear, 40));
  put(g, cyl(r * 0.94, h * 0.7 * fill, paint(color, { r: 0.08, coat: 1, coatR: 0.02 }), { bevel: 0.002 }), 0, 0.003, 0); put(g, cyl(r * 0.58, 0.018, cap, { bevel: 0.0015 }), 0, h - 0.004, 0); return g;
}
