// Simulated seconds, with one representative plate per 3D view.
import {curves} from './curves.js'
import {recipient} from './protocol.js'
import {exampleData} from './examples.js'
import {propose} from './agent.js'
export const names = {
  el406:'EL406', stx220:'LiCONiC', star:'Hamilton STAR', hotel:'Dark hotel',
  lcms:'Agilent 6470B', pherastar:'PHERAstar', arm:'PF400 sim', qc:'Curve review', out:'Complete'
}
export const modes = {normal:'Standard run', delay:'Reader busy', retry:'Nest occupied'}
export const workflows={
  ipone:{name:'IP-One',title:'Peptide potency',readout:'IP-One Gq'},
  arrestin:{name:'β-arrestin',title:'β-arrestin',readout:'Light signal'},
  camp:{name:'cAMP',title:'cAMP',readout:'Paired channels'},
  plasma:{name:'Plasma stability',title:'Plasma stability',readout:'LC-MS signal'}
}
const hour = 3600

function route(plate, jobs, scenario,workflow) {
  const events = []
  let time = 0
  function add(key,title,seconds,station,detail,reply,clip,locks=[station]) {
    const e = {plate,key,title,start:time,end:time+seconds,station,detail,reply,clip,locks}
    events.push(e)
    time = e.end
    return e
  }
  function move(i) {
    const job = jobs[i]
    const from = job.from.split('.')[0], to = job.to.split('.')[0]
    const a = Math.min(...job.lines.map(l=>l.t0)), b = Math.max(...job.lines.map(l=>l.t1))
    const event = add('move'+i,names[from]+' → '+names[to],30,'arm',
      'The agent waits for the receiving nest, picks up the plate and confirms delivery.',
      'Transfer confirmed',[a,b],['arm',from,to])
    Object.assign(event,{from,to,job:i,pick:(job.pick-a)/(b-a),set:(job.set-a)/(b-a)})
  }
  const slot = 'incubator-'+plate, hotel = 'hotel-'+plate
  const ip=workflow==='ipone', light=workflow==='arrestin'
  // The extra profiles use illustrative software bookings and recorded views.
  // Their clock lengths are arbitrary and have no experimental interpretation.
  if(workflow==='plasma'){
    add('accession','Register trace plate',80,'star','Create a virtual plate for the LC-MS trace records. This is the separate STAR F4 recording.','Plate ready',[62.7582,62.7582])
    add('frames','Index signal frames',100,'star','Associate synthetic frame IDs with the tracked plate.','Frames indexed',[62.7582,62.7582])
    if(scenario!=='normal'){
      const busy=scenario==='delay'
      add(busy?'msbusy':'msblocked',busy?'LC-MS busy':'LC-MS nest occupied',busy?720:120,'star',
        'The LC-MS simulator declines the reservation. The plate waits at the STAR.','LC-MS unavailable',
        [62.7582,62.7582],['star','lcms']).fault=true
    }
    move(6)
    add('mass','Collect LC-MS traces',300,'lcms','Load the fictional signal and reference records for the selected plate.','Trace complete',[71.95,71.95])
    add('qc','Check signal continuity',30,'qc','Isolate duplicate and frozen frames in the synthetic records.','Decisions ready',[71.95,71.95],[]).camera='lcms'
    return events
  }
  if(ip){
    add('seed','Seed cells',180,'el406','Start a fresh assay plate at the EL406.','Plate ready',[0,2.1])
    move(0)
    add('overnight','Overnight hold',24*hour,'stx220','24 h at 37 °C. The arm is free to handle other plates.','Hold complete',[10.064,10.064],[slot])
    time -= 360
    add('series','11-point series',360,'star','The STAR prepares the virtual peptide series on deep-well sources during the final six minutes of the overnight hold.','Source ready',[10.064,12.2924])
  } else {
    add('seed','Register plate',90,'el406','Register the plate ID in the virtual workcell.','Plate ready',[0,2.1])
    move(0)
    add('overnight','Reserve waiting slot',light?600:480,'stx220','Book one virtual slot. Another plate may use the shared arm.','Hold complete',[10.064,10.064],[slot])
    time-=120
    add('series','Create trace labels',120,'star','Create a parallel set of fictional trace IDs while the plate stays parked.','Source ready',[10.064,12.2924])
  }
  if (scenario==='retry') {
    add('blocked','Nest occupied',120,'stx220','STAR declines the reservation. The plate stays in its incubator slot until the next check.','Reserve declined',[12.2924,12.2924],[slot,'star']).fault = true
  }
  move(1)
  if(ip){
    add('wash','Media exchange',180,'star','The model records media removal and one PBS wash on the STAR deck.','Wash recorded',[19.38,19.38])
    add('buffer','Stimulation buffer',60,'star','The plate map records the buffer change before the peptide transfer.','Buffer recorded',[19.38,19.38])
    add('dose','Transfer peptides',240,'star','Map the 11 points to the assay plate. The example labels the peptide input as 2× in Stim B.','Transfer recorded',[19.3912,25.6856])
    move(2)
    add('stim','Stimulation',hour,'stx220','One simulated hour at 37 °C.','Hold complete',[34.158,34.5578],[slot])
    move(3)
    add('detect','Add detection pair',180,'star','The model records IP1-d2 and the anti-IP1 cryptate antibody together.','Detection recorded',[41.657,44.4337])
  } else {
    add('attach','Match plate and labels',120,'star','Join the plate identity and simulated trace labels.','Labels matched',[19.38,25.6856])
    if(light){
      move(2)
      add('window','Queue reporter records',300,'stx220','Track a second virtual wait for the reporter records.','Window complete',[34.158,34.5578],[slot])
      move(3)
      add('reporter','Bind reporter channel',100,'star','Link the light trace to its synthetic reference.','Reporter linked',[41.657,44.4337])
    } else {
      add('pair','Pair cAMP channels',90,'star','Match two signal records by their shared mock frame index.','Channels paired',[25.6856,25.6856])
    }
  }
  move(4)
  if(ip) add('dark','Detection hold',hour,'hotel','One hour at room temperature per the kit manual. The hotel represents a protected waiting position.','Hold complete',[52.64,52.9888],[hotel])
  else add('park','Queue for reader',180,'hotel','Hold the virtual plate while the reader queue advances.','Reader queue ready',[52.64,52.9888],[hotel])
  if (scenario==='delay') {
    add('busy','Reader busy',720,'hotel','The reader is reserved. The plate remains in the hotel for 12 more minutes before a new reservation.','Reader unavailable',[52.9888,52.9888],[hotel,'pherastar']).fault = true
  }
  move(5)
  if(ip){
    add('read','Read HTRF signal',180,'pherastar','Generate two synthetic channels for each point. The signal ratio falls as simulated IP1 increases.','Read complete',[59.81,62.75])
    add('qc','Review curves',30,'qc','Rank only bracketed fits. Route out-of-range curves to a separate simulation and flat traces to review.','Decisions ready',[62.75,62.75],[])
  } else {
    add(light?'light':'ratio',light?'Read reporter signal':'Read signal ratio',light?150:120,'pherastar','Collect fictional signal and reference frames in the shared PHERAstar view.','Signal complete',[59.81,62.75])
    add('qc','Check signal continuity',30,'qc','Flag duplicated frames for a proposed replay. Keep frozen traces out of the revision.','Decisions ready',[62.75,62.75],[])
  }
  return events
}

