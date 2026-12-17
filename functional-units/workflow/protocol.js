import {stations} from './stations.js'
import {plateLayouts} from './layouts.js'

// The inspector, Run JSON and the downloadable Python use the same bookings.
const handlers={
  seed:'register_plate', overnight:'overnight_hold', series:'prepare_series',
  blocked:'decline_nest', wash:'exchange_media', buffer:'record_buffer',
  dose:'map_series', stim:'stimulation_hold', detect:'mark_detection',
  window:'reporter_window', attach:'join_labels', reporter:'bind_reporter',
  pair:'pair_channels', park:'queue_reader', light:'read_light', ratio:'read_ratio',
  accession:'register_trace_plate', frames:'index_frames', mass:'read_traces',
  msbusy:'decline_queue', msblocked:'decline_slot',
  dark:'protected_hold', busy:'reader_busy', read:'read_signals', qc:'review'
}

export const ref=s=>s.plate+'.'+s.key
export function protocol(run,jobs) {
  const points=new Set(), samples={}, traces={}, frameIds={}
  const reviews=run.plates.filter(p=>!p.repeat).map(p=>p.id+'.qc')
  const steps=run.plates.flatMap(p=>{
    // Each frame retains the original [reference, signal] pairs in copy order.
    traces[p.id]=p.data.map(c=>({code:c.code,
      frames:c.readings.map(row=>row.map(r=>[r.donor,r.acceptor]))}))
    samples[p.id]=p.data.map(c=>{
      if(run.workflow!=='ipone' && !p.repeat) {
        // Each packet is identified by the index of its first appearance.
        const packets=c.readings.map(row=>JSON.stringify(row))
        frameIds[c.code]=packets.map(item=>packets.indexOf(item)+1)
      }
      const readings=c.readings.flat()
      const sum=channel=>readings.reduce((n,r)=>n+r[channel],0)
      return {code:c.code,donor:sum('donor'),acceptor:sum('acceptor'),qc:c.qc}
    })
    let holder=jobs[p.events.find(e=>e.from).job].from
    return p.events.map((e,i)=>{
      // The parallel series and hold both depend on the first delivery.
      // Their shared end time is a join, including before a declined reservation.
      const predecessors=p.events.slice(0,i).filter(s=>s.end===e.start)
      const after=i===0?(p.repeat?reviews:[]):e.key==='series'?[p.id+'.move0']:predecessors.map(ref)
      const step={plate:p.id,key:e.key,start:e.start,end:e.end,source:holder,
        device:recipient(e),action:e.from?'dispatch':handlers[e.key],after,locks:e.locks,reply:e.reply}
      if (!e.from) return step
      const job=jobs[e.job]
      if (job.from!==holder) throw Error('Discontinuous scene route')
      points.add(job.from)
      points.add(job.to)
      holder=job.to
      const clear=job.lines.find(l=>l.ask==='Place').t1
      const elapsed=u=>e.start+(e.end-e.start)*u
      return {...step,target:holder,take:elapsed(e.pick),place:elapsed(e.set),
        verify:elapsed((clear-e.clip[0])/(e.clip[1]-e.clip[0]))}
    })
  })
  const summary=run.workflow==='ipone'?run.plates.filter(p=>!p.repeat).flatMap(p=>p.data.map(c=>({
    code:c.code,qc:c.qc,midpoint:Number.isFinite(c.mid)?c.mid+1:null,reason:c.reason??null
  }))):[]
  return {summary,schema:'openrsi.sim.v3',simulation:true,workflow:run.workflow,revision:run.revision,format:run.format,count:run.count,scenario:run.scenario,
    instruments:stations(run.workflow),transport:'arm',proposal:run.proposal,frame_ids:frameIds,
    teach_points:Object.fromEntries([...points].map(name=>[name,null])),steps,samples,traces,layouts:plateLayouts(run)}
}

export const recipient=e=>['msblocked','msbusy'].includes(e.key)?'lcms':e.key==='busy'?'pherastar':e.key==='blocked'?'star':e.station
export const declined=s=>['blocked','busy','msblocked','msbusy'].includes(s.key)

export function calls(step){
  const first={at:step.start,method:step.action}
  return step.target?[first,...['take','place','verify'].map(method=>({at:step[method],method}))]:[first]
}

// The plan stays JSON data. Never splice labels into Python statements.
export function bundle(source,plan) {
  const marker='EMBEDDED = ""'
  if (!source.includes(marker)) throw Error('Missing simulation template')
  // Keep the step blocks navigable. One line per well or trace bounds the
  // number of DOM rows in the full-file viewer on larger runs.
  function render(value,pad='') {
    if(value===plan.steps) return JSON.stringify(value,null,2).replaceAll('\n','\n'+pad)
    if(!value||typeof value!=='object'||!Object.keys(value).length) return JSON.stringify(value)
    const next=pad+'  ', list=Array.isArray(value)
    if(list&&typeof value[0]!=='object') return JSON.stringify(value)
    const lines=list?value.map(item=>JSON.stringify(item)):
      Object.entries(value).map(([k,v])=>JSON.stringify(k)+': '+render(v,next))
    return (list?'[':'{')+'\n'+next+lines.join(',\n'+next)+'\n'+pad+(list?']':'}')
  }
  const data=render(plan)
  return source.replace(marker,()=>"EMBEDDED = r'''"+data.replaceAll("'",'\\u0027')+"'''")
}
