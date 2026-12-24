// Plate washer and dispenser, about 420 x 420 x 326 mm. Silver housing on a black tray, sloped console at the right,
// peristaltic pump upper left with eight tubes, 96 tube wash head below it, plate carrier that travels left under the heads.
// Numbers in this file are millimetres (see the helpers); heights count from the underside of the tray, which stands on 15 mm feet.
import { THREE, M, paint, sheet, group, screw, vent, label, decal, screen, circle, rig, slide, anchor, latheGeo } from 'kit';
import { k, PI, at, box, rod, pg, rr, mv, cut, hose, mix, cap, fuse } from '_mm';

// flat collar around a drain hole
const drain = (ro, ri) => new THREE.Mesh(latheGeo([[ro, 0], [ro, 0.8], [ro - 0.5, 1.2], [ri + 0.4, 1.2], [ri, 0.8], [ri, 0]].map((q) => q.map((v) => v * k)), 22), M.steel);
// knurled thumb screw, facing +z
function knob(r, h, mat) { const n = 24, o = Array.from({ length: n * 2 }, (_, i) => { const a = PI * i / n, q = (i & 1 ? r : r * 0.93) * k; return [q * Math.cos(a), q * Math.sin(a)]; }); return cut(o, h, mat, { bevel: 0.9, bseg: 2 }); }
// open sheet that follows a side profile [z, y] from x0 to x1
function ribbon(prof, x0, x1, mat) {
  const p = [], n = [], ix = [], N = prof.length;
  for (let i = 0; i < N; i++) { const a = prof[Math.max(0, i - 1)], c = prof[Math.min(N - 1, i + 1)], dz = c[0] - a[0], dy = c[1] - a[1], l = Math.hypot(dz, dy); for (const x of [x0, x1]) { p.push(x * k, prof[i][1] * k, prof[i][0] * k); n.push(0, -dz / l, dy / l); } if (i) { const q = i * 2; ix.push(q - 2, q - 1, q + 1, q - 2, q + 1, q); } }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(n, 3)); g.setIndex(ix);
  return new THREE.Mesh(g, mat);
}
// flat single sheet in a plane of constant x, outline [z, y]
function pane(pts, mat) { const g = new THREE.ShapeGeometry(new THREE.Shape(pts.map(([z, y]) => new THREE.Vector2(-z * k, y * k)))); const o = new THREE.Mesh(g, mat), w = group('pane'); o.rotation.y = PI / 2; w.add(o); return w; }
// many equal fine tubes
function needles(list, r, len, mat, seg = 6) { const im = new THREE.InstancedMesh(latheGeo([[0, 0], [r * k, 0], [r * k, len * k]], seg), mat, list.length), m = new THREE.Matrix4(); list.forEach(([x, y, z], i) => { m.makeTranslation(x * k, y * k, z * k); im.setMatrixAt(i, m); }); im.instanceMatrix.needsUpdate = true; im.castShadow = im.receiveShadow = true; im.frustumCulled = false; return im; }

// 5 x 7 dot characters for the two line display
const DOT = { A: 'EHHVHHH', B: 'UHHUHHU', C: 'EHGGGHE', D: 'UHHHHHU', E: 'VGGUGGV', F: 'VGGUGGG', G: 'EHGNHHE', I: 'E44444E', L: 'GGGGGGV', M: 'HRLLHHH', N: 'HHPLJHH', O: 'EHHHHHE', P: 'UHHUGGG', R: 'UHHUKIH', S: 'EHGE1HE', T: 'V444444', U: 'HHHHHHE', W: 'HHHLLRH', Y: 'HHA4444' };
const ROW = (c) => ({ E: 14, H: 17, V: 31, U: 30, G: 16, N: 23, 4: 4, R: 27, L: 21, P: 25, J: 19, K: 20, I: 18, 1: 1, A: 10 })[c] ?? 0;

