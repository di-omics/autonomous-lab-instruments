// uv run --python 3.12 --with pylabrobot==0.2.2 node tools/workcells/check-suite.mjs
// The original IP-One dispatch checks are in check-protocol.mjs.
import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
import {readFileSync} from 'node:fs'
import {H} from './recorded.mjs'
import {schedule,ledger} from '../../functional-units/workflow/model.js'
import {decisions} from '../../functional-units/workflow/curves.js'
import {protocol,bundle} from '../../functional-units/workflow/protocol.js'
import {report} from '../../functional-units/workflow/agent.js'

const jobs=H.shows.cell.jobs
assert.equal(jobs.length,7)
const routes={arrestin:[0,1,2,3,4,5],camp:[0,1,4,5],plasma:[6]}
const reader={ipone:'read',arrestin:'light',camp:'ratio',plasma:'mass'}
const instruments=workflow=>workflow==='plasma'?['star','lcms']:['el406','stx220','star','hotel','pherastar']
const codes=rows=>rows.map(r=>r.code)
const key=s=>s.plate+'.'+s.key

// Classify the original packets independently of the browser's QC labels.
function packets(plate,plan) {
  const traces=plan.traces[plate.id]
  assert.deepEqual(codes(traces),codes(plate.data))
  for(const [i,t] of traces.entries()) {
    const raw=t.frames.map(frame=>frame.map(([donor,acceptor])=>({donor,acceptor})))
    assert.deepEqual(raw,plate.data[i].readings)
  }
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
  assert.deepEqual(plan.summary,[])
  assert.deepEqual(plan.proposal.shortlist,[])
  assert.equal(plan.transport,'arm')
  assert.deepEqual(plan.instruments,instruments(settings.workflow))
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
  const plotted=Object.fromEntries(run.plates.map(p=>[p.id,p.data.map(c=>c.values)]))
  return {plan,plotted}
}

const cases=[]
for(const workflow of ['arrestin','camp','plasma']) for(const format of ['96','384','quad'])
  for(const count of [1,2,3,4]) for(const scenario of ['normal','delay','retry'])
    for(const revision of ['pending','approved','declined'])
      cases.push(JSON.stringify(checkPlan({workflow,format,count,scenario,revision})))
assert.equal(cases.length,324)

// Stream the plans on stdin. Compare the Python dispatch records in memory
// so no run data or device connection is needed for this test.
const cwd=new URL('../../functional-units/workflow/',import.meta.url)
const summary=execFileSync('python3',['-B','-c',`
import copy, json, sys
from protocol import Dispatcher, replay

def check(plan, plotted):
    dispatcher = Dispatcher(plan)
    devices = {handler.__self__.device for handler in dispatcher.routes.values()}
    assert devices == set(plan["instruments"]) | {"arm", "qc"}
    for plate, counts in dispatcher.cell.reconciliation.items():
        copies = 4 if plan["format"] == "quad" else 1
        capacity = 96 if plan["format"] == "96" else 384
        n = len(plan["samples"][plate]) * copies
        assert counts["capacity"] == counts["rows"] * counts["columns"] == capacity
        assert counts["copies"] == copies
        assert counts["occupied"] == n * 11 and counts["reserved"] == n
        assert counts["unused"] == capacity - 12 * n
        assert counts["total_uL"] == counts["occupied"] * counts["volume_uL"] == 110 * n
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
            if step["key"] in ("light", "ratio", "mass"):
                plate = row["plate"]
                traces = row["output"]["traces"]
                assert row["output"]["channels"] == ["reference", "signal"]
                assert [t["values"] for t in traces] == plotted[plate]
                assert [t["qc"] for t in traces] == [r["qc"] for r in plan["samples"][plate]]
                assert [dict(code=t["code"], frames=t["frames"]) for t in traces] == plan["traces"][plate]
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

approved = {}
for count, line in enumerate(sys.stdin, 1):
    case = json.loads(line)
    plan = case["plan"]
    check(plan, case["plotted"])
    if plan["revision"] == "approved":
        approved.setdefault(plan["workflow"], plan)
assert len(approved) == 3
for p in approved.values():
    reject(dict(p, summary=[p["samples"]["P01"][0]]))
    reject(dict(p, proposal=dict(p["proposal"], shortlist=[p["proposal"]["pass"][0]])))
    altered = copy.deepcopy(p)
    altered["proposal"]["changes"][0]["frames"] = [1]
    reject(altered)
    altered = copy.deepcopy(p)
    altered["frame_ids"][p["proposal"]["replay"][0]] = list(range(1, 12))
    reject(altered)
    altered = copy.deepcopy(p)
    altered["traces"]["P01"][0]["frames"][0][0][1] += 1
    reject(altered)
    altered = copy.deepcopy(p)
    altered["traces"]["P01"][0]["frames"].pop()
    reject(altered)
    altered = copy.deepcopy(p)
    altered["traces"]["P01"][0]["frames"][0].append([1, 1])
    reject(altered)
    altered = copy.deepcopy(p)
    altered["layouts"]["P01"]["wells"][0]["source"] = "Unexpected"
    reject(altered)
    altered = copy.deepcopy(p)
    altered["layouts"]["R01"]["wells"][-1].update(index=95, well="H12")
    reject(altered)
    # Swapping frames preserves channel totals and uniqueness, but the agent
    # only approved rebuilding the duplicated frame.
    altered = copy.deepcopy(p)
    frames = altered["traces"]["R01"][0]["frames"]
    frames[0], frames[1] = frames[1], frames[0]
    reject(altered)
    reject(dict(p, instruments=p["instruments"][:-1]))
    reject(dict(p, instruments=p["instruments"] + ["unknown"]))
    reject(dict(p, transport="unknown"))
    reject(dict(p, simulation=False))
    reject(dict(p, revision="pending"))
    reject(dict(p, revision="declined"))
    points = p["teach_points"].copy()
    points[next(iter(points))] = "unknown"
    reject(dict(p, teach_points=points))
print(count, "synthetic schedules matched Python stations, dispatch, frames, approvals, QC, identity and replies.")
`],{cwd,encoding:'utf8',input:cases.join('\n')})
console.log(summary.trim())

