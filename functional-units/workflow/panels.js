import {decisions} from './curves.js'
import {showExampleResults} from './examples.js'
const $=id=>document.getElementById(id)
export function plateMap(run,plate,s,layout,reset=false) {
  const ip=run.workflow==='ipone'
  const cols=run.format==='96'?12:24, step=336/cols
  const reps=run.format==='quad'?4:1
  const select=$('lane'), pick=$('wellSelect')
  if (select.dataset.plate!==plate.id+run.workflow || select.options.length!==plate.data.length) {
    select.dataset.plate=plate.id+run.workflow
    select.replaceChildren(...plate.data.map(c=>new Option(c.code,c.lane)))
    reset=true
  }
  const lane=Number(select.value)
  const code=plate.data[lane].code
  const series=layout.wells.filter(w=>w.code===code)
  const first=series[0],last=series.find(w=>w.point===11 && w.copy===1)
  const dest=Array.from({length:reps},(_,r)=>{
    const copy=series.filter(w=>w.copy===r+1 && w.point)
    return copy[0].well+'–'+copy.at(-1).well
  })
  $('mapTitle').textContent=plate.id+' · '+cols*cols*2/3+' wells'
  $('mapInfo').textContent=plate.data.length+' '+(ip?'series of 11 points':'synthetic records of 11 frames')+' · '+reps+' '+(reps===1?'copy':'copies')+' · '+layout.reserved+' reserved'
  $('wellInfo').textContent=(ip?first.source+'–'+last.source.split(' · ')[1]:code)+' → '+dest.join(', ')+'.'+(ip?'':' Positions index the data display only.')
  $('volumes').innerHTML='<span>Mock volume<strong>'+layout.volume_uL+' µL / well</strong></span><span>Occupied<strong>'+layout.occupied+'</strong></span><span>Plate total<strong>'+layout.total_uL.toLocaleString('en-US')+' µL</strong></span>'
  const previous=pick.value
  if(pick.dataset.series!==code+run.format+plate.id){
    pick.replaceChildren(...series.map(w=>new Option(w.well,w.well)))
    pick.dataset.series=code+run.format+plate.id
    reset=true
  }
  const selected=!reset && series.find(w=>w.well===previous) || first
  pick.value=selected.well
  $('seeWell').hidden=!selected.point
  $('wellVolume').textContent=selected.point?selected.volume_uL+' µL · Copy '+selected.copy:'Reserved · 0 µL'
  $('wellDetail').textContent=selected.point?(selected.source||code)+' · '+(ip?'Point ':'Frame ')+selected.point+' of 11 → '+plate.id+' · '+selected.well:'Reserved positions are excluded from totals.'
  const cells=Array(cols*cols*2/3).fill(null)
  for(const w of layout.wells) cells[w.index]=w
  const dose=plate.events.find(e=>['dose','frames','attach'].includes(e.key))
  const filled=clamp((s.event.start+s.progress*(s.event.end-s.event.start)-dose.start)/(dose.end-dose.start))
  const dots=cells.map((p,i)=>{
    const col=i%cols, row=Math.floor(i/cols)
    const x=18+step*(col+.5), y=18+step*(row+.5)
    let color='#f0f3f8', label='Unused',attrs=''
    if (p) {
      const shade=(p.point-1)/10, blue='rgb('+[200-177*shade,220-144*shade,255-33*shade].join(',')+')'
      color=!p.point?'#9dacc2':p.point<=Math.floor(filled*11)?blue:'#e0e9f9'
      if (s.event.key==='wash' && p.point) color='#e0f6f2'
      if (s.event.key==='buffer' && p.point) color='#d3eff7'
      label=p.well+' · '+(p.point?p.code+' · '+(ip?'point ':'frame ')+p.point+' · '+p.volume_uL+' µL mock':'Reserved')
      attrs=' data-index="'+i+'"'
    }
    const stroke=p===selected?'#ed7519':p?.code===code?'#16294c':'none'
    return '<circle cx="'+x+'" cy="'+y+'" r="'+step*.36+'" fill="'+color+'" stroke="'+stroke+'" stroke-width="'+(p===selected?2.8:1.5)+'"'+attrs+'><title>'+label+'</title></circle>'
  })
  const tag=(x,y,t)=>'<text x="'+x+'" y="'+y+'" font-size="9" fill="#526277" text-anchor="middle">'+t+'</text>'
  for(let c=0;c<cols;c++) dots.push(tag(18+step*(c+.5),12,c+1))
  for(let r=0;r<cols*2/3;r++) dots.push(tag(8,21+step*(r+.5),String.fromCharCode(65+r)))
  $('wells').innerHTML=dots.join('')
  pick.onchange=()=>plateMap(run,plate,s,layout)
  $('wells').onclick=event=>{
    const w=cells[event.target.dataset.index]
    if(!w) return
    if(w.code!==code){
      select.value=String(plate.data.findIndex(c=>c.code===w.code))
      select.onchange()
    }
    pick.value=w.well
    pick.onchange()
  }
}

