import {reportHTML} from './report.js'
import {labels,stations} from './stations.js'
import {schedule,state,names,ledger,workflows} from './model.js'
import {report} from './agent.js'
import {reviewPanel} from './review.js'
import {mapping,decisions} from './curves.js'
import {plateMap,showResults} from './panels.js'
import {world} from './world.js'
import {protocol,recipient} from './protocol.js'
import {inspector,download} from './inspector.js'

const $=id=>document.getElementById(id)
const clock=t=>[Math.floor(t/3600), Math.floor(t/60)%60, Math.floor(t)%60].map(x=>String(x).padStart(2,'0')).join(':')
const duration=t=>[Math.floor(t/3600)+' h',Math.floor(t/60)%60+' min',t%60+' s'].filter(v=>!v.startsWith('0 ')).join(' ')
const scene=world($('scene'),$('camera'),$('load'))
const palette=['blue','hold','move','fault','read']
const kind=e=>e.fault?3:e.from?2:['qc','read','light','ratio','mass'].includes(e.key)?4:['overnight','stim','window','park','dark'].includes(e.key)?1:0
const color=i=>'var(--'+palette[i]+')'
const jobs=sceneData.jobs
const code=inspector((t,id)=>go(id?run.plates.find(p=>p.id===id):plate,t),pause,clock)
let plan
const params=new URLSearchParams(location.search)
let showCode=params.get('view')==='code'
let workflow=Object.hasOwn(workflows,params.get('workflow'))?params.get('workflow'):(location.protocol==='file:'?'arrestin':'ipone')
const agent=reviewPanel(clock,()=>complete(run.ready),decide)
let run,plate,now,playing=false,speed=1,tab='schedule',shown,lastTime,request,stamp,scale,log,logged

// Compress long holds. All tracks use the same piecewise linear axis.
function axis(plates) {
  const events=plates.flatMap(p=>p.events)
  const breaks=[...new Set(events.flatMap(e=>[e.start,e.end]))].sort((a,b)=>a-b)
  const ranges=[]
  let total=0
  for(let i=1;i<breaks.length;i++){
    const a=breaks[i-1],b=breaks[i]
    const active=events.filter(e=>e.start<=a&&e.end>=b)
    const seconds=Math.max(...active.map(e=>{
      const length=e.end-e.start
      return (b-a)/length*(e.from?5:length>=3600?4:e.key==='dose'?5:2.5)
    }))
    ranges.push({a,b,from:total,to:total+seconds})
    total+=seconds
  }
  return {
    total,
    pos(t){
      const r=ranges.find(q=>t<q.b)
      return r?r.from+(r.to-r.from)*(t-r.a)/(r.b-r.a):total
    },
    time(x){
      const r=ranges.find(q=>x<q.to)
      return r?r.a+(r.b-r.a)*(x-r.from)/(r.to-r.from):breaks.at(-1)
    }
  }
}

