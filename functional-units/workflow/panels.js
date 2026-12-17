import {mapping,decisions} from './curves.js'
import {showExampleResults} from './examples.js'
const $=id=>document.getElementById(id)
export function plateMap(run,plate,s) {
  const ip=run.workflow==='ipone'
  const format=run.format, cols=format==='96'?12:24, step=336/cols
  const reps=format==='quad'?4:1
  const select=$('lane')
  if (select.dataset.plate!==plate.id+run.workflow || select.options.length!==plate.data.length) {
    select.dataset.plate=plate.id+run.workflow
    select.replaceChildren(...plate.data.map(c=>new Option(c.code,c.lane)))
  }
  const lane=Number(select.value)
  const map=(x,r)=>mapping(format,lane,x,r)
  const first=map(0,0), last=map(10,0)
  const dest=Array.from({length:reps},(_,r)=>map(0,r).well+'–'+map(10,r).well)
  $('mapTitle').textContent=plate.id+' · '+cols*cols*2/3+' wells'
  $('mapInfo').textContent=(format==='quad'?'One source, four interleaved copies. ':format==='384'?'Four interleaved 96-well sources. ':'One 96-well source. ')+plate.data.length+' series of 11 points.'
  $('wellInfo').textContent=first.source+'–'+last.source.split(' · ')[1]+' → '+dest.join(', ')+'.'
  if(!ip){
    $('mapInfo').textContent=plate.data.length+' synthetic records · 11 frames each · '+reps+' '+(reps===1?'copy':'copies')+'.'
    $('wellInfo').textContent=plate.data[lane].code+' → '+dest.join(', ')+'. Positions index the data display only.'
  }
  const cells=Array(cols*cols*2/3).fill(null)
  for (const c of plate.data) for(let x=0;x<12;x++) for(let r=0;r<reps;r++) {
    const pos=mapping(format,c.lane,x,r)
    cells[pos.index]={...pos,x,c}
  }
  const dose=plate.events.find(e=>['dose','frames','attach'].includes(e.key))
  const filled=clamp((s.event.start+s.progress*(s.event.end-s.event.start)-dose.start)/(dose.end-dose.start))
  const dots=cells.map((p,i)=>{
    const col=i%cols, row=Math.floor(i/cols)
    const x=18+step*(col+.5), y=18+step*(row+.5)
    let color='#f0f3f8', label='Unused'
    if (p) {
      const active=p.x<11
      const shade=p.x/10, blue='rgb('+[200-177*shade,220-144*shade,255-33*shade].join(',')+')'
      color=!active?'#9dacc2':p.x<Math.floor(filled*11)?blue:'#e0e9f9'
      if (s.event.key==='wash' && active) color='#e0f6f2'
      if (s.event.key==='buffer' && active) color='#d3eff7'
      label=p.well+' · '+(active?p.c.code+' · point '+(p.x+1):'Reserved')
    }
    return '<circle cx="'+x+'" cy="'+y+'" r="'+step*.36+'" fill="'+color+'" stroke="'+(p?.c.lane===lane?'#16294c':'none')+'" stroke-width="1.5"><title>'+label+'</title></circle>'
  })
  const tag=(x,y,t)=>'<text x="'+x+'" y="'+y+'" font-size="9" fill="#526277" text-anchor="middle">'+t+'</text>'
  for(let c=0;c<cols;c++) dots.push(tag(18+step*(c+.5),12,c+1))
  for(let r=0;r<cols*2/3;r++) dots.push(tag(8,21+step*(r+.5),String.fromCharCode(65+r)))
  $('wells').innerHTML=dots.join('')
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
  const top=sorted.find(c=>stability.includes(c.code))||sorted[0]
  box.innerHTML='<h3>'+(initial.length?initial.length+' synthetic curves':'Awaiting the reader')+'</h3>'+
    (initial.length?'<p>'+initial.filter(c=>c.qc==='Pass').length+' initial fits · '+review.length+' for review · '+(refit?refit+' refitted':repeat.length+' to repeat')+'</p>':
      '<p>After the read, inspect each 11-point curve, its fitted midpoint and the quality decision.</p>')+
    (stability.length?'<div class="queue"><strong>Stability queue</strong><br>'+stability.join(' · ')+'</div>':'')+
    (!finished?'<button class="jump">'+(ready?'Run repeats →':'See primary results →')+'</button>':'')+
    (top?'<label>Inspect a synthetic series<select id="curve"></select></label><div id="plot"></div>':'')
  if(!finished) box.querySelector('.jump').onclick=()=>jump(ready)
  if (!top) return
  const choice=$('curve')
  choice.replaceChildren(...sorted.map((c,i)=>new Option(c.code+' · '+(c.window==='Alternate'?'Refit · ':'')+c.qc,i)))
  choice.value=String(sorted.indexOf(top))
  choice.onchange=()=>{
    const c=sorted[Number(choice.value)]
    $('plot').innerHTML=chart(results.filter(r=>r.plate===c.plate),c)+
      '<strong>'+(c.reason||'Midpoint '+(c.mid+1).toFixed(2)+' · RMS '+c.rms.toFixed(3))+'</strong>'+
      '<p>'+ (c.window==='Alternate'?'Refit on a different, unranked scale.':c.qc==='Review'?'Excluded from ranking.':c.qc==='Repeat'?'Original window. Trace retained for comparison.':'Lower midpoints rank first within the initial window.')+
      ' Values are synthetic and unitless.</p>'
  }
  choice.onchange()
}
