'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { inflateSync } = require('node:zlib');

const site = path.resolve(__dirname, '../../functional-units');
for (const name of ['routes', 'profiles', 'model']) require(path.join(site, 'twins', name + '.js'));
const { create, inspect, act, exportTrace } = globalThis.WorkcellTwin;
const raw = inflateSync(fs.readFileSync(path.join(site, 'hall.bin')));
const { shows } = JSON.parse(raw.toString('utf8', 4, 4 + raw.readUInt32LE(0)));
const scenarios = ['standard', 'busy', 'conflict', 'readout'];
const epsilon = 0.00001;

function checkRecording(run, recording) {
  const end = inspect(run, run.duration);
  assert.equal(end.sceneTime, recording.len);
  assert.equal(run.jobs.length, recording.jobs.length);
  assert.equal(end.handoffsDone, recording.jobs.length);
  assert.ok(end.result?.rows.length > 0);
  assert.equal(end.reviewStatus, 'awaiting review');
  assert.equal(end.delivery.evidenceId, 'N' + run.jobs.length);
  assert.equal(end.receipt.evidenceId, 'R' + run.jobs.length);
  assert.notEqual(end.delivery.source, end.receipt.source);
  assert.equal(inspect(run, run.jobs.at(-1).set - epsilon).result, null);
  const finalMeasurement = end.operations.find(item => item.jobIndex === run.jobs.length - 1);
  assert.ok(finalMeasurement);
  assert.equal(inspect(run, run.jobs.at(-1).set).result, null);
  assert.equal(inspect(run, finalMeasurement.end - epsilon).result, null);
  assert.ok(inspect(run, finalMeasurement.end).result);
  assert.equal(end.operations.length, end.events.filter(item => item.type === 'operation-start').length);
  assert.equal(end.operations.length, end.events.filter(item => item.type === 'measurement').length);
  for (const operation of end.operations) {
    const job = run.jobs[operation.jobIndex];
    const depart = run.jobs.slice(job.index + 1).find(next => next.plate === job.plate && next.from === job.to);
    assert.equal(operation.start, job.set);
    assert(operation.start < operation.end && operation.end < (depart?.pick ?? run.duration));
    assert(!inspect(run, operation.start - epsilon).operations.some(item => item.jobIndex === job.index));
    const during = exportTrace(run, operation.end - epsilon);
    const pending = during.operations.find(item => item.jobIndex === job.index);
    assert.equal(pending.status, 'running');
    assert(!Object.hasOwn(pending, 'detail'));
    assert(!Object.hasOwn(pending, 'raw'));
    assert(!during.events.some(item => item.type === 'measurement' && item.jobIndex === job.index));
    const finished = exportTrace(run, operation.end);
    const measurement = finished.events.find(item => item.type === 'measurement' && item.jobIndex === job.index);
    assert.equal(measurement.source, 'station-readout');
    assert.equal(measurement.detail, operation.detail);
    assert.equal(operation.status, 'complete');
    assert.deepEqual(measurement.raw, operation.raw);
    assert.deepEqual(operation.raw, run.profile.observe(job.plate, job.to, run.scenario).raw);
    assert.equal(finished.carriers.find(item => item.plate === job.plate).location.split('.')[0], job.to.split('.')[0]);
  }
  assert.equal(inspect(run, run.jobs.at(-1).end - epsilon).receipt, undefined);
  const points = new Set([0, run.duration]);
  for (const [i, job] of run.jobs.entries()) {
    const recorded = recording.jobs[i];
    assert.deepEqual([job.plate, job.from, job.to, job.by], [recorded.plate, recorded.from, recorded.to, recorded.by]);
    for (const key of ['start', 'pick', 'set', 'end']) {
      for (const offset of [-epsilon, 0, epsilon]) points.add(job[key] + offset);
    }
    assert.equal(inspect(run, job.pick - epsilon).occupancy[job.from], job.plate);
    assert.equal(inspect(run, job.pick).occupancy[job.by], job.plate);
    assert.equal(inspect(run, job.set - epsilon).occupancy[job.by], job.plate);
    assert.equal(inspect(run, job.set).occupancy[job.to], job.plate);
    assert.equal(inspect(run, job.pick).jobIndex, i);
  }
  for (const { plate } of run.carriers) {
    for (const [knot] of recording.plates[plate].where.slice(1)) {
      const t = knot + (knot >= run.pauseStart ? run.pause : 0);
      points.add(t - epsilon);
      points.add(t);
      points.add(t + epsilon);
    }
  }
  // Compare with every moved carrier's actual full-precision ownership track,
  // including VSpin's internal holder changes and simultaneous multi-plate bookings.
  for (const time of points) {
    const snapshot = inspect(run, time);
    assert.equal(new Set(snapshot.carriers.map(item => item.location)).size, snapshot.carriers.length);
    assert.equal(new Set(snapshot.reservations.map(item => item.station)).size, snapshot.reservations.length);
    for (const { plate, location } of snapshot.carriers) {
      const knot = recording.plates[plate].where.findLast(([t]) => t <= snapshot.sceneTime);
      assert.equal(location, knot[1], run.profile.id + '/' + run.scenario + ' carrier ' + plate + ' @' + time);
    }
    assert(snapshot.events.every(event => event.time <= snapshot.time));
  }
}

