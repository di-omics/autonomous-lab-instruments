// Modelling kit for the functional units hall.
// Units are metres. Y is up. An instrument's front faces +Z. Origin = centre of its footprint, at the surface it stands on.
// One geometry source feeds both the path traced film and the interactive page.
import * as THREE from 'three';

export { THREE };
export const FONT = '"Helvetica Neue", Helvetica, Arial, sans-serif';

/* ------------------------------------------------------------------ materials */
const cache = new Map();

// r roughness, m metalness, coat clearcoat, grain = powder coat micro bump, brush = 'x'|'y'|'z' brushed metal direction
export function paint(hex, { r = 0.45, m = 0, coat = 0, coatR = 0.08, grain = 0, brush = null, name = '' } = {}) {
  const key = ['p', hex, r, m, coat, coatR, grain, brush].join('|');
  if (cache.has(key)) return cache.get(key);
  const mat = new THREE.MeshPhysicalMaterial({ color: new THREE.Color(hex), roughness: r, metalness: m, clearcoat: coat, clearcoatRoughness: coatR });
  mat.name = name || key;
  mat.userData.pt = { kind: 'opaque', grain, brush };
  cache.set(key, mat);
  return mat;
}

// Thin walled clear or tinted sheet: tint is the colour of light that passes one wall.
export function sheet(tintHex = '#f4f8f9', { r = 0.04, opacity = 0.14, name = '' } = {}) {
  const key = ['g', tintHex, r, opacity].join('|');
  if (cache.has(key)) return cache.get(key);
  const mat = new THREE.MeshPhysicalMaterial({ color: new THREE.Color(tintHex), roughness: r, metalness: 0, transparent: true, opacity, depthWrite: false, side: THREE.DoubleSide, clearcoat: 1, clearcoatRoughness: r });
  mat.name = name || key;
  mat.userData.pt = { kind: 'thin', tint: tintHex };
  cache.set(key, mat);
  return mat;
}

// Light emitting surface. level 1 = a bright screen, 4+ = a light strip.
export function glow(hex = '#ffffff', level = 1, { name = '', led = null } = {}) {
  const key = ['e', hex, level, led].join('|');
  if (cache.has(key)) return cache.get(key);
  const mat = new THREE.MeshPhysicalMaterial({ color: 0x000000, roughness: 0.5, emissive: new THREE.Color(hex), emissiveIntensity: level });
  mat.name = name || key;
  mat.userData.pt = { kind: 'emit', led };
  cache.set(key, mat);
  return mat;
}