// Exercise the downloaded script, including IP-One, with all four copies.
const source=readFileSync(new URL('protocol.py',cwd),'utf8')
for(const [workflow,step] of Object.entries(reader)) {
  const run=schedule({workflow,format:'quad',count:4,scenario:'delay',revision:'approved'},jobs)
  const plan=protocol(run,jobs)
  const script=bundle(source,plan)
  const lines=script.split('\n').map(l=>l.trim())
  for(const s of plan.steps) {
    const block=JSON.stringify(s,null,2).split('\n').map(l=>l.trim())
    const start=lines.findIndex((l,i)=>l===block[1]&&lines[i+1]===block[2])-1
    assert(start>0,'Inspector must find '+key(s))
    assert.deepEqual(lines.slice(start,start+block.length-1),block.slice(0,-1))
  }
  const input=JSON.parse(script.split("EMBEDDED = r'''")[1].split("'''")[0])
  assert.deepEqual(input,plan)
  for(const plate of run.plates) for(const row of plan.samples[plate.id])
    assert(lines.some(l=>l.startsWith(JSON.stringify(row))))
  const signals=JSON.parse(execFileSync('python3',['-B','-','--signals'],{cwd,encoding:'utf8',input:script}))
  const maps=JSON.parse(execFileSync('python3',['-B','-','--maps'],{cwd,encoding:'utf8',input:script}))
  assert.deepEqual([maps.simulation,maps.workflow,maps.format],[true,workflow,'quad'])
  assert.deepEqual(maps.layouts,plan.layouts)
  assert.deepEqual(Object.keys(signals).sort(),run.plates.map(p=>p.id).sort())
  for(const plate of run.plates) {
    const n=plate.data.length*4
    assert.deepEqual(maps.reconciliation[plate.id],{rows:16,columns:24,capacity:384,copies:4,
      occupied:n*11,reserved:n,unused:384-n*12,volume_uL:10,total_uL:n*110})
    const event=plate.events.find(e=>e.key===step)
    const channels=workflow==='ipone'?['donor','acceptor']:['reference','signal']
    const traces=plate.data.map(c=>({code:c.code,values:c.values,qc:c.qc,
      frames:c.readings.map(row=>row.map(r=>[r.donor,r.acceptor]))}))
    assert.deepEqual(signals[plate.id],{device:event.station,at:event.end,step,channels,traces})
  }
}
console.log('All four downloaded scripts reproduced browser values, per-copy signals and reconciled maps.')
