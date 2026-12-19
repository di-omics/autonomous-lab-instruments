// Synthetic, dimensionless test inputs. No concentrations or empirical thresholds.
export function mapping(format,lane,point,replicate=0) {
  const row = lane%8, q = format==='quad' ? replicate : Math.floor(lane/8)
  const well = (r,c)=>String.fromCharCode(65+r)+(c+1)
  const dest = format==='96' ? [row,point] : [row*2+(q>>1),point*2+(q%2)]
  return {source:point===11 ? null : 'S'+(1+Math.floor(lane/8))+' · '+well(row,point),
    well:well(...dest), index:dest[0]*(format==='96'?12:24)+dest[1]}
}
const sigmoid = (x,mid,slope)=>1/(1+Math.exp((x-mid)*slope))
const grid = []
for (let i=4;i<=36;i++) for (const slope of [0.8,1.2,1.6,2]) {
  const mid = i/4
  grid.push({mid,slope,values:Array.from({length:11},(_,x)=>sigmoid(x,mid,slope))})
}
export function fit(values) {
  if (values.length!==11 || !values.every(Number.isFinite) || Math.max(...values)-Math.min(...values)<0.12)
    return {qc:'Review',reason:'Flat or missing signal'}
  if (values[0]<0.75 || values[10]>0.25)
    return {qc:'Repeat',reason:'Range misses a plateau'}
  let error = Infinity, best
  for (const test of grid) {
    let sum = 0
    for (let k=0;k<11;k++) sum += (test.values[k]-values[k])**2
    if (sum<error) { best=test; error=sum }
  }
  const rms = Math.sqrt(error/11)
  return rms>0.06 ? {qc:'Review',reason:'Poor fit'} : {qc:'Pass',mid:best.mid,slope:best.slope,rms}
}

export function curves(id,format,parents) {
  const n = parents?.length ?? (format==='384'?32:8)
  let seed = (parents ? 53 : 19)+Number(id.slice(1))
  const noise = ()=>((seed = Math.imul(seed,1664525)+1013904223>>>0)/4294967296-0.5)
  return Array.from({length:n},(_,i)=>{
    const ref = parents?.[i]
    const code = ref?.code ?? id+'-'+String(i+1).padStart(2,'0')
    const mid = ref ? 5.5 : i%8===6 ? 10.1 : 2+Math.round((noise()+0.5)*23)/4
    const slope = [1.2,1.6,2][i%3]
    const readings = Array.from({length:11},(_,x)=>{
      const target = !ref && i%8===7 ? 0.75 : sigmoid(x,mid,slope)
      return Array.from({length:format==='quad'?4:1},()=>{
        const donor = 10000+Math.round(noise()*300)
        return {donor,acceptor:Math.round(donor*(0.25+0.45*(target+noise()*0.04)))}
      })
    })
    const values = readings.map(reps=>reps.reduce((v,r)=>v+(r.acceptor/r.donor-0.25)/0.45,0)/reps.length)
    return {code,lane:i,readings,values,...fit(values),window:ref?'Alternate':'Initial'}
  })
}

export function rankedInitial(records) {
  return records.filter(r=>r.qc==='Pass' && r.window==='Initial' && Number.isFinite(r.mid))
    .sort((a,b)=>a.mid-b.mid || a.code.localeCompare(b.code))
}

export function decisions(run,now) {
  const finished = run.plates.filter(p=>p.end<=now)
  const results = finished.flatMap(p=>p.data.map(c=>({...c,plate:p.id})))
  const latest = [...new Map(results.map(r=>[r.code,r])).values()]
  // The new window has a different scale. Never rank its midpoint against the initial one.
  const ranked = rankedInitial(latest)
  const stability = now>=run.ready ? ranked.slice(0,3).map(c=>c.code) : []
  return {results,stability,repeat:latest.filter(c=>c.qc==='Repeat').map(c=>c.code),
    review:latest.filter(c=>c.qc==='Review').map(c=>c.code)}
}
