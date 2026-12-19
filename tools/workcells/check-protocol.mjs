// uv run --python 3.12 --with pylabrobot==0.2.2 node tools/workcells/check-protocol.mjs
import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
import {mkdtempSync,readFileSync,rmdirSync,unlinkSync,writeFileSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {H} from './recorded.mjs'
import {schedule,ledger,modes,state,names} from '../../functional-units/workflow/model.js'
import {decisions} from '../../functional-units/workflow/curves.js'
import {protocol,calls,bundle} from '../../functional-units/workflow/protocol.js'

const cwd=new URL('../../functional-units/workflow/',import.meta.url)
const source=readFileSync(new URL('protocol.py',cwd),'utf8')
const jobs=H.shows.cell.jobs.slice(0,6)
const python=(args,input)=>JSON.parse(execFileSync('python3',['-B',...args],
  {cwd,input,encoding:'utf8',maxBuffer:16*1024*1024}))

// Derive the expected outputs from the browser's original synthetic readings,
// independently of the compact samples exported to Python.
function outputs(plate,plan) {
  const {id,events}=plate
  const end=key=>events.find(e=>e.key===key)?.end
  const read={donor:0,acceptor:0},qc={Pass:0,Repeat:0,Review:0}
  const samples=plate.data.map(c=>{
    const sample={code:c.code,donor:0,acceptor:0,qc:c.qc}
    for(const group of c.readings) for(const pair of group) {
      sample.donor+=pair.donor
      sample.acceptor+=pair.acceptor
    }
    read.donor+=sample.donor
    read.acceptor+=sample.acceptor
    qc[c.qc]++
    return sample
  })
  assert.deepEqual(plan.samples[id],samples)
  const labels=samples.map(s=>s.code), channels=['donor','acceptor']
  return {
    seed:{id}, overnight:{slot:'stx220.plate/'+id,until:end('overnight')},
    series:{labels}, blocked:{retry_at:end('blocked')},
    wash:{id,layer:'exchange'}, buffer:{id,layer:'buffer'}, dose:{id,labels},
    stim:{labels,until:end('stim')}, detect:{labels,channels},
    dark:{labels,channels,available_at:end('dark')}, busy:{retry_at:end('busy')},
    read,qc
  }
}

// The two parallel jobs join before the next step, including a rejection.
function dependencies(run,plate,index) {
  const e=plate.events[index]
  if(!index) return plate.repeat?run.plates.filter(p=>!p.repeat).map(p=>p.id+'.qc'):[]
  const previous=plate.events[index-1].key
  const keys=e.key==='series'?['move0']:previous==='series'?['overnight','series']:[previous]
  return keys.map(key=>plate.id+'.'+key)
}

// Compare every dispatch, motion and completion with the original schedule.
const actions=new Map()
function expected(run,plan) {
  const log=ledger(run,jobs)
  const history=[]
  let i=0
  for(const plate of run.plates) {
    const {id,events}=plate
    const results=outputs(plate,plan)
    const slot=name=>['stx220.plate','hotel.slot5'].includes(name)?name+'/'+id:name
    let holder=jobs[0].from
    for(const [index,e] of events.entries()) {
      const step=plan.steps[i++]
      assert.deepEqual([step.plate,step.key,step.start,step.end,step.source],[id,e.key,e.start,e.end,holder])
      const device=e.key==='blocked'?'star':e.key==='busy'?'pherastar':e.station
      assert.equal(step.device,device)
      assert.equal(step.reply,e.reply)
      assert.deepEqual(step.locks,e.locks)
      assert.deepEqual(step.after,dependencies(run,plate,index))
      const entries=[]
      function record(method,at,owner,phase) {
        if(phase!=='finish') entries.push({method,at})
        const reply=phase===(e.fault?'start':'finish')?e.reply:null
        const row={at,plate:id,step:e.key,action:method,holder:owner,device,phase,reply}
        if(phase==='finish') row.output=e.from?{to:owner}:results[e.key]
        history.push(row)
      }
      if(e.from) {
        const job=jobs[e.job]
        const at=t=>e.start+(e.end-e.start)*((t-e.clip[0])/(e.clip[1]-e.clip[0]))
        const clear=log.find(r=>r.plate===id && r.step===e.key && r.action==='Place')
        assert.equal(holder,job.from)
        assert.equal(step.target,job.to)
        record('dispatch',e.start,slot(holder),'start')
        record('take',at(job.pick),'PF400','motion')
        assert.equal(state(plate,step.take).location,names.arm)
        assert.equal(state(plate,step.place).location,names[e.to])
        holder=job.to
        record('place',at(job.set),slot(holder),'motion')
        record('verify',clear.time,slot(holder),'motion')
      } else {
        if(actions.has(e.key)) assert.equal(step.action,actions.get(e.key))
        actions.set(e.key,step.action)
        const reply=log.filter(r=>r.plate===id && r.step===e.key)
        assert.deepEqual(reply.map(r=>[r.device,r.reply,r.time]),[[device,e.reply,e.fault?e.start:e.end]])
        if(e.key==='qc') holder='complete/'+id
        record(step.action,e.start,slot(holder),'start')
      }
      record(step.action,e.end,slot(holder),'finish')
      assert.deepEqual(calls(step),entries)
    }
  }
  assert.equal(i,plan.steps.length)
  // On ties finish old jobs, free the reader for review, then admit new work.
  const priority=row=>row.phase==='finish'?0:row.step==='qc'?1:2
  return history.sort((a,b)=>a.at-b.at || priority(a)-priority(b))
}

// The initial decision precedes the replay. No alternate-scale fit belongs in the ranking.
function review(run,plan) {
  const {results,stability,repeat,review:hold}=decisions(run,run.ready)
  assert(results.every(r=>r.window==='Initial'))
  const summary=results.map(r=>({code:r.code,qc:r.qc,
    midpoint:r.qc==='Pass'?r.mid+1:null,reason:r.reason??null}))
  assert.deepEqual(plan.summary,summary)
  const shortlist=stability.map(code=>({code,midpoint:results.find(r=>r.code===code).mid+1}))
  assert.deepEqual(plan.proposal.shortlist,shortlist)
  assert(!hold.some(code=>repeat.includes(code)))
  assert(shortlist.every(r=>!hold.includes(r.code)&&!repeat.includes(r.code)))
  const changes=repeat.map(code=>({code,change:'alternate-window'}))
  return {shortlist,replay:repeat,hold,changes,status:run.revision}
}

const plans=[], histories=[], reviews=[]
for(const format of ['96','384','quad']) for(const scenario of Object.keys(modes)) for(const count of [1,2,3,4]) {
  const run=schedule({format,count,scenario},jobs)
  const plan=protocol(run,jobs)
  assert.deepEqual([plan.format,plan.count,plan.scenario],[format,count,scenario])
  assert.equal(run.plates.length,count+1)
  plans.push(plan)
  histories.push(expected(run,plan))
  reviews.push(review(run,plan))
}
assert.equal(plans.length,36)
assert.equal(actions.size,13)
assert.equal(new Set(actions.values()).size,actions.size,'Every instrument step has its own handler')

const invalid=[]
function reject(reason,change,base=plans[0]) {
  const plan=structuredClone(base)
  change(plan)
  invalid.push({plan,reason})
}
reject('Missing point',p=>delete p.teach_points['star.E4'])
reject('Non-null point',p=>p.teach_points['star.E4']='unknown')
reject('Wrong mode',p=>p.simulation=false)
reject('Unsupported format',p=>p.format='unknown')
reject('Boolean count',p=>p.count=true)
reject('Boolean clock',p=>p.steps[0].start=false)
reject('Wrong owner',p=>p.steps[1].source='star.E4')
reject('Wrong target',p=>p.steps[1].target='star.E4')
reject('Unknown callback',p=>p.steps[0].action='unknown')
reject('Broken transfer clock',p=>p.steps[1].take=p.steps[1].place)
reject('Wrong device',p=>p.steps[0].device='star')
reject('Missing lock',p=>p.steps[1].locks=p.steps[1].locks.slice(1))
reject('Premature join',p=>p.steps.find(s=>s.key==='move1').after=['P01.series'])
reject('Missing primary review',p=>p.steps.find(s=>s.plate==='R01').after=['P01.qc'],plans[1])
reject('Wrong reply',p=>p.steps[0].reply='Unexpected reply')
reject('Repeat label mismatch',p=>p.samples.R01[0].code=p.samples.P01[0].code)
reject('Missing primary summary',p=>delete p.summary)
reject('Lost initial record',p=>p.summary.pop())
reject('Added alternate-scale record',p=>p.summary.push({code:p.samples.R01[0].code,
  qc:'Pass',midpoint:p.proposal.shortlist[0].midpoint,reason:null}))
reject('Reordered records',p=>p.summary.reverse())
reject('Repeat marked held',p=>p.summary.find(r=>r.qc==='Repeat').qc='Review')
reject('Held record missing reason',p=>p.summary.find(r=>r.qc==='Review').reason=null)
reject('Held record given a fit',p=>p.summary.find(r=>r.qc==='Review').midpoint=p.summary[0].midpoint)
reject('Boolean fit',p=>p.summary[0].midpoint=true)
reject('Missing fit',p=>p.summary[0].midpoint=null)
reject('Incorrect shortlist score',p=>p.proposal.shortlist[0].midpoint=p.proposal.shortlist[1].midpoint)
reject('Shortlist order',p=>p.proposal.shortlist.reverse())
const tied=plans.find(p=>p.proposal.shortlist[0].midpoint===p.proposal.shortlist[1].midpoint)
assert(tied,'Exercise the stable code tie-break')
reject('Tied fit order',p=>{
  const [first,second]=p.proposal.shortlist
  p.proposal.shortlist.splice(0,2,second,first)
},tied)
reject('Repeat added to shortlist',p=>p.proposal.shortlist[0].code=p.proposal.replay[0])
reject('Held record added to shortlist',p=>p.proposal.shortlist[0].code=p.proposal.hold[0])
reject('Held records also marked for replay',p=>p.proposal.replay.push(...p.proposal.hold))
reject('Lost hold',p=>p.proposal.hold.pop())
reject('Held record assigned to pass',p=>p.proposal.pass.push(...p.proposal.hold))
reject('Missing plate map',p=>delete p.layouts.R01)
reject('Extra plate map',p=>p.layouts.P02=p.layouts.P01)
reject('Incomplete map',p=>p.layouts.P01.wells.pop())
reject('Duplicate grid destination',p=>p.layouts.P01.wells[1]=p.layouts.P01.wells[0])
reject('Index outside grid',p=>p.layouts.P01.wells.at(-1).index=96)
reject('Wrong destination name',p=>p.layouts.P01.wells[0].well='B1')
reject('Wrong point',p=>p.layouts.P01.wells[0].point=2)
reject('Wrong source ID',p=>p.layouts.P01.wells[0].source='S2 · A1')
reject('Missing reservation',p=>p.layouts.P01.wells[11].point=12)
reject('Reserved entry has a mock volume',p=>p.layouts.P01.wells[11].volume_uL=10)
reject('Boolean copy ID',p=>p.layouts.P01.wells[0].copy=true)
reject('Wrong replay well ID',p=>p.layouts.R01.wells[0].code=p.samples.P01[0].code)
reject('Trace ID mismatch',p=>p.traces.P01[0].code=p.samples.P01[1].code)
reject('Renamed primary ID across all records',p=>{
  p.samples.P01[0].code=p.traces.P01[0].code='P02-01'
  for(const w of p.layouts.P01.wells) if(w.code==='P01-01') w.code='P02-01'
})
reject('Incorrect interleaved lane',p=>p.layouts.P01.wells[1].code='P01-01',plans.find(p=>p.format==='384'))
reject('Incorrect interleaved copy',p=>p.layouts.P01.wells[1].copy=3,plans.find(p=>p.format==='quad'))
for(const field of ['occupied','reserved','volume_uL','total_uL'])
  reject('Incorrect '+field,p=>p.layouts.R01[field]++)
reject('Changed mock fixture with matching totals',p=>{
  const map=p.layouts.P01
  map.volume_uL++
  for(const w of map.wells) if(w.point!==null) w.volume_uL=map.volume_uL
  map.total_uL=map.volume_uL*map.occupied
})
// Shift the second plate and its repeat together so the clocks stay valid.
// The third pair has disjoint ports, so only the arm conflicts.
for(const [reason,firstKey,secondKey] of [
  ['Nest busy','dose','move1'], ['Arm and port busy','move2','move1'], ['Arm busy','move5','move0']
]) {
  reject(reason,p=>{
    const start=(id,key)=>p.steps.find(s=>s.plate===id && s.key===key).start
    const offset=start('P01',firstKey)-start('P02',secondKey)
    const shifted=p.steps.filter(s=>s.plate!=='P01')
    for(const step of shifted) for(const field of ['start','end','take','place','verify'])
      if(field in step) step[field]+=offset
  },plans[1])
}

// Import PyLabRobot once for the matrix, with no per-run files.
const simulations=python(['-c',`
import json, sys
from protocol import replay, simulate
cases = json.load(sys.stdin)
for case in cases["invalid"]:
    try:
        replay(case["plan"])
    except ValueError:
        pass
    else:
        raise AssertionError("Accepted invalid replay: " + case["reason"])
json.dump([simulate(plan) for plan in cases["plans"]], sys.stdout)
`],JSON.stringify({plans,invalid}))
assert.deepEqual(simulations.map(([,decision])=>decision),reviews)
const results=simulations.map(([history])=>history)
assert.equal(results.length,plans.length)
for(const [i,result] of results.entries()) {
  assert.equal(result.length,histories[i].length)
  for(const [j,row] of result.entries()) assert.deepEqual(row,histories[i][j])
}

// Exercise both download paths through the real CLI. Use different schedules
// to catch accidentally ignoring the JSON override in a bundled script.
const script=bundle(source,plans.at(-1))
assert.deepEqual(python(['-','--json'],script),results.at(-1))
assert.deepEqual(python(['-','--decision'],script),reviews.at(-1))
for(const revision of ['pending','declined','approved']) {
  const run=schedule({format:plans[0].format,count:plans[0].count,scenario:plans[0].scenario,revision},jobs)
  const download=bundle(source,protocol(run,jobs))
  assert.deepEqual(python(['-','--decision'],download),{...reviews[0],status:revision})
}
const dir=mkdtempSync(join(tmpdir(),'openrsi-replay-'))
const path=join(dir,'run.json')
try {
  writeFileSync(path,JSON.stringify({simulation:true,protocol:plans[0]}))
  assert.deepEqual(python(['protocol.py',path,'--json']),results[0])
  assert.deepEqual(python(['-',path,'--json'],script),results[0])
  assert.deepEqual(python(['-',path,'--decision'],script),reviews[0])
  const maps=python(['-',path,'--maps'],script)
  assert.equal(maps.format,'96')
  assert.deepEqual(maps.layouts,plans[0].layouts)
  assert.deepEqual(maps.reconciliation.R01,{rows:8,columns:12,capacity:96,copies:1,
    occupied:11,reserved:1,unused:84,volume_uL:10,total_uL:110})
} finally {
  unlinkSync(path)
  rmdirSync(dir)
}
console.log(plans.length+' simulations matched browser dispatch, custody, replies, synthetic results and shortlists. Both downloads passed and '+invalid.length+' invalid plans were rejected.')