const lazy = (f) => { let v; return () => (v ??= f()); };
const defs = {
  // housings
  white: lazy(() => paint('#ebecec', { r: 0.42, grain: 0.35, name: 'white' })),            // satin powder coat, the default instrument white
  whiteGloss: lazy(() => paint('#eeefef', { r: 0.35, coat: 0.7, coatR: 0.1, name: 'whiteGloss' })), // moulded ABS
  whiteMatte: lazy(() => paint('#eeeeec', { r: 0.85, name: 'whiteMatte' })),
  grey1: lazy(() => paint('#cfd2d4', { r: 0.42, grain: 0.3, name: 'grey1' })),
  grey2: lazy(() => paint('#9ea2a6', { r: 0.42, grain: 0.3, name: 'grey2' })),
  grey3: lazy(() => paint('#5d6268', { r: 0.42, grain: 0.3, name: 'grey3' })),
  charcoal: lazy(() => paint('#2c2e31', { r: 0.42, grain: 0.3, name: 'charcoal' })),
  black: lazy(() => paint('#111214', { r: 0.4, grain: 0.2, name: 'black' })),
  blackGloss: lazy(() => paint('#08090a', { r: 0.2, coat: 1, coatR: 0.03, name: 'blackGloss' })),
  void: lazy(() => paint('#030303', { r: 0.95, name: 'void' })),                              // inside of slots and gaps
  rubber: lazy(() => paint('#161616', { r: 0.8, name: 'rubber' })),
  // metals
  alu: lazy(() => paint('#d3d5d7', { r: 0.34, m: 1, brush: 'x', name: 'alu' })),
  aluY: lazy(() => paint('#d3d5d7', { r: 0.34, m: 1, brush: 'y', name: 'aluY' })),
  aluSatin: lazy(() => paint('#c9ccce', { r: 0.42, m: 1, name: 'aluSatin' })),               // bead blasted, anodised clear
  steel: lazy(() => paint('#c3c6c9', { r: 0.2, m: 1, name: 'steel' })),
  darkSteel: lazy(() => paint('#5a5d61', { r: 0.35, m: 1, name: 'darkSteel' })),
  anodBlack: lazy(() => paint('#1b1c1f', { r: 0.38, m: 0.55, name: 'anodBlack' })),
  brass: lazy(() => paint('#c9a45c', { r: 0.28, m: 1, name: 'brass' })),
  // clear parts
  clear: lazy(() => sheet('#f3f8f9', { r: 0.03, opacity: 0.1, name: 'clear' })),
  smoke: lazy(() => sheet('#5c6166', { r: 0.03, opacity: 0.5, name: 'smoke' })),
  smokeDark: lazy(() => sheet('#26282b', { r: 0.03, opacity: 0.78, name: 'smokeDark' })),
  frost: lazy(() => sheet('#e6ecee', { r: 0.35, opacity: 0.4, name: 'frost' })),
  // labware plastics
  ppNatural: lazy(() => paint('#e3e7e8', { r: 0.38, coat: 0.3, coatR: 0.15, name: 'ppNatural' })),
  psWhite: lazy(() => paint('#f0f1f1', { r: 0.3, coat: 0.5, coatR: 0.08, name: 'psWhite' })),
  psBlack: lazy(() => paint('#121315', { r: 0.3, coat: 0.5, coatR: 0.08, name: 'psBlack' })),
  tipBlack: lazy(() => paint('#17181a', { r: 0.35, name: 'tipBlack' })),
  liquid: lazy(() => paint('#ffffff', { r: 0.12, coat: 1, coatR: 0.02, name: 'liquid' })),     // tinted per well
};
// M.white, M.alu ... each is one shared material
export const M = new Proxy({}, { get: (_, k) => { if (!defs[k]) throw new Error('no material M.' + String(k)); return defs[k](); } });

/* ------------------------------------------------------------------ 2D outlines: arrays of [x, y], counter clockwise */
const arc = (cx, cy, r, a0, a1, n) => Array.from({ length: n + 1 }, (_, i) => { const a = a0 + (a1 - a0) * i / n; return [cx + r * Math.cos(a), cy + r * Math.sin(a)]; });
const nseg = (r, sweep = Math.PI / 2) => Math.max(2, Math.min(16, Math.ceil(sweep / (Math.PI / 2) * (3 + Math.sqrt(Math.max(r, 0) * 1000) * 0.9))));

