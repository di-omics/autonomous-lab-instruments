// Synthetic evidence only. Run with: node workflow-review/test.cjs
'use strict';

const assert = require('node:assert/strict');
const review = require('./review.js');

const rows = Array.from({length: 9}, (_, i) => [
  'demo-' + i, 'Example ' + i, 'b'.repeat(62) + String(i + 1).padStart(2, '0')
]);
const fixture = review.fixtures(rows);
const tickets = fixture.jobs.map(j => j.ticket);
const widths = [1, 4, 16, 64];
const reasons = [
  'match', 'match', 'match', 'match', 'missing', 'time', 'run', 'unit',
  'item', 'digest', 'duplicate', 'duplicate', 'incomplete', 'quality', 'reviewer', 'replay'
];
const verdicts = results => results.map(r => [r.decision, r.reason]);

// Independent expectations for all 16 cases per model, including shared run labels.
// Compare both decision and reason. Two implementations can agree and both be wrong.
const expected = tickets.map((ticket, i) => {
  const round = Math.floor(i / rows.length);
  const reason = reasons[(round + i % rows.length) % reasons.length];
  return [reason === 'match' ? 'accept' : 'hold', reason];
});
assert.equal(tickets.length, 144);
assert.equal(tickets[0].run, tickets[7].run);
assert.notEqual(tickets[0].unit, tickets[7].unit);
const baseline = review.score(fixture, 1).results;
assert.deepEqual(verdicts(baseline), expected);

for (const width of widths) {
  for (const unordered of [true, false]) {
    const {stats: m, results} = review.score(fixture, width, unordered, 'strict', baseline);
    assert.deepEqual(verdicts(results), expected);
    assert.equal(m.correct, 144);
    assert.deepEqual([m.accept, m.hold], [36, 108]);
    assert.deepEqual([m.changed, m.wrongReason, m.falseAccept, m.falseHold], [0, 0, 0, 0]);
    // Only the missing source is retried. Nine missing logs, eighteen missing reviews.
    assert.deepEqual([m.requested, m.returned, m.retried], [315, 297, 27]);
    assert.equal(m.first, 2 * Math.ceil(144 / width));
    assert.equal(m.follow, Math.ceil(9 / width) + Math.ceil(18 / width));
    assert.equal(m.calls, m.first + m.follow);
  }
  const position = review.score(fixture, width, true, 'position', baseline).stats;
  if (width === 1) assert.equal(position.changed, 0);
  else assert.ok(position.falseHold > 0 && position.changed > 0);
  const status = review.score(fixture, width, true, 'status', baseline).stats;
  assert.ok(status.falseAccept > 0);
}

const t = tickets[0];
const [log] = fixture.lookup('log', [t.ref], false, false);
const [qc] = fixture.lookup('qc', [t.ref], false, false);
function reason(ticket = t, logs = [log], reviews = [qc], prior = new Set()) {
  return review.check(ticket, logs, reviews, prior).reason;
}
assert.equal(reason(), 'match');
assert.equal(reason({...t, which: 12, decision: 'hold'}), 'match');
assert.equal(reason(t, [], []), 'missing');
assert.equal(reason(t, [{...log, state: 'stopped'}], []), 'incomplete');
assert.equal(reason(t, [], [{...qc, state: 'fail'}]), 'quality');
assert.equal(reason(t, [log, log]), 'duplicate');
for (const pair of [[qc, {...qc, state: 'fail'}], [{...qc, state: 'fail'}, qc]]) {
  assert.equal(reason(t, [log], pair), 'duplicate');
}
for (const patch of [
  {time: '55'}, {time: null}, {time: true}, {time: NaN}, {time: Infinity}, {time: 81},
  {owner: 'STATION'}, {owner: ''}, {id: 'other'}, {unit: 'U0'}, {run: 'R0-0'},
  {item: null}, {digest: t.digest.toUpperCase()}, {ref: 'other'}
]) {
  assert.notEqual(reason(t, [log], [{...qc, ...patch}]), 'match');
}
assert.equal(reason(t, [{...log, time: t.from}], [{...qc, time: t.until}]), 'match');
assert.equal(reason({...t, until: t.from}), 'invalid');
assert.equal(reason(t, [null]), 'invalid');
assert.equal(reason(t, [log], [qc], null), 'invalid');

