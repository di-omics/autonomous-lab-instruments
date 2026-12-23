// Local helpers for stx220.js and vspin.js: folded sheet panels with separate edge radii, and merging of static parts.
import { THREE, group } from 'kit';

const area2 = (c) => { let s = 0; for (let i = 0, n = c.length; i < n; i++) { const a = c[i], b = c[(i + 1) % n]; s += a[0] * b[1] - b[0] * a[1]; } return s; };
const clean = (c) => c.filter((p, i) => { const q = c[(i + c.length - 1) % c.length]; return Math.hypot(p[0] - q[0], p[1] - q[1]) > 1e-7; });

// Extruded outline like the kit, but each edge has its own radius: front rim, back rim, and the rims of the holes.
// A back radius of 0 lets another wall continue behind it without a visible joint.
export function panelGeo(outline, holes = [], depth, { front = 0.0015, back = 0, hole = 0.0004, holeBack = 0, bseg = 3, crease = 0.6, capBack = true, bands = null } = {}) {
  const P = [], N = [], I = [], v = (x, y, z, a, b, c) => { P.push(x, y, z); N.push(a, b, c); return P.length / 3 - 1; };
  const rings = (f, b) => {
    const o = [];
    if (b > 1e-6) for (let k = 0; k <= bseg; k++) { const a = k / bseg * Math.PI / 2; o.push({ s: b * (1 - Math.sin(a)), z: b * (1 - Math.cos(a)), c: Math.sin(a), w: -Math.cos(a) }); } else o.push({ s: 0, z: 0, c: 1, w: 0 });
    if (f > 1e-6) for (let k = bseg; k >= 0; k--) { const a = k / bseg * Math.PI / 2; o.push({ s: f * (1 - Math.sin(a)), z: depth - f * (1 - Math.cos(a)), c: Math.sin(a), w: Math.cos(a) }); } else o.push({ s: 0, z: depth, c: 1, w: 0 });
    return o;
  };
  const contour = (c, isHole) => {
    c = clean(c); if ((area2(c) < 0) !== isHole) c = c.slice().reverse();
    const R = isHole ? rings(hole, holeBack) : rings(front, back), n = c.length, en = [], mit = [], na = [], nb = [];
    for (let i = 0; i < n; i++) { const p = c[i], q = c[(i + 1) % n], l = Math.hypot(q[0] - p[0], q[1] - p[1]); en.push([(q[1] - p[1]) / l, -(q[0] - p[0]) / l]); }
    for (let i = 0; i < n; i++) {
      const a = en[(i + n - 1) % n], b = en[i], d = a[0] * b[0] + a[1] * b[1], k = 1 / Math.max(0.25, 1 + d); mit.push([(a[0] + b[0]) * k, (a[1] + b[1]) * k]);
      if (Math.acos(Math.max(-1, Math.min(1, d))) > crease) { na.push(a); nb.push(b); } else { const l = Math.hypot(a[0] + b[0], a[1] + b[1]), s = [(a[0] + b[0]) / l, (a[1] + b[1]) / l]; na.push(s); nb.push(s); }
    }
    const at = (i, r) => [c[i][0] - mit[i][0] * r.s, c[i][1] - mit[i][1] * r.s];
    for (let i = 0; i < n; i++) {
      const j = (i + 1) % n, row = (q, m) => R.map((r) => { const p = at(q, r); return v(p[0], p[1], r.z, m[0] * r.c, m[1] * r.c, r.w); }), A = row(i, nb[i]), B = row(j, na[j]);
      for (let k = 0; k < R.length - 1; k++) I.push(A[k], B[k], B[k + 1], A[k], B[k + 1], A[k + 1]);
    }
    return { f: c.map((_, i) => at(i, R[R.length - 1])), b: c.map((_, i) => at(i, R[0])) };
  };
  const o = contour(outline, false), h = holes.map((x) => contour(x, true)), V = (p) => new THREE.Vector2(p[0], p[1]);
  // bands: y levels that cut the face into strips, one per row of slots. Only for a rectangular outline. Keeps the triangulation clean with many holes.
  if (bands) {
    for (const [side, z, w] of [['f', depth, 1], ['b', 0, -1]]) {
      if (side === 'b' && !capBack) continue;
      const xs = o[side].map((p) => p[0]), ys = o[side].map((p) => p[1]), a = Math.min(...xs), b = Math.max(...xs), Y = [Math.min(...ys), ...bands, Math.max(...ys)];
      for (let k = 0; k < Y.length - 1; k++) {
        const r = [[a, Y[k]], [b, Y[k]], [b, Y[k + 1]], [a, Y[k + 1]]], inside = h.filter((x) => x[side][0][1] > Y[k] && x[side][0][1] < Y[k + 1]).map((x) => x[side]), t = THREE.ShapeUtils.triangulateShape(r.map(V), inside.map((x) => x.map(V))), F = r.concat(...inside).map((p) => v(p[0], p[1], z, 0, 0, w));
        for (const q of t) w > 0 ? I.push(F[q[0]], F[q[1]], F[q[2]]) : I.push(F[q[0]], F[q[2]], F[q[1]]);
      }
    }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(N, 3)); g.setIndex(I); return g;
  }
  const T = THREE.ShapeUtils.triangulateShape(o.f.map(V), h.map((x) => x.f.map(V)));
  const F = o.f.concat(...h.map((x) => x.f)).map((p) => v(p[0], p[1], depth, 0, 0, 1)); for (const t of T) I.push(F[t[0]], F[t[1]], F[t[2]]);
  if (capBack) { const K = o.b.concat(...h.map((x) => x.b)).map((p) => v(p[0], p[1], 0, 0, 0, -1)); for (const t of T) I.push(K[t[0]], K[t[2]], K[t[1]]); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(N, 3)); g.setIndex(I); return g;
}