export function schedule({format='384',count=1,scenario='normal',workflow='ipone',revision=workflow==='ipone'?'projected':'pending'}={}, jobs) {
  if(!Object.hasOwn(workflows,workflow) || !['approved','declined','pending',...(workflow==='ipone'?['projected']:[])].includes(revision))
    throw RangeError('Unsupported workflow or decision')
  if (!['96','384','quad'].includes(format) || ![1,2,3,4].includes(count) || !Object.hasOwn(modes,scenario))
    throw RangeError('Unsupported run settings')
  const bookings = new Map(), plates = []
  // Earliest conflict-free offset preserving both hold durations and plate custody.
  // Separate waiting slots let holds overlap. Each access port and the arm stay exclusive.
  function book(id, fault, earliest, parents) {
    const events = route(id,jobs,fault,workflow)
    let offset = earliest
    for (;;) {
      let next = offset
      for (const e of events) for (const resource of e.locks) {
        for (const b of bookings.get(resource) || []) {
          if (e.start+offset < b.end && e.end+offset > b.start)
            next = Math.max(next,b.end-e.start)
        }
      }
      if (next===offset) break
      offset = next
    }
    for (const e of events) {
      e.start += offset
      e.end += offset
      for (const key of e.locks) {
        if (!bookings.has(key)) bookings.set(key,[])
        bookings.get(key).push(e)
      }
    }
    const data = workflow==='ipone'?curves(id,format,parents):exampleData(workflow,id,format,parents)
    plates.push({id,events,data,start:offset,end:events.at(-1).end,repeat:!!parents})
  }
  for (let i=0;i<count;i++) book('P0'+(i+1),i===0?scenario:'normal',0)
  const ready = Math.max(...plates.map(p=>p.end))
  const proposal=propose(workflow,plates,scenario)
  const selected=new Set(proposal.replay)
  const repeats = plates.flatMap(p=>p.data.filter(c=>selected.has(c.code)))
  if (repeats.length && (revision==='approved'||revision==='projected')) book('R01','normal',ready,repeats)
  const end = Math.max(...plates.map(p=>p.end))
  return {workflow,revision,proposal,format,count,scenario,plates,ready,end,bookings}
}

export function state(plate,now) {
  const event = plate.events.findLast(e=>e.start<=now)
  if (!event) return {location:'Queued',progress:0}
  const progress = Math.max(0,Math.min(1,(now-event.start)/(event.end-event.start)))
  const {from,to,pick,set,station,clip} = event
  // Compare on the same elapsed clock as the Python callbacks. Dividing
  // back to a fraction can put an exact seek just before the handoff.
  const elapsed=u=>event.start+(event.end-event.start)*u
  const at = progress===1?'out':!from?station:now<elapsed(pick)?from:now<elapsed(set)?'arm':to
  const location = event.key==='series'?names.stx220:names[at]
  return {event,progress,location,frame:clip[0]+(clip[1]-clip[0])*progress}
}

// Project the recorded reply clocks into the resource bookings. The projected
// times are shared between the on-screen log and the downloadable record.
export function ledger(run,jobs) {
  const rows=[]
  for (const p of run.plates) for (const e of p.events) {
    const tag={plate:p.id,step:e.key}
    if (e.from) {
      for (const l of jobs[e.job].lines) {
        const u=(l.t1-e.clip[0])/(e.clip[1]-e.clip[0])
        rows.push({...tag,time:e.start+(e.end-e.start)*u,device:l.to,action:l.ask,reply:l.say})
      }
    } else {
      const device=recipient(e)
      rows.push({...tag,time:e.fault?e.start:e.end,device,action:e.title,reply:e.reply})
    }
  }
  return rows.sort((a,b)=>a.time-b.time)
}
