// Standalone visual review. Only static page assets are fetched. No hardware or model is connected.
(()=>{
const $=id=>document.getElementById(id)
const els=sel=>[...document.querySelectorAll(sel)]
const esc=s=>String(s??'Unavailable').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const cams=[['room','Room','Full workcell'],['pair','YAMs','Both arms'],['deck','Deck','Hamilton STAR'],['reader','Reader','Plate reader'],['light','Lights','Arm indicator']]
const link={whelix:'room',el406:'lid',liconic:'incubator',king:'across',star:'deck',fire:'across',vario:'reader',sh800:'sorter',a24:'source',q7:'quant',tape:'readout',qx:'drop',rail:'pair'}
const cameraByStep=['room','reader','deck','pair','across']
const values=['Idle','Running','Attention','Fault']
const next=['Compare reports','See the first call','Read the critique','Check the source','Start again']
const pad=n=>String(n).padStart(2,'0')
let film=false, running=false, tick=0, progress=0, start=0, lastFrame=-1
let at=0,choice=2,look=1,selected='room',state=1,playing=false,timeout=0,available=false
let data=story.snapshot(0)
let active=-1
const instruments=['quant','drop','source','sorter','reader']
function inspect(k,move=true){
 if(at!==0||!story.readouts[k])return
 const r=story.readouts[k]
 active=k;pause()
 if(move&&available)renderCamera(instruments[k],r.source)
 els('[data-review]').forEach(b=>b.setAttribute('aria-pressed',String(Number(b.dataset.review)===k)))
 $('focuscopy').innerHTML=note(r.id+' · '+r.source,r.reason)
}
const layouts=['rail','mobile']
const externalView=()=>location.hash.slice(1)
const staticRoom=$('flat').getAttribute('src')
let transport=externalView()==='mobile'?'mobile':'rail'
function platformDisplay(){
 const mobile=transport==='mobile'
 $('platform').title=mobile?'Illustrative mobile lift and base':'Illustrative fixed rail'
 els('[data-platform]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.platform===transport))
 $('studio').setAttribute('aria-label',mobile?'Two YAM arms on a mobile lift in a simulated workcell':'Two YAM arms on a horizontal rail in a simulated workcell')
 document.body.dataset.platform=transport
 if(!available){
   $('flat').src=mobile?$('flat').dataset.mobile:staticRoom
   $('flat').alt=mobile?'Two YAM arms on a mobile base. Concept rendering.':'Simulated room with two YAM arms on a fixed rail.'
   $('vname').textContent=mobile?'I2RT mobile concept':'Full workcell'
 }else window.chamber.transport(transport)
}
function pickPlatform(n,anchor=true){
 if(!layouts.includes(n))return
 if(film){
   const resume=running
   stopFilm()
   transport=n;platformDisplay()
   paintFilm(progress)
   if(resume)runFilm()
   if(anchor)historyForLayout(n)
   return
 }
 pause();transport=n;platformDisplay()
 if(available)renderCamera(selected)
 if(anchor){try{historyForLayout(n)}catch(_){/* Optional URL fragment. */}}
}
function historyForLayout(n){window.history.replaceState(null,'','#'+n)}
window.addEventListener('hashchange',()=>{if(layouts.includes(externalView())){pickPlatform(externalView(),false);if(!film)renderCamera('pair')}})
const row=(label,value)=>'<div class="fact"><dt>'+esc(label)+'</dt><dd>'+esc(value)+'</dd></div>'
const mono=s=>'<span class="mono">'+esc(s)+'</span>'
const block=(title,text)=>'<h2>'+esc(title)+'</h2><p>'+esc(text)+'</p>'
const facts=(...rows)=>'<dl>'+rows.map(r=>row(...r)).join('')+'</dl>'
const note=(title,text)=>'<div class="note"><small>'+esc(title)+'</small><p>'+esc(text)+'</p></div>'
const chapterButtons=story.chapters.map((name,i)=>'<button data-step="'+i+'"><i></i><span>'+pad(i+1)+'</span> '+name+'</button>')
$('chapters').innerHTML=chapterButtons.join('')
$('views').innerHTML=cams.map(([key,name])=>'<button data-lens="'+key+'">'+name+'</button>').join('')
$('stage').insertAdjacentHTML('beforeend','<div id="lamps" hidden><div id="lamptype" role="group" aria-label="Illustrative indicator"><button data-lens="light">YAM</button><button data-lens="lamp">Reader</button></div><div id="lightset" role="group" aria-label="Light example">'+values.map((v,i)=>'<button data-state="'+i+'">'+v+'</button>').join('')+'</div></div>')
function renderCamera(name,detail){
 if(!available)return
 if(film)closeFilm(false)
 selected=name
 const lamp=name==='lamp'||name==='light'
 const dual=['pair','arm','chassis'].includes(name)
 const rigNames=transport==='mobile'?{across:'Mobile concept',pair:'I2RT mobile concept',arm:'Two YAM arms',chassis:'FLOW-style base'}:{pair:'YAMs on rail',arm:'YAM on rail',chassis:'Rail carriage'}
 const cam=cams.findIndex(c=>c[0]===name)
 $('vname').textContent=detail||rigNames[name]||cams[cam]?.[2]||({lamp:'Reader indicator',across:'Rail overview',lid:'EL406',sorter:'SH800S',source:'AVITI24',readout:'Readout bank',quant:'QuantStudio 7 Pro',drop:'QX600',incubator:'LiCONiC'})[name]||'Detail'
 $('vnum').textContent=cam>=0?pad(cam+1)+' / ':''
 $('lamps').hidden=!lamp
 $('hint').hidden=lamp||dual
 $('detailView').hidden=!dual
 els('[data-lens]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.lens===name||(dual&&b.parentElement.id==='views'&&b.dataset.lens==='pair')||(lamp&&b.parentElement.id==='views'&&b.dataset.lens==='light')))
 els('[data-look]').forEach(b=>b.setAttribute('aria-pressed',Number(b.dataset.look)===look))
 const light=lamp?state:1
 els('[data-state]').forEach(b=>b.setAttribute('aria-pressed',Number(b.dataset.state)===light))
 window.chamber.inspectSet(name,look)
 window.chamber.signal(light)
}
function showDecision(){
 const lead='<small class="kicker">'+pad(at+1)+' / 05 &nbsp; · &nbsp; '+story.chapters[at]+'</small>'
 let s=''
 if(at===0){
  const chips=story.readouts.map((r,k)=>'<button data-review="'+k+'" aria-pressed="false" aria-label="Inspect '+r.name+'">'+['qPCR','ddPCR','RNA-seq','Flow cytometry','Function'][k]+'</button>').join('')
  s=block('One case. Five readouts.','Two reports agree in this fictional antisense oligonucleotide (ASO) study. Do they count as two observations?')+
    '<div class="readouts"><small>Inspect a readout</small><div role="group" aria-label="Five simulated readouts">'+chips+'</div></div>'+
    '<div aria-live="polite" id="focuscopy">'+note('Scripted review','See what the agent knew when it made its first call. Then change one record and see what the evidence supports.')+'</div>'
 }else if(at===1){
  s=block('The summaries agree.','Two functional reports for case 07 describe the same finding. Only one identifies its original observation.')+
    facts(['First report',data.reports.firstObservation+'  /  '+data.model],['Second report','Origin unknown'],['Source checks left','1'])+
    note('What is missing?','A reference linking the second report to its own observation.')
 }else if(at===2){
  s=block('Count both reports?', 'The scripted agent treats two matching files as two observations and recommends passing both on for review.')+
    facts(['Based on','Summary P01'],['Second source','Unknown'],['First call',data.decisions[0].assessment])+
    note('Why the call is premature','A second file could be a copy. Even a later match would leave this first decision unsupported at the time.')
 }else if(at===3){
  s=block('“Are these two observations or two copies?”','A simulated reviewer asks the agent to check where the second report came from before counting it.')+
    facts(['First observation',data.reports.firstObservation],['Expected model',data.model],['Next check','Source register'])+
    note('What would change the call?','A matching case and model, plus a separate original observation.')
 }else{
  const r=data.receipt,d=data.decisions[2]
  const alt=story.options.map(o=>'<button data-choice="'+o.id+'" aria-pressed="'+(o.id===choice)+'">'+o.name+'</button>').join('')
  s='<div class="endcard">'+block(d.title,d.reason)+
    facts(['First report',data.reports.firstObservation+'  /  '+data.model],['Second report',r.observation?r.observation+'  /  '+r.model:'No linked record'])+
    note('Revised call',d.claim)+
    '<div class="variants"><small>Change the source record</small><div role="group" aria-label="Alternative source records">'+alt+'</div></div></div>'
 }
 $('copy').innerHTML=lead+s
 $('back').disabled=at===0
 $('advance').innerHTML='<span>'+next[at]+'</span><b aria-hidden="true">'+(at===4?'↺':'→')+'</b>'
 els('[data-step]').forEach((b,i)=>{b.classList.toggle('past',i<at);if(i===at)b.setAttribute('aria-current','step');else b.removeAttribute('aria-current')})
 $('copy').scrollTop=0
}
function frame(i,move=true){
 at=Math.max(0,Math.min(4,i));active=-1
 if(at<4)choice=2
 data=story.snapshot(at,choice)
 showDecision()
 if(move)renderCamera(cameraByStep[at])
 if(at===4)pause()
}
const playIcon='<svg width="15" height="15" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><path d="M4 2l10 6-10 6z"/></svg>'
const pauseIcon='<svg width="15" height="15" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><path d="M3 2h3v12H3zm7 0h3v12h-3z"/></svg>'
function player(){
 $('play').innerHTML=playing?pauseIcon:playIcon
 $('play').title=playing?'Pause replay':'Play replay'
 $('play').setAttribute('aria-label',$('play').title)
}
function pause(){
 clearTimeout(timeout);playing=false;player()
 if(film)stopFilm()
}
function controls(){
 $('runMotion').innerHTML=running?pauseIcon:playIcon
 $('runMotion').title=running?'Pause handoff':progress>=18?'Replay handoff':'Play handoff'
 $('runMotion').setAttribute('aria-label',$('runMotion').title)
}
function paintFilm(t){
 progress=Math.max(0,Math.min(18,t))
 const frame=window.chamber.demo.seek(progress,transport)
 $('motion').dataset.owner=frame.owner
 $('cue').textContent=frame.cue
 $('clock').textContent=pad(Math.floor(progress))+' / 18 s'
 $('seekMotion').value=String(progress)
}
function stopFilm(){
 cancelAnimationFrame(tick);tick=0;running=false;controls()
}
function advanceFilm(now){
 if(!film||!running)return
 if(now-lastFrame>=1000/32){
   lastFrame=now
   paintFilm((now-start)/1000)
 }
 if(progress>=18){stopFilm();return}
 tick=requestAnimationFrame(advanceFilm)
}
function runFilm(){
 if(progress>=18)progress=0
 cancelAnimationFrame(tick)
 running=true;start=performance.now()-progress*1000;lastFrame=-1000
 controls();tick=requestAnimationFrame(advanceFilm)
}
function openFilm(){
 if(!available)return
 pause()
 if(film){runFilm();return}
 renderCamera('room');film=true
 $('stage').classList.add('inFilm')
 $('watch').hidden=true;$('motion').hidden=false
 $('hint').hidden=true
 $('vnum').textContent='SIM  /  '
 $('vname').textContent='Handoff'
 paintFilm(0);runFilm()
}
function closeFilm(back=true){
 stopFilm();film=false
 window.chamber.demo.exit()
 $('stage').classList.remove('inFilm')
 $('motion').hidden=true;$('watch').hidden=!available
 if(back)renderCamera('room')
}
$('watch').onclick=openFilm
$('runMotion').onclick=()=>running?stopFilm():runFilm()
$('exitMotion').onclick=()=>closeFilm()
$('seekMotion').addEventListener('input',event=>{stopFilm();paintFilm(+event.target.value)})
new ResizeObserver(()=>{if(film&&!running)requestAnimationFrame(()=>{if(film)paintFilm(progress)})}).observe($('stage'))
function animate(){
 if(!playing||at===4){pause();return}
 timeout=setTimeout(()=>{if(playing){frame(at+1);animate()}},[5100,6600,7100,5900][at])
}
function toggle(){if(film){closeFilm();frame(0)}if(playing)return pause();if(at===4)frame(0);playing=true;player();animate()}
function goto(i){pause();frame(i)}
$('play').onclick=toggle
$('rewind').onclick=()=>goto(0)
$('back').onclick=()=>goto(at-1)
$('advance').onclick=()=>goto(at===4?0:at+1)
$('reset').onclick=()=>renderCamera(selected)
$('studio').addEventListener('pointerdown',pause)
$('studio').addEventListener('wheel',pause,{passive:true})
document.addEventListener('visibilitychange',()=>{if(document.hidden)pause()})
document.addEventListener('click',event=>{
 const b=event.target.closest('button')
 if(!b)return
 const d=b.dataset
 if(d.review!==undefined){inspect(Number(d.review));return}
 if(d.step!==undefined)goto(Number(d.step))
 if(d.choice!==undefined&&at===4){
   choice=Number(d.choice);frame(4,false)
   document.querySelector('[data-choice="'+choice+'"]').focus({preventScroll:true})
 }
 if(d.platform!==undefined){pickPlatform(d.platform);return}
 if(!available)return
 if(d.lens!==undefined){pause();renderCamera(d.lens)}
 if(d.state!==undefined){pause();state=Number(d.state);renderCamera(selected)}
 if(d.look!==undefined){look=Number(d.look);renderCamera(selected)}
 if(d.zoom!==undefined){pause();chamber.zoom(Number(d.zoom))}
})
document.addEventListener('keydown',e=>{
 if(e.key==='Escape'&&film&&!$('drawer').open){closeFilm();return}
 if($('drawer').open||e.altKey||e.ctrlKey||e.metaKey||e.target.closest('select,textarea,input'))return
 if(e.key==='ArrowRight'||e.key==='ArrowLeft'){e.preventDefault();goto(at+(e.key==='ArrowRight'?1:-1))}
 else if(e.code==='Space'&&!e.target.closest('button,summary')){e.preventDefault();toggle()}
})
function history(){
 const log=data
 let h='<p class="summary">Showing what was known by '+mono(log.asOf)+'. Times show the order of fictional records.</p>'
 if(log.decisions.length){
  h+='<h3>Review history</h3>'+log.decisions.map((item,i)=>{
   let row='<section><div class="time">'+esc(item.t)+' &nbsp; / &nbsp; '+esc(item.actor)+'</div><h4>'+esc(item.claim)+'</h4><p>'+esc(item.reason)+'</p>'
   if(item.assessment)row+='<p class="assessment">'+esc(item.assessment)+'. '+esc(item.uncertainty)+'</p>'
   if(item.request)row+='<p>'+esc(item.request)+'</p>'
   if(item.whatWouldChangeIt)row+='<p>'+esc(item.whatWouldChangeIt)+'</p>'
   return row+'<div class="cite">Evidence &nbsp; '+esc(item.evidence.join(' + '))+'</div></section>'
  }).join('')
 }
 if(log.receipt){
  const x=log.receipt
  h+='<h3>X01 &nbsp; / &nbsp; Source register</h3>'+facts(['Lookup',x.t+'  ·  1 of 1'],['Source',x.observation],['Model ID',x.model],['Case',x.subject],['Origin',x.origin],['Receipt',x.registration])
 }
 h+='<h3>Record history &nbsp; / &nbsp; '+log.caseEvidence.length+'</h3><p class="muted">Open any entry to inspect the source and its limits.</p>'
 h+=log.caseEvidence.map(e=>'<details><summary><span>'+esc(e.t)+'</span><b>'+esc(e.id)+'</b>'+esc(e.kind)+'</summary><div class="inside"><p>'+esc(e.source)+' · '+esc(e.status)+'</p><p>'+esc(e.reason)+'</p><div class="cite">Linked entries &nbsp; '+esc(e.parents.join(', ')||'None')+'</div></div></details>').join('')
 h+='<p class="summary">This example illustrates why the origin of a report matters. The simulation uses scripted decisions and fictional evidence. There are no patient records, model scores or hardware runs.</p>'
 $('history').innerHTML=h
}
$('log').onclick=()=>{pause();history();$('drawer').showModal();$('history').scrollTop=0}
$('closeTrace').onclick=()=>$('drawer').close()
$('drawer').addEventListener('click',e=>{if(e.target===$('drawer')&&e.clientX<$('drawer').getBoundingClientRect().left)$('drawer').close()})
$('save').onclick=()=>{
 const a=document.createElement('a')
 const uri=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}))
 a.href=uri;a.download='ASO-demo-07_'+story.chapters[at].replace(' ','_')+(at===4?'_'+story.options.find(o=>o.id===choice).name.replace(' ','_'):'')+'.json'
 a.click();setTimeout(()=>URL.revokeObjectURL(uri),2000)
}
function fallback(){
 if(film)closeFilm(false)
 $('watch').hidden=true
 available=false;document.body.dataset.ready='fallback'
 $('flat').hidden=false;$('studio').hidden=true
 $('glhint').hidden=false;$('glhint').textContent='Still image · 3D unavailable'
 $('settings').hidden=true;$('camera').hidden=true;$('hint').hidden=true;$('lamps').hidden=true;$('detailView').hidden=true
 $('vnum').textContent='';platformDisplay()
}
window.workcell={
 loaded(){
   available=true
   $('flat').hidden=true
   $('studio').hidden=false
   $('settings').hidden=false
   $('camera').hidden=false
   $('glhint').hidden=true
   platformDisplay()
   renderCamera(active>=0?instruments[active]:layouts.includes(externalView())?'pair':cameraByStep[at])
   $('watch').hidden=false
   document.body.dataset.ready='yes'
   const direct=new URLSearchParams(location.search).get('play')
   if(!at&&active<0&&!playing&&(direct==='1'||(direct!=='0'&&!externalView()&&!matchMedia('(prefers-reduced-motion: reduce)').matches)))openFilm()
 },
 noGL:fallback,
 pick(k){pause();const name=link[k];if(name)renderCamera(name);if(at===0&&instruments.includes(name))inspect(instruments.indexOf(name),false)}
}
platformDisplay();player();frame(0)
setTimeout(()=>{if(!document.body.dataset.ready)fallback()},12000)
})();