function configure(revision='pending') {
  pause()
  const profile=workflows[workflow]
  $('plateSize').textContent=$('format').value==='96'?'96 wells · 8 × 12':'384 wells · 16 × 24'
  $('profileName').textContent=profile.readout
  $('title').textContent=profile.title
  document.title=profile.name+' | OpenRSI'
  for(const button of $('profiles').children) button.setAttribute('aria-pressed',button.dataset.workflow===workflow)
  for(const item of document.querySelectorAll('.ipOnly')) item.hidden=workflow!=='ipone'
  $('equipment').textContent=stations(workflow).map(id=>labels[id]).join(' · ')+' · Simulated PF400 transport'
  const ids=stations(workflow)
  $('scene').setAttribute('aria-label',profile.name+' · '+ids.map(k=>labels[k]).join(', ')+' · Simulated rail transport')
  $('slotInfo').hidden=workflow==='plasma'
  $('still').replaceChildren(...ids.map(key=>{
    const item=document.createElement('span')
    item.textContent=labels[key]
    return item
  }))
  $('stations').replaceChildren(...ids.map(key=>{
    const b=document.createElement('button')
    b.dataset.station=key
    b.textContent=labels[key]
    b.title='Jump to '+labels[key]
    b.onclick=()=>{
      const e=plate.events.find(e=>e.station===key && !e.fault)
      go(plate,e.start)
      scene.follow()
    }
    return b
  }))
  $('map').querySelector('label').firstChild.textContent=workflow==='ipone'?'Source to assay plate':'Trace on plate'
  $('scenario').options[1].textContent=workflow==='plasma'?'LC-MS busy':'Reader busy'
  run=schedule({workflow,revision,format:$('format').value,count:Number($('count').value),scenario:$('scenario').value},jobs)
  plate=run.plates[0]
  plan=protocol(run,jobs)
  code.configure(plan)
  const selected=plate.events.find(e=>e.key===params.get('step'))??plate.events.find(e=>e.key==='series'||e.key==='frames')
  now=showCode?selected.start:0
  scale=axis(run.plates)
  log=ledger(run,jobs)
  logged=-1
  $('scrub').max=scale.total
  $('duration').textContent=run.ready===run.end?clock(run.ready)+' primary':clock(run.ready)+' primary · '+clock(run.end)+' total'
  const n=run.plates.filter(p=>!p.repeat).reduce((a,p)=>a+p.data.length,0)
  const transfers=plate.events.filter(e=>e.from).length*run.count
  $('summary').textContent=n+' initial traces · '+transfers+' primary handoffs · One shared arm. Display time is compressed.'+
    (revision==='approved'?' R01 contains only the approved traces.':'')
  $('lanes').replaceChildren(...run.plates.map(p=>{
    const lane=document.createElement('div')
    lane.className='lane'
    lane.innerHTML='<button>'+p.id+'</button><div class="track"></div><small></small>'
    lane.firstChild.onclick=()=>go(p,Math.max(p.start,Math.min(p.end,now)))
    const bar=lane.children[1]
    for (const e of p.events){
      const b=document.createElement('button')
      const a=scale.pos(e.start), end=scale.pos(e.end)
      b.style.cssText='--color:'+color(kind(e))+';left:'+100*a/scale.total+'%;width:'+100*(end-a)/scale.total+'%'
      if(e.key==='series'||e.key==='overnight') b.className=e.key
      b.title=p.id+' · '+e.title+' · '+clock(e.start)
      b.setAttribute('aria-label',b.title)
      b.onclick=()=>{go(p,e.start);scene.follow()}
      bar.append(b)
    }
    bar.append(document.createElement('i'))
    return lane
  }))
  selectPlate(plate)
  scene.overview(!showCode)
  openTab(showCode || tab==='code'?'code':'schedule')
  showCode=false
}

function decide(revision){
  if(now<run.ready) return
  configure(revision)
  if(revision==='approved'){
    go(run.plates.at(-1),run.ready)
    openTab('schedule')
    play()
  } else complete(run.ready)
}

