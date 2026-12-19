// The agent that runs a workcell, and the rules for a plate to change hands.
//
// Devices never talk to each other. The agent sends 1 command to 1 device, the device answers, and the answer decides
// what may happen next. No answer is written by hand: each one is measured in the scene at that moment (how far a door
// is open, how far the fingers are closed, where the plate is). Everything here is a simulation.

// What each device needs before a hand may come in. doors: parts that must be fully open. still: parts that must be at rest.
export const DEVICES = {
  el406: { name: 'EL406', still: ['carrier', 'manifold'], gives: 'Carrier out', takes: 'Carrier out' },
  stx220: { name: 'LiCONiC', doors: ['gate', 'shovel'], gives: 'Plate at the gate', takes: 'Gate open' },
  star: { name: 'Hamilton STAR', head: true, gives: 'Head parked', takes: 'Head parked' },
  vspin: { name: 'VSpin', still: ['loader', 'door'], gives: 'Loader out', takes: 'Loader out' },
  hotel: { name: 'Dark hotel', doors: ['shutter'], gives: 'Shutter open', takes: 'Shutter open' },
  pherastar: { name: 'PHERAstar', doors: ['drawer'], gives: 'Drawer out', takes: 'Drawer out' },
  lcms: { name: 'LC-MS', doors: ['drawer'], gives: 'Drawer out', takes: 'Drawer out' },
  cytation10: { name: 'Cytation C10', doors: ['hatch', 'drawer'], gives: 'Tray out', takes: 'Tray out' },
  imagexpress: { name: 'ImageXpress', doors: ['drawer'], gives: 'Tray out', takes: 'Tray out' },
  nextseq: { name: 'NextSeq 2000', doors: ['visor', 'tray'], gives: 'Tray out', takes: 'Tray out' },
  aviti: { name: 'AVITI', doors: ['door', 'tray'], gives: 'Tray out', takes: 'Tray out' },
  sh800: { name: 'SH800S', doors: ['door', 'stage'], gives: 'Stage out', takes: 'Stage out' },
  cytoflex: { name: 'CytoFLEX', doors: ['loader'], gives: 'Loader out', takes: 'Loader out' },
  exchange: { name: 'Exchange', gives: 'Plate here', takes: 'Nest open' },
  arm: { name: 'Rail arm', carrier: true },
  mob: { name: 'Mobile robot', carrier: true },
};

export const LIMIT = {
  open: 0.985, // a door counts as open from here, 1 = all the way
  shut: 0.015,
  near: 0.11, // a hand this close to a nest (m, seen from above) is inside the instrument
  front: 0.215, // a hand that waits in front of a nest is at most this far from it (m)
  grip: 0.0004, // fingers closed: what is left of the gap per side (m)
  free: 0.005, // fingers open: at least this much per side (m)
  head: 0.16, // the pipetting head stays this far from a hand on the deck (m)
  still: 0.012, // what counts as standing still (m per second)
};

// The commands, and what a device answers once it is true.
export const answerTo = (ask, d) => ({ Reserve: 'Nest free', Release: d.gives, Go: 'In front', Dock: 'Docked', Take: 'Holding', Check: d.doors ? 'Empty, shut' : 'Empty', Open: d.takes, Stow: 'On board', Place: 'Clear', Close: 'Plate in' })[ask];

const station = (nest) => nest.split('.')[0];
const aboard = (nest) => station(nest) === 'mobile'; // the robot's own deck
const flat = (a, b) => Math.hypot(a[0] - b[0], a[2] - b[2]);
const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
const turn = (a, b) => 2 * Math.acos(Math.min(1, Math.abs(a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3])));

/* ---- what the devices can measure */
export class Sensors {
  // pose(t, out): place, turn and presence of every node. facts: full travel of each part and the true place of each nest, from the 3D model
  constructor({ names, movers, pose, plates, facts }) {
    this.pose = pose; this.plates = plates; this.facts = facts; this.buf = new Float32Array(names.length * 8); this.t = null;
    const of = (who, name) => names.findIndex((n, i) => n === name && movers[i] === who);
    this.hands = { arm: ['hand', 'fingerL', 'fingerR'].map((n) => of('rail', n)), mob: ['hand', 'fingerL', 'fingerR'].map((n) => of('mobile', n)) };
    this.base = of('mobile', 'mobile'); this.head = of('star', 'arm');
  }
  at(t) { if (t !== this.t) { this.pose(t, this.buf); this.t = t; } return this; }
  place(i) { return [this.buf[i * 8], this.buf[i * 8 + 1], this.buf[i * 8 + 2]]; }
  facing(i) { return [3, 4, 5, 6].map((k) => this.buf[i * 8 + k]); }
  travel(part) { // 0 = shut, 1 = all the way out
    const f = this.facts.parts[part], p = this.place(f.node), slide = dist(f.shut.p, f.open.p);
    if (slide < 1e-4) return turn(this.facing(f.node), f.shut.q) / turn(f.open.q, f.shut.q);
    return [0, 1, 2].reduce((s, k) => s + (p[k] - f.shut.p[k]) * (f.open.p[k] - f.shut.p[k]), 0) / slide ** 2;
  }
  gap(by) { const [, l, r] = this.hands[by]; return (dist(this.place(l), this.place(r)) - this.facts.hands[by].shut) / 2; } // per side
  grasp(by) { // the point between the fingers, where a held plate is
    const [h] = this.hands[by], p = this.place(h), [x, y, z, w] = this.facing(h), v = this.facts.hands[by].tool, c = [y * v[2] - z * v[1] + w * v[0], z * v[0] - x * v[2] + w * v[1], x * v[1] - y * v[0] + w * v[2]];
    return [p[0] + v[0] + 2 * (y * c[2] - z * c[1]), p[1] + v[1] + 2 * (z * c[0] - x * c[2]), p[2] + v[2] + 2 * (x * c[1] - y * c[0])];
  }
  nest(name) { return this.facts.nests[name].p; }
  aboard(name) { // a place on the robot's own deck, wherever the robot is
    const [x, y, z] = this.facts.deck[name], b = this.place(this.base), q = this.facing(this.base), a = 2 * Math.atan2(q[1], q[3]), s = Math.sin(a), c = Math.cos(a); return [b[0] + c * x + s * z, b[1] + y, b[2] - s * x + c * z];
  }
  who(nest, t) { return this.plates.findIndex((p) => !p.rack && this.where(p, t) === nest); } // which plate sits there, -1 = none
  where(p, t) { let w = p.where[0]; for (const q of p.where) if (q[0] <= t + 1e-6) w = q; return w[1]; }
}

