// Millimetre helpers for the washer and the plate hotel. Outlines made here are in metres, all other numbers are millimetres.
import { THREE, M, group, put, slab, rbox, tube, poly, rrect, move, latheGeo } from 'kit';

export const k = 0.001, PI = Math.PI;
export const at = (parent, o, x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0) => put(parent, o, x * k, y * k, z * k, rx, ry, rz);
export const box = (w, h, d, r, mat, seg = r > 1.5 ? 2 : 1) => rbox(w * k, h * k, d * k, r * k, mat, seg);
const gc = new Map(); // round bar with a small chamfer, base at 0 and running along the axis
export function rod(r, h, mat, axis = 'y', bevel = Math.min(0.6, r * 0.3, h * 0.3), seg = 0) {
  seg = seg || Math.max(12, Math.min(40, Math.round(9 + Math.sqrt(r) * 4.5))); const key = [r, h, bevel, seg].join('|'), q = bevel;
  if (!gc.has(key)) gc.set(key, latheGeo((q ? [[0, 0], [r - q, 0], [r, q], [r, h - q], [r - q, h], [0, h]] : [[0, 0], [r, 0], [r, h], [0, h]]).map((p) => p.map((v) => v * k)), seg));
  const m = new THREE.Mesh(gc.get(key), mat), w = group(); m.castShadow = m.receiveShadow = true; if (axis === 'z') m.rotation.x = PI / 2; if (axis === 'x') m.rotation.z = -PI / 2; w.add(m); return w;
}
export const pg = (pts, r = 0) => poly(pts.map((p) => p.map((v) => v * k)), r * k);
export const rr = (w, h, r = 0) => rrect(w * k, h * k, Array.isArray(r) ? r.map((v) => v * k) : r * k);
export const mv = (o, x, y) => move(o, x * k, y * k);
export const cut = (outline, depth, mat, { holes = [], bevel = 1, axis = 'z', bseg = 2, back = true } = {}) => slab({ outline, holes, depth: depth * k, bevel: bevel * k, bseg, axis, mat, back });
export const hose = (pts, r, mat, seg = 34, sides = 8) => tube(pts.map((p) => p.map((v) => v * k)), r * k, mat, { seg, sides });
export const mix = (a, b, t) => a + (b - a) * t;

// socket head cap screw with washer, facing +z, one piece with a real socket
const capGeo = new Map();
export function cap(r = 4.6, h = 6) {
  const key = r + '|' + h; if (!capGeo.has(key)) { const q = r * 1.34, t = h + 1.2; capGeo.set(key, latheGeo([[q, 0], [q, 0.9], [q - 0.3, 1.2], [r, 1.2], [r, t - 0.6], [r - 0.6, t], [r * 0.6, t], [r * 0.52, t - 0.5], [r * 0.52, t * 0.45], [0, t * 0.45]].map((p) => p.map((v) => v * k)), 18)); }
  const o = group('cap'), m = new THREE.Mesh(capGeo.get(key), M.steel); m.rotation.x = PI / 2; o.add(m); return o;
}
// join still meshes that share a material, separately for the body and for each moving part
export function fuse(root) {
  root.updateMatrixWorld(true); const bases = [root]; root.traverse((o) => { if (o !== root && o.userData.dyn) bases.push(o); });
  for (const base of bases) {
    const by = new Map(), inv = base.matrixWorld.clone().invert();
    const walk = (o) => { for (const c of o.children) { if (c.userData.dyn) continue; if (c.isMesh && !c.isInstancedMesh && c.material.userData.pt?.kind === 'opaque') by.set(c.material, [...(by.get(c.material) || []), c]); walk(c); } }; walk(base);
    for (const [mat, list] of by) {
      if (list.length < 2) continue; const P = [], N = [], I = [], v = new THREE.Vector3(), nm = new THREE.Matrix3(), m4 = new THREE.Matrix4();
      for (const o of list) { m4.multiplyMatrices(inv, o.matrixWorld); nm.getNormalMatrix(m4); const a = o.geometry.attributes.position, b = o.geometry.attributes.normal, s = P.length / 3; for (let i = 0; i < a.count; i++) { v.fromBufferAttribute(a, i).applyMatrix4(m4); P.push(v.x, v.y, v.z); v.fromBufferAttribute(b, i).applyMatrix3(nm).normalize(); N.push(v.x, v.y, v.z); } for (const i of o.geometry.index.array) I.push(s + i); o.removeFromParent(); }
      const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(N, 3)); g.setIndex(I);
      const o = new THREE.Mesh(g, mat); o.name = mat.name.startsWith('p|') ? 'paint' : mat.name; o.castShadow = o.receiveShadow = true; base.add(o);
    }
  }
  const empty = []; root.traverse((o) => { if (o.type === 'Group' && !o.userData.dyn && o !== root) { let n = 0; o.traverse((c) => { if (c.isMesh || c.name.startsWith('anchor:') || c.userData.dyn) n++; }); if (!n) empty.push(o); } }); empty.forEach((o) => o.removeFromParent());
  return root;
}