export function build({ flask = false, warn = true } = {}) {
  const g = rig(group('el406')), b = group('body'), F = 15; at(g, b, 0, F, 0);
  const tray = paint('#27292d', { r: 0.4, coat: 0.5, coatR: 0.14, grain: 0.2 }), blk = paint('#1a1b1e', { r: 0.34, coat: 0.4, coatR: 0.16 }), satin = paint('#303236', { r: 0.4, m: 0.3 });
  const sil = paint('#cdd0d4', { r: 0.38, m: 0.28, grain: 0.3 }), clear = sheet('#f4f8fb', { r: 0.03, opacity: 0.05 }), head = paint('#aab0b5', { r: 0.36, m: 0.75 }), inox = paint('#dfe1e2', { r: 0.3, m: 0.88 });
  const hoseM = paint('#d6dfe3', { r: 0.28, coat: 0.6, coatR: 0.1 }), needle = paint('#eceeef', { r: 0.3, m: 0.35 }), amber = paint('#b98f3c', { r: 0.35, coat: 0.5 }), key = paint('#eceeee', { r: 0.5 }), edge = paint('#cfd8ee', { r: 0.16, coat: 1 });

  /* ---- black tray */
  for (const [x, z] of [[-178, -178], [178, -178], [-178, 182], [178, 182], [4, 190]]) at(g, rod(14, F + 1, M.rubber, 'y', 1.2), x, 0, z);
  at(b, cut(rr(420, 420, 7), 54, tray, { holes: [rr(412, 412, 4)], bevel: 1.5, axis: 'y' }));
  at(b, cut(rr(413, 413, 4), 3, M.black, { bevel: 0, axis: 'y' }), 0, 1.5, 0);
  const wx = 73, wz = 114, wW = 248, wD = 132; // open well at the right, under the carrier
  at(b, cut(rr(408.6, 408.6, 3), 3.4, tray, { holes: [mv(rr(wW, wD, 7), wx, wz)], bevel: 0.8, axis: 'y' }), 0, 49.8, 0);
  at(b, cut(rr(wW + 5, wD + 5, 9), 42, M.black, { holes: [rr(wW - 0.6, wD - 0.6, 6.5)], bevel: 0, axis: 'y' }), wx, 8.4, wz);
  at(b, box(wW + 2, 3, wD + 2, 0, M.black), wx, 9, wz);
  for (const x of [-60, 0, 60]) at(b, box(2.4, 5, wD - 8, 0.8, M.black, 1), wx + x, 12.5, wz);
  at(b, drain(9, 5.5), wx + 96, 10.6, wz - 34);

  /* ---- housing: front skin, crowned roof in four strips, sloped console, sides, rear */
  const dome = (z) => 301 - (z + 30) ** 2 / 660, zs = (a, c, n) => Array.from({ length: n + 1 }, (_, i) => a + (c - a) * i / n);
  const FZ = 28, sy = 201, sz = 31, cy = 311, cz = -93, th = Math.atan2(sz - cz, cy - sy); // slope runs from the front edge (31, 201) up to the crest (-93, 311)
  const slope = (z) => sy + (sz - z) * (cy - sy) / (sz - cz);
  const slots = [mv(rr(22, 86, 8), -150, 147), mv(rr(22, 86, 8), -76, 147), pg([[-60, 80, 7], [192, 80, 7], [192, 95, 7], [-3.5, 95, 2], [-3.5, 178, 5], [-18.5, 178, 5], [-18.5, 95, 2], [-60, 95, 7]])];
  at(b, cut(pg([[-209, 55, 1.5], [209, 55, 1.5], [209, 202.2, 2.5], [63, 202.2, 0.6], [63, 295.8, 2], [-209, 295.8, 3]]), 3.2, sil, { holes: slots, bevel: 1.3, bseg: 3 }), 0, 0, FZ);
  // roof strips: the 1.2 mm gaps between them are the flutes
  const arch = (d) => pg([...zs(FZ + 0.5, -186, 30).map((z) => [z, dome(z) - d]), [-199.6 + d, dome(-190) - 7 - d, 9], [-199.6 + d, 244], [-195, 244], [-195, 250], ...zs(-188, FZ + 0.5, 12).map((z) => [z, dome(z) - 5 - d])]);
  for (const [x0, x1] of [[-207.5, -155.6], [-154.4, -81.6], [-80.4, -7.6], [-6.4, 62.2]]) at(b, cut(arch(0.2), x1 - x0, sil, { bevel: 0.7, bseg: 2, axis: 'x' }), x0);
  at(b, cut(pg([[8, 56], [8, dome(8) - 8], ...zs(0, -180, 14).map((z) => [z, dome(z) - 8]), [-190, 240], [-190, 56]]), 262, M.void, { bevel: 0, axis: 'x' }), -204);
  at(b, cut(pg([[8, 56], [8, 212], [cz, 298], [-190, 262], [-190, 56]]), 146, M.void, { bevel: 0, axis: 'x' }), 58);
  const side = (d) => [[FZ + 1.4, 55.4], [FZ + 1.4, dome(FZ) - 0.4 - d, 2], ...zs(20, -186, 26).map((z) => [z, dome(z) - d]), [-199.8, dome(-190) - 7, 9], [-199.8, 55.4]];
  at(b, cut(pg(side(0)), 4, sil, { bevel: 1.5, axis: 'x' }), -208.9);
  // console roof, the ridge behind the crown, right side wall
  const ridge = (d) => [[cz, cy - d, 5], [-186, 273.5 - d], [-199.6 + d, 268 - d, 9]];
  at(b, cut(pg([[FZ + 0.5, slope(FZ + 0.5) - 0.2], ...ridge(0.2), [-199.4, 244], [-195, 244], [-195, 264], [cz, 304.6], [FZ + 0.5, slope(FZ + 0.5) - 8]]), 144.6, sil, { bevel: 0, axis: 'x' }), 63);
  at(b, cut(pg([[-62, slope(-62) - 0.35], ...ridge(0.3), [-199.3, 244.1], [-62, 244.1]]), 58, sil, { bevel: 1.4, axis: 'x' }), 14);
  at(b, cut(pg([[FZ + 1.4, 55.4], [FZ + 1.4, slope(FZ + 1.4) - 0.4, 3], ...ridge(0), [-199.8, 55.4]]), 4.4, sil, { bevel: 1.8, bseg: 4, axis: 'x' }), 204.5);
  // wall of the recess between crown and console
  at(b, cut(pg([[FZ + 0.6, slope(FZ) - 8], [FZ + 0.6, dome(FZ) - 0.3], ...zs(20, -76, 12).map((z) => [z, dome(z) - 0.05]), [-84, slope(-84) - 5], [-84, slope(-84) - 9]]), 4, sil, { bevel: 0.9, axis: 'x' }), 59);

  /* ---- console */
  const c = group('console'); at(b, c, 0, sy, sz, -th); // x as in the body, y = up the slope, z = out of the slope
  const X = 139, Y = 80.5, win = [139.5, 120.5, 101, 19.5];
  at(c, cut(rr(132, 129, 2), 1.4, paint('#3a4047', { r: 0.5 }), { holes: [mv(rr(win[2], win[3], 0.6), win[0] - X, win[1] - Y)], bevel: 0.35, bseg: 2 }), X, Y, 0.1);
  at(c, screen(101.6 * k, 20 * k, (x, W, H) => {
    x.fillStyle = '#2ba3c6'; x.fillRect(0, 0, W, H); const gr = x.createLinearGradient(0, 0, W, 0); gr.addColorStop(0, 'rgba(0,40,70,.25)'); gr.addColorStop(0.2, 'rgba(0,0,0,0)'); gr.addColorStop(0.8, 'rgba(0,0,0,0)'); gr.addColorStop(1, 'rgba(0,40,70,.25)'); x.fillStyle = gr; x.fillRect(0, 0, W, H);
    const pw = 0.62, cw = 3.82, x0 = (W - 24 * cw) / 2 + 0.2, txt = ['READY', ' RUN   EDIT  PRIME  SET '];
    for (let l = 0; l < 2; l++) for (let i = 0; i < 24; i++) { const gl = DOT[txt[l][i]]; for (let r = 0; r < 7; r++) for (let q = 0; q < 5; q++) { const on = gl && ROW(gl[r]) >> (4 - q) & 1; x.fillStyle = on ? '#062433' : 'rgba(0,40,60,.07)'; x.fillRect(x0 + i * cw + q * pw, 2.5 + l * 8.4 + r * 0.98, pw * 0.88, 0.86); } }
  }, { level: 1.15, px: 12, name: 'lcd' }), win[0], win[1], 0.35);
  c.children.at(-1).material.setValues({ roughness: 0.5, clearcoat: 0.15 }); // matt polariser, so the text stays readable under bright lamps
  for (const x of [103, 128, 152.5, 177]) at(c, rod(6.2, 1.1, key, 'z', 0.4, 32), x, 96, 1.4);
  for (const x of [154, 177.5]) at(c, rod(8, 1.1, key, 'z', 0.4, 36), x, 34.5, 1.4);
  at(c, cut(rr(49, 57, 6), 1.1, key, { bevel: 0.4, bseg: 2 }), 111.5, 58.5, 1.4);
  for (const x of [152, 181]) at(c, cut(rr(16, 6.4, 1.2), 1.1, key, { bevel: 0.35, bseg: 2 }), x, 79.5, 1.4);
  for (const [x, y, w] of [[152, 65, 14], [181, 65, 14], [151, 50.5, 11.5], [166.5, 50.5, 11.5], [182, 50.5, 11.5]]) at(c, cut(rr(w, 6.6, 1.2), 1.0, M.black, { bevel: 0.3, bseg: 2 }), x, y, 1.4);
  at(c, decal(132 * k, 129 * k, (x, W, H) => {
    const px = (v) => v - (X - 66), py = (v) => Y + 64.5 - v; x.lineJoin = 'round';
    x.strokeStyle = '#d6dadd'; x.lineWidth = 0.5; x.beginPath(); x.roundRect(2.6, 2.6, W - 5.2, H - 5.2, 1.2); x.stroke(); x.beginPath(); x.roundRect(px(win[0]) - 52.6, py(win[1]) - 11.9, 105.2, 23.8, 0.8); x.stroke();
  }, { px: 10 }), X, Y, 1.95);
  at(c, decal(132 * k, 129 * k, (x) => {
    const px = (v) => v - (X - 66), py = (v) => Y + 64.5 - v, tri = (a, e, s, d) => { x.beginPath(); x.moveTo(px(a) + s * Math.cos(d), py(e) - s * Math.sin(d)); for (const q of [2.1, -2.1]) x.lineTo(px(a) + s * Math.cos(d + q), py(e) - s * Math.sin(d + q)); x.closePath(); x.fill(); };
    x.fillStyle = '#3b4046'; x.textAlign = 'center'; x.font = '400 8.2px "Helvetica Neue", Helvetica, Arial, sans-serif';
    '789456123'.split('').forEach((d, i) => x.fillText(d, px(97.5 + i % 3 * 14), py(79.5 - Math.floor(i / 3) * 14))); x.fillText('0', px(97.5), py(37.5));
    x.beginPath(); x.arc(px(111.5), py(36), 0.75, 0, 7); x.fill(); x.lineWidth = 0.8; x.strokeStyle = '#3b4046'; x.beginPath(); x.moveTo(px(129), py(37.5)); x.lineTo(px(122), py(37.5)); x.moveTo(px(124.4), py(39.6)); x.lineTo(px(122), py(37.5)); x.lineTo(px(124.4), py(35.4)); x.stroke();
    x.fillRect(px(154) - 2.7, py(34.5) - 2.7, 5.4, 5.4); tri(177, 34.5, 3.9, 0);
    x.fillStyle = '#8b9197'; for (const a of [152, 181]) x.fillRect(px(a) - 4, py(79.5) - 0.5, 8, 1);
    x.strokeStyle = '#c9ced2'; x.lineWidth = 0.4; for (const [a, e, w] of [[152, 65, 14], [181, 65, 14], [151, 50.5, 11.5], [166.5, 50.5, 11.5], [182, 50.5, 11.5]]) { x.beginPath(); x.roundRect(px(a) - w / 2 + 0.5, py(e) - 2.8, w - 1, 5.6, 0.8); x.stroke(); }
    x.fillStyle = '#eef1f3'; tri(151, 50.5, 2.1, PI); tri(182, 50.5, 2.1, 0); tri(164.2, 50.5, 1.7, PI / 2); tri(168.8, 50.5, 1.7, -PI / 2); x.fillRect(px(152) - 3, py(65) - 0.4, 6, 0.8); x.strokeStyle = '#eef1f3'; x.lineWidth = 0.6; x.strokeRect(px(181) - 2.6, py(65) - 1.3, 5.2, 2.6);
  }, { px: 12 }), X, Y, 2.9);

  /* ---- name plate */
  const bd = group('badge'); at(b, bd, 26, 274, FZ + 3.2);
  at(bd, cut(rr(62, 28, 5), 1.6, paint('#7c8186', { r: 0.32, m: 0.9 }), { holes: [rr(50, 17, 8.4)], bevel: 0.5 })); at(bd, cut(rr(52, 19, 9), 0.7, paint('#2a2d31', { r: 0.4, m: 0.3 }), { bevel: 0 }));
  at(bd, label('EL406', { size: 0.0118, color: '#e9ebed', weight: 500, track: 0.03, px: 14 }), 0.4, 0, 1.15);

  /* ---- splash plate behind the priming trough */
  at(b, cut(pg([[-206, 56, 1], [-63, 56, 1], [-63, 126, 2], [-65, 126], [-65, 112, 8], [-87, 112, 8], [-87, 126, 1], [-139, 126, 1], [-139, 112, 8], [-161, 112, 8], [-161, 126, 1], [-206, 126, 2]]), 1, inox, { bevel: 0.25, bseg: 1 }), 0, 0, FZ + 3.4);
  for (const x of [-199, -113]) at(b, screw(0.0026), x, 119, FZ + 4.5);

  /* ---- priming trough: black frame with a steel basin */
  const tr = group('trough'); at(b, tr, -118, 53.4, 116.5);
  at(tr, cut(rr(120, 97, 3), 16.4, tray, { holes: [rr(100, 75, 8)], bevel: 1.2, axis: 'y' }));
  at(tr, cut(rr(100.4, 75.4, 8), 14.4, inox, { holes: [rr(97.6, 72.6, 7)], bevel: 0.5, bseg: 2, axis: 'y' }), 0, 0.4, 0); at(tr, cut(rr(99, 74, 7), 1.2, inox, { bevel: 0, axis: 'y' }), 0, 1.6, 0); at(tr, drain(6.2, 3.8), 36, 2.8, -24); at(tr, rod(3.8, 0.5, M.void, 'y', 0, 16), 36, 2.9, -24);
  for (const x of [-16, 13]) at(tr, screw(0.0026), x, 6, 48.6);

  /* ---- peristaltic pump: mount, eight channel cassette, end plate, front cover */
  const p = group('pump'); b.add(p);
  at(p, cut(rr(100, 66, 5.5), 7, blk, { bevel: 1.3 }), -125, 243.5, FZ + 3.6); for (const sx of [-1, 1]) for (const q of [-1, 1]) at(p, screw(0.0034), -125 + sx * 42.5, 243.5 + q * 25.5, FZ + 10.7);
  at(p, cut(pg([[-166, 208, 14], [-146, 193, 14], [-112, 193, 14], [-92, 210, 6], [-92, 238, 2], [-166, 238, 4]]), 106, satin, { bevel: 1 }), 0, 0, 36);
  at(p, box(82, 5, 4, 0.8, blk), -129, 240, 44); at(p, box(82, 5, 4, 0.8, blk), -129, 240, 141.6);
  // rotor with steel rollers, seen between the tubes on the left
  at(p, rod(13, 94, M.black, 'z', 0.5, 28), -146, 230, 46); for (let i = 0; i < 5; i++) { const a = 0.35 + i * 0.61; at(p, rod(2.6, 94, M.steel, 'z', 0.3, 12), -146 + 13.5 * Math.cos(a), 230 + 13.5 * Math.sin(a), 46); }
  // amber cassette bed, tubes across it, stops at the right
  at(p, cut(rr(40, 96, 2), 4.6, amber, { bevel: 0.6, bseg: 2, axis: 'y' }), -106.5, 240.4, 92.8);
  const zp = (i) => 52 + 11.6 * i, zb = (i) => 85.5 + 9 * i;
  const cream = paint('#e9dfc4', { r: 0.4, coat: 0.3 }); for (let i = 0; i < 8; i++) { at(p, box(13, 5.6, 7.4, 1.1, cream, 1), -93.5, 247.4, zp(i)); if (i < 7) at(p, box(27, 4.6, 3.6, 0.8, amber, 1), -113.5, 246.4, zp(i) + 5.8); }
  at(p, box(7, 15, 101, 1.2, blk), -86.4, 238.4, 92.8); at(p, box(6, 12, 101, 1.2, blk), -87.6, 222.6, 92.8);
  for (let i = 0; i < 8; i++) at(p, screw(0.0021, M.darkSteel), -82.8, 240.5, zp(i), 0, PI / 2); for (const z of [60, 101]) at(p, screw(0.0024), -84.5, 222.6, z, 0, PI / 2); at(p, screw(0.003), -82.8, 234, 139, 0, PI / 2);
  at(p, hose([[-88, 229.6, 143], [-80.6, 229.6, 143.5], [-79.6, 230, 138], [-79.4, 231, 92], [-79.6, 231.6, 46], [-84, 231.8, 41]], 0.75, M.steel, 40, 6)); // wire bail
  at(p, cut(circle(0.029, 44), 8, blk, { bevel: 1.6 }), -167, 217, 131.5); at(p, rod(7, 2, satin, 'z', 0.6, 22), -182, 217, 139.6);
  at(p, cut(rr(60, 48, 3), 6, blk, { bevel: 1 }), -118, 227, 141); at(p, cut(rr(20, 62, 3.5), 11, blk, { bevel: 1.6 }), -161.5, 216.5, 140.4);
  at(p, cut(rr(49, 43, 6), 14, satin, { bevel: 1 }), -112, 229, 147); at(p, cut(rr(49, 43, 6), 5.6, blk, { bevel: 2, bseg: 4 }), -112, 229, 161.6);
  for (const y of [245, 227, 209]) at(p, screw(0.003), -143.5, y, 147.1); at(p, screw(0.0026), -161.5, 193, 151.5); at(p, screw(0.0026), -161.5, 240, 151.5);
  if (warn) at(p, decal(15 * k, 14 * k, (x, W, H) => { x.lineJoin = 'round'; x.beginPath(); x.moveTo(W / 2, 1.2); x.lineTo(W - 1.1, H - 1.2); x.lineTo(1.1, H - 1.2); x.closePath(); x.fillStyle = '#e8c51e'; x.fill(); x.lineWidth = 0.8; x.strokeStyle = '#1b1b1b'; x.stroke(); x.fillStyle = '#1b1b1b'; x.beginPath(); x.roundRect(W / 2 - 0.65, 4.8, 1.3, 4, 0.5); x.fill(); x.beginPath(); x.arc(W / 2, 10.5, 0.75, 0, 7); x.fill(); }, { px: 24 }), -112, 229, 167.65);
  // tubes: supply side on the left, delivery side arcs over to the dispense bar
  for (let i = 0; i < 8; i++) {
    const a = zp(i), q = zb(i), out = (7 - i) * 2.1;
    at(b, hose([[-168, 248, a], [-128, 248.2, a], [-91, 248, a]], 2.1, hoseM, 4));
    at(b, hose([[-99, 211, a], [-84, 212, a], [-62 + out * 0.2, 209 + out * 0.25, mix(a, q, 0.12)], [-41 + out * 0.6, 197 + out * 0.45, mix(a, q, 0.35)], [-27 + out, 177 + out * 0.3, mix(a, q, 0.62)], [-22.5 + out * 0.75, 157, mix(a, q, 0.86)], [-25.5 + out * 0.26, 142, q], [-28, 130, q]], 2.1, hoseM, 28));
    const u = i & 1 ? -5 : 0, v = (i >> 1) * 5;
    at(b, hose(flask ? [[-168, 248, a], [-186, 246, a], [-206, 233, mix(a, 100, 0.3)], [-228, 205, mix(a, 100, 0.7)], [-243 + u, 168, 100 + v], [-249 + u, 110, 100 + v], [-252 + u, 40, 99 + v], [-254 + u, 8, 98 + v]]
      : [[-168, 248, a], [-178, 247.6, mix(a, 60, 0.02)], [-190, 243.5, mix(a, 58, 0.12)], [-203 + u * 0.3, 231, mix(a, 54, 0.34)], [-212 + u * 0.7, 211 + v * 0.4, mix(a, 46, 0.64)], [-215 + u, 184 + v, mix(a, 30, 0.9)], [-215 + u, 156 + v, -30], [-215 + u, 138 + v, -100], [-215 + u, 118 + v, -168], [-212 + u, 88 + v, -214 + u], [-196, 42 + v * 0.8, -232 + u], [-178 + v * 0.6, -10.5, -240 + u]], 2.1, hoseM, 37, 6));
  }
  if (!flask) for (const [y, z] of [[156.2, -60], [137.6, -126]]) { at(b, cut(rr(13.6, 25.4, 4.6), 9, blk, { holes: [rr(11, 22.8, 3.4)], bevel: 0.5, bseg: 1 }), -217.2, y, z - 4.5); at(b, box(2.4, 40, 11, 0.8, blk), -210.2, y, z); for (const e of [-16, 16]) at(b, screw(0.002), -211.4, y + e, z, 0, -PI / 2); }
  else { const fl = group('flask'); at(g, fl, -260, 0, 108); const m = new THREE.Mesh(latheGeo([[0, 0.001], [0.044, 0, 0.004], [0.048, 0.012, 0.01], [0.02, 0.118, 0.02], [0.019, 0.142, 0.003], [0.023, 0.148]], 44), clear); fl.add(m); at(fl, new THREE.Mesh(latheGeo([[0, 0], [0.0425, 0, 0.003], [0.0455, 0.011, 0.008], [0.0335, 0.06], [0, 0.06]], 40), paint('#dcebf0', { r: 0.08, coat: 1, coatR: 0.02 })), 0, 2, 0); }

  /* ---- dispense bar: eight nozzles in a row */
  const d = group('dispense'); b.add(d);
  at(d, box(13, 22, 78, 1.2, blk), -28, 118, 117); at(d, box(3, 17, 74, 0.8, satin), -19.6, 118, 117); for (const z of [93, 117, 141]) at(d, cap(2.7, 2.4), -18, 118, z, 0, PI / 2);
  at(d, box(9, 2.4, 74, 0.6, satin), -28, 130, 117);
  for (let i = 0; i < 8; i++) { at(d, rod(3.2, 6, blk, 'y', 0.6, 16), -28, 130.5, zb(i)); at(d, rod(2.1, 2.6, blk, 'y', 0.5, 12), -28, 104.8, zb(i)); }
  at(d, needles(Array.from({ length: 8 }, (_, i) => [-28, 102.6, zb(i)]), 0.8, 4, M.steel));
  at(d, box(30, 20, 12, 1.4, blk), -20, 118, 72.4); at(d, box(11, 17, 84, 1.2, satin), -11, 118, 26); at(d, cap(3, 3), -13, 118, 78.4);

  /* ---- wash head, moves down 12 mm */
  const w = group('manifold'); at(b, w, -113, 0, 117); const well = []; for (let r = 0; r < 8; r++) for (let q = 0; q < 12; q++) well.push([(q - 5.5) * 9, (r - 3.5) * 9]);
  at(w, cut(rr(138, 100, 2), 6, head, { bevel: 0.8, axis: 'y' }), 0, 175.2, 0); for (const x of [-60, 60]) for (const z of [-42, 42]) at(w, rod(1.6, 0.4, M.void, 'y', 0, 10), x, 180.9, z);
  for (const y of [159.6, 122.4]) {
    at(w, box(135, 7, 97, 0.9, satin), 0, y + 3.5, 0); at(w, box(135, 7, 97, 0.9, satin), 0, y + 11.5, 0); at(w, box(134, 3, 96, 0, M.black, 0), 0, y + 7.5, 0);
    at(w, box(138, 13.6, 4.5, 0.9, blk), 0, y + 7.5, 51); for (const x of [-61.5, 61.5]) at(w, cap(4.5, 5.6), x, y + 7.5, 53.3); at(w, rod(1.5, 0.4, M.void, 'z', 0, 10), 0, y + 7.5, 53.1);
    for (const s of [-1, 1]) at(w, rod(4, 88, M.black, 'z', 0.8, 18), s * 66, y + 7.5, -44);
  }
  for (const x of [-61, 61]) for (const z of [-42, 42]) at(w, rod(3.6, 22.6, M.darkSteel, 'y', 0.3, 16), x, 137.2, z);
  at(w, needles(well.map(([x, z]) => [x, 113, z]), 0.75, 48, needle)); at(w, needles(well.map(([x, z]) => [x + 2.4, 117, z]), 0.5, 7, needle, 5));
  at(w, box(104, 28, 9, 1.4, blk), 0, 160, -54.4); for (const x of [-37, 37]) { at(w, box(17, 20, 76, 1.2, satin), x, 158, -94); at(w, cap(3.6, 4), x, 168, -49.8); }
  slide(g, 'manifold', w, 'y', 0, -0.012);

  /* ---- carrier rail and plate carrier, travels 215 mm to the left */
  at(b, rod(3.4, 252, M.steel, 'x', 0.5, 20), -62, 88, 40.5); for (const x of [-63, 190.5]) at(b, box(7, 13, 12.2, 1.2, blk), x, 88, 38);
  const q = group('carrier'); at(b, q, 102, 84, 117);
  at(q, cut(mv(rr(157, 117, 3), 0.5, -13.5), 2.4, tray, { holes: [rr(129, 86.6, 3.4)], bevel: 0.6, axis: 'y' }), 0, -0.1, 0);
  at(q, cut(mv(rr(157, 117, 3), 0.5, -13.5), 9.4, satin, { holes: [rr(106, 64, 4)], bevel: 0.8, axis: 'y' }), 0, -9.8, 0);
  at(q, box(96, 3.2, 0.7, 0.3, M.steel, 1), -9, -2.4, 45.6); for (const x of [-52, 34]) at(q, screw(0.0016), x, -2.4, 46);
  at(q, cut(pg([[-88, -70, 2], [-74.6, -70, 2], [-74.6, 79, 6], [-88, 79, 6]]), 9, tray, { bevel: 1.2, axis: 'y' }), -1.6, -7.6, 0);
  for (const x of [-82.9, 73]) { at(q, box(13.5, 27, 12, 3, tray), x, -13.5, 73); at(q, rod(4.2, 4, M.rubber, 'y', 0.8, 18), x, -29.4, 73); }
  at(q, rod(2.4, 24, M.steel, 'z', 0.4, 14), 73, -4.2, 44.5); at(q, rod(3.8, 2.2, M.steel, 'z', 0.5, 18), 73, -5.4, 78.8); at(q, rod(1.4, 0.4, M.void, 'z', 0, 6), 73, -5.4, 80.9); at(q, rod(4.4, 1.2, M.steel, 'z', 0.4, 20), 73, -16.4, 78.8);
  at(q, box(26, 14, 15, 1.6, blk), 69, 4, -76.5); at(q, box(22, 7, 8, 1, satin), 69, -3.6, -69); at(q, screw(0.0032), 62, 11.1, -76, -PI / 2); at(q, screw(0.0032), 76, 11.1, -76, -PI / 2); at(q, box(13, 7, 34, 1, satin), 69, 4, -98);
  slide(g, 'carrier', q, 'x', 0, -0.215); anchor(g, 'plate', q, 0, 0, 0);

  /* ---- clear mist shield on two thumb screws */
  const prof = [[213.4, 37], [213.4, 62], [213.2, 88], [212, 110], [209, 131], [204.4, 149], [198.6, 164], [191.4, 177], [189, 178.4], [176, 178]], xl = -207.5, xr = -37.5, m = group('shield'); b.add(m);
  m.add(ribbon(prof, xl, xr, clear)); at(m, pane([[170, 55], ...prof.slice(1, 9), [171, 177.8]], clear), xl); const rw = [...prof.slice(3), [174.5, 118], [178, 113.5]]; at(m, pane(rw, clear), xr);
  const e3 = (pts, x) => pts.map(([z, y]) => [x, y, z]), E = (pts) => m.add(hose(pts, 1, edge, pts.length * 3, 6));
  E(e3(prof, xl)); E(e3([...prof, [174.5, 150], [174.5, 122], [178, 113.5], [211.6, 111.5]], xr)); E([[xl, 37, 213.4], [(xl + xr) / 2, 37, 213.4], [xr, 37, 213.4]]); E([[xl, 178.6, 189.6], [(xl + xr) / 2, 178.6, 189.6], [xr, 178.6, 189.6]]); E([[xl, 178, 176], [(xl + xr) / 2, 178, 176], [xr, 178, 176]]); E(e3([[176, 178], [171, 177.6], [170, 170], [170, 110], [170, 62], [171.5, 55.4], [190, 55], [212.6, 55]], xl));
  for (const x of [-195, -51]) { at(m, rod(4, 4.4, M.steel, 'z', 0.4, 16), x, 44.5, 209.6); at(m, knob(7.4, 11, blk), x, 44.5, 214.4); at(m, rod(4.6, 0.8, satin, 'z', 0.3, 20), x, 44.5, 225.2); }

  /* ---- rear and right side service parts */
  at(b, cut(rr(404, 185, 2), 2.4, M.grey3, { bevel: 0.6 }), 0, 149.5, -199.6);
  const back = group('back'); at(b, back, 0, 0, -199.8, 0, PI); // x mirrored, z = out of the rear
  at(back, vent(0.092, 0.08, { cols: 3, rows: 9, round: false, r: 0.001, mat: M.grey3 }), 120, 182, 1.4);
  at(back, cut(rr(50, 30, 3), 5, M.black, { holes: [rr(26, 19, 2)], bevel: 1 }), -150, 92, 0); at(back, box(27, 20, 1, 0, M.void), -150, 92, 1); at(back, box(16, 22, 5, 1.5, M.black), -116, 92, 2.5);
  at(back, cut(rr(34, 15, 2), 3, M.aluSatin, { holes: [rr(25, 9, 2)], bevel: 0.5 }), -60, 92, 0.2); at(back, box(26, 10, 0.8, 0, M.void), -60, 92, 0.8);
  for (const [i, x] of [20, 52, 84, 116].entries()) { at(back, rod(8.5, 4, M.aluSatin, 'z', 0.6, 6), x, 96, 0.2); at(back, rod(5.6, 13, i === 3 ? M.brass : M.grey1, 'z', 0.8, 20), x, 96, 4); }
  at(b, hose([[150, 92, -202], [150, 91, -222], [156, 70, -244], [160, 22, -254], [160, -11, -268]], 3.4, M.rubber, 30));
  at(b, vent(0.07, 0.052, { cols: 2, rows: 8, round: false, r: 0.001, mat: sil }), 209.2, 92, -140, 0, PI / 2);
  for (const [y, z] of [[70, 14], [70, -184], [238, -184]]) for (const s of [-1, 1]) at(b, screw(0.003), s * 209, y, z, 0, s * PI / 2);
  return fuse(g);
}