function checkReview(profile) {
  const standard = create(profile, 'standard');
  const busy = create(profile, 'busy');
  const conflict = create(profile, 'conflict');
  const last = standard.jobs.at(-1);
  assert.deepEqual(exportTrace(standard, last.end - epsilon), exportTrace(conflict, last.end - epsilon));
  assert.deepEqual(inspect(standard, standard.duration).result, inspect(conflict, conflict.duration).result);
  assert.deepEqual(exportTrace(standard, 0), exportTrace(busy, 0));
  assert.equal(busy.duration - standard.duration, 8);
  const replayWait = busy.pauseStart + busy.pause / 2;
  const waiting = inspect(busy, replayWait);
  assert.equal(waiting.sceneTime, busy.pauseStart);
  assert.equal(waiting.waiting, true);
  assert.equal(waiting.occupancy[busy.jobs[0].from], busy.jobs[0].plate);
  assert.equal(waiting.occupancy[busy.jobs[0].to], undefined);
  assert.equal(waiting.reservations[0].booking, 'prior booking');
  assert.equal(inspect(busy, busy.jobs[0].start).reservations[0].booking, 'transfer');
  assert.deepEqual(inspect(busy, busy.duration).result, inspect(standard, standard.duration).result);

  // A new receipt changes one reported identity, with identical physical evidence.
  const receipt = inspect(conflict, conflict.duration).receipt;
  const accurate = inspect(standard, standard.duration).receipt;
  assert.notEqual(receipt.reportedPlate, accurate.reportedPlate);
  assert.deepEqual(inspect(conflict, conflict.duration).delivery, inspect(standard, standard.duration).delivery);
  const before = exportTrace(conflict, last.end - epsilon);
  assert.equal(act(conflict, 0, 'release').ok, false);
  assert.equal(conflict.decisions.length, 0);
  assert.equal(act(conflict, conflict.duration, 'release').ok, false);
  let state = inspect(conflict, conflict.duration);
  assert.deepEqual(state.events.slice(-3).map(item => item.type), ['proposal', 'guard', 'outcome']);
  assert.equal(state.events.at(-1).actor, 'safeguard');
  assert.equal(state.reviewStatus, 'held');
  assert.equal(act(conflict, conflict.duration, 'reconcile').ok, true);
  assert.equal(act(conflict, conflict.duration, 'reconcile').ok, false);
  state = inspect(conflict, conflict.duration);
  assert.equal(state.receiptStatus, 'reconciled');
  assert.deepEqual(state.receipt, receipt);
  assert.deepEqual(state.events.at(-1).references, [receipt.evidenceId, state.delivery.evidenceId]);
  assert.equal(act(conflict, conflict.duration, 'release').ok, true);
  assert.equal(act(conflict, conflict.duration, 'release').ok, false);
  assert.deepEqual(exportTrace(conflict, last.end - epsilon), before);
  assert.equal(inspect(conflict, conflict.duration).handoffsDone, conflict.jobs.length);
  assert.equal(inspect(conflict, conflict.duration).events.at(-1).outcome, 'released');

  const fresh = create(profile, 'conflict');
  assert.equal(act(fresh, fresh.duration, 'hold').ok, true);
  assert.equal(inspect(fresh, fresh.duration).events.at(-1).actor, 'reviewer');
  assert.equal(inspect(fresh, fresh.duration).reviewStatus, 'held');
  assert.equal(inspect(fresh, fresh.duration).events.at(-2).verdict, 'allowed');
  assert.equal(act(standard, standard.duration, 'release').ok, true);
  assert.equal(inspect(standard, standard.duration).reviewStatus, 'released');
}