// Rounded polygon. pts: [[x, y, radius?], ...] counter clockwise. r = default corner radius.
export function poly(pts, r = 0) {
  const out = [], N = pts.length;
  for (let i = 0; i < N; i++) {
    const [x, y, rr] = pts[i], p = pts[(i + N - 1) % N], q = pts[(i + 1) % N];
    let rad = rr ?? r;
    if (!rad) { out.push([x, y]); continue; }
    let ax = p[0] - x, ay = p[1] - y, bx = q[0] - x, by = q[1] - y;
    const la = Math.hypot(ax, ay), lb = Math.hypot(bx, by); ax /= la; ay /= la; bx /= lb; by /= lb;
    const dot = Math.max(-1, Math.min(1, ax * bx + ay * by)), ang = Math.acos(dot);
    if (Math.PI - ang < 0.02) { out.push([x, y]); continue; }
    let d = rad / Math.tan(ang / 2); const dm = Math.min(la, lb) * 0.499; if (d > dm) { d = dm; rad = d * Math.tan(ang / 2); }
    const s = [x + ax * d, y + ay * d], e = [x + bx * d, y + by * d];
    let mx = ax + bx, my = ay + by; const ml = Math.hypot(mx, my); mx /= ml; my /= ml;
    const h = rad / Math.sin(ang / 2), c = [x + mx * h, y + my * h];
    let a0 = Math.atan2(s[1] - c[1], s[0] - c[0]), a1 = Math.atan2(e[1] - c[1], e[0] - c[0]);
    let dA = a1 - a0; while (dA > Math.PI) dA -= 2 * Math.PI; while (dA < -Math.PI) dA += 2 * Math.PI;
    out.push(...arc(c[0], c[1], rad, a0, a0 + dA, nseg(rad, Math.abs(dA))));
  }
  return out;
}
// Rounded rectangle centred on 0,0. r = number or [bottomLeft, bottomRight, topRight, topLeft]
export function rrect(w, h, r = 0) { const q = Array.isArray(r) ? r : [r, r, r, r]; return poly([[-w / 2, -h / 2, q[0]], [w / 2, -h / 2, q[1]], [w / 2, h / 2, q[2]], [-w / 2, h / 2, q[3]]]); }
export function circle(r, n = 0) { n = n || Math.max(12, Math.min(64, Math.ceil(10 + Math.sqrt(r * 1000) * 4))); return Array.from({ length: n }, (_, i) => [r * Math.cos(2 * Math.PI * i / n), r * Math.sin(2 * Math.PI * i / n)]); }
export const move = (pts, x, y) => pts.map((p) => [p[0] + x, p[1] + y]);

/* ------------------------------------------------------------------ geometry builders with exact normals */
class B { // triangle soup builder
  constructor() { this.p = []; this.n = []; this.i = []; }
  v(x, y, z, nx, ny, nz) { this.p.push(x, y, z); this.n.push(nx, ny, nz); return this.p.length / 3 - 1; }
  tri(a, b, c) { this.i.push(a, b, c); }
  quad(a, b, c, d) { this.i.push(a, b, c, a, c, d); }
  geo() {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(this.p, 3));
    g.setAttribute('normal', new THREE.Float32BufferAttribute(this.n, 3));
    g.setIndex(this.i);
    return g;
  }
}
const area2 = (c) => { let s = 0; for (let i = 0, n = c.length; i < n; i++) { const a = c[i], b = c[(i + 1) % n]; s += a[0] * b[1] - b[0] * a[1]; } return s; };
const clean = (c) => c.filter((p, i) => { const q = c[(i + c.length - 1) % c.length]; return Math.hypot(p[0] - q[0], p[1] - q[1]) > 1e-7; });

