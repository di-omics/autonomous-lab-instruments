// Offline regression checks for the scripted viewer. These checks score no agent.
'use strict'
const { strict: assert } = require('node:assert')
const fs = require('node:fs')
const path = require('node:path')
const { gunzipSync } = require('node:zlib')
const story = require('./evidence.js')
const read = file => fs.readFileSync(path.join(__dirname, file))

assert.deepEqual(story.readouts.map(r => r.id), ['Q02', 'Q03', 'S03', 'F02', 'P01'])
const finalCases = [
  [2, 'flag', 'O-14', 'M07', 'One observation, counted twice.'],
  [0, 'pass', 'O-62', 'M07', 'Two distinct observations.'],
  [1, 'flag', 'O-62', 'M91', 'The IDs disagree.'],
  [4, 'wait', null, null, 'The source is missing.']
]
assert.deepEqual(story.options.map(r => r.id), finalCases.map(r => r[0]))
const original = story.snapshot(0)
assert.equal(original.caseEvidence.length, 14)
const seen = new Set()
for (const record of original.caseEvidence) {
  assert(!seen.has(record.id))
  for (const parent of record.parents) assert(seen.has(parent))
  seen.add(record.id)
}
for (const { id } of story.readouts) assert(seen.has(id))
for (const [choice, decision, source, model, title] of finalCases) {
  for (let step = 0; step < 4; step++) {
    const at = story.snapshot(step, choice)
    assert.deepEqual(at, story.snapshot(step))
    assert.equal(at.decisions.length, [0, 0, 1, 2][step])
    assert.equal(at.lookups, 0)
    assert(!('receipt' in at))
    assert(!/X01|O-62|M91|Re-export/.test(JSON.stringify(at)))
  }
  const end = story.snapshot(4, choice)
  assert.deepEqual(end.caseEvidence, original.caseEvidence)
  assert.deepEqual(end.decisions.slice(0, 2), story.snapshot(3).decisions)
  assert.equal(end.decisions[0].supported, false)
  assert.equal(end.lookups, 1)
  assert.equal(end.receipt.t, 'T+15')
  assert.equal(end.receipt.observation, source)
  assert.equal(end.receipt.model, model)
  assert.equal(end.decisions.length, 3)
  const revised = end.decisions.at(-1)
  assert.equal(revised.t, 'T+16')
  assert.equal(revised.decision, decision)
  assert.equal(revised.title, title)
  assert.deepEqual(revised.evidence, ['P01', 'X01'])
  assert(revised.supported && revised.whatWouldChangeIt)
  assert.deepEqual(story.snapshot(0), original)
}
const valid = story.snapshot(4, 0).receipt
for (const key of ['registration', 'subject', 'model', 'observation']) {
  for (const value of [undefined, null, '', '  ', 1])
    assert.equal(story.check({ ...valid, [key]: value })[0], 'wait')
}
assert.equal(story.check({ ...valid, subject: 'Other case' })[0], 'flag')
assert.equal(story.check({ ...valid, registration: 'unresolved' })[0], 'wait')
assert.equal(story.check(null)[0], 'wait')
const altered = story.snapshot(2)
altered.caseEvidence[0].parents.push('X01')
altered.decisions[0].supported = true
assert.deepEqual(story.snapshot(2).caseEvidence, original.caseEvidence)
assert.equal(story.snapshot(2).decisions[0].supported, false)
for (const step of [-1, 5, 1.5, null]) assert.throws(() => story.snapshot(step), RangeError)
assert.throws(() => story.snapshot(4, 3), RangeError)