// Each applicable observation changes exactly one measured value. Tokenize
// the optical method calls because a capture serializes eight calls as a string.
function scalars(value) {
  if (Array.isArray(value)) return value.flatMap(scalars);
  if (value && typeof value === 'object') return Object.values(value).flatMap(scalars);
  return typeof value === 'string' ? value.split(' ') : [value];
}

const changedInputs = {
  small: [42, 52], paint: [0, 8], seq: [30, 31], flow: ['S+', 'S−'],
  cell: [38, 48], screen: ['A', 'B']
};

function checkReadingContrast(profile) {
  const reference = create(profile);
  const variant = create(profile, 'readout');
  assert.deepEqual(variant.jobs, reference.jobs);
  assert.deepEqual(variant.operations, reference.operations);
  const expected = inspect(reference, reference.duration);
  const observed = inspect(variant, variant.duration);
  const changes = observed.events.map((event, index) => ({ event, previous: expected.events[index] }))
    .filter(({ event, previous }) => JSON.stringify(event) !== JSON.stringify(previous));
  assert.equal(changes.length, 1, profile.id + ' should change exactly one acquisition');
  const { event, previous } = changes[0];
  assert.equal(event.type, 'measurement');
  assert.notEqual(event.detail, previous.detail);
  const original = scalars(previous.raw), revised = scalars(event.raw);
  assert.equal(revised.length, original.length);
  const changedValues = original.map((value, index) => [value, revised[index]])
    .filter(([oldValue, newValue]) => oldValue !== newValue);
  assert.deepEqual(changedValues, [changedInputs[profile.id]]);
  assert.deepEqual({ ...event, raw: previous.raw, detail: previous.detail }, previous);
  assert.deepEqual(exportTrace(reference, event.time - epsilon), exportTrace(variant, event.time - epsilon));
  assert.deepEqual(expected.carriers, observed.carriers);
  assert.deepEqual(expected.receipt, observed.receipt);
  assert.deepEqual(expected.delivery, observed.delivery);
  assert.equal(expected.handoffsDone, observed.handoffsDone);
  assert.notDeepEqual(observed.result.rows, expected.result.rows);
  assert.equal(observed.receiptStatus, 'matched');
  assert.equal(act(variant, variant.duration, 'release').ok, true);
  assert.equal(inspect(variant, variant.duration).reviewStatus, 'released');
  // Recreating the reference after building the variant uses the original fixture.
  assert.deepEqual(exportTrace(create(profile), reference.duration), exportTrace(reference, reference.duration));
}

for (const workflow of WorkcellProfiles) {
  for (const scenario of scenarios) checkRecording(create(workflow, scenario), shows[workflow.unit]);
  checkReview(workflow);
  checkReadingContrast(workflow);
}
// The table is calculated from completed acquisition payloads. A different
// captured intensity must change the corresponding reported raw value.
const smallProfile = WorkcellProfiles.find(profile => profile.id === 'small');
const optical = create(smallProfile);
const captures = structuredClone(inspect(optical, optical.duration).events.filter(event => event.type === 'measurement'));
const native = smallProfile.read(captures);
const scan = captures.find(event => event.to === 'cytation10.plate');
scan.raw.wells.A01 += 10;
const revised = smallProfile.read(captures);
assert.equal(revised.rows[0][1], native.rows[0][1] + 10);
assert.deepEqual(inspect(optical, optical.duration).result, native);
assert.equal(new Set(WorkcellProfiles.map(profile => profile.unit)).size, Object.keys(shows).length);
console.log(WorkcellProfiles.length + ' workflows passed recorded custody, bookings, timed station operations, readouts, time visibility and review checks under all four scenarios.');