// Extrude an outline (with holes) along z from 0 to depth, with rounded edges of radius bevel on both caps.
export function extrudeGeo(outline, holes, depth, bevel = 0, bseg = 3, { back = true, crease = 0.6 } = {}) {
  const b = new B();
  bevel = Math.min(bevel, depth / 2 - 1e-6);
  const rings = [];
  if (bevel > 1e-6) {
    for (let k = 0; k <= bseg; k++) { const a = k / bseg * Math.PI / 2; rings.push({ s: bevel * (1 - Math.sin(a)), z: bevel * (1 - Math.cos(a)), c: Math.sin(a), w: -Math.cos(a) }); }
    for (let k = bseg; k >= 0; k--) { const a = k / bseg * Math.PI / 2; rings.push({ s: bevel * (1 - Math.sin(a)), z: depth - bevel * (1 - Math.cos(a)), c: Math.sin(a), w: Math.cos(a) }); }
  } else rings.push({ s: 0, z: 0, c: 1, w: 0 }, { s: 0, z: depth, c: 1, w: 0 });
  const caps0 = [], caps1 = [];
  const doContour = (c, hole) => {
    c = clean(c); if ((area2(c) < 0) !== hole) c = c.slice().reverse(); // outer ccw, holes cw
    const N = c.length, en = [];
    for (let i = 0; i < N; i++) { const p = c[i], q = c[(i + 1) % N], l = Math.hypot(q[0] - p[0], q[1] - p[1]); en.push([(q[1] - p[1]) / l, -(q[0] - p[0]) / l]); }
    const mit = [], na = [], nb = [];
    for (let i = 0; i < N; i++) {
      const e0 = en[(i + N - 1) % N], e1 = en[i], d = e0[0] * e1[0] + e0[1] * e1[1];
      const k = 1 / Math.max(0.25, 1 + d); mit.push([(e0[0] + e1[0]) * k, (e0[1] + e1[1]) * k]);
      if (Math.acos(Math.max(-1, Math.min(1, d))) > crease) { na.push(e0); nb.push(e1); }
      else { const l = Math.hypot(e0[0] + e1[0], e0[1] + e1[1]); const s = [(e0[0] + e1[0]) / l, (e0[1] + e1[1]) / l]; na.push(s); nb.push(s); }
    }
    const at = (i, r) => [c[i][0] - mit[i][0] * r.s, c[i][1] - mit[i][1] * r.s];
    for (let i = 0; i < N; i++) {
      const j = (i + 1) % N, ca = rings.map((r) => { const p = at(i, r), n = nb[i]; return b.v(p[0], p[1], r.z, n[0] * r.c, n[1] * r.c, r.w); }), cb = rings.map((r) => { const p = at(j, r), n = na[j]; return b.v(p[0], p[1], r.z, n[0] * r.c, n[1] * r.c, r.w); });
      for (let k = 0; k < rings.length - 1; k++) b.quad(ca[k], cb[k], cb[k + 1], ca[k + 1]);
    }
    const capC = c.map((_, i) => at(i, rings[0]));
    return capC;
  };
  const oc = doContour(outline, false), hc = (holes || []).map((h) => doContour(h, true));
  const V = (p) => new THREE.Vector2(p[0], p[1]);
  const faces = THREE.ShapeUtils.triangulateShape(oc.map(V), hc.map((h) => h.map(V)));
  const all = oc.concat(...hc);
  const front = all.map((p) => b.v(p[0], p[1], depth, 0, 0, 1));
  for (const f of faces) b.tri(front[f[0]], front[f[1]], front[f[2]]);
  if (back) { const bk = all.map((p) => b.v(p[0], p[1], 0, 0, 0, -1)); for (const f of faces) b.tri(bk[f[0]], bk[f[2]], bk[f[1]]); }
  return b.geo();
}

// Re-axis an extruded geometry. 'z': outline is x,y and it grows toward +z. 'y': outline is x,z and it grows up. 'x': outline is z,y and it grows toward +x.
function axisGeo(g, axis) {
  if (axis === 'z') return g;
  const m = new THREE.Matrix4();
  if (axis === 'y') m.set(1, 0, 0, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 0, 1);       // x->x, y->z, z->y (mirrored, so flip winding)
  else if (axis === 'x') m.set(0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 1);  // x->z, y->y, z->x (mirrored)
  g.applyMatrix4(m);
  const n = g.attributes.normal; // applyMatrix4 uses the normal matrix, which is correct for a pure axis swap
  const idx = g.index.array; for (let i = 0; i < idx.length; i += 3) { const t = idx[i + 1]; idx[i + 1] = idx[i + 2]; idx[i + 2] = t; }
  n.needsUpdate = true;
  return g;
}

const gcache = new Map();
const G = (key, f) => { if (!gcache.has(key)) gcache.set(key, f()); return gcache.get(key); };

