// 2D pictures drawn from the state of a running protocol: the deck seen from above and the plate map. Used by the film and the page.
const COLX = [-517.5, -360, -202.5, -45, 112.5, 270], ROWZ = [-138.5, -42.5, 53.5, 149.5, 245.5];
const rr = (g, x, y, w, h, r) => { g.beginPath(); g.roundRect(x, y, w, h, r); };
const rgba = (hex, a) => { const n = parseInt(hex.slice(1), 16); return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`; };

// plate map: rows x columns of wells, colour = what is in the well. parts: wells stained with a mix show every colour of the mix as slices
const mixed = (c) => { const v = c[0] === '#' ? [parseInt(c.slice(1, 3), 16), 0, parseInt(c.slice(5, 7), 16)] : c.match(/\d+/g).map(Number); return v[2] - v[0] > 18; };
function drawPlate(g, p, x, y, w, { line = '#d5d9dd', empty = '#ffffff', parts = null } = {}) {
  const cols = p.cols, rows = p.rows, pad = w * 0.035, s = (w - 2 * pad) / cols, h = rows * s + 2 * pad, r = s * 0.39; g.lineWidth = Math.max(1, w / 420);
  rr(g, x, y, w, h, w * 0.035); g.fillStyle = '#ffffff'; g.fill(); g.strokeStyle = line; g.stroke();
  for (let i = 0; i < rows * cols; i++) { const cx = x + pad + (i % cols + 0.5) * s, cy = y + pad + (Math.floor(i / cols) + 0.5) * s, l = p.L ? p.L[i] : 0, c = p.C && p.C[i]; g.beginPath(); g.arc(cx, cy, r, 0, 7); g.fillStyle = empty; g.fill(); if (l > 0.01 && c) { g.globalAlpha = Math.min(1, l * 1.6); if (parts && mixed(c)) parts.forEach((q, k) => { g.beginPath(); g.moveTo(cx, cy); g.arc(cx, cy, r, (k / parts.length - 0.25) * 2 * Math.PI, ((k + 1) / parts.length - 0.25) * 2 * Math.PI); g.fillStyle = q; g.fill(); }); else { g.fillStyle = c; g.fill(); } g.globalAlpha = 1; g.beginPath(); g.arc(cx, cy, r, 0, 7); } g.strokeStyle = line; g.stroke(); }
  return h;
}
// what sits on each deck nest right now
function deckItems(S) { const o = {}; for (const p of S.plates) { const a = p.now || p.where[0].at; if (a.startsWith('star.')) o[a.slice(5)] = p.rack ? 'tips' : p.n ? 'plate' : 'trough'; } return o; }
// deck map: 6 carriers with 5 places each, source and destination of the step, and the pipetting head where it is now
function drawDeck(g, S, step, t, x, y, w, color, { line = '#cfd4d9' } = {}) {
  const pw = w / 6, nw = pw * 0.8, nh = nw * 0.42, ph = nh * 1.28, h = ph * 5 - (ph - nh), it = deckItems(S), hop = step?.hop || []; const px = (mm) => x + pw / 2 + (mm - COLX[0]) / 157.5 * pw, py = (mm) => y + nh / 2 + (mm - ROWZ[0]) / 96 * ph; g.lineWidth = Math.max(1, w / 320);
  for (let c = 0; c < 6; c++) for (let r = 0; r < 5; r++) { const n = 'ABCDEF'[c] + r, k = it[n], X = px(COLX[c]) - nw / 2, Y = py(ROWZ[r]) - nh / 2; rr(g, X, Y, nw, nh, nh * 0.16); g.fillStyle = n === hop[1] ? color : n === hop[0] ? rgba(color, 0.28) : k === 'tips' ? '#3a3f45' : k ? '#dfe3e7' : '#ffffff'; g.fill(); g.strokeStyle = hop.includes(n) ? color : line; g.stroke(); }
  const hd = S.head.at(t), hx = px(hd[0] * 1000), top = hd[9] > S.top - 0.004 ? 0.35 : 1; if (hd[0] < 0.36) { g.fillStyle = '#111'; g.globalAlpha = 0.35 + 0.65 * top; for (let i = 0; i < 8; i++) { g.beginPath(); g.arc(hx, py(hd[1 + i] * 1000), Math.max(1.3, w * 0.0068), 0, 7); g.fill(); } g.globalAlpha = 1; }
  return h;
}