function chart(all,c) {
  const X=x=>29+26*x, Y=y=>142-y*114
  const points=a=>a.map((y,x)=>X(x)+','+Y(y)).join(' ')
  const lines=all.map(row=>'<polyline points="'+points(row.values)+'" fill="none" stroke="#cdd8ed" stroke-width="1"/>')
  if (c.qc==='Pass') {
    const fit=Array.from({length:101},(_,i)=>X(i/10)+','+Y(1/(1+Math.exp((i/10-c.mid)*c.slope))))
    lines.push('<polyline points="'+fit.join(' ')+'" fill="none" stroke="#164cdf" stroke-width="2.5"/>')
  }
  return '<svg id="chart" viewBox="0 0 310 183" role="img" aria-label="Normalized synthetic signal for 11 points of '+c.code+'">'+
    '<g fill="#56647a" font-size="11"><text x="28" y="12">Normalized ratio</text><text x="2" y="32">1.0</text><text x="2" y="89">0.5</text><text x="11" y="146">0</text><text x="25" y="165">1</text><text x="113" y="165">Dose level</text><text x="281" y="165">11</text></g>'+
    '<path d="M28 28H290M28 85H290M28 142H290" stroke="#e2e7ee"/>'+lines.join('')+
    c.values.map((y,x)=>'<circle cx="'+X(x)+'" cy="'+Y(y)+'" r="3.8" fill="#164cdf" stroke="white"/>').join('')+'</svg>'
}

export function showResults(run,now,jump) {
  if(run.workflow!=='ipone') return showExampleResults(run,now,jump)
  const box=$('results')
  const {results,stability,review,repeat}=decisions(run,now)
  const finished=now>=run.end, ready=now>=run.ready
  const initial=results.filter(c=>c.window==='Initial')
  const refit=results.length-initial.length
  const sorted=results.toSorted((a,b)=>(a.mid??99)-(b.mid??99))
  const list=ready?run.proposal.shortlist:[]
  const tied=list.length?initial.filter(c=>c.mid+1===list[0].midpoint).length:0
  const top=sorted.find(c=>stability.includes(c.code))||sorted[0]
  box.innerHTML='<h3>'+(initial.length?initial.length+' synthetic curves':'Awaiting the reader')+'</h3>'+
    (initial.length?'<p>'+initial.filter(c=>c.qc==='Pass').length+' initial fits · '+review.length+' for review · '+(refit?refit+' refitted':repeat.length+' to repeat')+'</p>':
      '<p>After the read, inspect each 11-point curve, its fitted midpoint and the quality decision.</p>')+
    (list.length?'<div class="queue" id="ranking"><strong>Agent shortlist · Initial fits</strong>'+
      list.map((r,i)=>'<button data-candidate="'+r.code+'"><span>'+r.code+'</span><b>'+r.midpoint.toFixed(2)+'</b></button>').join('')+
      '<small>'+(tied>1?tied+' share the lowest midpoint. ':'Lowest midpoint first. ')+'Synthetic levels, no concentration scale.</small></div>'+
      '<div class="reviewChoices"><button id="seeRepeat">Inspect replay candidate</button><button id="seeHold">Inspect hold</button></div>':'')+
    (!finished?'<button class="jump">'+(ready?'Run repeats →':'See primary results →')+'</button>':'')+
    (top?'<label>Inspect a synthetic series<select id="curve"></select></label><div id="plot"></div>':'')
  if(!finished) box.querySelector('.jump').onclick=()=>jump(ready)
  if (!top) return
  const choice=$('curve')
  choice.replaceChildren(...sorted.map((c,i)=>new Option(c.code+' · '+(c.window==='Alternate'?'Refit · ':'')+c.qc,i)))
  sorted.forEach((c,i)=>Object.assign(choice.options[i].dataset,{code:c.code,plate:c.plate}))
  if(list.length){
    function inspect(code){
      choice.value=String(sorted.findIndex(c=>c.code===code&&c.window==='Initial'))
      choice.onchange()
      $('plot').scrollIntoView({block:'nearest'})
    }
    for(const b of $('ranking').querySelectorAll('button')) b.onclick=()=>inspect(b.dataset.candidate)
    $('seeRepeat').onclick=()=>inspect(run.proposal.replay[0])
    $('seeHold').onclick=()=>inspect(run.proposal.hold[0])
  }
  choice.value=String(sorted.indexOf(top))
  choice.onchange=()=>{
    const c=sorted[Number(choice.value)]
    const alternate=c.window==='Initial'&&results.find(r=>r.code===c.code&&r.window==='Alternate')
    const action=c.qc==='Review'?'Hold for a scientist · Excluded from replay.':
      c.qc==='Repeat'?(alternate?'Replay complete. The refit uses a separate scale.':
      run.revision==='declined'?'Replay declined. The original trace is preserved.':
      run.revision==='approved'?'R01 scheduled on a separate synthetic scale.':
      'Propose a replay on a separate synthetic scale. Approval required.'):''
    $('plot').innerHTML=chart(results.filter(r=>r.plate===c.plate),c)+
      '<strong>'+(c.reason||'Midpoint '+(c.mid+1).toFixed(2)+' · RMS '+c.rms.toFixed(3))+'</strong>'+
      '<p>'+ (action||(c.window==='Alternate'?'Refit on a different, unranked scale.':'Lower midpoints rank first within the initial window.'))+
      ' Values are synthetic and unitless.</p>'
  }
  choice.onchange()
}