function rboxGeo(w, h, d, r, seg) {
  r = Math.min(r, w / 2 - 1e-5, h / 2 - 1e-5, d / 2 - 1e-5);
  const b = new B();
  if (!(r > 1e-5)) seg = 0;
  const line = (half) => { const inn = half - (seg ? r : 0), o = []; for (let i = seg; i >= 0; i--) o.push([-inn, seg ? -Math.tan(i / seg * Math.PI / 4) : 0]); for (let i = 0; i <= seg; i++) o.push([inn, seg ? Math.tan(i / seg * Math.PI / 4) : 0]); return o; };
  const H = [w / 2, h / 2, d / 2];
  for (let ax = 0; ax < 3; ax++) for (const sg of [1, -1]) {
    const u = (ax + 1) % 3, v = (ax + 2) % 3, U = line(H[u]), W = line(H[v]), ids = [];
    for (const [pv, tv] of W) for (const [pu, tu] of U) {
      const n = [0, 0, 0]; n[ax] = sg; n[u] = tu; n[v] = tv; const l = Math.hypot(...n); n[0] /= l; n[1] /= l; n[2] /= l;
      const p = [0, 0, 0]; p[ax] = sg * (H[ax] - (seg ? r : 0)); p[u] = pu; p[v] = pv;
      const rr = seg ? r : 0; ids.push(b.v(p[0] + n[0] * rr, p[1] + n[1] * rr, p[2] + n[2] * rr, n[0], n[1], n[2]));
    }
    const nu = U.length; for (let j = 0; j < W.length - 1; j++) for (let i = 0; i < nu - 1; i++) { const a = ids[j * nu + i], c = ids[j * nu + i + 1], e = ids[(j + 1) * nu + i + 1], f = ids[(j + 1) * nu + i]; sg > 0 ? b.quad(a, c, e, f) : b.quad(a, f, e, c); }
  }
  return b.geo();
}

// Lathe around y. prof: [[radius, y, cornerRound?], ...] from bottom to top (outside facing out).
export function latheGeo(prof, seg = 48, crease = 0.6) {
  // round requested corners of the open profile
  let P = [];
  for (let i = 0; i < prof.length; i++) {
    const [x, y, r] = prof[i];
    if (!r || i === 0 || i === prof.length - 1) { P.push([x, y]); continue; }
    const p = prof[i - 1], q = prof[i + 1]; let ax = p[0] - x, ay = p[1] - y, bx = q[0] - x, by = q[1] - y; const la = Math.hypot(ax, ay), lb = Math.hypot(bx, by); ax /= la; ay /= la; bx /= lb; by /= lb;
    const ang = Math.acos(Math.max(-1, Math.min(1, ax * bx + ay * by))); if (Math.PI - ang < 0.02) { P.push([x, y]); continue; }
    let rad = r, d = rad / Math.tan(ang / 2); const dm = Math.min(la, lb) * 0.499; if (d > dm) { d = dm; rad = d * Math.tan(ang / 2); }
    let mx = ax + bx, my = ay + by; const ml = Math.hypot(mx, my); mx /= ml; my /= ml; const h = rad / Math.sin(ang / 2), c = [x + mx * h, y + my * h];
    const s = [x + ax * d, y + ay * d], e = [x + bx * d, y + by * d]; let a0 = Math.atan2(s[1] - c[1], s[0] - c[0]), a1 = Math.atan2(e[1] - c[1], e[0] - c[0]), dA = a1 - a0; while (dA > Math.PI) dA -= 2 * Math.PI; while (dA < -Math.PI) dA += 2 * Math.PI;
    P.push(...arc(c[0], c[1], rad, a0, a0 + dA, Math.max(2, Math.min(8, nseg(rad, Math.abs(dA))))));
  }
  P = P.filter((p, i) => !i || Math.hypot(p[0] - P[i - 1][0], p[1] - P[i - 1][1]) > 1e-7);
  const b = new B(), N = P.length, en = [];
  for (let i = 0; i < N - 1; i++) { const dx = P[i + 1][0] - P[i][0], dy = P[i + 1][1] - P[i][1], l = Math.hypot(dx, dy); en.push([dy / l, -dx / l]); }
  for (let i = 0; i < N - 1; i++) {
    const nA = i > 0 && Math.acos(Math.max(-1, Math.min(1, en[i][0] * en[i - 1][0] + en[i][1] * en[i - 1][1]))) < crease ? avg(en[i], en[i - 1]) : en[i];
    const nB = i < N - 2 && Math.acos(Math.max(-1, Math.min(1, en[i][0] * en[i + 1][0] + en[i][1] * en[i + 1][1]))) < crease ? avg(en[i], en[i + 1]) : en[i];
    const ra = [], rb = [];
    for (let k = 0; k <= seg; k++) { const a = 2 * Math.PI * k / seg, c = Math.cos(a), s = Math.sin(a); ra.push(b.v(P[i][0] * c, P[i][1], P[i][0] * s, nA[0] * c, nA[1], nA[0] * s)); rb.push(b.v(P[i + 1][0] * c, P[i + 1][1], P[i + 1][0] * s, nB[0] * c, nB[1], nB[0] * s)); }
    for (let k = 0; k < seg; k++) { if (P[i][0] > 1e-7) b.tri(ra[k], rb[k], ra[k + 1]); if (P[i + 1][0] > 1e-7) b.tri(ra[k + 1], rb[k], rb[k + 1]); }
  }
  return b.geo();
}
const avg = (a, b) => { const x = a[0] + b[0], y = a[1] + b[1], l = Math.hypot(x, y) || 1; return [x / l, y / l]; };