function selectPlate(p) {
  plate=p
  code.select(p)
  shown=null
  stamp=null
  $('schedTitle').textContent=p.id+(p.repeat?' · Repeat':' · Primary')+' · '+p.events.length+' steps'
  $('steps').replaceChildren(...p.events.map((e,i)=>{
    const b=document.createElement('button')
    b.className='row'+(e.fault?' fault':'')
    b.innerHTML='<span class="num">'+(i+1)+'</span><span>'+e.title+'<small>'+names[recipient(e)]+' · '+duration(e.end-e.start)+'</small></span><span class="time">'+clock(e.start)+'</span>'
    b.onclick=()=>{go(p,e.start);scene.follow()}
    return b
  }))
}
function go(p,t){
  pause()
  now=t
  if (p!==plate) selectPlate(p)
  if (tab==='results' && t<p.end) openTab('schedule')
  else paint()
}
function openTab(name){
  tab=name
  document.querySelector('.bench').classList.toggle('coding',name==='code')
  for(const b of document.querySelectorAll('[data-tab]')) {
    b.setAttribute('aria-pressed',b.dataset.tab===tab)
    $(b.dataset.tab).hidden=b.dataset.tab!==tab
  }
  $('body').scrollTop=0
  shown=stamp=null
  paint()
}
function sync(){
  const text=playing?'Pause':now>=run?.end?'Replay':'Play'
  if ($('play').querySelector('span').textContent===text) return
  $('play').querySelector('span').textContent=text
  $('play').setAttribute('aria-label',text+' simulation')
  $('play').querySelector('path').setAttribute('d',playing?'M4 3h4v14H4zm8 0h4v14h-4z':'M5 2.8v14.4L17 10z')
}
function pause(){
  playing=false
  cancelAnimationFrame(request)
  sync()
}
function play(){
  if (playing) return pause()
  if(now>=run.end) go(run.plates[0],0)
  if(now>=run.ready && !plate.repeat) selectPlate(run.plates.at(-1))
  if(tab==='results') openTab('schedule')
  scene.follow()
  playing=true
  sync()
  lastTime=performance.now()
  request=requestAnimationFrame(tick)
}
function tick(t) {
  if (!playing) return
  const until=plate.repeat?run.end:run.ready
  // The first animation timestamp can predate the click that began playback.
  const delta=Math.max(0,Math.min(.15,(t-lastTime)/1000))
  now=Math.max(now,Math.min(until,scale.time(scale.pos(now)+delta*speed)))
  lastTime=t
  if (now>=until-.0001) return complete(until)
  if (now>=plate.end) selectPlate(run.plates.find(p=>p.end>now))
  paint()
  request=requestAnimationFrame(tick)
}
function complete(t){
  now=t
  pause()
  selectPlate(run.plates.find(p=>p.end===now))
  openTab('results')
}
function resultAction(repeat){
  if(!repeat) return complete(run.ready)
  go(run.plates.at(-1),run.ready)
  play()
}
function paint(){
  const s=state(plate,now)
  const e=s.event, done=now>=plate.end
  scene(s,workflow,run.format,plan.layouts[plate.id])
  $('clock').textContent=clock(now)
  $('scrub').value=scale.pos(now)
  $('scrub').setAttribute('aria-valuetext',clock(now)+' · '+e.title)
  $('custody').textContent=plate.id+' · '+s.location
  $('finish').textContent=now<run.ready?'Skip to QC':now<run.end?'See replay':'Restart'
  agent(run,now)
  if(shown!==e || done){
    shown=e
    const task=plan.steps.find(q=>q.plate===plate.id&&q.key===e.key)
    $('goHandler').textContent=task.action+'()'
    $('goDispatcher').title='Wait for '+(task.after.join(', ') || 'the initial booking')+' · '+task.locks.join(', ')
    for(const b of $('stations').children){
      const key=b.dataset.station
      b.classList.toggle('active',!done && (key===recipient(e) || key===e.to || key===e.from))
    }
    $('action').textContent=done?(plate.repeat?'Repeat complete':'Plate complete'):e.title
    const model=window.workcells.models[recipient(e)]
    $('instrument').textContent=names[recipient(e)]
    if(model){
      const a=document.createElement('a')
      a.href='../../index.html?inst='+encodeURIComponent(model.catalogId)+'#hall'
      a.target='_blank'
      a.rel='noopener'
      a.textContent=model.label+' ↗'
      $('instrument').replaceChildren(a)
    }
    if(e.station==='qc') $('instrument').textContent=workflow==='ipone'?'Curve review':'Signal review'
    $('detail').textContent=done?'Inspect the synthetic results and QC decisions in Results.':e.detail
    for(const [i,b] of [...$('steps').children].entries()){
      const q=plate.events[i]
      b.classList.toggle('done',q.end<=now)
      b.firstChild.textContent=q.end<=now?'✓':String(i+1)
      if(q===e){
        b.setAttribute('aria-current','step')
        const panel=$('body')
        if(tab==='schedule' && (b.offsetTop<panel.scrollTop+38 || b.offsetTop+b.offsetHeight>panel.scrollTop+panel.clientHeight))
          panel.scrollTop=Math.max(0,b.offsetTop-panel.clientHeight/2)
      } else b.removeAttribute('aria-current')
    }
  }
  if (e.from){
    const replies=log.filter(r=>r.plate===plate.id && r.step===e.key && r.time<=now)
    const last=replies.at(-1)
    $('detail').textContent=last?'Agent · '+last.action+' → '+names[last.device]+' · '+last.reply+'  ('+replies.length+'/'+jobs[e.job].lines.length+')':e.detail
  }
  for(const [i,l] of [...$('lanes').children].entries()){
    const p=run.plates[i],other=state(p,now)
    l.firstChild.setAttribute('aria-pressed',p===plate)
    l.lastChild.textContent=p.repeat&&now===run.ready&&!plate.repeat?'Queued':other.location
    l.querySelector('i').style.left=100*scale.pos(now)/scale.total+'%'
  }
  const seen=log.findLastIndex(r=>r.time<=now)
  if(seen!==logged){
    logged=seen
    $('logCount').textContent=(seen+1)+' replies'
    $('log').replaceChildren(...log.slice(0,seen+1).reverse().map(r=>{
      const line=document.createElement('li')
      line.textContent=clock(r.time)+' · '+r.plate+' · '+names[r.device]+' · '+r.action+' → '+r.reply
      return line
    }))
  }
  const key=plate.id+e.key+Math.floor(s.progress*11)+':'+run.plates.filter(p=>p.end<=now).length
  if(tab==='code') code.paint(e,now)
  if(tab==='map' && key!==stamp) plateMap(run,plate,s,plan.layouts[plate.id])
  if(tab==='results' && stamp!==key.split(':')[1]) showResults(run,now,resultAction)
  stamp=tab==='results'?key.split(':')[1]:key
  sync()
}

