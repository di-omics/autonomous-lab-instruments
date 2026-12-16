// Validate the recorded poses, command groups and replies without a browser.
// node tools/workcells/check-handoffs.mjs [study] [--log]
import { H, study } from './recorded.mjs';
import { verify, DEVICES, handoff, answerTo } from './harness.mjs';

const only = process.argv.slice(2).find(arg => !arg.startsWith('-'));
const log = process.argv.includes('--log');
const counts = { cell: 7, small: 9, paint: 6, seq: 8, flow: 8 };
if (only && !Object.hasOwn(counts, only)) throw new Error('Unknown study: ' + only);
const ids = H.units.map(u => u.id);
if (ids.length !== 5 || Object.keys(counts).some(id => !ids.includes(id))) {
  throw new Error('Unexpected recorded studies');
}

// These tolerances apply to the animation only.
const limits = {
  'plate jump, mm': 1,
  'hand tilt, degrees': 0.1,
  'rail arm link stretch, mm': 0.5,
  'robot arm link stretch, mm': 0.5,
  'rail arm hand, m/s': 1.6,
  'robot arm hand, m/s': 1.6,
  'robot base, m/s': 1.0,
  'fingers, m/s': 0.1,
  'answer later than true, s': 0.15,
};
const worst = {};
const distance = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);

function track(key, value, where) {
  if (!Number.isFinite(value)) throw new Error(`${where}: invalid ${key}`);
  if (!worst[key] || value > worst[key][0]) worst[key] = [value, where];
}

// Members of one group may run concurrently. All must finish before the next group.
function checkCommands(p, job) {
  const pending = [...job.lines];
  let ready = 0;
  for (const group of handoff(job)) {
    let finished = ready;
    for (const { to, ask, nest } of group) {
      const i = pending.findIndex(line => line.to === to && line.ask === ask && line.nest === nest);
      if (i < 0) throw new Error(`${p.id}: missing ${ask} at ${nest}`);
      const [line] = pending.splice(i, 1);
      if (line.say !== answerTo(ask, DEVICES[to]) || !(ready <= line.t0 && line.t0 <= line.t1 && line.t1 <= p.len)) {
        throw new Error(`${p.id}: invalid ${ask} reply from ${to} at ${line.t1}`);
      }
      finished = Math.max(finished, line.t1);
    }
    ready = finished;
  }
  if (pending.length) throw new Error(p.id + ': unexpected extra commands');
}

// Compare the plate and gripper displacements across each transfer boundary.
function checkPlate(p, see, job) {
  const node = p.plates[job.plate].node;
  const frame = 1 / p.fps;
  const hand = see.hands[job.by][0];
  for (const t of [job.pick, job.set]) {
    const step = i => distance(see.at(t - frame).place(i), see.at(t + frame).place(i));
    const jump = Math.max(0, step(node) - step(hand)) * 1000;
    track('plate jump, mm', jump, `${p.id} ${job.from} > ${job.to}`);
  }
  if (log) console.log(`  ${job.from} > ${job.to}`);
  for (const line of job.lines) {
    const device = DEVICES[line.to].name;
    if (['Go', 'Take', 'Open', 'Close'].includes(line.ask)) {
      track('answer later than true, s', line.late ?? 0, `${p.id} ${device} ${line.ask} ${line.t1}`);
    }
    if (log) console.log(`    ${line.t0.toFixed(2)} ${line.ask} ${device}  ${line.t1.toFixed(2)} ${line.say}`);
  }
}

function checkArm(p, see, who, name) {
  const parts = H.names.map((_, i) => i).filter(i => H.movers[i] === who && !/wheel/.test(H.names[i]));
  const at = label => parts.find(i => H.names[i] === label);
  const links = parts.filter(i => !/^(carriage|mobile|lift|hand|fingerL|fingerR)$/.test(H.names[i]));
  const chain = [at('lift'), ...links, at('hand')];
  const lengths = [];
  const hz = 120; // Includes samples between the recorded frames.
  let last;
  for (let t = 0; t < p.len - 0.02; t += 1 / hz) {
    see.at(t);
    const points = chain.map(i => see.place(i));
    const q = see.facing(at('hand'));
    const hand = points.at(-1);
    const base = see.place(at(who === 'rail' ? 'carriage' : 'mobile'));
    const gap = see.gap(who === 'rail' ? 'arm' : 'mob');
    const where = `${p.id} ${t.toFixed(1)}`;
    for (let k = 2; k < points.length; k++) {
      const d = distance(points[k], points[k - 1]);
      const range = lengths[k] ??= [d, d];
      range[0] = Math.min(range[0], d);
      range[1] = Math.max(range[1], d);
    }
    const tilt = 2 * Math.asin(Math.min(1, Math.hypot(q[0], q[2])));
    track('hand tilt, degrees', tilt * 180 / Math.PI, where);
    if (last) {
      track(`${name} hand, m/s`, distance(hand, last.hand) * hz, where);
      track('fingers, m/s', Math.abs(gap - last.gap) * hz, where);
      if (who === 'mobile') track('robot base, m/s', distance(base, last.base) * hz, where);
    }
    last = { hand, base, gap };
  }
  lengths.forEach(([min, max]) => {
    track(`${name} link stretch, mm`, (max - min) * 1000, `${p.id}, link of ${Math.round(max * 1000)} mm`);
  });
}

let total = 0, replies = 0, issues = 0;
for (const id of ids) {
  if (only && id !== only) continue;
  const { p, see } = study(id);
  if (p.jobs.length !== counts[id]) throw new Error(id + ': handoff count changed');
  for (const job of p.jobs) checkCommands(p, job);
  const wrong = verify(see, p.jobs, p.len);
  const answers = p.jobs.reduce((sum, j) => sum + j.lines.length, 0);
  total += p.jobs.length;
  replies += answers;
  issues += wrong.length;
  console.log(`${id.padEnd(6)} ${p.len.toFixed(0)} s  ${p.jobs.length} handoffs  ${answers} answers`);
  for (const w of wrong.slice(0, 12)) console.error('  !', w);
  for (const job of p.jobs) checkPlate(p, see, job);
  checkArm(p, see, 'rail', 'rail arm');
  checkArm(p, see, 'mobile', 'robot arm');

  // Plate locations change only at the recorded custody transitions.
  const plates = p.plates.filter(plate => !plate.rack);
  const times = new Set([0, ...plates.flatMap(plate => plate.where.map(([t]) => t))]);
  for (const t of times) {
    const places = plates.map(plate => see.where(plate, t));
    const shared = places.find((place, i) => places.indexOf(place) !== i);
    if (shared) throw new Error(`${id}: two plates in ${shared} at ${t}`);
  }
}

console.log('\nWorst case');
for (const [key, limit] of Object.entries(limits)) {
  if (!worst[key]) throw new Error('No measurement for ' + key);
  const [value, where] = worst[key];
  if (value > limit) issues++;
  console.log(`  ${key.padEnd(28)} ${value.toFixed(2).padStart(6)}  limit ${limit}  ${where}`);
}
console.log(`\n${total} handoffs, ${replies} answers: ${issues ? issues + ' problems' : 'all agreed'}`);
process.exitCode = issues ? 1 : 0;