/* ---- the workcell: is the answer to a command true at time t? */
export class Workcell {
  constructor(sensors) { this.see = sensors; }
  ready(nest, t) { // may a hand come in?
    const s = station(nest), d = DEVICES[s], q = this.see.at(t);
    return (d.doors || []).every((p) => q.travel(`${s}.${p}`) >= LIMIT.open) && (d.still || []).every((p) => Math.abs(q.travel(`${s}.${p}`)) <= LIMIT.shut)
      && (!d.head || Math.abs(q.place(q.head)[0] - q.nest(nest)[0]) >= LIMIT.head);
  }
  closed(nest, t) { const s = station(nest), q = this.see.at(t); return (DEVICES[s].doors || []).every((p) => q.travel(`${s}.${p}`) <= LIMIT.shut); }
  reach(by, nest, t) { const q = this.see.at(t); return flat(q.grasp(by), aboard(nest) ? q.aboard(nest) : q.nest(nest)); }
  still(of, t) { const q = this.see, a = of(q.at(t - 0.02)), b = of(q.at(t + 0.02)); return dist(a, b) / 0.04 < LIMIT.still; }
  true({ ask, nest, plate, by }, t) {
    const q = this.see, here = q.who(nest, t), far = () => this.reach(by, nest, t) > LIMIT.near, loose = () => q.at(t).gap(by) >= LIMIT.free;
    switch (ask) {
      case 'Reserve': return here < 0;
      case 'Release': return here === plate && this.ready(nest, t);
      case 'Open': return here < 0 && this.ready(nest, t);
      case 'Go': return far() && this.reach(by, nest, t) <= LIMIT.front && this.still((s) => s.grasp(by), t);
      case 'Dock': return this.still((s) => s.place(s.base), t) && flat(q.at(t).place(q.base), q.nest(nest)) < 1.4;
      case 'Take': return q.where(q.plates[plate], t) === by && q.at(t).gap(by) <= LIMIT.grip;
      case 'Check': return here < 0 && far() && this.closed(nest, t);
      case 'Stow': return here === plate && loose();
      case 'Place': return here === plate && loose() && far();
      case 'Close': return here === plate && this.closed(nest, t);
      default: throw new Error(`no such command: ${ask}`);
    }
  }
}

/* ---- the agent: 1 handoff, written as the conversation it is. Each yield sends commands and goes on when all are answered */
export function* handoff({ plate, from, to, by }) {
  const say = (who, ask, nest) => ({ to: who, ask, nest, plate, by }), giver = station(from), taker = station(to), own = aboard(from), home = aboard(to);
  if (!home) yield [say(taker, 'Reserve', to)]; // never pick up a plate that has nowhere to go
  yield [...(own ? [] : [say(giver, 'Release', from)]), say(by, by === 'mob' ? 'Dock' : 'Go', own ? to : from)]; // the giver opens while the robot comes
  yield [say(by, 'Take', from)];
  if (home) { yield [say(by, 'Stow', to), say(giver, 'Check', from)]; return; }
  yield [...(own ? [] : [say(giver, 'Check', from), say(by, 'Go', to)]), say(taker, 'Open', to)]; // open as late as possible: an incubator loses warmth
  yield [say(by, 'Place', to)];
  yield [say(taker, 'Close', to)];
}

/* ---- check a run: every answer true when it is given and not before, and no hand in an instrument without permission */
export function verify(sensors, jobs, len, dt = 1 / 120) {
  const cell = new Workcell(sensors), wrong = [], MOVING = new Set(['Go', 'Dock', 'Take', 'Stow', 'Place', 'Close', 'Check', 'Open', 'Release']);
  for (const j of jobs) {
    for (const l of j.lines) {
      const name = `${DEVICES[l.to].name} ${l.ask} at ${l.t1.toFixed(2)}`; if (!cell.true(l, Math.min(len, l.t1 + 0.034))) { wrong.push(`${name}: the answer is not true`); continue; }
      let first = l.t0; if (MOVING.has(l.ask)) while (first < l.t1 && !cell.true(l, first)) first += dt; l.late = l.t1 - first;
    }
    const yes = (ask, nest) => j.lines.find((l) => l.ask === ask && l.nest === nest)?.t1 ?? Infinity;
    for (const [nest, ask, a, b] of [[j.from, 'Release', j.lines[0].t0, j.set], [j.to, 'Open', j.pick, j.lines[j.lines.length - 1].t1]]) if (!aboard(nest)) for (let t = a; t < b; t += 1 / 60) if (t < yes(ask, nest) - 0.02 && cell.reach(j.by, nest, t) < LIMIT.near) { wrong.push(`${DEVICES[j.by].name} is in ${DEVICES[station(nest)].name} at ${t.toFixed(2)}, before its answer at ${yes(ask, nest).toFixed(2)}`); break; }
  }
  return wrong;
}
