// Share one plan between the code inspector, JSON export and PyLabRobot replay.
const handlers = {
  seed:'start_plate', overnight:'hold', series:'parallel_work', blocked:'wait',
  wash:'checkpoint', buffer:'checkpoint', dose:'checkpoint', stim:'hold',
  detect:'checkpoint', dark:'hold', busy:'wait', read:'checkpoint', qc:'review'
}

export function protocol(run,jobs) {
  const points=new Set()
  const steps=run.plates.flatMap(p=>{
    let holder=jobs[0].from
    return p.events.map(e=>{
      const step={plate:p.id,key:e.key,start:e.start,end:e.end,source:holder}
      if (!e.from) return {...step,action:handlers[e.key]}
      const job=jobs[e.job]
      if (job.from!==holder) throw Error('Discontinuous scene route')
      points.add(job.from)
      points.add(job.to)
      holder=job.to
      const clear=job.lines.find(l=>l.ask==='Place').t1
      const elapsed=u=>e.start+(e.end-e.start)*u
      return {...step,action:'dispatch',target:holder,take:elapsed(e.pick),place:elapsed(e.set),
        verify:elapsed((clear-e.clip[0])/(e.clip[1]-e.clip[0]))}
    })
  })
  return {schema:'openrsi.replay.v1',simulation:true,format:run.format,count:run.count,scenario:run.scenario,
    teach_points:Object.fromEntries([...points].map(name=>[name,null])),steps}
}

export function calls(step){
  const first={at:step.start,method:step.action}
  return step.target?[first,...['take','place','verify'].map(method=>({at:step[method],method}))]:[first]
}

// The plan stays JSON data. Never splice labels into Python statements.
export function bundle(source,plan) {
  const marker='EMBEDDED = ""'
  if (!source.includes(marker)) throw Error('Missing replay template')
  const data=JSON.stringify(plan,null,2)
  return source.replace(marker,()=>"EMBEDDED = r'''"+data.replaceAll("'",'\\u0027')+"'''")
}