/* ------------------------------------------------------------------ parts you place */
const mesh = (g, m) => { const o = new THREE.Mesh(g, m); o.castShadow = o.receiveShadow = true; return o; };
export const group = (name = '') => { const g = new THREE.Group(); g.name = name; return g; };

// Add obj to parent at a position (and optional rotation in radians). Returns obj.
export function put(parent, obj, x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0) { obj.position.set(x, y, z); obj.rotation.set(rx, ry, rz); parent.add(obj); return obj; }

// Box with all edges rounded, centred on its own origin.
export const rbox = (w, h, d, r, mat, seg = 3) => mesh(G(`b${w}|${h}|${d}|${r}|${seg}`, () => rboxGeo(w, h, d, r, seg)), mat);

// Extruded outline. axis 'z' (default): outline is x,y, body runs z = 0..depth, so its face points to the viewer.
// axis 'y': outline is x,z, body runs y = 0..depth. axis 'x': outline is z,y, body runs x = 0..depth.
export function slab({ outline, holes = [], depth, bevel = 0.0015, bseg = 3, axis = 'z', mat, back = true }) { return mesh(axisGeo(extrudeGeo(outline, holes, depth, bevel, bseg, { back }), axis), mat); }

// Upright cylinder, base at y = 0, edges rounded by bevel. axis 'y' | 'x' | 'z' for its direction.
export function cyl(r, h, mat, { bevel = Math.min(0.0012, r * 0.3, h * 0.3), seg = 0, axis = 'y' } = {}) {
  seg = seg || Math.max(14, Math.min(64, Math.round(12 + Math.sqrt(r * 1000) * 5)));
  const g = G(`c${r}|${h}|${bevel}|${seg}`, () => latheGeo([[0, 0], [r, 0, bevel], [r, h, bevel], [0, h]], seg));
  const o = mesh(g, mat); if (axis === 'z') { const w = group(); o.rotation.x = Math.PI / 2; w.add(o); return w; } if (axis === 'x') { const w = group(); o.rotation.z = -Math.PI / 2; w.add(o); return w; } return o;
}
export const lathe = (prof, mat, seg = 48) => mesh(latheGeo(prof, seg), mat);
// Open ring (washer / bezel): outer radius, inner radius, height, base at y = 0
export const ring = (ro, ri, h, mat, { bevel = Math.min(0.0008, h * 0.3, (ro - ri) * 0.3), seg = 48 } = {}) => mesh(G(`r${ro}|${ri}|${h}|${bevel}|${seg}`, () => latheGeo([[ri, h / 2], [ri, 0, bevel], [ro, 0, bevel], [ro, h, bevel], [ri, h, bevel], [ri, h / 2]], seg)), mat);

