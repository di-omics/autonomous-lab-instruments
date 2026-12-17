// uv run --python 3.12 --with pylabrobot==0.2.2 node tools/workcells/check-suite.mjs
// Exercise only the synthetic examples. The original IP-One checks are separate.
import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
import {H} from './recorded.mjs'
import {schedule,ledger} from '../../functional-units/workflow/model.js'
import {decisions} from '../../functional-units/workflow/curves.js'
import {protocol} from '../../functional-units/workflow/protocol.js'
import {report} from '../../functional-units/workflow/agent.js'

const jobs=H.shows.cell.jobs
assert.equal(jobs.length,7)
const routes={arrestin:[0,1,2,3,4,5],camp:[0,1,4,5],plasma:[6]}
const codes=rows=>rows.map(r=>r.code)
const key=s=>s.plate+'.'+s.key

// Classify the original packets independently of the browser's QC labels.
function packets(plate,plan) {
  const samples=plate.data.map(c=>{
    const distinct=new Set(c.readings.map(row=>JSON.stringify(row))).size
    assert.equal(c.readings.length,11)
    assert.equal(c.qc,distinct===1?'Review':distinct===11?'Pass':'Repeat')
    const sum=k=>c.readings.flat().reduce((n,row)=>n+row[k],0)
    return {code:c.code,qc:c.qc,donor:sum('donor'),acceptor:sum('acceptor')}
  })
  assert.deepEqual(plan.samples[plate.id],samples)
}

function approval(run,plan) {
  const primary=run.plates.filter(p=>!p.repeat)
  const repeats=run.plates.filter(p=>p.repeat)
  const approved=plan.revision==='approved'
  assert.deepEqual(primary.map(p=>p.id),Array.from({length:plan.count},(_,i)=>'P0'+(i+1)))
  assert.deepEqual(repeats.map(p=>p.id),approved?['R01']:[])
  assert.deepEqual(Object.keys(plan.samples).sort(),run.plates.map(p=>p.id).sort())
  assert.equal(run.ready,Math.max(...primary.map(p=>p.end)))
  const source=primary.flatMap(p=>p.data)
  const again=codes(source.filter(c=>c.qc==='Repeat'))
  const held=codes(source.filter(c=>c.qc==='Review'))
  assert.equal(new Set(codes(source)).size,source.length)
  assert.equal(again.length,plan.count*(plan.format==='384'?4:1))
  assert.equal(held.length,again.length)
  const before=decisions(run,run.ready)
  const after=decisions(run,run.end)
  assert.deepEqual(before.repeat,again)
  assert.deepEqual(before.review,held)
  assert.deepEqual(after.review,held)
  assert.deepEqual(after.stability,[])
  assert.equal(report(run,run.ready-1).status,'observing')
  const review=report(run,run.ready),final=report(run,run.end)
  assert.equal(review.status,plan.revision)
  assert.deepEqual(review.proposal.replay,again)
  assert.deepEqual(review.proposal.hold,held)
  assert.deepEqual(review.recovered,[])
  assert.deepEqual(final.held,held)
  assert.deepEqual(final.recovered,approved?again:[])
  assert.equal(final.events.some(e=>e.event==='checked'),approved)
  if(!approved) {
    assert.equal(run.end,run.ready)
    assert(!plan.steps.some(s=>s.plate==='R01'))
    return
  }
  const [repeat]=repeats
  assert(repeat.start>=run.ready && repeat.end===run.end)
  const first=plan.steps.find(s=>s.plate===repeat.id)
  assert.deepEqual(first.after,primary.map(p=>p.id+'.qc'))
  assert.deepEqual(codes(repeat.data),again)
  assert(repeat.data.every(c=>c.qc==='Pass' && !held.includes(c.code)))
  for(const c of repeat.data) {
    const original=source.find(row=>row.code===c.code)
    const changed=c.readings.map((r,i)=>JSON.stringify(r)!==JSON.stringify(original.readings[i]))
    assert.equal(changed.filter(Boolean).length,1)
    assert(changed[6])
  }
  assert.deepEqual(after.repeat,[])
}

