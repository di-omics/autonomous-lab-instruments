import {decisions} from './curves.js'

// Hand-drawn traces for testing the data path. Frame indices are unitless.
// The shared export calls the two numbers donor and acceptor. Here they hold
// a synthetic reference and a signal, irrespective of the simulated workflow.
const examples={
  arrestin:{
    name:'β-arrestin',reader:'PHERAstar FSX',step:'light',axis:'Relative light',color:'#6945bd',
    trace:[.08,.09,.13,.21,.32,.50,.70,.81,.86,.89,.90]
  },
  camp:{
    name:'cAMP',reader:'PHERAstar FSX',step:'ratio',axis:'Signal ratio',color:'#164cdf',
    trace:[.91,.90,.87,.79,.66,.45,.28,.17,.12,.10,.09]
  },
  plasma:{
    name:'Plasma stability',reader:'Agilent 6470B LC-MS',step:'mass',axis:'Relative signal retained',color:'#087768',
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

const x=i=>34+27*i, y=v=>133-105*v
const display=v=>v.toFixed(3)
const replay=r=>r.window==='Alternate'
const elapsed=t=>[Math.floor(t/3600),Math.floor(t/60)%60,t%60].map(n=>String(n).padStart(2,'0')).join(':')

function plot(profile,row,other,flag) {
  const points=series=>series.values.map((v,i)=>x(i)+','+y(v)).join(' ')
  const line=points(row)
  const marks=row.values.map((v,i)=>
    `<circle cx="${x(i)}" cy="${y(v)}" r="4" stroke="white" stroke-width="1.5"><title>Frame ${i+1} · ${display(v)}</title></circle>`)
  // The dashed comparison is only available after the second record finishes.
  const comparison=other?`
    <polyline points="${points(other)}" stroke="#a44c0d" stroke-width="2" stroke-dasharray="4 3" fill="none"/>
    <circle cx="${x(flag)}" cy="${y(other.values[flag])}" r="4" fill="white" stroke="#a44c0d" stroke-width="2"/>`:''
  return `<svg id="chart" viewBox="0 0 320 156" role="img" style="cursor:crosshair;margin:8px 0 0" aria-label="${profile.name} · ${profile.axis} over 11 synthetic frames">
    <g fill="#56647a" font-size="12">
      <text x="34" y="13">${profile.axis}</text>
      <text x="304" y="13" text-anchor="end" fill="${profile.color}" font-weight="600" id="traceValue"></text>
      <text x="4" y="32">1.0</text><text x="4" y="85">0.5</text><text x="14" y="137">0</text>
      <g text-anchor="middle"><text x="34" y="151">1</text><text x="169" y="151">Synthetic frame</text><text x="304" y="151">11</text></g>
    </g>
    <path d="M34 28H304M34 80.5H304M34 133H304" stroke="#dfe4ed"/>
    <polygon points="34,133 ${line} 304,133" fill="${profile.color}" fill-opacity=".07"/>
    <line id="traceCursor" y1="24" y2="133" stroke="${profile.color}" opacity=".5" stroke-dasharray="3 2"/>
    ${comparison}
    <polyline points="${line}" fill="none" stroke="${profile.color}" stroke-width="2.5" stroke-linejoin="round"/>
    <g fill="${profile.color}">${marks.join('')}</g>
    ${!other&&row.qc==='Repeat'?`<rect x="${x(flag-1)-9}" y="${y(row.values[flag])-9}" width="45" height="18" rx="9" stroke="#a44c0d" stroke-width="2" fill="none"/>`:''}
    <circle id="traceFocus" r="6" fill="white" stroke="${profile.color}" stroke-width="3"/>
  </svg>`
}

function inspectRecord(box,run,profile,row,records) {
  const other=records.find(r=>r!==row)
  const packets=row.readings.map(r=>JSON.stringify(r))
  const flag=other?packets.findIndex((v,i)=>v!==JSON.stringify(other.readings[i])):
    packets.findIndex((v,i)=>packets.indexOf(v)!==i)
  const first=flag<0?0:flag
  box.innerHTML=plot(profile,row,other,first)+`
    <input type="range" id="traceFrame" min="1" max="${row.values.length}" value="${first+1}"
      aria-label="Inspect synthetic frame" style="width:89%;margin:0 0 5px 8%;height:24px;accent-color:${profile.color}">
    <div id="traceComparison" style="font-size:12px;font-variant-numeric:tabular-nums;margin-bottom:6px"></div>
    <strong>${row.qc} · ${row.reason}</strong>
    <details style="margin-top:7px">
      <summary>Simulated ${profile.reader} · ${row.plate}</summary>
      <div id="traceSource" style="margin-top:8px;font-variant-numeric:tabular-nums"></div>
    </details>`
  const slider=box.querySelector('#traceFrame')
  const chart=box.querySelector('#chart')
  const time=record=>{
    const plate=run.plates.find(p=>p.id===record.plate)
    return elapsed(plate.events.find(e=>e.key===profile.step).end)
  }
  function showFrame(){
    const i=Number(slider.value)-1
    const text='Frame '+(i+1)+' · '+display(row.values[i])
    chart.querySelector('#traceValue').textContent=text
    chart.querySelector('#traceCursor').setAttribute('transform',`translate(${x(i)},0)`)
    chart.querySelector('#traceFocus').setAttribute('transform',`translate(${x(i)},${y(row.values[i])})`)
    const values=records.map(r=>(replay(r)?'Replay ':'Initial ')+display(r.values[i]))
    slider.setAttribute('aria-valuetext','Frame '+(i+1)+', '+values.join(', '))
    if(other) box.querySelector('#traceComparison').innerHTML=records.map((r,k)=>
      `<b style="color:${r===row?profile.color:'#a44c0d'}">${values[k]}</b>`).join(' → ')
    box.querySelector('#traceSource').innerHTML=records.map(r=>{
      const pairs=r.readings[i].map(p=>p.acceptor+' / '+p.donor)
      return `<div style="margin-top:5px">${replay(r)?'Replay':'Initial'} · ${r.plate} · ${time(r)} elapsed<br>${pairs.join(' · ')}</div>`
    }).join('')+`<div style="margin-top:7px">Frame ${i+1} · Signal / reference. ${row.readings[i].length>1?'The plot averages the four ratios. ':''}Values are synthetic and unitless.</div>`
  }
  slider.oninput=showFrame
  chart.onclick=event=>{
    const point=new DOMPoint(event.clientX,event.clientY).matrixTransform(chart.getScreenCTM().inverse())
    slider.value=1+Math.round((point.x-x(0))/(x(1)-x(0)))
    showFrame()
  }
  showFrame()
}

export function showExampleResults(run,now,jump) {
  const box=document.getElementById('results')
  const profile=examples[run.workflow]
  const {results,repeat,review}=decisions(run,now)
  const ready=now>=run.ready
  const rows=results.toSorted((a,b)=>a.code.localeCompare(b.code))
  const total=new Set(rows.map(c=>c.code)).size
  const pass=total-repeat.length-review.length
  const summary=total?
    pass+' pass · '+repeat.length+' to repeat · '+review.length+' for review':
    'Each trace has 11 synthetic frames. The software checks for duplicated frames and frozen signals after each plate finishes.'
  box.innerHTML=`<h3>${profile.name} · Signal check</h3><p>${summary}</p>
    ${now<run.end?'<button class="jump">'+(ready?'Run repeats →':'See primary results →')+'</button>':''}
    ${rows.length?'<select id="curve" aria-label="Inspect a synthetic series"></select><div id="plot"></div>':''}`
  const button=box.querySelector('.jump')
  if(button) button.onclick=()=>jump(ready)
  if(!rows.length) return
  const select=box.querySelector('#curve')
  select.replaceChildren(...rows.map((c,i)=>new Option(
    c.code+' · '+(replay(c)?'Replay':'Initial')+' · '+c.qc,i)))
  rows.forEach((c,i)=>Object.assign(select.options[i].dataset,{code:c.code,plate:c.plate}))
  const latest=rows.findIndex(replay)
  select.selectedIndex=latest>=0?latest:Math.max(0,rows.findIndex(c=>c.qc==='Repeat'))
  select.onchange=()=>{
    const row=rows[select.selectedIndex]
    inspectRecord(box.querySelector('#plot'),run,profile,row,rows.filter(r=>r.code===row.code))
  }
  select.onchange()
}
