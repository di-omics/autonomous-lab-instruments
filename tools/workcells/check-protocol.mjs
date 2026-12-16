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
const python=(args,input)=>JSON.parse(execFileSync('python3',['-B',...args],{cwd,input,encoding:'utf8'}))

// Derive ownership from the recorded scene, including the private waiting slots.
// The code inspector and the Python log must agree at every callback.
function expected(run,plan) {
  const log=ledger(run,jobs)
  const history=[]
  let i=0
  for(const plate of run.plates) {
    const {id,events}=plate
    const slot=name=>['stx220.plate','hotel.slot5'].includes(name)?name+'/'+id:name
    let holder=jobs[0].from
    for(const e of events) {
      const step=plan.steps[i++]
      assert.deepEqual([step.plate,step.key,step.start,step.end,step.source],[id,e.key,e.start,e.end,holder])
      const entries=[]
      function record(method,at,owner) {
        entries.push({method,at})
        history.push({at,plate:id,step:e.key,action:method,holder:owner})
      }
      if(e.from) {
        const job=jobs[e.job]
        const at=t=>e.start+(e.end-e.start)*((t-e.clip[0])/(e.clip[1]-e.clip[0]))
        const clear=log.find(r=>r.plate===id && r.step===e.key && r.action==='Place')
        assert.equal(holder,job.from)
        assert.equal(step.target,job.to)
        record('dispatch',e.start,slot(holder))
        record('take',at(job.pick),'PF400')
        assert.equal(state(plate,step.take).location,names.arm)
        assert.equal(state(plate,step.place).location,names[e.to])
        holder=job.to
        record('place',at(job.set),slot(holder))
        record('verify',clear.time,slot(holder))
      } else {
        record(step.action,e.start,e.key==='qc'?'complete/'+id:slot(holder))
      }
      assert.deepEqual(calls(step),entries)
    }
  }
  assert.equal(i,plan.steps.length)
  return history.sort((a,b)=>a.at-b.at || Number(b.action==='review')-Number(a.action==='review'))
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
// Preserve each plate's local clock. Request P01's slot from P02 while
// occupied, then separately during a pending reservation to leave that slot.
for(const [reason,key] of [['Nest busy','dose'],['Arm reserved','move2']]) {
  reject(reason,p=>{
    const second=p.steps.filter(s=>s.plate==='P02')
    const offset=p.steps.find(s=>s.key===key).start-second.find(s=>s.key==='move1').start
    for(const step of second) for(const field of ['start','end','take','place','verify'])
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
    except ValueError as exc:
        if case["reason"] in ("Arm reserved", "Nest busy"):
            assert str(exc) == case["reason"], str(exc)
    else:
        raise AssertionError("Accepted invalid replay: " + case["reason"])
json.dump([replay(plan) for plan in cases["plans"]], sys.stdout)
`],JSON.stringify({plans,invalid}))
assert.equal(results.length,plans.length)
for(const [i,result] of results.entries()) assert.deepEqual(result,histories[i])

// Exercise both download paths through the real CLI. Use different schedules
// to catch accidentally ignoring the JSON override in a bundled script.
const script=bundle(source,plans.at(-1))
assert.deepEqual(python(['-','--json'],script),histories.at(-1))
const dir=mkdtempSync(join(tmpdir(),'openrsi-replay-'))
const path=join(dir,'run.json')
try {
  writeFileSync(path,JSON.stringify({simulation:true,protocol:plans[0]}))
  assert.deepEqual(python(['protocol.py',path,'--json']),histories[0])
  assert.deepEqual(python(['-',path,'--json'],script),histories[0])
} finally {
  unlinkSync(path)
  rmdirSync(dir)
}
console.log(plans.length+' PyLabRobot replays matched browser clocks and custody. Both downloads passed and '+invalid.length+' invalid plans were rejected.')