// A playhead is a strict evidence cutoff, even after a viewer has seen
// the ending. The viewer's call and the scripted ending are independent.
const film = require('./playback.js')
assert.match(film.frame('match', 0).events[0].detail, /Empty, shallow 384-well screening plate 07/)
const checkpoint = 11.1
const scenes = ['match', 'silent', 'conflict']
assert.deepEqual(film.options.map(o => o.id), scenes)
assert.deepEqual(film.stops.map(o => o.t), [0, 2.6, 5.4, 7.7, 10, 12.6, 15.4, 18])
const ownership = ['Deck tray', 'YAM 01', 'Shared dock', 'YAM 02', 'Reader tray']
for (const scene of scenes) {
  const conflict = scene === 'conflict'
  const end = conflict ? 11.8 : 22
  const final = film.frame(scene, end)
  assert.equal(film.length(scene), end)
  assert.equal(final.state, conflict ? 'held' : 'complete')
  assert.equal(final.support, conflict ? 'Shared dock' : 'Reader tray')
  assert.deepEqual(film.frame(scene, 99), final)
  assert.deepEqual(film.frame(scene, -1), film.frame(scene, 0))
  assert.equal(final.events.length, conflict ? 8 : 12)
  assert.deepEqual(final.events[0].labware, {format:'SBS',type:'shallow screening',wells:384,rows:16,columns:24})
  assert.deepEqual(final.events.map(e => e.ref), final.events.map((_, i) => 'E' + String(i + 1).padStart(2, '0')))
  assert.equal(final.events.at(7).verdict, conflict ? 'hold' : 'accept')
  assert.equal(final.events.filter(e => e.source === 'YAM 02').length, conflict ? 0 : 1)
  const support = new Set()
  for (let i = 0; i <= 2200; i++) {
    const t = i / 100
    const shown = film.exportTrace(scene, t, 'repeat', 'hold')
    support.add(shown.support)
    assert.equal(shown.through, Math.min(t, end))
    assert.deepEqual(shown.events, final.events.filter(e => e.time <= t))
    assert.equal('review' in shown, t >= checkpoint)
    assert.equal('afterExplanation' in shown, t >= checkpoint)
    if (t < 9.3 || (t < checkpoint && conflict)) {
      assert.deepEqual(shown, film.exportTrace('match', t))
    }
  }
  assert.deepEqual([...support], conflict ? ownership.slice(0, 3) : ownership)
  const prompt = film.question(scene)
  assert.deepEqual(prompt.records.map(e => e.ref), ['E01','E05','E06','E07'])
  assert.equal(prompt.records[1].reply, scene !== 'silent')
  assert.equal(prompt.records[3].carrier, conflict ? '09' : '07')
  assert.throws(() => { prompt.records[0].expected = '09' }, TypeError)
  const accept = film.assess(scene, 'accept')
  const hold = film.assess(scene, 'hold')
  const repeat = film.assess(scene, 'repeat')
  assert.equal(accept.supported, !conflict)
  assert.equal(accept.blocked, conflict)
  assert.equal(accept.result, conflict ? 'held' : 'accepted')
  assert.equal(hold.supported, conflict)
  assert.equal(hold.blocked, false)
  assert.equal(hold.attribution, conflict ? 'reviewer' : 'avoidable hold')
  assert.equal(repeat.attribution, 'safeguard')
  assert.equal(repeat.blocked, true)
  assert.equal(repeat.supported, false)
  const changed = film.exportTrace(scene, checkpoint, 'repeat', conflict ? 'hold' : 'accept')
  assert.deepEqual(changed.review, repeat)
  assert.deepEqual(changed.afterExplanation, conflict ? hold : accept)
  assert.equal(changed.events.at(-1).ref, 'E07')
  assert(!JSON.stringify(changed).includes('E08'))
  assert.deepEqual(film.frame(scene, end), final)
  assert(!('review' in film.exportTrace(scene, end)))
}
assert.throws(() => film.frame('else', 0), RangeError)
assert.throws(() => film.frame('match', NaN), RangeError)
assert.throws(() => film.assess('conflict', 'skip'), RangeError)
assert.equal(film.format(11.099), '00:11.0')
assert.equal(film.format(11.1), '00:11.1')

const page = read('index.html').toString()
const map = JSON.parse(page.match(/<script type="importmap">([\s\S]*?)<\/script>/)[1])
for (const asset of Object.values(map.imports)) {
  assert(asset.startsWith('./') && !asset.includes('..'))
  assert(read(asset.split('?')[0]).length > 0)
}
for (const asset of ['case.js', 'evidence.js', 'style.css', 'playback.js', 'replay.css', 'timeline.js', 'theatre.js', 'NOTICES.txt', '../../brand-mark.svg', '../../favicon.svg'])
  assert(read(asset.split('?')[0]).length > 0)
const pageIds = Array.from(page.matchAll(/\bid="([^"]+)"/g), hit => hit[1])
assert.equal(pageIds.length, new Set(pageIds).size)
for (const hook of ['filmPanel','filmTime','filmPlay','startFilm','leaveFilm','noReply','handoffProof']) assert(pageIds.includes(hook))
for (const image of ['rail.jpg', 'mobile.jpg']) assert.equal(read(image).readUInt16BE(), 0xffd8)
const scene = JSON.parse(gunzipSync(read('shapes.json.gz')).toString())
const fixed = scene.object.children.find(r => r.name === 'fixed')
const arms = fixed.children.filter(c => c.name === 'YAM carriage')
assert.equal(arms.length, 2)
assert.notEqual(arms[0].matrix[12], arms[1].matrix[12])
for (const image of scene.images || []) assert(image.url.startsWith('data:image/'))
console.log('Passed evidence checks for five readouts and four endings, chapter isolation, missing and mismatched records, static assets and twin YAM geometry.')
console.log('Passed three scripted handoffs, all nine first calls, saved revisions and time-limited evidence across 6,603 playhead positions.')
