import {decisions} from './curves.js'

// Hand-drawn traces for testing the data path. Frame indices are unitless.
// The shared export calls the two numbers donor and acceptor. Here they hold
// a synthetic reference and a signal, irrespective of the simulated workflow.
const examples={
  arrestin:{
    name:'β-arrestin',axis:'Relative light',color:'#6945bd',
    trace:[.08,.09,.13,.21,.32,.50,.70,.81,.86,.89,.90]
  },
  camp:{
    name:'cAMP',axis:'Signal ratio',color:'#164cdf',
    trace:[.91,.90,.87,.79,.66,.45,.28,.17,.12,.10,.09]
  },
  plasma:{
    name:'Plasma stability',axis:'Relative signal retained',color:'#087768',
    trace:[.96,.76,.61,.50,.41,.35,.29,.25,.22,.20,.18]
  }
}

// Test for exact duplicate packets, including all copies. No assay cutoffs.
function inspect(readings) {
  const packets=readings.map(row=>JSON.stringify(row))
  const distinct=new Set(packets).size
  if(distinct===1) return {qc:'Review',reason:'The same frame appears 11 times.'}
  const index=packets.findIndex((p,i)=>packets.indexOf(p)!==i)
  if(index!==-1) return {qc:'Repeat',reason:'Frame '+(index+1)+' duplicates frame '+(packets.indexOf(packets[index])+1)+'.'}
  return {qc:'Pass',reason:'All 11 frames are distinct.'}
}

export function exampleData(workflow,id,format,parents) {
  const {trace}=examples[workflow]
  const count=parents?.length??(format==='384'?32:8)
  return Array.from({length:count},(_,lane)=>{
    const parent=parents?.[lane]
    const code=parent?.code??id+'-'+String(lane+1).padStart(2,'0')
    // Seed from the original label so a replay changes only the affected frame.
    const seed=Array.from(code).reduce((n,c)=>(n*31+c.charCodeAt(0))%251,0)
    const readings=trace.map((level,i)=>Array.from({length:format==='quad'?4:1},(_,copy)=>{
      const donor=1000+seed+i*4+copy
      const signal=level*(.88+(seed%15)/100)+.01*Math.sin(seed+i+copy)
      return {donor,acceptor:Math.round(signal*donor)}
    }))
    if(!parent && lane%8===6) readings[6]=readings[5]
    if(!parent && lane%8===7) readings.fill(readings[0])
    const values=readings.map(row=>row.reduce((v,r)=>v+r.acceptor/r.donor,0)/row.length)
    return {code,lane,values,readings,...inspect(readings),window:parent?'Alternate':'Initial'}
  })
}

function plot(profile,row,original) {
  const x=i=>34+27*i, y=v=>137-109*v
  const points=series=>series.values.map((v,i)=>x(i)+','+y(v)).join(' ')
  const line=points(row)
  const marks=row.values.map((v,i)=>{
    const label='Frame '+(i+1)+' · '+v.toFixed(3)
    return '<circle cx="'+x(i)+'" cy="'+y(v)+'" r="4" stroke="white" stroke-width="1.5"><title>'+label+'</title></circle>'
  })
  return `<svg id="chart" viewBox="0 0 320 170" role="img" aria-label="${profile.name} · ${profile.axis} over 11 synthetic frames">
    <g fill="#56647a" font-size="12">
      <text x="34" y="13">${profile.axis}</text>
      <text x="4" y="32">1.0</text><text x="4" y="87">0.5</text><text x="14" y="141">0</text>
      <g text-anchor="middle"><text x="34" y="160">1</text><text x="169" y="160">Synthetic frame</text><text x="304" y="160">11</text></g>
    </g>
    <path d="M34 28H304M34 82.5H304M34 137H304" stroke="#dfe4ed"/>
    <polygon points="34,137 ${line} 304,137" fill="${profile.color}" fill-opacity=".07"/>
    <polyline points="${line}" fill="none" stroke="${profile.color}" stroke-width="2.5" stroke-linejoin="round"/>
    <g fill="${profile.color}">${marks.join('')}</g>
    ${original?`<circle cx="${x(6)}" cy="${y(original.values[6])}" r="6" stroke="#a44c0d" stroke-width="2" fill="none"/>`:''}
    ${row.qc==='Repeat'?`<rect x="${x(5)-9}" y="${y(row.values[5])-9}" width="45" height="18" rx="9" stroke="#a44c0d" stroke-width="2" fill="none"/>`:''}
  </svg>`
}

export function showExampleResults(run,now,jump) {
  const box=document.getElementById('results')
  const profile=examples[run.workflow]
  const {results,repeat,review}=decisions(run,now)
  const ready=now>=run.ready
  const rows=results.toSorted((a,b)=>a.code.localeCompare(b.code))
  const latest=new Map(rows.map(c=>[c.code,c]))
  const pass=latest.size-repeat.length-review.length
  const summary=latest.size?
    pass+' pass · '+repeat.length+' to repeat · '+review.length+' for review':
    'Each trace has 11 synthetic frames. The software checks for duplicated frames and frozen signals after each plate finishes.'
  box.innerHTML=`<h3>${profile.name} · Signal check</h3><p>${summary}</p>
    ${now<run.end?'<button class="jump">'+(ready?'Run repeats →':'See primary results →')+'</button>':''}
    ${rows.length?'<label>Inspect a synthetic series<select id="curve"></select></label><div id="plot"></div>':''}`
  const button=box.querySelector('.jump')
  if(button) button.onclick=()=>jump(ready)
  if(!rows.length) return
  const select=box.querySelector('#curve')
  const alternate=c=>c.window==='Alternate'
  select.replaceChildren(...rows.map((c,i)=>new Option(
    c.code+' · '+(alternate(c)?'Replay':'Initial')+' · '+c.qc,i)))
  select.selectedIndex=Math.max(0,rows.findIndex(c=>now>=run.end&&rows.some(alternate)?alternate(c):c.qc==='Repeat'))
  select.onchange=()=>{
    const c=rows[select.selectedIndex]
    const original=alternate(c)?rows.find(r=>r.code===c.code&&!alternate(r)):null
    const detail=original?'The ring marks the original value at frame 7.':
      c.qc==='Repeat'?(latest.get(c.code)===c?'This series is eligible for a simulated replay.':'The replay appears next in the list.'):
      c.qc==='Review'?'This trace stays on hold for review.':'The signal is synthetic and unitless.'
    box.querySelector('#plot').innerHTML=plot(profile,c,original)+'<strong>'+c.qc+' · '+c.reason+'</strong><p>'+detail+'</p>'
  }
  select.onchange()
}