// Smooth hose or cable through points [[x,y,z], ...]
export function tube(points, r, mat, { seg = 0, sides = 10, tension = 0.5 } = {}) {
  const c = new THREE.CatmullRomCurve3(points.map((p) => new THREE.Vector3(...p)), false, 'catmullrom', tension);
  return mesh(new THREE.TubeGeometry(c, seg || points.length * 8, r, sides, false), mat);
}

export function feet(parent, w, d, { r = 0.016, h = 0.014, inset = 0.035, mat = M.rubber } = {}) { for (const sx of [-1, 1]) for (const sz of [-1, 1]) put(parent, cyl(r, h, mat), sx * (w / 2 - inset), 0, sz * (d / 2 - inset)); }
// Button head screw, head facing +z
export function screw(r = 0.003, mat = M.steel) {
  const o = group('screw');
  const head = mesh(G(`s${r}`, () => latheGeo([[r, 0], [r, r * 0.12], [r * 0.82, r * 0.44], [r * 0.5, r * 0.58], [0, r * 0.58]], 18, 0.75)), mat); head.rotation.x = Math.PI / 2; o.add(head);
  const hex = mesh(G(`sh${r}`, () => latheGeo([[r * 0.42, 0], [0, 0]], 6)), M.void); hex.rotation.x = Math.PI / 2; hex.position.z = r * 0.6; o.add(hex);
  return o;
}

// Panel with a grid of vent slots, facing +z, centred, thickness t. Slots see a dark backing.
export function vent(w, h, { cols = 2, rows = 12, slotW, slotH, gapX = 0.006, mat = M.white, t = 0.002, r = 0.002, round = true, margin = 0.008 } = {}) {
  const g = group('vent');
  const sw = slotW ?? (w - 2 * margin - (cols - 1) * gapX) / cols, pitch = (h - 2 * margin) / rows, sh = slotH ?? pitch * 0.5, holes = [];
  const x0 = -((cols - 1) * (sw + gapX)) / 2, y0 = -((rows - 1) * pitch) / 2;
  for (let i = 0; i < cols; i++) for (let j = 0; j < rows; j++) holes.push(move(rrect(sw, sh, round ? Math.min(sw, sh) * 0.49 : 0), x0 + i * (sw + gapX), y0 + j * pitch));
  put(g, slab({ outline: rrect(w, h, r), holes, depth: t, bevel: 0.0003, bseg: 1, mat, back: false }), 0, 0, -t);
  put(g, rbox(w - 0.002, h - 0.002, 0.001, 0, M.void), 0, 0, -t - 0.004);
  return g;
}

