// Controls for a scripted, fictional handoff. The five readouts and
// original review are separate and paused while the film is visible.
(()=>{
'use strict'
const $=id=>document.getElementById(id)
const all=selector=>Array.from(document.querySelectorAll(selector))
const book=playback
const {stops}=book
const display=$('filmContent')
const strip=$('bottomFilm')
const play='<svg viewBox="0 0 16 16" width="16" height="16" fill="currentColor" aria-hidden="true"><path d="M4 2v12l10-6z"/></svg>'
const pause='<svg viewBox="0 0 16 16" width="16" height="16" fill="currentColor" aria-hidden="true"><path d="M3 2h3v12H3zm7 0h3v12h-3z"/></svg>'
const search=new URLSearchParams(location.search)
const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches
let active=false, running=false, speed=1, time=0, request=0, last=0
let shot=reduced?'wide':'follow',mode='steps',selection='match',prior='',answer=null
let rethinking=false,revision=null
let shownWebgl=false,initialFocus=null,waitingForScene=false
const lenses=['follow','wide','top','front']
const ids=book.options.map(o=>o.id)
const modes=['steps','records','review']
const pct=v=>Math.round(Math.max(0,Math.min(1,v))*100)+'%'
function write(id,value){
  const field=$(id), next=String(value)
  if(field.textContent!==next)field.textContent=next
}
function clearReview(){
  answer=revision=null
  rethinking=false
}
// A copied URL identifies the film and the scene, never the viewer's call.
function shareView(){
  try{
    const url=new URL(location.href)
    if(active)url.searchParams.set('play','1')
    else url.searchParams.delete('play')
    if(active&&selection!=='match')url.searchParams.set('scenario',selection)
    else url.searchParams.delete('scenario')
    history.replaceState(null,'',url)
  }catch{/* The viewer also works in an embedded preview. */}
}
const press=(id,value)=>all('[data-'+id+']').forEach(el=>el.setAttribute('aria-pressed',String(el.dataset[id]===value)))
const badge=(value,label)=>'<div class="traceLine"><span>'+label+'</span><b>'+value+'</b></div>'
const footerButton=(action,text)=>'<button class="nextFilm" data-next="'+action+'">'+text+'<span>→</span></button>'
const mini=(key,text)=>'<button class="smallFilm" data-next="'+key+'">'+text+'</button>'
$('versions').innerHTML=book.options.map(o=>'<button data-version="'+o.id+'">'+o.name+'</button>').join('')

function rows(v){
  return '<ol id="stepList">'+stops.map(({name,part},i)=>{
    const blocked=v.held&&i>4
    return '<li><button data-stop="'+i+'" '+(blocked?'disabled':'')+'><span class="tick">'+String(i+1).padStart(2,'0')+'</span><span class="motionText"><b>'+name+'</b><span>'+part+'</span></span><span class="stepFlag"></span><i></i></button></li>'
  }).join('')+'</ol>'
}

function records(v){
  const html=v.events.slice().reverse().map(x=>
    '<li><time>'+book.format(x.time)+'</time><span><b>'+x.source+'</b><span>'+x.detail+'</span></span><small>'+x.ref+'</small></li>').join('')
  return '<ol id="eventList" aria-label="Simulated records, latest first">'+html+'</ol>'
}

function review(){
  const info=book.question(selection)
  const [item,reply,receipt,image]=info.records
  let html='<div class="checkpoint"><small>Dock review &nbsp; / &nbsp; 00:11.1</small><h3>Is this the right plate?</h3>'+
    badge(item.expected,'Expected ID')+badge(reply.reply?'Received':'Missing','Arm reply')+
    badge(receipt.carrier+' · one entry','Dock receipt')+badge(image.carrier,'Current camera ID')
  const label=id=>info.options.find(a=>a[0]===id)[1]
  if(answer&&!rethinking){
    const r=book.assess(selection,revision||answer)
    html+='<div class="filmVerdict '+(r.supported?'ok':'warn')+'"><h4>'+(r.supported?'Supported decision':r.blocked?'Safeguard intervened':'Unnecessary hold')+
      (revision?'':'<button data-adjust="again">Reconsider</button>')+'</h4><p>'+r.reason+'</p></div>'+
      (revision?badge(label(answer),'First call'):'')+
      badge(label(r.proposal),revision?'After explanation':'Your call')+
      badge(r.result==='accepted'?'Accepted':r.blocked?'Held by safeguard':'Held by you','Outcome')
  }else{
    html+=(rethinking?badge(label(answer),'First call')+'<p>Would you keep or change your call?</p>':
      '<p>Do the receipt and the current image both match the expected ID?</p>')+
     '<div id="answerList">'+info.options.map(([id,txt])=>'<button data-answer="'+id+'">'+txt+'</button>').join('')+'</div>'
  }
  return html+'</div>'
}

function below(v){
  if(mode==='review')return answer&&!rethinking?
    mini('export','Save decision ↓')+footerButton('continue','Resume film'):
    '<span class="captionFilm">Your call is separate from the scripted replay.</span>'
  if(mode==='records')return mini('export','Save trace ↓')+footerButton('question','Review the handoff')
  if(v.held)return footerButton('question','Review the ID conflict')
  if(v.state==='complete')return mini('question','Your call')+footerButton('reports','Compare reports')
  return '<span class="captionFilm" id="cueText"></span>'+mini('question','Your call →')
}

function redrawPanel(v){
  const index=[selection,mode,answer,revision,rethinking,mode==='records'?v.events.length:0,v.state].join('.')
  if(index!==prior){
    press('mode',mode)
    press('version',selection)
    $('filmPanel').dataset.mode=mode
    const focus=document.activeElement
    const stable=prior.split('.')[0]===selection&&prior.split('.')[1]===mode
    if(mode!=='steps'||!stable||v.held||prior.endsWith('.held')){
      display.innerHTML=mode==='steps'?rows(v):mode==='records'?records(v):review()
      display.scrollTop=0
    }
    strip.innerHTML=below(v)
    if(focus?.dataset?.answer&&answer)strip.querySelector('[data-next=continue]')?.focus({preventScroll:true})
    if(rethinking&&focus?.dataset?.adjust)display.querySelector('[data-answer]')?.focus({preventScroll:true})
    prior=index
  }
  const cueText=$('cueText')
  if(cueText)write('cueText',v.events.at(-1).detail)
  write('recordCount',v.events.length)
  if(mode!=='steps')return
  for(const [i,b] of all('#stepList button').entries()){
    const active=i===v.step,done=i<v.step||v.state==='complete'
    const status=done?'Done':active?(v.held?'Held':pct(v.progress)):b.disabled?'Skipped':''
    if(b.dataset.phase!==status){
      b.dataset.phase=status
      b.querySelector('.stepFlag').textContent=status
      b.classList.toggle('done',done)
      if(active&&!done)b.setAttribute('aria-current','step')
      else b.removeAttribute('aria-current')
      if(active && (b.offsetTop<display.scrollTop || b.offsetTop+b.offsetHeight>display.scrollTop+display.clientHeight))
        display.scrollTop=b.offsetTop-display.clientHeight/2+b.offsetHeight/2
    }
    if(active)b.style.setProperty('--through',pct(v.progress))
  }
}

function schematic(v){
  const root=$('flatTrack')
  if(!root.childElementCount){
    root.innerHTML='<small>Shallow SBS plate · 384 wells · 2D replay</small><div class="railLine"><div id="pathBar"></div><div id="piece">07</div></div><div class="railLabels"><b>Deck</b><b>Dock</b><b>Reader</b></div>'
  }
  const stopsAt=(start,end)=>Math.min(1,Math.max(0,(v.t-start)/(end-start)))
  const pos=pct(.5*(stopsAt(5.4,7.7)+stopsAt(15.4,18)))
  $('piece').style.left=pos
  $('pathBar').style.width=pos
}
function artwork(v){
  const {available,transport,look}=window.workcell.scene()
  const ok=!!(available&&window.chamber?.theatre)
  if(shownWebgl!==ok||$('flatTrack').hidden!==ok){
    $('flatTrack').hidden=ok
    $('movieCamera').hidden=!ok
    shownWebgl=ok
  }
  if(ok)window.chamber.theatre.show(v,transport,look,shot)
  else schematic(v)
}
function paint(){
  if(!active)return
  const v=book.frame(selection,time)
  time=v.t
  const end=time===v.end
  if(end&&running)stop()
  $('filmTime').max=v.end
  $('filmTime').value=time
  $('filmTime').style.setProperty('--time',pct(time/v.end))
  $('filmTime').setAttribute('aria-valuetext',book.format(time)+' of '+book.format(v.end))
  write('filmClock',book.format(time))
  const label=v.held?'ID conflict':end?'Arrived':mode==='review'?'Your call':running?'Playing':waitingForScene&&!document.body.dataset.ready?'Loading':'Paused'
  write('mediaLabel',label)
  const mediaState=v.held?'held':end?'done':running?'playing':'paused'
  if(document.body.dataset.mediaState!==mediaState)document.body.dataset.mediaState=mediaState
  write('locationName',v.support)
  const receipt=v.events.find(e=>e.ref==='E06'), image=v.events.find(e=>e.ref==='E07')
  $('handoffProof').hidden=!receipt||v.t>=14
  $('noReply').hidden=!v.events.some(e=>e.reply===false)
  write('dockTag',receipt?.carrier??'…')
  write('cameraTag',image?.carrier??'…')
  $('handoffProof').classList.toggle('mismatch',!!image&&receipt.carrier!==image.carrier)
  // A different case can have the same timestamp and step. Never leave
  // an earlier verdict in the accessibility tree after a switch or seek.
  const announcement=mode==='review'
    ? answer&&!rethinking ? book.assess(selection,revision||answer).reason
      : 'Dock review. Receipt '+receipt.carrier+'. Current camera ID '+image.carrier+'.'
    : stops[v.step].name+' · '+v.support+' · '+label
  write('announcement',announcement)
  redrawPanel(v)
  artwork(v)
  setButton()
}
function setButton(){
  const label=running?'Pause handoff':time>=book.length(selection)?'Play handoff again':'Play handoff'
  if($('filmPlay').getAttribute('aria-label')!==label){
    $('filmPlay').innerHTML=running?pause:play
    $('filmPlay').setAttribute('aria-label',label)
    $('filmPlay').title=label
  }
}
function tick(now){
  if(!running||!active)return
  const dt=Math.min(.25,Math.max(0,(now-last)/1000))
  if(dt<1/42){request=requestAnimationFrame(tick);return}
  last=now;time+=dt*speed
  paint()
  if(running)request=requestAnimationFrame(tick)
}
function stop(){
  waitingForScene=false;running=false;cancelAnimationFrame(request);setButton()
}
function changeMode(next){
  if(!modes.includes(next))return
  if(next==='review'){stop();time=11.1}
  mode=next;paint()
}
function run(){
  if(!active)return
  if(mode==='review')mode='steps'
  if(time>=book.length(selection)){time=0;clearReview()}
  stop();running=true;paint()
  last=performance.now();request=requestAnimationFrame(tick)
}
function jump(t){
  if(!active)return
  stop()
  if(mode==='review')mode='steps'
  time=t;paint()
}
function replaceScene(id){
  if(!ids.includes(id)||selection===id)return
  const resume=running,reviewing=mode==='review'
  const oldEnd=time>=book.length(selection)
  stop()
  selection=id;clearReview();shareView()
  if(reviewing)time=11.1
  else if(oldEnd||time>=10){time=9.55}
  if(!reviewing&&(resume||(oldEnd&&!reduced)))run()
  else paint()
}
function show(){
  if(active)return
  initialFocus=document.activeElement
  window.workcell.suspend()
  active=true
  document.body.classList.add('filming')
  for(const id of ['motionView','timeBar','leaveFilm','filmPanel','disclaimer'])$(id).hidden=false
  mode='steps';prior='';time=0;clearReview();shareView();press('shot',shot)
  $('filmPlay').focus({preventScroll:true})
  window.scrollTo({top:0,behavior:'instant'})
  if(!document.body.dataset.ready){
    waitingForScene=true
    paint()
    return
  }
  if(reduced)paint()
  else run()
}
function exit(report=false){
  stop();active=false
  window.chamber?.theatre?.leave()
  for(const id of ['motionView','timeBar','leaveFilm','filmPanel','disclaimer'])$(id).hidden=true
  document.body.classList.remove('filming')
  window.workcell.restoreView()
  if(report)window.workcell.review()
  shareView()
  if(initialFocus?.id==='startFilm'&&!report)initialFocus.focus({preventScroll:true})
  else $('advance').focus({preventScroll:true})
  window.scrollTo(0,0)
}

function download(){
  const a=document.createElement('a')
  const trace=book.exportTrace(selection,time,answer,revision)
  const url=URL.createObjectURL(new Blob([JSON.stringify(trace,null,2)],{type:'application/json'}))
  a.href=url;a.download='ASO-display-07-'+Math.floor(time*100)+'.json';a.click()
  setTimeout(()=>URL.revokeObjectURL(url),1500)
}
$('startFilm').onclick=show
$('leaveFilm').onclick=()=>exit()
$('filmHome').onclick=()=>{clearReview();jump(0)}
$('filmPlay').onclick=()=>{if(running){stop();paint()}else run()}
$('filmTime').oninput=e=>jump(Number(e.target.value))
$('pace').onclick=()=>{
  speed=speed===1 ? 2 : speed===2 ? .5 : 1
  $('pace').textContent=speed+'×'
  $('pace').setAttribute('aria-label','Playback speed '+speed+' times')
}
document.addEventListener('click',e=>{
  if(!active)return
  const d=e.target.closest('button')?.dataset
  if(!d)return
  if(d.shot&&lenses.includes(d.shot)){shot=d.shot;press('shot',shot);paint()}
  if(d.mode)changeMode(d.mode)
  if(d.version)replaceScene(d.version)
  if(d.stop!=null&&stops[d.stop])jump(stops[d.stop].t)
  if(d.adjust&&mode==='review'&&answer&&!revision){rethinking=true;paint()}
  if(d.answer&&mode==='review'&&(!answer||rethinking)){
    if(rethinking)revision=d.answer
    else answer=d.answer
    rethinking=false
    paint()
  }
  if(d.next==='question')changeMode('review')
  if(d.next==='continue'){mode='steps';run()}
  if(d.next==='reports')exit(true)
  if(d.next==='export')download()
})
document.addEventListener('keydown',e=>{
  if(!active||e.altKey||e.ctrlKey||e.metaKey)return
  if(e.key==='Escape'){e.preventDefault();exit();return}
  if(e.target.closest('input,select,textarea'))return
  if(e.code==='Space'&&!e.target.closest('button')){e.preventDefault();$('filmPlay').click()}
  if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();jump(time+(e.key==='ArrowRight'?1:-1))}
})
document.addEventListener('visibilitychange',()=>{if(document.hidden&&active){stop();paint()}})
window.displayReplay={
 get active(){return active},
 resize(){
   if(!active)return
   if(waitingForScene&&document.body.dataset.ready&&!reduced)run()
   else paint()
 }
}
if(ids.includes(search.get('scenario')))selection=search.get('scenario')
if(search.get('play')==='1')show()
})()