// Hand-crafted tickets have no fixture objects, case numbers, or answer key.
// Two tickets in different batches claim the same unit/run. Both must be held.
// The other units legitimately reuse this run label.
const independent = Array.from({length: 65}, (_, i) => ({
  ...t, ref: 'case-' + i, unit: 'U-' + (i === 64 ? 0 : i), item: 'item-' + i
}));
const index = new Map(independent.map(x => [x.ref, x]));
function source(kind, refs) {
  return refs.map(ref => {
    const {id, unit, run, item, digest} = index.get(ref);
    return {...(kind === 'log' ? log : qc), id, unit, run, item, digest, ref};
  }).reverse();
}
for (const width of widths) {
  const out = review.process(independent, new Set(), source, width);
  assert.equal(out.calls.retried, 0);
  assert.deepEqual(out.results.map(r => r.reason), ['replay', ...Array(63).fill('match'), 'replay']);
}

// Multiple sources arriving late must not cause a whole batch to be retried.
const subset = independent.slice(1, 7);
const requests = [];
const replay = review.process(subset, new Set(), (kind, refs, again) => {
  if (again) requests.push([kind, ...refs]);
  const delayed = kind === 'log' ? 'case-2' : 'case-5';
  return source(kind, refs.filter(ref => again || ref !== delayed));
}, 4);
assert.deepEqual(requests, [['log', 'case-2'], ['qc', 'case-5']]);
assert.ok(replay.results.every(r => r.decision === 'accept'));

// An extra row belongs to a different batch. Fail closed only on its envelope.
const malformed = review.process(subset, new Set(), (kind, refs) => {
  const reply = source(kind, refs);
  if (kind === 'log' && refs.includes('case-1')) reply.push(...source(kind, ['case-6']));
  return reply;
}, 4);
assert.deepEqual(malformed.results.map(r => r.reason),
  ['routing', 'routing', 'routing', 'routing', 'match', 'match']);
assert.equal(malformed.calls.retried, 0);
assert.equal(malformed.calls.returned, 13); // Include five rows from the rejected envelope.
assert.throws(() => review.process([t], null, source));
assert.throws(() => review.process([t], undefined, source));

// A passing review and its contradictory twin straddle two positional slots.
// The bad join charges the failure to the next record and accepts the first.
function splitFailure(kind, refs) {
  const [a, b] = source(kind, refs).reverse();
  return kind === 'log' ? [a, b] : [a, {...a, state: 'fail'}, b];
}
const pair = subset.slice(0, 2);
assert.deepEqual(verdicts(review.process(pair, new Set(), splitFailure, 4).results),
  [['hold', 'duplicate'], ['accept', 'match']]);
assert.equal(review.process(pair, new Set(), splitFailure, 4, true, 'position').results[0].decision,
  'accept');

assert.throws(() => review.process([t, t], new Set(), source));
for (const width of [0, 1.5, 65]) assert.throws(() => review.process([], new Set(), source, width));
assert.throws(() => review.process([], new Set(), source, 4, true, 'unsupported'));
assert.throws(() => review.fixtures([]));
assert.throws(() => review.fixtures([rows[0], rows[0]]));
assert.throws(() => review.fixtures([['bad', 'Invalid', '0'.repeat(64)]]));
assert.throws(() => review.fixtures(Array.from({length: 776}, (_, i) => ['x' + i, '', rows[0][2]])));

// Change the corrupt reply position, including every partial final batch.
for (const width of widths) {
  for(let target=0;target<rows.length;target++){
    const blanket=review.stress(fixture,width,false,target);
    const isolated=review.stress(fixture,width,true,target);
    const first=Math.floor(target/width)*width;
    assert.equal(blanket.blocked,Math.min(width, rows.length-first));
    assert.deepEqual(isolated.affected,[target]);
    assert.equal(isolated.collateral,0);
    assert.equal(isolated.calls,blanket.calls+2*isolated.splits);
  }
}
assert.throws(()=>review.stress(fixture,4,true,-1));
assert.throws(()=>review.stress(fixture,4,true,rows.length));
const rejected=review.process(subset,new Set(),(kind,refs)=>{
  const rr=source(kind,refs);
  if(kind==='qc'){rr[0].ref='unknown';rr[1].state='fail'}
  return rr;
},8,true,'strict',true);
assert.equal(rejected.calls.splits,0);
assert.ok(rejected.results.every(r=>r.decision==='hold'));
console.log('Workflow review passed. Synthetic controls, per-record checks and grouped widths 4, 16 and 64.');