/* ------------------------------------------------------------------ print and screens */
function canvasTex(wm, hm, draw, pxPerMm, transparent) {
  const c = document.createElement('canvas'); c.width = Math.max(4, Math.round(wm * 1000 * pxPerMm)); c.height = Math.max(4, Math.round(hm * 1000 * pxPerMm));
  const x = c.getContext('2d'); if (!transparent) { x.fillStyle = '#000'; x.fillRect(0, 0, c.width, c.height); }
  x.scale(c.width / (wm * 1000), c.height / (hm * 1000)); // draw in millimetres, origin top left
  x.textBaseline = 'middle'; draw(x, wm * 1000, hm * 1000);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; return t;
}
// Printed graphic facing +z. draw(ctx, wMm, hMm) uses millimetres with the origin at top left. Place it 0.4 mm proud of the surface.
export function decal(w, h, draw, { px = 6, r = 0.5 } = {}) {
  const t = canvasTex(w, h, draw, px, true);
  const m = new THREE.MeshPhysicalMaterial({ map: t, transparent: true, roughness: r, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2 }); m.userData.pt = { kind: 'decal' };
  const o = mesh(new THREE.PlaneGeometry(w, h), m); o.castShadow = false; return o;
}
// Text print facing +z. size = cap height-ish font size in metres. align 'left'|'center'|'right' sets where the origin sits.
export function label(text, { size = 0.012, color = '#3a3d40', weight = 400, align = 'center', track = 0, px = 8, italic = false, r = 0.5 } = {}) {
  const mm = size * 1000, cv = document.createElement('canvas').getContext('2d'); cv.font = `${italic ? 'italic ' : ''}${weight} 100px ${FONT}`; cv.letterSpacing = `${track * 100}px`;
  const w = (cv.measureText(text).width / 100 * mm + mm * 0.3) / 1000, h = size * 1.5;
  const d = decal(w, h, (x, W, H) => { x.font = `${italic ? 'italic ' : ''}${weight} ${mm}px ${FONT}`; x.letterSpacing = `${track * mm}px`; x.fillStyle = color; x.fillText(text, mm * 0.1, H / 2 + mm * 0.04); }, { px, r });
  const g = group('label'); d.position.x = align === 'left' ? w / 2 : align === 'right' ? -w / 2 : 0; g.add(d); g.userData.w = w; return g;
}
// Lit display facing +z. draw(ctx, wMm, hMm) in millimetres. level = brightness.
export function screen(w, h, draw, { level = 0.9, px = 6, name = '' } = {}) {
  const t = canvasTex(w, h, draw, px, false);
  const m = new THREE.MeshPhysicalMaterial({ color: 0x020203, roughness: 0.16, clearcoat: 1, clearcoatRoughness: 0.04, emissive: 0xffffff, emissiveMap: t, emissiveIntensity: level }); m.userData.pt = { kind: 'screen' };
  const o = mesh(new THREE.PlaneGeometry(w, h), m); o.castShadow = false; o.name = name; return o;
}

/* ------------------------------------------------------------------ rig: moving parts and plate nests */
export function rig(g) { g.userData.parts ??= {}; g.userData.anchors ??= {}; return g; }
// A sliding part. t = 0 sits at `from`, t = 1 at `to` (offsets along axis in metres, relative to where the part is placed now).
export function slide(g, name, obj, axis, from, to) { rig(g); obj.userData.dyn = true; obj.name = name; g.userData.parts[name] = { kind: 'slide', obj, axis, from, to, base: obj.position.clone() }; setPart(g, name, 0); return obj; }
// A turning part. Angles in radians around the part's own origin.
export function hinge(g, name, obj, axis, from, to) { rig(g); obj.userData.dyn = true; obj.name = name; g.userData.parts[name] = { kind: 'hinge', obj, axis, from, to, base: obj.rotation.clone() }; setPart(g, name, 0); return obj; }
export function setPart(g, name, t) { const p = g.userData.parts[name]; if (!p) throw new Error('no part ' + name); const v = p.from + (p.to - p.from) * t; if (p.kind === 'slide') p.obj.position[p.axis] = p.base[p.axis] + v; else p.obj.rotation[p.axis] = p.base[p.axis] + v; p.t = t; }
// A plate nest: where the bottom centre of a plate sits. The plate's long side runs along the anchor's x axis.
// parent may be a moving part (a drawer), then the nest moves with it.
export function anchor(g, name, parent, x, y, z, yaw = 0) { rig(g); const a = new THREE.Object3D(); a.position.set(x, y, z); a.rotation.y = yaw; a.name = 'anchor:' + name; parent.add(a); g.userData.anchors[name] = a; return a; }

export const mm = (v) => v / 1000;
export const deg = (v) => v * Math.PI / 180;
