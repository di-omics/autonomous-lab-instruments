// Test the static browser model with the same motion and metadata as production.
import assert from 'node:assert/strict'
import {H} from './recorded.mjs'
import {schedule,state,names,modes,ledger} from '../../functional-units/workflow/model.js'
import {decisions,mapping,fit,curves} from '../../functional-units/workflow/curves.js'

const jobs=H.shows.cell.jobs.slice(0,6)
const make=settings=>schedule(settings,jobs)
const formats=['96','384','quad']
let checks=0
for (const format of formats) for (const scenario of Object.keys(modes)) for (const count of [1,2,3,4]) {
  const run=make({format,count,scenario})
  assert.equal(run.plates.length,count+1)
  assert.equal(run.plates.at(-1).start,run.ready)
  for (const [key,list] of run.bookings) {
    const busy=list.slice().sort((a,b)=>a.start-b.start)
    for (let i=1;i<busy.length;i++)
      assert(busy[i].start>=busy[i-1].end,'Double booking on '+key)
  }
  for (const plate of run.plates) {
    const by=key=>plate.events.find(e=>e.key===key)
    assert.equal(by('overnight').end-by('overnight').start,86400)
    assert.equal(by('series').end,by('overnight').end)
    for(const k of ['stim','dark']) assert.equal(by(k).end-by(k).start,3600)
    assert.equal(state(plate,plate.start-1).location,'Queued')
    assert.equal(state(plate,plate.end).location,'Complete')
    let location='el406'
    for (const [i,e] of plate.events.entries()) {
      if (i && e.key!=='series') assert.equal(e.start,plate.events[i-1].end)
      assert.equal(state(plate,e.start).event,e)
      assert(e.clip[0]>=0 && e.clip[1]<=H.shows.cell.len && e.clip[1]>=e.clip[0])
      if (e.from) {
        assert.equal(e.from,location)
        const s=state(plate,e.start+(e.end-e.start)*(e.pick+e.set)/2)
        assert.equal(s.location,names.arm)
        assert(s.frame>jobs[e.job].pick && s.frame<jobs[e.job].set)
        assert.equal(state(plate,e.end-.01).location,names[e.to])
        location=e.to
      } else if (!['series','qc'].includes(e.key)) assert.equal(e.station,location)
    }
    assert.equal(location,'pherastar')
    const wells=new Set()
    const capacity=format==='96'?96:384
    for (const c of plate.data) {
      for (let x=0;x<12;x++) for(let r=0;r<(format==='quad'?4:1);r++){
        const {index,source,well}=mapping(format,c.lane,x,r)
        assert(index>=0 && index<capacity)
        assert.equal(source===null,x===11)
        assert(!wells.has(well))
        wells.add(well)
      }
      assert.equal(c.qc,fit(c.values).qc)
    }
    if (!plate.repeat) assert.equal(wells.size,capacity)
  }
  const log=ledger(run,jobs)
  assert(log.every((r,i)=>names[r.device] && r.time<=run.end && (!i || log[i-1].time<=r.time)))
  for(const p of run.plates){
    assert.equal(log.filter(r=>r.plate===p.id && r.step.startsWith('move')).length,54)
  }
  const first=run.plates[0]
  const bad=first.events.filter(e=>e.fault)
  assert.equal(bad.length,scenario==='normal'?0:1)
  if (bad.length) {
    const delay=scenario==='retry'?120:720
    assert.equal(first.end,make({format}).plates[0].end+delay)
    assert.equal(state(first,bad[0].start+1).location,scenario==='retry'?names.stx220:names.hotel)
  }
  assert.equal(decisions(run,first.end-1).results.length,0)
  assert.equal(decisions(run,run.ready-1).stability.length,0)
  const initial=decisions(run,run.ready), final=decisions(run,run.end)
  assert.equal(initial.stability.length,3)
  assert.equal(initial.repeat.length,count*(format==='384'?4:1))
  assert.deepEqual(initial.repeat,run.plates.at(-1).data.map(c=>c.code))
  assert.deepEqual(final.stability,initial.stability)
  assert.equal(final.repeat.length,0)
  assert.deepEqual(final.review,initial.review)
  assert(initial.stability.every(id=>initial.results.find(c=>c.code===id).qc==='Pass'))
  checks++
}
assert.throws(()=>make({format:'unknown'}),RangeError)
assert.throws(()=>make({count:5}),RangeError)
assert.equal(fit(Array(11).fill(NaN)).qc,'Review')
assert.equal(fit([1,.3,1,0,1,0,1,0,1,.5,0]).qc,'Review')
console.log(checks+' schedules passed with exclusive resources, occupied nests, delays, plate identity, well maps and repeat QC.')
if (process.argv.includes('--benchmark')) {
  const start=performance.now()
  const totals={Pass:0,Repeat:0,Review:0}
  for(let i=1;i<=3125;i++) for(const c of curves('P'+i,'384')) totals[c.qc]++
  assert.deepEqual(totals,{Pass:75000,Repeat:12500,Review:12500})
  console.log('100,000 synthetic traces generated and classified in '+((performance.now()-start)/1000).toFixed(2)+' seconds.',totals)
}
