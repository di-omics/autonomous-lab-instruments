// Benchtop cell sorter, 550 x 550 x 720 mm. Glossy black top with a status screen, brushed doors, sort chamber behind the right door.
// Front measures come from a rectified product photo. Coordinates are model metres, so panels line up by reading the numbers.
import { THREE, M, paint, sheet, glow, slab, rbox, rrect, poly, move, circle, cyl, lathe, ring, vent, screw, label, decal, screen, put, group, rig, slide, hinge, anchor, tube, deg } from 'kit';

const W = 0.55, D = 0.55, F = D / 2, Y0 = 0.018;           // Y0 = underside of the body
const X = new THREE.Vector3(1, 0, 0);
// disc or ring whose axis points to the viewer
const facing = (o) => { const w = group(); o.quaternion.setFromAxisAngle(X, Math.PI / 2); w.add(o); return w; };

const bx = (w, h, d, r, mat, seg = r > 0.0022 ? 2 : 1) => rbox(w, h, d, r, mat, seg);   // small hardware does not need fine corners

export function build() {
  const g = rig(group('sh800'));
  const brushed = paint('#e3e5e6', { r: 0.32, m: 0.55, brush: 'x', name: 'sh800Brushed' }), skin = paint('#c2c4c6', { r: 0.4, m: 0.3, grain: 0.22, name: 'sh800Skin' }), polish = paint('#e4e5ea', { r: 0.14, m: 0.8, name: 'sh800Polish' }), foot = paint('#e4e6e7', { r: 0.34, m: 0.35, name: 'sh800Foot' });
  const liner = paint('#dadddf', { r: 0.5, name: 'sh800Liner' }), inner = paint('#74777b', { r: 0.45, m: 0.2, name: 'sh800Inner' });
  const paneL = sheet('#9aa1a6', { r: 0.03, opacity: 0.13, name: 'sh800PaneL' }), paneR = sheet('#6d7479', { r: 0.03, opacity: 0.3, name: 'sh800PaneR' });

  /* ---- stand: four metal feet, dark plinth well inside the footprint */
  for (const sx of [-1, 1]) for (const sz of [-1, 1]) { put(g, cyl(0.0205, 0.0125, foot, { bevel: 0.0016, seg: 30 }), sx * 0.226, 0.002, sz * 0.226); put(g, cyl(0.017, 0.003, M.rubber, { bevel: 0, seg: 24 }), sx * 0.226, 0, sz * 0.226); put(g, cyl(0.011, 0.006, M.darkSteel, { bevel: 0, seg: 20 }), sx * 0.226, 0.013, sz * 0.226); }
  put(g, bx(0.40, 0.0115, 0.40, 0.002, M.charcoal), 0, 0.0132, 0);
  put(g, bx(0.538, 0.004, 0.522, 0.001, M.charcoal), 0, Y0 + 0.0025, -0.008);

  /* ---- skin: side panels carry the full profile, the lid falls 7.8 degrees to the back */
  const fall = Math.tan(deg(7.8)), Yc = 0.725, lid = (z) => Yc - (F - z) * fall;
  const prof = poly([[-F, Y0, 0.003], [F, Y0, 0.0015], [F, Yc, 0.034], [-F, lid(-F), 0.014]]);
  for (const s of [-1, 1]) put(g, slab({ outline: prof, depth: 0.0045, bevel: 0.0013, axis: 'x', mat: skin }), s > 0 ? W / 2 - 0.0045 : -W / 2, 0, 0);
  const iw = W - 2 * 0.0045 - 2 * 0.0012, seam = 0.196; // width between the side panels, where the black top ends
  const t = 0.005, k = t / Math.cos(deg(7.8));
  put(g, slab({ outline: poly([[F, 0.5179, 0.0015], [F, Yc, 0.034], [seam, lid(seam), 0.0015], [seam, lid(seam) - k], [F - t, lid(F - t) - k, 0.029], [F - t, 0.5179]]), depth: iw, bevel: 0.0012, axis: 'x', mat: M.blackGloss }), -iw / 2, 0, 0);
  const zb = -F, yb = lid(-F);
  put(g, slab({ outline: poly([[seam - 0.0014, lid(seam - 0.0014) - k], [seam - 0.0014, lid(seam - 0.0014), 0.0012], [zb, yb, 0.014], [zb, yb - 0.04], [zb + 0.004, yb - 0.04], [zb + 0.004, yb - 0.0045, 0.01]]), depth: iw, bevel: 0.0011, axis: 'x', mat: skin }), -iw / 2, 0, 0);
  // dark core closes every gap
  put(g, bx(0.537, 0.182, 0.505, 0, M.void), 0, 0.5355, -0.0105); put(g, bx(0.537, 0.42, 0.195, 0, M.void), 0, 0.232, -0.1655);

  /* ---- fascia: status screen under the glass, a touch mark, the model name */
  put(g, screen(0.151, 0.097, ui, { px: 9, level: 0.95, name: 'status' }), 0.1175, 0.6055, F + 0.0005);
  put(g, decal(0.016, 0.016, (x, w, h) => { x.strokeStyle = '#e2e5e8'; x.lineWidth = 0.55; x.beginPath(); x.arc(w / 2, h / 2, 5.6, 0, 7); x.stroke(); x.fillStyle = '#e2e5e8'; for (const y of [-1.7, 0, 1.7]) x.fillRect(w / 2 - 2.3, h / 2 + y - 0.28, 4.6, 0.56); }, { px: 14 }), 0.237, 0.5695, F + 0.0004);
  put(g, label('SH800S', { size: 0.0165, color: '#d4d7da', weight: 500, align: 'left', track: 0.03, px: 12 }), -0.2335, 0.646, F + 0.0004);

  /* ---- brushed strip and the fixed left door */
  put(g, slab({ outline: rrect(iw, 0.0538, 0.0012), depth: 0.0185, bevel: 0.0011, mat: brushed }), 0, 0.4896, F - 0.0185); g.add(lines(move(rrect(iw - 0.0026, 0.0512, 0), 0, 0.4896)));
  const dy = 0.2404, dh = 0.4418;
  const lw = 0.2601, lx = -0.13925, win = move(rrect(0.162, 0.228, 0.013), -0.128 - lx, 0.2 - dy);
  put(g, slab({ outline: rrect(lw, dh, 0.0012), holes: [win], depth: 0.0185, bevel: 0.0011, mat: brushed }), lx, dy, F - 0.0185); g.add(lines(move(rrect(lw - 0.0026, dh - 0.0026, 0), lx, dy), [move(rrect(0.1646, 0.2306, 0.0143), -0.128, 0.2)]));
  put(g, slab({ outline: rrect(0.1614, 0.2274, 0.0127), holes: [rrect(0.1566, 0.2226, 0.0105)], depth: 0.003, bevel: 0.0005, mat: M.rubber }), -0.128, 0.2, F - 0.0052);
  put(g, slab({ outline: rrect(0.161, 0.227, 0.0125), depth: 0.0012, bevel: 0, mat: paneL }), -0.128, 0.2, F - 0.0066);

  /* ---- front frame behind the doors, with the two chamber openings and the latch slots */
  const R = { x0: 0.008, x1: 0.252, y0: 0.036, y1: 0.44, z1: F - 0.0405, z0: -0.06 }, L = { x0: -0.246, x1: -0.026, y0: 0.05, y1: 0.4, z1: F - 0.0405, z0: 0.05 };
  const open = (b, r) => move(rrect(b.x1 - b.x0, b.y1 - b.y0, r), (b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2);
  put(g, slab({ outline: move(rrect(0.5385, 0.4975, 0.001), 0, 0.269), holes: [open(R, 0.009), open(L, 0.009), move(rrect(0.007, 0.026, 0.002), -0.0012, 0.12), move(rrect(0.007, 0.026, 0.002), -0.0012, 0.355)], depth: 0.02, bevel: 0.0007, bseg: 2, mat: M.charcoal }), 0, 0, F - 0.0406);
  for (const b of [R, L]) {
    const mat = b === R ? liner : inner, w = b.x1 - b.x0, h = b.y1 - b.y0, d = b.z1 - b.z0, cx = (b.x0 + b.x1) / 2, cy = (b.y0 + b.y1) / 2, cz = (b.z0 + b.z1) / 2;
    for (const s of [-1, 1]) put(g, bx(0.002, h + 0.002, d, 0, mat), cx + s * (w / 2 + 0.0008), cy, cz);
    put(g, bx(w + 0.002, 0.002, d, 0, mat), cx, b.y1 + 0.0008, cz); put(g, bx(w + 0.002, 0.002, d, 0, b === R ? M.aluSatin : M.grey3), cx, b.y0 - 0.0008, cz);
    put(g, bx(w + 0.002, h + 0.002, 0.002, 0, mat), cx, cy, b.z0 - 0.0012);
    put(g, bx(w - 0.05, 0.005, 0.009, 0.001, glow('#f4f9ff', b === R ? 3.2 : 1.6)), cx, b.y1 - 0.0032, b.z1 - 0.012); // work light, tucked behind the frame
  }
  leftBay(g);
  sortChamber(g);

  /* ---- right door: turns on its outer front edge, so it stays clear of the side panel and opens to the right */
  const AX = 0.2683, AZ = F - 0.001, door = group('door'), d = group('doorBody'); put(g, door, AX, 0, AZ); put(door, d, -AX, 0, -AZ);
  const rw = 0.2771, rx = 0.13075, at = (o, x, y) => move(o, x - rx, y - dy);
  const pocket = [0.0835, 0.349, 0.039, 0.142], flap = [0.084, 0.1705, 0.13, 0.177], bt = [0.237, 0.349], bl = [0.237, 0.17];
  put(d, slab({ outline: rrect(rw, dh, 0.0012), holes: [at(rrect(pocket[2], pocket[3], 0.0055), pocket[0], pocket[1]), at(rrect(flap[2], flap[3], 0.014), flap[0], flap[1]), at(circle(0.0152, 48), ...bt), at(circle(0.0139, 48), ...bl)], depth: 0.0185, bevel: 0.0011, mat: brushed }), rx, dy, F - 0.0185);
  d.add(lines(move(rrect(rw - 0.0026, dh - 0.0026, 0), rx, dy), [move(rrect(pocket[2] + 0.0026, pocket[3] + 0.0026, 0.0068), pocket[0], pocket[1]), move(rrect(flap[2] + 0.0026, flap[3] + 0.0026, 0.0153), flap[0], flap[1]), move(circle(0.0165, 40), ...bt), move(circle(0.0152, 40), ...bl)]));
  d.add(lines(move(rrect(flap[2] - 0.0034, flap[3] - 0.0034, 0.0123), flap[0], flap[1]), [move(rrect(0.0618, 0.1448, 0.0074), flap[0], flap[1] + 0.001)]));
  // small sample hatch with its own window
  put(d, slab({ outline: rrect(flap[2] - 0.0016, flap[3] - 0.0016, 0.0132), holes: [move(rrect(0.06, 0.143, 0.0065), 0, 0.001)], depth: 0.017, bevel: 0.0007, mat: brushed }), flap[0], flap[1], F - 0.0171);
  put(d, slab({ outline: rrect(0.0594, 0.1424, 0.0062), holes: [rrect(0.0562, 0.1392, 0.0048)], depth: 0.0025, bevel: 0.0004, bseg: 2, mat: M.rubber }), flap[0], flap[1] + 0.001, F - 0.0045);
  put(d, slab({ outline: rrect(0.059, 0.142, 0.006), depth: 0.0012, bevel: 0, mat: paneR }), flap[0], flap[1] + 0.001, F - 0.0058);
  // recessed handle: dark pocket on the left, polished bar on the right
  put(d, slab({ outline: rrect(pocket[2] - 0.0006, pocket[3] - 0.0006, 0.0052), holes: [rrect(pocket[2] - 0.0026, pocket[3] - 0.0026, 0.0044)], depth: 0.0165, bevel: 0.0003, bseg: 1, mat: M.anodBlack }), pocket[0], pocket[1], F - 0.0181);
  put(d, bx(pocket[2] - 0.001, pocket[3] - 0.001, 0.0015, 0, M.anodBlack), pocket[0], pocket[1], F - 0.0174);
  const bar = poly([[-0.0165, -0.0685], [-0.001, -0.0685, 0.0026], [0.0085, -0.0575, 0.0036], [0.0085, 0.0575, 0.0036], [-0.001, 0.0685, 0.0026], [-0.0165, 0.0685], [-0.0165, 0.06], [-0.002, 0.052, 0.004], [-0.002, -0.052, 0.004], [-0.0165, -0.06]]);
  put(d, slab({ outline: bar, depth: 0.0222, bevel: 0.0022, bseg: 4, axis: 'x', mat: polish }), 0.0797, pocket[1], F);
  // two round buttons with lit rings
  const btn = (x, y, ro, ri, mat, icon) => {
    put(d, facing(cyl(ro + 0.0014, 0.004, M.anodBlack, { bevel: 0.0003 })), x, y, F - 0.0085);
    put(d, facing(ring(ro, ri, 0.0056, mat, { bevel: 0.0007, seg: 40 })), x, y, F - 0.0046); put(d, facing(cyl(ri - 0.0005, 0.005, M.aluSatin, { bevel: 0.0008 })), x, y, F - 0.0046);
    put(d, decal(0.012, 0.012, icon, { px: 18 }), x, y, F + 0.0008);
  };
  const ink = '#4b4f53', doorIcon = (c) => { c.strokeStyle = ink; c.lineWidth = 0.6; c.lineJoin = 'round'; c.strokeRect(3.2, 2.6, 4, 6.8); c.beginPath(); c.moveTo(7.2, 2.6); c.lineTo(9.4, 3.8); c.lineTo(9.4, 10.2); c.lineTo(7.2, 9.4); c.stroke(); };
  const tubeIcon = (c) => { c.strokeStyle = ink; c.lineWidth = 0.6; c.lineCap = 'round'; c.beginPath(); c.moveTo(4.4, 2.4); c.lineTo(7.6, 2.4); c.moveTo(4.9, 2.4); c.lineTo(4.9, 8.2); c.arc(6, 8.2, 1.1, Math.PI, 0, true); c.lineTo(7.1, 2.4); c.moveTo(4.9, 5.6); c.lineTo(7.1, 5.6); c.stroke(); };
  btn(...bt, 0.0141, 0.0103, glow('#57e39a', 1.5), doorIcon); btn(...bl, 0.0129, 0.0112, glow('#eef3f5', 1), tubeIcon);
  put(d, label('SH800S', { size: 0.0056, color: '#55595d', weight: 500, align: 'right', track: 0.04, px: 24 }), 0.2525, 0.0425, F + 0.0004);
  // inside of the door: seal, moulded liner, latch cover, cable cover, strikers
  const zi = F - 0.0185;
  put(d, slab({ outline: rrect(0.2585, 0.4165, 0.013), holes: [rrect(0.2485, 0.4065, 0.01)], depth: 0.0017, bevel: 0.0006, bseg: 2, mat: M.rubber }), 0.13, 0.238, zi - 0.0017);
  put(d, slab({ outline: rrect(0.234, 0.392, 0.009), holes: [move(rrect(0.07, 0.153, 0.007), flap[0] - 0.13, flap[1] + 0.001 - 0.238)], depth: 0.0045, bevel: 0.0012, mat: liner }), 0.13, 0.238, zi - 0.0046);
  put(d, bx(0.056, 0.156, 0.009, 0.003, M.grey2), pocket[0], pocket[1], zi - 0.0076); for (const s of [-1, 1]) for (const q of [-1, 1]) put(d, screw(0.0026), pocket[0] + s * 0.022, pocket[1] + q * 0.071, zi - 0.0123, 0, Math.PI, 0);
  put(d, bx(0.026, 0.262, 0.008, 0.003, M.grey2), 0.2265, 0.259, zi - 0.0072); for (const q of [-1, 1]) put(d, screw(0.0024), 0.2265, 0.259 + q * 0.121, zi - 0.0114, 0, Math.PI, 0);
  for (const y of [0.12, 0.355]) put(d, bx(0.0032, 0.019, 0.0135, 0.0012, M.steel), -0.0012, y, zi - 0.006);
  hinge(g, 'door', door, 'y', 0, deg(105));

  /* ---- sides and back */
  for (const s of [-1, 1]) for (const [y, z] of [[0.045, -0.245], [0.33, -0.245], [0.605, -0.245]]) put(g, screw(0.0034), s * (W / 2 + 0.0002), y, z, 0, s * Math.PI / 2, 0);
  back(g, skin, yb);
  return fuse(g);
}

/* what the left window shows: light grey housing with its port and screws on top, a carrier on a stem and two guide rods below.
   Sideways positions are taken from the photo and corrected for how far each part sits behind the glass. */
function leftBay(g) {
  const face = paint('#d0d3d5', { r: 0.36, m: 0.3, name: 'sh800Face' }), carrier = paint('#9fa3a7', { r: 0.38, m: 0.3, name: 'sh800Carrier' }), zf = 0.222;
  put(g, slab({ outline: rrect(0.218, 0.15, 0.003), holes: [move(rrect(0.0165, 0.0145, 0.0015), -0.0175, -0.0555), move(rrect(0.0225, 0.031, 0.0015), 0.0535, -0.0625)], depth: 0.012, bevel: 0.0012, mat: face }), -0.136, 0.3225, zf - 0.012);
  put(g, bx(0.216, 0.148, 0.002, 0, M.void), -0.136, 0.3225, zf - 0.02); put(g, bx(0.218, 0.0035, 0.018, 0.0012, M.steel), -0.136, 0.2445, zf - 0.002);
  put(g, facing(cyl(0.034, 0.011, M.aluSatin, { bevel: 0.0025, seg: 48 })), -0.1265, 0.31, zf - 0.001); put(g, facing(cyl(0.02, 0.005, face, { bevel: 0.0012, seg: 36 })), -0.1265, 0.31, zf + 0.0095);
  for (const y of [0.2535, 0.267]) put(g, screw(0.0027), -0.1, y, zf + 0.0003);
  put(g, bx(0.032, 0.0085, 0.012, 0.0015, M.black), -0.0805, 0.2955, zf + 0.0055); put(g, bx(0.008, 0.024, 0.012, 0.0015, M.black), -0.0925, 0.3035, zf + 0.0055);
  // carrier on a stem
  put(g, bx(0.118, 0.041, 0.024, 0.0025, carrier), -0.126, 0.1975, 0.213); put(g, bx(0.122, 0.0035, 0.03, 0.0012, M.aluSatin), -0.126, 0.2197, 0.213);
  put(g, bx(0.051, 0.066, 0.008, 0.0015, carrier), -0.1475, 0.146, 0.219); put(g, screw(0.0028), -0.1435, 0.1235, 0.2232);
  for (const y of [0.1385, 0.1215]) put(g, cyl(0.004, 0.214, M.steel, { axis: 'x', bevel: 0 }), -0.243, y, 0.186);
  put(g, bx(0.044, 0.04, 0.026, 0.002, M.charcoal), -0.1475, 0.13, 0.19);
  for (const x of [-0.2425, -0.0295]) put(g, bx(0.0065, 0.044, 0.02, 0.0012, M.charcoal), x, 0.13, 0.186);
  put(g, bx(0.21, 0.012, 0.15, 0.002, M.grey3), -0.136, 0.057, 0.14);
}

/* sort chamber: head with a lit stream window, deflection plates, waste catcher, drop camera, stage on rails */
function sortChamber(g) {
  const cx = 0.124, nz = 0.125, sx = cx, sz = nz;
  const zh = 0.168, hy = 0.3845, head = paint('#e6e8e9', { r: 0.38, coat: 0.3, name: 'sh800Head' });
  // head housing with a recessed stream window
  put(g, slab({ outline: rrect(0.152, 0.104, 0.006), holes: [move(rrect(0.046, 0.064, 0.005), 0, -0.008)], depth: 0.014, bevel: 0.0018, mat: head }), cx, hy, zh - 0.014);
  put(g, bx(0.15, 0.102, 0.172, 0.002, M.grey2), cx, hy, 0.028);
  const wz = zh - 0.0135, wy = hy - 0.008; // pocket behind the window
  put(g, bx(0.05, 0.068, 0.0015, 0, M.void), cx, wy, zh - 0.0525);
  for (const s of [-1, 1]) { put(g, bx(0.0015, 0.068, 0.04, 0, M.black), cx + s * 0.0244, wy, wz - 0.0195); put(g, bx(0.05, 0.0015, 0.04, 0, M.black), cx, wy + s * 0.0334, wz - 0.0195); }
  put(g, slab({ outline: rrect(0.0456, 0.0636, 0.0048), holes: [rrect(0.0406, 0.0586, 0.0036)], depth: 0.0035, bevel: 0.0006, bseg: 2, mat: M.anodBlack }), cx, wy, zh - 0.0048);
  put(g, slab({ outline: rrect(0.045, 0.063, 0.0046), depth: 0.0008, bevel: 0, mat: M.clear }), cx, wy, zh - 0.0062);
  const zs = zh - 0.032; // plane of the stream inside the pocket
  put(g, lathe([[0, 0], [0.0012, 0], [0.0046, 0.0085, 0.001], [0.0062, 0.0095, 0.0006], [0.0062, 0.0155]], M.steel, 28), cx, wy + 0.0175, zs);
  put(g, cyl(0.00085, 0.043, glow('#2f8dff', 2.6), { axis: 'x', bevel: 0 }), cx - 0.0215, wy - 0.003, zs);       // laser line
  put(g, cyl(0.00055, 0.05, glow('#9fdcff', 0.9), { bevel: 0 }), cx, wy - 0.0325, zs);                             // stream in the window
  put(g, bx(0.0026, 0.0026, 0.0026, 0.0012, glow('#b9f4ff', 4)), cx, wy - 0.003, zs);                            // crossing point
  put(g, cyl(0.0092, 0.008, M.darkSteel, { axis: 'x', bevel: 0.001 }), cx + 0.0155, wy - 0.003, zs); put(g, cyl(0.006, 0.0012, M.blackGloss, { axis: 'x', bevel: 0.0004 }), cx + 0.0146, wy - 0.003, zs);
  put(g, cyl(0.0058, 0.008, M.darkSteel, { axis: 'x', bevel: 0.001 }), cx - 0.0235, wy - 0.003, zs);
  // chip latch on the left, four screws
  put(g, facing(cyl(0.0105, 0.009, M.aluSatin, { bevel: 0.0015 })), cx - 0.0505, hy - 0.006, zh - 0.001); put(g, bx(0.0036, 0.019, 0.004, 0.0012, M.darkSteel), cx - 0.0505, hy - 0.006, zh + 0.0086);
  put(g, bx(0.004, 0.034, 0.0022, 0.001, glow('#57e39a', 0.9)), cx + 0.0505, hy - 0.006, zh + 0.0006);
  for (const a of [-1, 1]) for (const b of [-1, 1]) put(g, screw(0.0027), cx + a * 0.068, hy + b * 0.044, zh + 0.0002);
  // below the head: nozzle skirt, deflection plates on white insulators
  put(g, bx(0.104, 0.008, 0.07, 0.0015, M.anodBlack), cx, 0.3295, zs); put(g, lathe([[0.004, -0.007], [0.011, 0, 0.001]], M.steel, 28), cx, 0.3256, zs);
  for (const s of [-1, 1]) {
    put(g, bx(0.011, 0.062, 0.016, 0.0015, M.aluSatin), cx + s * 0.0405, 0.296, zs); put(g, bx(0.018, 0.013, 0.013, 0.0015, M.whiteMatte), cx + s * 0.027, 0.29, zs);
    put(g, bx(0.0022, 0.05, 0.03, 0.0009, M.steel), cx + s * 0.0165, 0.29, zs, 0, 0, s * deg(6));
  }
  put(g, cyl(0.0004, 0.075, glow('#9fdcff', 0.7), { bevel: 0 }), cx, 0.2525, zs);
  // waste catcher under the undeflected stream, its line runs back into the wall
  put(g, lathe([[0, -0.012], [0.003, -0.012, 0.0005], [0.003, -0.004], [0.0056, 0.0035, 0.0006], [0.0048, 0.0035], [0.0022, -0.003], [0, -0.003]], M.steel, 28), cx, 0.249, zs);
  put(g, tube([[cx, 0.2375, zs], [cx, 0.2315, zs - 0.006], [cx, 0.2295, zs - 0.03], [cx, 0.2295, -0.058]], 0.0026, M.steel), 0, 0, 0);
  // drop camera on the left wall, strobe on the right wall
  put(g, bx(0.026, 0.036, 0.04, 0.003, M.charcoal), 0.022, 0.289, zs); put(g, cyl(0.0125, 0.022, M.anodBlack, { axis: 'x', bevel: 0.0012 }), 0.034, 0.289, zs); put(g, cyl(0.0092, 0.0014, M.blackGloss, { axis: 'x', bevel: 0.0005 }), 0.0556, 0.289, zs);
  put(g, bx(0.016, 0.026, 0.026, 0.0025, M.charcoal), 0.2432, 0.289, zs); put(g, cyl(0.006, 0.003, M.frost, { axis: 'x', bevel: 0.0006 }), 0.2322, 0.289, zs);
  // fixed base, rails and lead screw
  put(g, bx(0.108, 0.009, 0.276, 0.0015, M.aluSatin), cx, 0.0412, 0.0815);
  for (const s of [-1, 1]) { put(g, bx(0.0095, 0.0095, 0.27, 0.0012, M.steel), cx + s * 0.032, 0.0502, 0.0815); for (const z of [0.0, 0.08, 0.16]) put(g, screw(0.0024), cx + s * 0.032, 0.0552, z, -Math.PI / 2, 0, 0); }
  put(g, cyl(0.0042, 0.262, M.darkSteel, { axis: 'z', bevel: 0 }), cx, 0.0512, -0.05); put(g, bx(0.03, 0.0105, 0.01, 0.0015, M.charcoal), cx, 0.0507, 0.2115);
  // stage: carriage, arm, pedestal, plate carrier. Plate ends stay free for a gripper
  const st = group('stage'), top = 0.118; put(g, st, cx, 0, nz);
  put(st, bx(0.086, 0.0165, 0.062, 0.002, M.charcoal), 0, 0.0657, -0.146); put(st, bx(0.058, 0.009, 0.218, 0.0015, M.aluSatin), 0, 0.0778, -0.071);
  put(st, bx(0.074, 0.0305, 0.07, 0.003, M.charcoal), 0, 0.0972, 0); put(st, bx(0.05, 0.005, 0.0015, 0.0006, M.aluSatin), 0, 0.097, 0.0356);
  put(st, slab({ outline: rrect(0.142, 0.1, 0.005), holes: [rrect(0.1, 0.06, 0.004)], depth: 0.006, bevel: 0.0008, axis: 'y', mat: M.anodBlack }), 0, top - 0.006, 0);
  put(st, bx(0.104, 0.002, 0.064, 0, M.black), 0, top - 0.0048, 0);
  for (const s of [-1, 1]) { for (const z of [-1, 1]) put(st, bx(0.022, 0.006, 0.0036, 0.0011, M.aluSatin), s * 0.043, top + 0.0028, z * 0.0462); put(st, screw(0.0022), s * 0.0655, top + 0.0002, 0.0445, -Math.PI / 2, 0, 0); put(st, screw(0.0022), s * 0.0655, top + 0.0002, -0.0445, -Math.PI / 2, 0, 0); }
  slide(g, 'stage', st, 'z', 0, 0.205); anchor(g, 'plate', st, 0, top + 0.0003, 0);
}

function back(g, skin, yb) {
  const h = yb - 0.0415 - Y0 - 0.0008, cy = Y0 + h / 2 + 0.0004, z = -F;
  const b = group('back'); put(g, b, 0, cy, z + 0.004, 0, Math.PI, 0); // local +z points to the rear
  const top = h / 2, cut = [move(rrect(0.2, 0.15, 0.004), -0.135, top - 0.11), move(rrect(0.15, 0.1, 0.004), 0.14, top - 0.085)];
  put(b, slab({ outline: rrect(0.5386, h, 0.002), holes: cut, depth: 0.004, bevel: 0.0008, mat: skin }), 0, 0, 0);
  put(b, vent(0.199, 0.149, { cols: 3, rows: 17, slotH: 0.0042, mat: M.charcoal, round: false }), -0.135, top - 0.11, 0.0034); put(b, vent(0.149, 0.099, { cols: 2, rows: 11, slotH: 0.0042, mat: M.charcoal, round: false }), 0.14, top - 0.085, 0.0034);
  put(b, bx(0.15, 0.11, 0.003, 0.0012, M.charcoal), -0.15, -0.19, 0.0046); put(b, bx(0.05, 0.028, 0.006, 0.002, M.black), -0.19, -0.165, 0.0075); put(b, bx(0.022, 0.016, 0.006, 0.002, M.black), -0.14, -0.165, 0.0075);
  for (const x of [-0.2, -0.175, -0.15]) put(b, bx(0.0155, 0.013, 0.003, 0.001, M.steel), x, -0.215, 0.0066);
  // fluid ports and lines, power lead
  const cols = ['#3f7fc4', '#e6e9ea', '#d9b24a', '#e6e9ea'];
  cols.forEach((c, i) => {
    const x = 0.075 + i * 0.035; put(b, facing(cyl(0.0105, 0.012, M.aluSatin, { bevel: 0.0008, seg: 22 })), x, -0.185, 0.0035); put(b, facing(cyl(0.0068, 0.014, paint(c, { r: 0.4 }), { bevel: 0.0006, seg: 18 })), x, -0.185, 0.0145);
    put(b, tube([[x, -0.185, 0.027], [x + 0.001, -0.187, 0.044], [x + 0.004, -0.225, 0.06], [x + 0.012, -cy + 0.014, 0.066], [x + 0.034, -cy + 0.0045, 0.082], [x + 0.07, -cy + 0.0045, 0.092]], 0.0036, sheet('#d6e2e8', { r: 0.12, opacity: 0.55, name: 'sh800Hose' }), { seg: 30, sides: 8 }), 0, 0, 0);
  });
  put(b, bx(0.03, 0.022, 0.028, 0.003, M.black), -0.19, -0.165, 0.0235);
  put(b, tube([[-0.19, -0.165, 0.036], [-0.19, -0.171, 0.056], [-0.188, -0.225, 0.068], [-0.18, -cy + 0.014, 0.072], [-0.155, -cy + 0.0045, 0.086], [-0.115, -cy + 0.0045, 0.096]], 0.0038, M.rubber, { seg: 30, sides: 8 }), 0, 0, 0);
}

/* status screen: state band, two tank levels, four laser dots, a plate outline */
function ui(x, w, h) {
  x.fillStyle = '#222427'; x.fillRect(0, 0, w, h);
  const top = x.createLinearGradient(0, 0, 0, 35); top.addColorStop(0, '#8ac057'); top.addColorStop(1, '#76ad4a'); x.fillStyle = top; x.fillRect(0, 0, w, 35);
  x.fillStyle = '#15200c'; x.font = '400 16px "Helvetica Neue", Helvetica, Arial, sans-serif'; x.fillText('Ready', 7, 22.5);
  x.fillStyle = '#3a3e43'; x.fillRect(7, 65.6, 84, 0.35);
  x.fillStyle = '#8e959c'; x.font = '400 5.2px "Helvetica Neue", Helvetica, Arial, sans-serif'; x.fillText('Tank', 7.2, 50.4); x.fillText('Laser', 7.2, 81);
  const rr = (a, b, c, d, r) => { x.beginPath(); x.roundRect(a, b, c, d, r); };
  for (const [tx, lvl] of [[32, 0.78], [62, 0.2]]) { x.strokeStyle = '#7d858d'; x.lineWidth = 0.7; rr(tx, 43.4, 20, 14, 1.6); x.stroke(); x.fillStyle = '#3f9bdc'; rr(tx + 1.3, 44.7 + 11.4 * (1 - lvl), 17.4, 11.4 * lvl, 0.8); x.fill(); }
  ['#8a63ff', '#2f86ff', '#b7e34a', '#ff5a52'].forEach((c, i) => { x.fillStyle = c; x.beginPath(); x.arc(36 + i * 14, 81, 3, 0, 7); x.fill(); });
  x.strokeStyle = '#7d858d'; x.lineWidth = 0.7; rr(99, 48, 43, 29.4, 2.4); x.stroke(); x.fillStyle = '#565d65';
  for (let r = 0; r < 8; r++) for (let c = 0; c < 12; c++) { x.beginPath(); x.arc(103.1 + c * 3.16, 51.7 + r * 3.16, 1.05, 0, 7); x.fill(); }
}

/* ---- fine horizontal polish lines: one shared picture, cut to the outline of each brushed panel */
let polishMat = null;
function lines(outline, holes = []) {
  if (!polishMat) {
    const w = 256, h = 2560, c = document.createElement('canvas'); c.width = w; c.height = h; const x = c.getContext('2d'), im = x.createImageData(w, h); let s = 11;
    const rnd = () => (s = (s * 16807) % 2147483647) / 2147483647 - 0.5, soft = (n) => { const a = Array.from({ length: n + 2 }, rnd); return (t) => { const f = t * n, i = Math.floor(f), u = f - i, k = u * u * (3 - 2 * u); return a[i] + (a[i + 1] - a[i]) * k; }; };
    const wide = soft(60), mid = soft(420);
    for (let j = 0; j < h; j++) { const fine = rnd(), along = soft(3), keep = 0.6 + 0.8 * Math.abs(rnd()); for (let i = 0; i < w; i++) { const v = (fine * 0.9 + mid(j / h) * 0.8 + wide(j / h) * 0.45) * keep + along(i / w) * 0.55 * Math.abs(fine), o = (j * w + i) * 4, g = v > 0 ? 255 : 0; im.data[o] = im.data[o + 1] = im.data[o + 2] = g; im.data[o + 3] = Math.min(255, Math.abs(v) * (v > 0 ? 40 : 30)); } }
    x.putImageData(im, 0, 0); const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8;
    polishMat = new THREE.MeshPhysicalMaterial({ map: t, transparent: true, roughness: 0.38, metalness: 0.3, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2 }); polishMat.name = 'sh800Lines'; polishMat.userData.pt = { kind: 'decal' };
  }
  const V = (c) => c.map((p) => new THREE.Vector2(p[0], p[1])), tri = THREE.ShapeUtils.triangulateShape(V(outline), holes.map((h) => V(h.slice().reverse()))), all = outline.concat(...holes.map((h) => h.slice().reverse())), g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(all.flatMap((p) => [p[0], p[1], F + 0.0003]), 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(all.flatMap(() => [0, 0, 1]), 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(all.flatMap((p) => [p[0] / W + 0.5, (p[1] - Y0) / 0.51]), 2)); g.setIndex(tri.flat());
  const o = new THREE.Mesh(g, polishMat); o.receiveShadow = true; return o;
}

/* ---- join still parts that share a material, separately for the body and for each moving part */
function fuse(root) {
  root.updateMatrixWorld(true);
  const sets = new Map(), home = (o) => { while (o !== root && !o.userData.dyn) o = o.parent; return o; };
  root.traverse((o) => { if (!o.isMesh || o.isInstancedMesh || o.material.transparent || o.material.emissiveMap) return; const h = home(o), k = h.uuid + o.material.uuid; if (!sets.has(k)) sets.set(k, { h, m: o.material, list: [] }); sets.get(k).list.push(o); });
  for (const { h, m, list } of sets.values()) {
    if (list.length < 2) continue;
    const p = [], n = [], idx = [], inv = h.matrixWorld.clone().invert(), v = new THREE.Vector3(), nm = new THREE.Matrix3();
    for (const o of list) {
      const mx = inv.clone().multiply(o.matrixWorld), a = o.geometry.attributes, at = p.length / 3; nm.getNormalMatrix(mx);
      for (let i = 0; i < a.position.count; i++) { v.fromBufferAttribute(a.position, i).applyMatrix4(mx); p.push(v.x, v.y, v.z); v.fromBufferAttribute(a.normal, i).applyMatrix3(nm).normalize(); n.push(v.x, v.y, v.z); }
      const ix = o.geometry.index.array; for (let i = 0; i < ix.length; i++) idx.push(ix[i] + at); o.removeFromParent();
    }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(n, 3)); g.setIndex(idx);
    const o = new THREE.Mesh(g, m); o.castShadow = o.receiveShadow = true; o.name = m.name; h.add(o);
  }
  return root;
}
