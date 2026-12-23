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

const page = read('index.html').toString()
const map = JSON.parse(page.match(/<script type="importmap">([\s\S]*?)<\/script>/)[1])
assert(map.imports.handoff.startsWith('./handoff.js'))
for (const id of ['watch','motion','runMotion','seekMotion','exitMotion']) assert(page.includes('id="'+id+'"'))
for (const entry of Object.values(map.imports)) {
  const asset = entry.split('?')[0]
  assert(asset.startsWith('./') && !asset.includes('..'))
  assert(read(asset).length > 0)
}
for (const asset of ['case.js', 'evidence.js', 'style.css', 'NOTICES.txt', '../../brand-mark.svg', '../../favicon.svg'])
  assert(read(asset).length > 0)
for (const image of ['rail.jpg', 'mobile.jpg']) assert.equal(read(image).readUInt16BE(), 0xffd8)
const scene = JSON.parse(gunzipSync(read('shapes.json.gz')).toString())
const fixed = scene.object.children.find(r => r.name === 'fixed')
const arms = fixed.children.filter(c => c.name === 'YAM carriage')
assert.equal(arms.length, 2)
assert.notEqual(arms[0].matrix[12], arms[1].matrix[12])
for (const image of scene.images || []) assert(image.url.startsWith('data:image/'))
console.log('Passed evidence checks for five readouts and four endings, chapter isolation, missing and mismatched records, static assets and twin YAM geometry.')