function checkPlan(settings) {
  const run=schedule(settings,jobs)
  const plan=protocol(run,jobs)
  for(const [field,value] of Object.entries(settings)) assert.equal(plan[field],value)
  assert.equal(plan.simulation,true)
  assert(Object.values(plan.teach_points).every(v=>v===null))
  approval(run,plan)
  const events=run.plates.flatMap(p=>p.events)
  const steps=new Map(plan.steps.map(s=>[key(s),s]))
  assert.equal(steps.size,events.length)
  assert.equal(steps.size,plan.steps.length)
  assert.equal(events.filter(e=>e.fault).length,settings.scenario==='normal'?0:1)
  const log=ledger(run,jobs)
  const occupied=new Map()
  for(const plate of run.plates) {
    packets(plate,plan)
    const route=routes[settings.workflow]
    assert.deepEqual(plate.events.filter(e=>e.from).map(e=>e.job),route)
    let owner=jobs[route[0]].from
    for(const event of plate.events) {
      const step=steps.get(key(event))
      assert.equal(event.plate,plate.id)
      assert.deepEqual([step.start,step.end,step.reply,step.source],[event.start,event.end,event.reply,owner])
      assert.deepEqual(step.locks,event.locks)
      for(const resource of step.locks) {
        if(!occupied.has(resource)) occupied.set(resource,[])
        occupied.get(resource).push(step)
      }
      const replies=log.filter(r=>r.plate===plate.id && r.step===event.key)
      if(event.from) {
        const job=jobs[event.job]
        assert.equal(job.from,owner)
        assert.equal(job.to,step.target)
        assert.equal(plan.teach_points[owner],null)
        assert.equal(plan.teach_points[job.to],null)
        assert.deepEqual(replies.map(r=>[r.device,r.action,r.reply]),
          [...job.lines].toSorted((a,b)=>a.t1-b.t1).map(l=>[l.to,l.ask,l.say]))
        owner=job.to
      } else {
        const rejected=settings.workflow==='plasma'?'lcms':settings.scenario==='delay'?'pherastar':'star'
        assert.equal(step.device,event.fault?rejected:event.station)
        assert.deepEqual(replies.map(r=>[r.device,r.time,r.reply]),
          [[step.device,event.fault?event.start:event.end,event.reply]])
      }
    }
  }
  for(const [resource,bookings] of occupied) {
    bookings.sort((a,b)=>a.start-b.start)
    for(let i=1;i<bookings.length;i++) assert(bookings[i-1].end<=bookings[i].start,'Conflict on '+resource)
  }
  return plan
}

const plans=[]
for(const workflow of ['arrestin','camp','plasma']) for(const format of ['96','384','quad'])
  for(const count of [1,2,3,4]) for(const scenario of ['normal','delay','retry'])
    for(const revision of ['pending','approved','declined'])
      plans.push(checkPlan({workflow,format,count,scenario,revision}))
assert.equal(plans.length,324)

// Stream the plans on stdin. Compare the Python dispatch records in memory
// so no run data or device connection is needed for this test.
const cwd=new URL('../../functional-units/workflow/',import.meta.url)
const summary=execFileSync('python3',['-B','-c',`
import copy, json, sys
from protocol import replay

def check(plan):
    steps = {(s["plate"], s["key"]): s for s in plan["steps"]}
    done, active = set(), set()
    last = -1
    for row in replay(plan):
        pair = row["plate"], row["step"]
        step = steps[pair]
        assert row["device"] == step["device"]
        assert last <= row["at"]
        last = row["at"]
        phase = row["phase"]
        if phase == "start":
            assert pair not in active and pair not in done
            assert all(tuple(ref.split(".", 1)) in done for ref in step["after"])
            assert row["at"] == step["start"]
            active.add(pair)
        elif phase == "finish":
            assert row["at"] == step["end"]
            active.remove(pair)
            done.add(pair)
            if step["key"] == "qc":
                samples = plan["samples"][row["plate"]]
                counts = {k: sum(s["qc"] == k for s in samples) for k in ("Pass", "Repeat", "Review")}
                assert row["output"] == counts
        else:
            assert phase == "motion" and pair in active
            assert row["at"] == step[row["action"]]
        fault = step["key"] in ("blocked", "busy", "msblocked", "msbusy")
        expected = "start" if fault else "finish"
        assert row["reply"] == (step["reply"] if phase == expected else None)
    assert not active and done == set(steps)

def reject(plan):
    try:
        replay(plan)
    except ValueError:
        return
    raise AssertionError("Invalid simulation accepted")

plans = json.load(sys.stdin)
for plan in plans:
    check(plan)
for workflow in ("arrestin", "camp", "plasma"):
    p = next(s for s in plans if s["workflow"] == workflow and s["revision"] == "approved")
    altered = copy.deepcopy(p)
    altered["proposal"]["changes"][0]["frames"] = [1]
    reject(altered)
    altered = copy.deepcopy(p)
    altered["frame_ids"][p["proposal"]["replay"][0]] = list(range(1, 12))
    reject(altered)
    reject(dict(p, simulation=False))
    reject(dict(p, revision="pending"))
    reject(dict(p, revision="declined"))
    points = p["teach_points"].copy()
    points[next(iter(points))] = "unknown"
    reject(dict(p, teach_points=points))
print(len(plans), "synthetic schedules matched Python dispatch, approvals, QC, identity and replies.")
`],{cwd,encoding:'utf8',input:JSON.stringify(plans)})
console.log(summary.trim())