// Same axis rule as the kit's slab: 'z' outline x,y. 'y' outline x,z. 'x' outline z,y.
export function reaxis(g, axis) {
  if (axis === 'z') return g;
  const m = new THREE.Matrix4(); if (axis === 'y') m.set(1, 0, 0, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 0, 1); else m.set(0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 1);
  g.applyMatrix4(m); const a = g.index.array; for (let i = 0; i < a.length; i += 3) { const t = a[i + 1]; a[i + 1] = a[i + 2]; a[i + 2] = t; } return g;
}
export const meshOf = (g, m) => { const o = new THREE.Mesh(g, m); o.castShadow = o.receiveShadow = true; return o; };
export const panel = (outline, holes, depth, opt, mat, axis = 'z') => meshOf(reaxis(panelGeo(outline, holes, depth, opt), axis), mat);

// Folded tray: a thin face with holes and a rim that runs back from it, open behind. The face looks along +axis.
export function tray({ outline, inner, holes = [], depth, t = 0.003, front = 0.002, hole = 0.0004, bseg = 4, mat, axis = 'z', bands = null }) {
  const g = group('tray'), face = panel(outline, holes, t, { front, back: 0, hole, bseg, bands, capBack: false }, mat, axis), rim = panel(outline, [inner], depth - t, { front: 0, back: Math.min(0.001, front), hole: 0 }, mat, axis);
  face.position[axis] = depth - t; g.add(rim, face); return g;
}

// Slope the top of an upright body: every point above y0 moves by k * (z - z0). Normals follow.
export function slopeTop(mesh, y0, k, z0) {
  const p = mesh.geometry.attributes.position, n = mesh.geometry.attributes.normal;
  for (let i = 0; i < p.count; i++) if (p.getY(i) > y0) { p.setY(i, p.getY(i) + k * (p.getZ(i) - z0)); const a = n.getX(i), b = n.getY(i), c = n.getZ(i) - k * b, l = Math.hypot(a, b, c); n.setXYZ(i, a / l, b / l, c / l); }
  return mesh;
}

// Merge everything in a group that never moves apart into one mesh per material. Prints, screens and clear sheets stay single.
export function bake(root) {
  root.updateMatrixWorld(true); const inv = root.matrixWorld.clone().invert(), by = new Map(), keep = [], out = group(root.name);
  root.traverse((o) => { if (!o.isMesh) return; const m = o.material; if (m.map || m.emissiveMap || m.transparent || o.isInstancedMesh) keep.push(o); else { if (!by.has(m)) by.set(m, []); by.get(m).push(o); } });
  const p = new THREE.Vector3(), q = new THREE.Vector3(), nm = new THREE.Matrix3();
  for (const [mat, list] of by) {
    let nv = 0, ni = 0; for (const o of list) { nv += o.geometry.attributes.position.count; ni += o.geometry.index ? o.geometry.index.count : o.geometry.attributes.position.count; }
    const P = new Float32Array(nv * 3), N = new Float32Array(nv * 3), I = new Uint32Array(ni); let a = 0, b = 0;
    for (const o of list) {
      const rel = new THREE.Matrix4().multiplyMatrices(inv, o.matrixWorld), G = o.geometry, gp = G.attributes.position, gn = G.attributes.normal, flip = rel.determinant() < 0; nm.getNormalMatrix(rel);
      for (let i = 0; i < gp.count; i++) { p.fromBufferAttribute(gp, i).applyMatrix4(rel); q.fromBufferAttribute(gn, i).applyMatrix3(nm).normalize(); p.toArray(P, (a + i) * 3); q.toArray(N, (a + i) * 3); }
      const c = G.index ? G.index.count : gp.count, ix = (i) => (G.index ? G.index.getX(i) : i);
      for (let i = 0; i < c; i += 3) { I[b + i] = a + ix(i); I[b + i + 1] = a + ix(flip ? i + 2 : i + 1); I[b + i + 2] = a + ix(flip ? i + 1 : i + 2); }
      a += gp.count; b += c;
    }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(P, 3)); g.setAttribute('normal', new THREE.BufferAttribute(N, 3)); g.setIndex(new THREE.BufferAttribute(I, 1));
    const m = meshOf(g, mat); m.name = mat.name; out.add(m);
  }
  for (const o of keep) { const rel = new THREE.Matrix4().multiplyMatrices(inv, o.matrixWorld); o.removeFromParent(); rel.decompose(o.position, o.quaternion, o.scale); out.add(o); }
  out.position.copy(root.position); out.quaternion.copy(root.quaternion); out.scale.copy(root.scale); return out;
}
