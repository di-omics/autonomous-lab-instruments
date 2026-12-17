// uv run --python 3.12 --with pylabrobot==0.2.2 node tools/workcells/check-protocol.mjs
import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
import {mkdtempSync,readFileSync,rmdirSync,unlinkSync,writeFileSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {H} from './recorded.mjs'
import {schedule,ledger,modes,state,names} from '../../functional-units/workflow/model.js'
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

const plans=[], histories=[]
for(const format of ['96','384','quad']) for(const scenario of Object.keys(modes)) for(const count of [1,2,3,4]) {
  const run=schedule({format,count,scenario},jobs)
  const plan=protocol(run,jobs)
  assert.deepEqual([plan.format,plan.count,plan.scenario],[format,count,scenario])
  assert.equal(run.plates.length,count+1)
  plans.push(plan)
  histories.push(expected(run,plan))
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
const results=python(['-c',`
import json, sys
from protocol import replay
cases = json.load(sys.stdin)
for case in cases["invalid"]:
    try:
        replay(case["plan"])
    except ValueError:
        pass
    else:
        raise AssertionError("Accepted invalid replay: " + case["reason"])
json.dump([replay(plan) for plan in cases["plans"]], sys.stdout)
`],JSON.stringify({plans,invalid}))
assert.equal(results.length,plans.length)
for(const [i,result] of results.entries()) {
  assert.equal(result.length,histories[i].length)
  for(const [j,row] of result.entries()) assert.deepEqual(row,histories[i][j])
}

// Exercise both download paths through the real CLI. Use different schedules
// to catch accidentally ignoring the JSON override in a bundled script.
const script=bundle(source,plans.at(-1))
assert.deepEqual(python(['-','--json'],script),results.at(-1))
const dir=mkdtempSync(join(tmpdir(),'openrsi-replay-'))
const path=join(dir,'run.json')
try {
  writeFileSync(path,JSON.stringify({simulation:true,protocol:plans[0]}))
  assert.deepEqual(python(['protocol.py',path,'--json']),results[0])
  assert.deepEqual(python(['-',path,'--json'],script),results[0])
} finally {
  unlinkSync(path)
  rmdirSync(dir)
}
console.log(plans.length+' simulations matched browser dispatch, custody, replies and synthetic results. Both downloads passed and '+invalid.length+' invalid plans were rejected.')