for(const [id,mode] of [['goQueue','queue'],['goDispatcher','dispatcher'],['goHandler','handler']]){
  $(id).onclick=()=>{
    pause()
    openTab('code')
    document.querySelector('[data-view="'+mode+'"]').click()
    if(mode==='dispatcher') document.querySelector('[data-fn="check_ready"]').click()
    if(innerWidth<781) document.querySelector('.panel').scrollIntoView({block:'nearest'})
  }
}
$('protocol').onclick=()=>download('openrsi-'+workflow+'-'+run.format+'-'+run.scenario+'-protocol.html',
  reportHTML(run,plan),'text/html;charset=utf-8')
$('download').onclick=()=>{
  const {format,count,scenario,plates,end,ready}=run
  const trace={simulation:true,units:'elapsed seconds',scene:sceneData.version,format,count,scenario,ready,end,
    at:now,workflow,scope:'Complete synthetic projection for the current review decision',agent:report(run,now),replies:log,protocol:plan,
    ...decisions(run,end),plates:plates.map(p=>({
      id:p.id,events:p.events,repeat:p.repeat,
      layout:p.data.map(c=>({code:c.code,wells:Array.from({length:12},(_,i)=>
        Array.from({length:format==='quad'?4:1},(_,r)=>mapping(format,c.lane,i,r)))}))
    }))}
  download('openrsi-'+workflow+'-'+format+'-'+scenario+'.json',JSON.stringify(trace,null,2),'application/json')
}
for(const b of document.querySelectorAll('[data-tab]')) b.onclick=()=>openTab(b.dataset.tab)
for(const [i,item] of [...$('legend').children].entries()) item.style.setProperty('--color',color(i))
for(const id of ['format','scenario','count']) $(id).onchange=()=>configure()
for(const b of $('profiles').children) b.onclick=()=>{
  if(workflow===b.dataset.workflow) return
  workflow=b.dataset.workflow
  if(location.protocol!=='file:'){
    const target=new URL(location.href)
    target.searchParams.set('workflow',workflow)
    target.searchParams.delete('step')
    history.replaceState(null,'',target)
  }
  configure()
}
$('lane').onchange=()=>plateMap(run,plate,state(plate,now),plan.layouts[plate.id],true)
$('seeWell').onclick=()=>{
  const well=plan.layouts[plate.id].wells.find(w=>w.well===$('wellSelect').value)
  if(!well?.point) return
  pause()
  now=Math.max(now,plate.end)
  openTab('results')
  const choice=$('curve')
  choice.value=Array.from(choice.options).find(o=>o.dataset.code===well.code && o.dataset.plate===plate.id).value
  choice.onchange()
  const slider=$('traceFrame')
  if(slider){slider.value=well.point; slider.oninput()}
  const record=plate.data.find(c=>c.code===well.code)
  const pair=record.readings[well.point-1][well.copy-1]
  const note=document.createElement('p')
  note.className='queue'
  note.textContent=plate.id+' · '+well.well+' · '+(workflow==='ipone'?'Point ':'Frame ')+well.point+' · Copy '+well.copy+' · '+pair.acceptor+' / '+pair.donor
  $('plot').prepend(note)
  if(!slider) $('chart').querySelectorAll('circle')[well.point-1].setAttribute('stroke','#ed7519')
}
$('wellsCSV').onclick=()=>{
  const rows=plan.layouts[plate.id].wells
  const csv=[['workflow','plate','well','series','point','copy','source','mock_volume_uL'],
    ...rows.map(w=>[workflow,plate.id,w.well,w.code,w.point,w.copy,w.source,w.volume_uL])]
  download('openrsi-'+workflow+'-'+plate.id+'-'+run.format+'-simulation.csv',
    csv.map(r=>r.join(',')).join('\r\n')+'\r\n','text/csv;charset=utf-8')
}
$('play').onclick=play
$('speed').onclick=()=>{
  speed=speed===1?2:speed===2?4:speed===4?0.5:1
  $('speed').textContent=speed+'×'
}
$('scrub').oninput=()=>{
  const t=scale.time(Number($('scrub').value))
  const p=t>=plate.start&&t<plate.end?plate:run.plates.findLast(q=>q.start<=t)
  go(p,t)
}
$('finish').onclick=()=>now<run.ready?complete(run.ready):now<run.end?complete(run.end):go(run.plates[0],0)
$('next').onclick=()=>{
  scene.follow()
  const next=plate.events.find(e=>e.start>now)
  if(next) go(plate,next.start)
  else if(plate.end<run.ready) go(run.plates.find(p=>p.end>plate.end),plate.end)
  else complete(plate.end)
}
configure()
