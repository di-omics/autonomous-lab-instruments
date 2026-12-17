import {modes, names, workflows} from './model.js'
import {declined, ref} from './protocol.js'
import {labels as stationLabels} from './stations.js'

// The download is a static view of the same run and plan as the inspector.
// Keep the elapsed clock unbounded so an overnight booking never wraps at 24 h.
const esc=value=>String(value).replace(/[&<>"']/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]))
const clock=s=>[Math.floor(s/3600),Math.floor(s/60)%60,s%60].map(n=>String(n).padStart(2,'0')).join(':')
const decisions={pending:'Awaiting review',approved:'Replay approved',declined:'Replay declined',projected:'Projected replay'}
const colors={Pass:'#164cdf',Repeat:'#b45509',Review:'#8348ac',Reserved:'#53647c',Unused:'#eff3f9'}

function wellMap(plate,layout,size){
  const cols=size===96?12:24, rows=size/cols
  const byIndex=new Map(layout.wells.map(w=>[w.index,w]))
  const traces=new Map(plate.data.map(c=>[c.code,c.qc]))
  const labels=(n,axis)=>Array.from({length:n},(_,i)=>{
    const pos=(i+1)*16
    return axis==='x'?`<text x="${pos}" y="2">${i+1}</text>`:
      `<text x="1" y="${pos+3}">${String.fromCharCode(65+i)}</text>`
  }).join('')
  const dots=Array.from({length:size},(_,i)=>{
    const x=(i%cols+1)*16, y=(Math.floor(i/cols)+1)*16
    const w=byIndex.get(i)
    const status=!w?'Unused':w.point===null?'Reserved':traces.get(w.code)
    const label=!w?'Unused':w.point===null?w.well+' · Reserved':
      [w.well,w.code,status,'Point '+w.point,'Copy '+w.copy,w.source,'Mock '+w.volume_uL+' µL'].filter(Boolean).join(' · ')
    const mark={Repeat:'↻',Review:'!',Reserved:'R'}[status]
    return `<g><title>${esc(label)}</title><circle cx="${x}" cy="${y}" r="6.5" fill="${colors[status]}"${w?'':' stroke="#c7d0df"'}/>
      ${mark?`<text x="${x}" y="${y+3}" fill="white" font-weight="bold">${mark}</text>`:''}</g>`
  }).join('')
  return `<svg viewBox="-6 -7 ${cols*16+31} ${rows*16+22}" role="img" aria-label="${esc(plate.id)} simulated well map"
    text-anchor="middle" font-size="9" fill="#43516b">${labels(cols,'x')}${labels(rows,'y')}${dots}</svg>`
}

function plateSummary(plate,layout,size){
  const states=['Pass','Repeat','Review'].map(qc=>{
    const count=plate.data.filter(c=>c.qc===qc).length
    return `<span><b style="color:${colors[qc]}">${count}</b> ${qc}</span>`
  }).join('')
  const exceptions=['Repeat','Review'].map(qc=>{
    const codes=plate.data.filter(c=>c.qc===qc).map(c=>esc(c.code))
    return codes.length?`<p><strong>${qc}</strong> · ${codes.join(', ')}</p>`:''
  }).join('')
  return `<div class="map">
    ${wellMap(plate,layout,size)}
    <div><h3>Mock outcomes · ${plate.data.length} traces</h3>
      <div class="counts">${states}</div>
      <p>${layout.occupied} occupied · ${layout.reserved} reserved · ${size-layout.wells.length} unused</p>
      <p>${layout.occupied} × ${layout.volume_uL} µL = <strong>${layout.total_uL} µL</strong> mock volume</p>
      <p class="legend">● Pass　↻ Repeat　! Review　R Reserved　○ Unused</p>
      ${plate.repeat?`<p><strong>Replay IDs</strong> · ${plate.data.map(c=>esc(c.code)).join(', ')}</p>`:''}
      ${exceptions}
    </div></div>`
}

function bookings(steps){
  const rows=steps.map(s=>{
    const recipient=names[s.device]??s.device
    const detail=s.target?esc(s.source)+' → '+esc(s.target):esc(s.reply)
    const after=s.after.length?s.after.map(esc).join(', '):'Start'
    return `<tr${declined(s)?' class="delay"':''}>
      <th scope="row"><code>${esc(ref(s))}</code><small>${esc(recipient)}</small></th>
      <td><code>${esc(s.action)}()</code><small>${detail}</small></td>
      <td>${clock(s.start)}</td><td>${clock(s.end)}</td><td>${clock(s.end-s.start)}</td>
      <td>${after}</td></tr>`
  }).join('')
  return `<div class="scroll"><table class="steps" aria-label="Simulated protocol">
    <thead><tr><th>Step / station</th><th>Handler / handoff or reply</th><th>Start</th><th>End</th><th>Duration</th><th>Depends on</th></tr></thead>
    <tbody>${rows}</tbody></table></div>`
}

function volumes(plates,layouts,size){
  const sum=field=>plates.reduce((n,p)=>n+layouts[p.id][field],0)
  const rows=plates.map(p=>{
    const l=layouts[p.id]
    return `<tr><th scope="row"><a href="#${esc(p.id)}">${esc(p.id)}</a> · ${p.repeat?'Replay':'Primary'}</th>
      <td>${l.occupied}</td><td>${l.reserved}</td><td>${size-l.wells.length}</td>
      <td>${l.volume_uL}</td><td>${l.total_uL}</td></tr>`
  }).join('')
  return `<div class="scroll"><table class="volumes" aria-label="Illustrative volumes">
    <thead><tr><th>Plate</th><th>Occupied</th><th>Reserved</th><th>Unused</th><th>µL / occupied well</th><th>Total µL</th></tr></thead>
    <tbody>${rows}</tbody>
    <tfoot><tr><th scope="row">All plates</th><td>${sum('occupied')}</td><td>${sum('reserved')}</td>
      <td>${size*plates.length-sum('occupied')-sum('reserved')}</td><td></td><td>${sum('total_uL')}</td></tr></tfoot>
    </table></div>`
}

export function reportHTML(run,plan){
  const {plates,workflow,proposal,revision,format,scenario}=run
  const {instruments,steps,layouts}=plan
  const assay=workflows[workflow], size=format==='96'?96:384
  const mode=workflow==='plasma'&&scenario==='delay'?'LC-MS busy':modes[scenario]
  const replay=plates.find(p=>p.repeat)
  const passed=replay?.data.filter(c=>c.qc==='Pass').length
  const fault=proposal.reservation
  const handoffs=steps.filter(s=>s.target).length
  const stats=[[plates.length,'Scheduled plates'],[steps.length,'Steps'],[handoffs,'Handoffs'],[clock(run.end),'Elapsed · h:m:s']]
  const reports=plates.map((p,i)=>{
    const entries=steps.filter(s=>s.plate===p.id)
    return `<section id="${esc(p.id)}">
      <div class="line"><strong>OpenRSI　/　${esc(assay.name)}</strong><span>Simulation only · ${i+1} of ${plates.length}</span></div>
      <div class="heading"><h2>${esc(p.id)} · ${p.repeat?'Software replay':'Primary plate'}</h2>
        <p>${clock(p.start)} → ${clock(p.end)} · ${clock(p.end-p.start)} elapsed</p></div>
      ${plateSummary(p,layouts[p.id],size)}
      <div class="heading"><h3>Simulated protocol · ${entries.length} steps</h3><p>Elapsed time from run start · hh:mm:ss</p></div>
      ${bookings(entries)}
      <footer>Simulated bookings can overlap. All handoffs use virtual positions. <a href="#summary">Return to summary</a></footer>
    </section>`
  }).join('')
  // Only reuse the site's official mark when the preview already embeds it.
  const src=globalThis.document?.querySelector('nav .brand img')?.getAttribute('src')??''
  const icon=globalThis.document?.querySelector('link[rel="icon"]')?.getAttribute('href')??''
  const embedded=/^data:image\/svg\+xml;base64,[A-Za-z0-9+/=]+$/
  const logo=embedded.test(src)?`<img alt="" width="23" height="23" src="${src}">`:''
  return `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:">
${embedded.test(icon)?`<link rel="icon" href="${icon}">`:''}
<title>${esc(assay.name)} · Simulated run · OpenRSI</title><style>${style}</style></head>
<body><main><section id="summary">
  <div class="line"><strong>${logo}OpenRSI　/　Workcell</strong><span>Simulation only</span></div>
  <h1>${esc(assay.name)}</h1>
  <p>${esc(assay.readout)} · ${size} wells${format==='quad'?' · four copies':''} · ${esc(mode)}</p>
  <div class="stats">${stats.map(([value,label])=>`<div><b>${value}</b>${label}</div>`).join('')}</div>
  <h2>Scheduled instruments</h2>
  <div class="stations">${instruments.map(id=>`<span>${esc(stationLabels[id]??names[id]??id)}</span>`).join('')}</div>
  <h2>Mock volume accounting</h2>
  <p>Every occupied well uses the same illustrative volume across all assays. Reserved and unused wells count as zero.</p>
  ${volumes(plates,layouts,size)}
  <h2>Software review</h2>
  <div class="review">
    <h3>${esc(decisions[revision]??revision)} · ${clock(run.ready)}</h3>
    <p>${proposal.observed} primary traces · ${proposal.pass.length} pass · ${proposal.replay.length} repeat · ${proposal.hold.length} held for review</p>
    ${proposal.shortlist.length?`<p>Initial fits by synthetic midpoint · ${proposal.shortlist.map(c=>esc(c.code)+' ('+c.midpoint.toFixed(2)+')').join(' · ')}</p>`:''}
    <p>Proposed rule · ${esc(proposal.rule)}. Held traces stay outside the replay.</p>
    ${replay?`<p>${esc(replay.id)} · ${passed} of ${replay.data.length} replayed traces pass at ${clock(replay.end)}.</p>`:''}
    ${fault?`<p>${esc(fault.reply)} · ${clock(fault.seconds)} simulated wait</p>`:''}
  </div>
  <footer>This report shows the complete synthetic schedule and mock outcomes. No physical instruments ran. The times and volumes serve only to illustrate the simulation.</footer>
</section>${reports}</main></body></html>`
}


const style=`
:root{font:15px/1.44 -apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;color:#152033;background:#f4f7fc;font-variant-numeric:tabular-nums}
*{box-sizing:border-box}
body,h1,h2,h3,p{margin:0}
main{max-width:980px;margin:auto;padding:22px 14px}
section{background:white;padding:clamp(16px,4vw,40px);margin-bottom:20px;border:1px solid #dce4ee;border-radius:18px}
.line,.heading,.line strong,.stations,.counts{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.line,.heading{justify-content:space-between}
.line{border-bottom:1px solid #dce4ee;padding-bottom:14px}
.line span{font-size:.75rem;color:#164cdf;font-weight:700;text-transform:uppercase;letter-spacing:.07em}
a{color:#164cdf;text-underline-offset:3px}
h1{font-size:clamp(2.1rem,5vw,3.3rem);line-height:1.08;margin:24px 0 8px;letter-spacing:-.045em}
h2{font-size:1.3rem;letter-spacing:-.025em;margin:23px 0 9px}
h3{font-size:1rem}
p,footer,.stats,small{color:#56647a}
p{font-size:.94rem}
.stats{display:grid;grid-template-columns:repeat(4,1fr);padding:18px 22px;background:#f1f5ff;border-radius:12px;gap:14px;margin-top:22px;font-size:.87rem}
.stats b{display:block;color:#164cdf;font-size:1.7rem;letter-spacing:-.03em}
.stations span{border:1px solid #d3ddea;border-radius:20px;padding:5px 12px;font-size:.9rem}
.review{background:#f4f7fc;border-radius:10px;padding:14px 18px}
.review p,.map p{margin-top:6px}
.scroll{overflow:auto;margin-top:10px}
table{text-align:left;border-collapse:collapse;font-size:.85rem;width:100%;min-width:640px}
td,th{border-bottom:1px solid #dce4ee;padding:9px 7px}
thead th,tfoot{background:#f3f6fb;color:#41536d;font-weight:650}
.volumes :is(td,th):not(:first-child){text-align:right}
.steps{min-width:766px}
.steps td:last-child{max-width:130px}
.steps td:nth-child(n+3):nth-child(-n+5){white-space:nowrap}
code{font-size:.96em}
small{display:block;font-size:.95em}
.delay{color:#9a4300;background:#fff8ee}
.heading{margin-top:18px;align-items:baseline}
.heading h2{margin:0}
.map{display:grid;grid-template-columns:46% 1fr;align-items:center;gap:3%;margin-top:14px;border:1px solid #dce4ee;border-radius:12px;padding:14px}
.map svg{display:block;width:100%}
.map p{font-size:.84rem}
.counts{font-size:.9rem;gap:16px}
.counts b{font-size:1.42rem}
p.legend{color:#152033;font-size:.78rem}
footer{margin-top:20px;border-top:1px solid #dce4ee;padding-top:14px;font-size:.86rem}
footer a{float:right}
@media screen and (max-width:850px){
  table,.steps,tbody,tfoot{display:block;min-width:0}
  thead{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
  tr{display:grid;grid-template-columns:repeat(3,1fr);border-top:1px solid #dce4ee;padding:8px 0}
  td,th{padding:4px;border:0}
  .volumes :is(td,th):not(:first-child){text-align:left}
  .steps th{grid-column:1}
  .steps td:nth-child(2){grid-column:span 2;overflow-wrap:anywhere}
  .steps td:last-child{grid-column:1/-1;max-width:none}
  td:before{display:block;color:#56647a;font-size:.73rem}
  .steps td:nth-child(3):before{content:"Start"}
  .steps td:nth-child(4):before{content:"End"}
  .steps td:nth-child(5):before{content:"Duration"}
  .steps td:last-child:before{content:"Depends on · ";display:inline}
  .volumes td:nth-child(2):before{content:"Occupied"}
  .volumes td:nth-child(3):before{content:"Reserved"}
  .volumes td:nth-child(4):before{content:"Unused"}
  .volumes tbody td:nth-child(5):before{content:"µL / occupied"}
  .volumes td:nth-child(6):before{content:"Total µL"}
}
@media screen and (max-width:720px){
  main{padding:8px}
  .line{font-size:.9rem}
  .line span{font-size:.68rem}
  .stats{grid-template-columns:repeat(2,1fr);padding:12px}
  .map{display:block;padding:10px}
  .map svg{margin-bottom:12px}
  footer a{float:none;display:block}
}
@page{size:A4 portrait;margin:12mm}
@media print{
  :root{font-size:13px;background:white;print-color-adjust:exact;-webkit-print-color-adjust:exact}
  main,section{padding:0;margin:0;border:0;max-width:none}
  section+section{break-before:page}
  .line{padding-bottom:8px}
  .heading{margin-top:9px}
  .map{padding:9px;margin-top:9px;grid-template-columns:43% 1fr}
  .scroll{overflow:visible;margin-top:6px}
  table,.steps{min-width:0}
  .steps td,.steps th{padding:4px 5px;line-height:1.16;font-size:10.6px}
  .steps td:last-child{max-width:91px}
  tr{break-inside:avoid}
  thead{display:table-header-group}
  footer{margin-top:10px;padding-top:8px}
  footer a{display:none}
  a{text-decoration:none}
}
`
