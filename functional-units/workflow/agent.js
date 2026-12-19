import {rankedInitial} from './curves.js'
// Local rule-based agent. Its only proposal is a smaller software replay.
// It cannot select device actions or change any physical settings.
export function propose(workflow,plates,scenario) {
  const cases=plates.filter(p=>!p.repeat).flatMap(p=>p.data)
  const select=qc=>cases.filter(r=>r.qc===qc).map(r=>r.code)
  const hold=select('Review'), replay=select('Repeat'), pass=select('Pass')
  const changes=cases.filter(r=>r.qc==='Repeat').map(r=>{
    if(workflow==='ipone') return {code:r.code,change:'alternate-window'}
    const packets=r.readings.map(row=>JSON.stringify(row))
    const duplicates=packets.flatMap((item,i)=>packets.indexOf(item)<i?[i+1]:[])
    return {code:r.code,change:'rebuild-frame',frames:duplicates}
  })
  const exception=plates[0].events.find(e=>e.fault)
  const rule=workflow==='ipone'?'Alternate synthetic window':'Replace duplicate frames'
  const shortlist=workflow==='ipone'?rankedInitial(cases).slice(0,3).map(c=>({
    code:c.code,midpoint:c.mid+1
  })):[]
  return {shortlist,policy:'software-review.v1',rule,scenario,observed:cases.length,hold,replay,pass,changes,
    reservation:exception?{step:exception.key,reply:exception.reply,seconds:exception.end-exception.start}:null}
}

export function report(run,now) {
  const complete=now>=run.ready
  if(!complete) return {status:'observing',reviewAt:run.ready}
  const {revision,proposal}=run
  const events=[{at:run.ready,event:'review',rule:proposal.rule}]
  if(revision!=='pending') events.push({at:run.ready,event:revision})
  if(run.end>run.ready && now>=run.end) events.push({at:run.end,event:'checked'})
  const checked=run.plates.filter(p=>p.repeat&&p.end<=now).flatMap(p=>p.data)
  return {status:revision,proposal,events,
    recovered:checked.filter(s=>s.qc==='Pass').map(s=>s.code),
    held:proposal.hold.concat(checked.filter(s=>s.qc!=='Pass').map(s=>s.code))}
}
