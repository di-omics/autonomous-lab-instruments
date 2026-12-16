/* ---- the agent at work: what it says, where to look, and which lights answer */
const NAME = { el406: 'EL406', stx220: 'LiCONiC', star: 'Hamilton STAR', vspin: 'VSpin', hotel: 'Dark hotel', pherastar: 'PHERAstar', lcms: 'LC‑MS', cytation10: 'Cytation C10', imagexpress: 'ImageXpress', nextseq: 'NextSeq 2000', aviti: 'AVITI', sh800: 'SH800S', cytoflex: 'CytoFLEX', exchange: 'Exchange', arm: 'Rail arm', mob: 'Mobile robot', mobile: 'Mobile robot' };
const place = (nest) => nest.split('.')[0], asked = (j, ask, nest) => j.lines.find((l) => l.ask === ask && (!nest || l.nest === nest));
// where the camera stands to see fingers and plate, found by tools/find-views.mjs
const handView = (p, j, what) => { const v = PRE.see[p.id][j.k][what]; return C(v.slice(0, 3), v.slice(3), 37); };
// 1 handoff at a time is in focus: the next one waits until the last word of the one before
function focus(p) { let free = -1; return p.jobs.map((j, k) => { const a = Math.max(j.lines[0].t0, free), b = Math.max(...j.lines.map((l) => l.t1)); free = b + 0.35; return { ...j, k, a, b: free }; }); }
const speaking = (p, t) => p.focus.find((j) => t >= j.a && t < j.b) || null;

function handKeys(p) { // camera plan: follow the plate
  const K = [], busy = (t) => p.focus.find((j) => t >= j.a - 0.05 && t < j.b);
  for (const s of p.steps) { const j = busy(s.t0 + 0.1), at = j ? j.b : s.t0 + 0.1; if (at < s.t1 - 0.4 && (s.at === 'deck' || (!j && VIEW[s.at]))) K.push([at, s.at === 'deck' ? VIEW[s.hop.join('')] || VIEW.C2E4 : VIEW[s.at]]); }
  for (const j of p.focus) {
    const pick = handView(p, j, 'pick'), set = handView(p, j, 'set'); if (j.by === 'arm') { K.push([j.a, pick], [asked(j, 'Go', j.to).t0 + 0.25, set]); if (VIEW[place(j.to)]) K.push([j.b, VIEW[place(j.to)]]); continue; }
    const dock = asked(j, 'Dock'), at = place(place(j.to) === 'mobile' ? j.from : j.to), wide = at === 'exchange' ? VIEW.exchange : { cytation10: VIEW.cyt, imagexpress: VIEW.imx }[at] || (p.id === 'seq' ? VIEW.seq : VIEW.flow), long = dock.t1 - j.a > 1.4; if (long) K.push([j.a, wide]); K.push([long ? dock.t1 - 0.6 : j.a, pick], [j.pick + 0.75, set]); // the robot comes, takes, gives
  }
  K.sort((x, y) => x[0] - y[0]); return K.filter(([a], i) => i === K.length - 1 || K[i + 1][0] - a > 0.5); // no view for less than half a second
}

let told = ''; function conversation(j) { // the card shows what the agent asks and what comes back
  const box = $('#talk'), on = !!j; $('#card').classList.toggle('talks', on); if (!on) { told = ''; return; } const L = j.lines.filter((l) => l.ask !== 'Go' && !(l.ask === 'Take' && place(l.nest) === 'mobile') && l.t0 <= t + 1e-3), key = cur.focus.indexOf(j) + ':' + L.map((l) => (t >= l.t1 ? 1 : 0)).join(''); if (key === told) return;
  const same = told.split(':')[0] === key.split(':')[0]; told = key; if (!same) box.textContent = '';
  while (box.children.length > L.length) box.lastChild.remove(); L.forEach((l, i) => { let li = box.children[i]; if (!li) { li = document.createElement('li'); for (const [k, v] of [['i', l.ask], ['b', NAME[l.to]], ['em', l.say]]) { const e = document.createElement(k); e.textContent = v; li.append(e); } box.append(li); } li.className = t >= l.t1 ? 'said' : ''; });
}
// lights: the 2 instruments that share a plate stay bright, each word makes its own light swell, the light on the rail goes with the arm
const swell = (t, at) => (t < at ? 0 : Math.exp(-(t - at) * 3.2) * Math.min(1, (t - at) * 14));
function accents(p, t) {
  const j = speaking(p, t), out = { rail: null }; if (!j) return out; const u = Math.min(1, (t - j.a) / 0.5, (j.b - t) / 0.35), mates = new Set([place(j.from), place(j.to)]);
  for (const s of H.units[unit].stations) out[s] = lerp(1, mates.has(s) ? 1.15 : 0.3, u); for (const l of j.lines) if (out[l.to] !== undefined) out[l.to] += 0.9 * Math.max(swell(t, l.t0), swell(t, l.t1)); if (j.by === 'arm') out.rail = u; return out;
}
// in the whole hall every device shows its own last word
const lastWords = (j, t) => { const o = {}; for (const l of j.lines) if (l.t0 <= t) o[l.to] = t >= l.t1 ? l.say : '…'; return o; };
const overhead = (who) => { if (!hall) return [0, 0, 0]; const i = H.names.indexOf(who === 'arm' ? 'carriage' : 'mobile'), k = (i + 1) * 16, N = hall.nodes; return [N[k + 3], who === 'arm' ? 1.45 : 1.5, N[k + 11]]; };
// what may throw a shadow on its surroundings: the robots' links and hands, plates and racks, nearest to the view first
function nearest(p, at) { const N = hall.nodes; return Object.keys(PRE.boxes).map(Number).filter((i) => N[(i + 1) * 16] || N[(i + 1) * 16 + 1] || N[(i + 1) * 16 + 2]).map((i) => { const k = (i + 1) * 16, b = PRE.boxes[i]; return [i, Math.hypot(N[k + 3] - at[0], N[k + 7] - at[1], N[k + 11] - at[2]) - b[5]]; }).filter((q) => q[1] < 1.1).sort((a, b) => a[1] - b[1]).map((q) => q[0]); }
