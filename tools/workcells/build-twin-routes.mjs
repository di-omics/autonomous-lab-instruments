import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { inflateSync } from 'node:zlib';

const site = new URL('../../functional-units/', import.meta.url);
const raw = inflateSync(readFileSync(new URL('hall.bin', site)));
const header = JSON.parse(raw.toString('utf8', 4, 4 + raw.readUInt32LE(0)));
const cameras = JSON.parse(readFileSync(new URL('see.json', import.meta.url), 'utf8'));
const routes = {};
const names = Object.fromEntries(Object.entries(header.stations).map(([id, entry]) => [id, entry.name]));

for (const { id } of header.units) {
  const show = header.shows[id];
  const moved = [...new Set(show.jobs.map(job => job.plate))];
  const carriers = moved.map(plate => ({ plate, location: show.plates[plate].where[0][1] }));
  const claimed = new Set();
  const jobs = show.jobs.map((job, index) => {
    // The renderer changes owner at the full-precision where[] knot.
    // Driver callbacks carry the same timestamp rounded to four places.
    function knot(roundedTime, at) {
      const path = show.plates[job.plate].where;
      const i = path.findIndex(([t, place]) => Math.abs(t - roundedTime) < 0.0001 && place === at);
      assert(i > 0, id + ' handoff ' + index + ' is missing a custody knot');
      claimed.add(job.plate + '/' + i);
      return path[i][0];
    }
    const { plate, by, from, to } = job;
    const start = Math.min(...job.lines.map(line => line.t0));
    const end = Math.max(...job.lines.map(line => line.t1));
    const pick = knot(job.pick, by);
    const set = knot(job.set, to);
    assert(start <= pick && pick < set && set <= end && end <= show.len);
    return { plate, by, from, to, start, pick, set, end };
  });
  const internal = [];
  for (const plate of moved) {
    const path = show.plates[plate].where;
    for (let i = 1; i < path.length; i++) {
      if (!claimed.has(plate + '/' + i)) {
        internal.push({ time: path[i][0], plate, from: path[i - 1][1], to: path[i][1] });
      }
    }
  }
  assert.equal(cameras[id].length, jobs.length);
  routes[id] = { duration: show.len, carriers, jobs, internal };
}

const generated = [
  '// Generated from hall.bin and the original job cameras by tools/workcells/build-twin-routes.mjs.',
  'globalThis.WorkcellStationNames = ' + JSON.stringify(names) + ';',
  'globalThis.WorkcellCameras = ' + JSON.stringify(cameras) + ';',
  'globalThis.WorkcellRoutes = {',
  ...Object.entries(routes).map(([id, route]) => '  ' + JSON.stringify(id) + ': ' + JSON.stringify(route) + ','),
  '};', ''
].join('\n');
const path = new URL('twins/routes.js', site);
if (process.argv.includes('--check')) {
  assert.equal(readFileSync(path, 'utf8'), generated, 'Rebuild the 3D transfer routes and cameras');
} else {
  writeFileSync(path, generated);
}
console.log('Verified ' + Object.keys(routes).length + ' hall recordings and their job cameras.');
