// A silent, captioned social cut. Only the simulation is recorded.
// node tools/workcells/assay-tour.mjs <built-preview.html> <output.mp4> [--cover]
// Set FFMPEG or install it on PATH. Requires uv, Playwright and Chrome.
import {createRequire} from 'node:module'
import {pathToFileURL} from 'node:url'
import {resolve} from 'node:path'
import {readFileSync} from 'node:fs'
import {spawn,execFileSync} from 'node:child_process'
import {once} from 'node:events'
import {schedule,workflows} from '../../functional-units/workflow/model.js'
import {protocol} from '../../functional-units/workflow/protocol.js'
import {block} from '../../functional-units/workflow/inspector.js'
import {H} from './recorded.mjs'
import {buildPreview} from './build-preview.mjs'

const {chromium}=createRequire(import.meta.url)('playwright')
const [, ,file,output,mode]=process.argv
const framesPerSecond=24,video=mode!=='--cover'&&mode!=='--test'
if (!file || !output || readFileSync(file,'utf8')!==buildPreview()) throw Error('Rebuild the offline preview first')
const source=readFileSync(new URL('../../functional-units/workflow/protocol.py',import.meta.url),'utf8').split('\n')
const trace=`
import sys, json, protocol
def seen(f, event, arg):
    if event == "line" and f.f_code.co_filename == protocol.__file__:
        name = f.f_code.co_qualname
        step = f.f_locals.get("step")
        if isinstance(step,protocol.Step) or name in ("ReviewAgent.propose","ReviewAgent.authorize"):
            key = step.key if step else "qc"
            lines = history.setdefault(key+" "+name, [])
            if not lines or lines[-1] != f.f_lineno:
                lines.append(f.f_lineno)
    return seen
history={}
sys.settrace(seen)
protocol.simulate(json.load(sys.stdin))
sys.settrace(None)
print(json.dumps(history))`
const plans={}
for (const workflow of Object.keys(workflows)){
  const scenario=workflow==='ipone'?'delay':'normal'
  const run=schedule({workflow,scenario,revision:'pending'},H.shows.cell.jobs)
  const plan=protocol(run,H.shows.cell.jobs)
  const history=JSON.parse(execFileSync('uv',['run','--python','3.12','--with','pylabrobot==0.2.2','python','-B','-c',trace],{
    cwd:new URL('../../functional-units/workflow/',import.meta.url),input:JSON.stringify(plan),encoding:'utf8'}))
  if(workflow==='plasma'){
    const approved=protocol(schedule({workflow,scenario,revision:'approved'},H.shows.cell.jobs),H.shows.cell.jobs)
    const replay=JSON.parse(execFileSync('uv',['run','--python','3.12','--with','pylabrobot==0.2.2','python','-B','-c',trace],{
      cwd:new URL('../../functional-units/workflow/',import.meta.url),input:JSON.stringify(approved),encoding:'utf8'}))
    history['qc ReviewAgent.authorize']=replay['qc ReviewAgent.authorize']
  }
  plans[workflow]={run,plan,history}
}

// Each excerpt preserves recorded time order within the selected booking.
// The Python line trace is stretched over each callback's visual interval.
const shots=[
  ['ipone','series',2,'Four assays. One agent.','overview'],
  ['ipone','dose',1.75,'Check the schedule and the replies.','checks'],
  ['ipone','dose',1.75,'Dispatch to the Hamilton STAR.','dispatch'],
  ['ipone','busy',1.75,'The reader is busy. Wait 12 min.'],
  ['ipone','move5',2.5,'Hand off the plate when it’s free.'],
  ['ipone','qc',2.5,'Three fits tie for first.','rank'],
  ['ipone','qc',2,'Outside the range? Propose a replay.','repeat'],
  ['ipone','qc',1.75,'Flat signal? Hold for review.','hold'],
  ['arrestin','attach',1.5,'Match the plate to its trace IDs.'],
  ['arrestin','reporter',1.25,'Bind the reporter channel.'],
  ['arrestin','light',1.25,'Read the light signal.'],
  ['arrestin','qc',2,'Frame 7 repeats frame 6.','result'],
  ['arrestin','qc',1.75,'Flag 4 of 32 traces for replay.','review'],
  ['camp','pair',2.5,'384 wells. Two channels per point.'],
  ['camp','move4',2.5,'Track each change of custody.'],
  ['camp','ratio',1.5,'Read the paired signals.'],
  ['camp','qc',1.5,'Follow well A13 to its ratio.','result'],
  ['plasma','frames',1.75,'Switch to Hamilton STAR and LC-MS.','overview'],
  ['plasma','frames',1.25,'Index the trace plate.'],
  ['plasma','move6',3,'Follow the plate to LC-MS.'],
  ['plasma','mass',1.25,'Collect simulated LC-MS traces.'],
  ['plasma','qc',1.5,'Inspect the synthetic signal.','result'],
  ['plasma','qc',2.5,'Approve a smaller replay.','review'],
  ['plasma','qc',2,'Explore the four simulations.','end']
]
const total=shots.reduce((n,s)=>n+s[2]*framesPerSecond,0)
function excerpt(workflow,key,step,u,mode) {
  const {history}=plans[workflow]
  let method=step.action,progress=u
  if(mode==='checks') method='check_ready'
  if(mode==='dispatch') method='start'
  if (['review','end','rank','repeat','hold'].includes(mode)) method='propose'
  if(workflow==='plasma'&&(mode==='end'||mode==='review'&&u>.52)){
    method='authorize'
    progress=mode==='end'?.35+.65*u:(u-.52)*.72
  }
  else if (step.target){
    const points=[['dispatch',0],...['take','place','verify'].map(m=>[m,(step[m]-step.start)/(step.end-step.start)])]
    const i=points.findLastIndex(p=>p[1]<=u)
    method=points[i][0]
    progress=(u-points[i][1])/((points[i+1]?.[1]??1)-points[i][1])
  }
  const name=Object.keys(history).find(k=>k.startsWith(key+' ')&&k.endsWith('.'+method))
  if(!name) throw Error(key+' '+method)
  const [cls,fn]=name.split(' ')[1].split('.')
  const [a,b]=block(source,cls,fn)
  let lines=history[name]
  if(['rank','repeat','hold'].includes(mode)){
    const parts={rank:'fitted',repeat:'replay',hold:'hold'}
    lines=lines.filter(n=>source[n-1].includes(parts[mode])&&!source[n-1].includes('proposal ='))
    if(!lines.length)throw Error('Review trace changed')
  }
  const line=lines[Math.min(lines.length-1,Math.floor(progress*lines.length))]
  const start=Math.max(a,Math.min(b-6,line-3))
  return {label:cls+'.'+fn+'()',first:start+1,lines:source.slice(start,Math.min(b,start+6)).map(l=>l.slice(4)),line}
}
const css=`
body{margin:0;background:#f5f7fb;font-family:Arial,sans-serif;overflow:hidden;color:#13233b;-webkit-font-smoothing:antialiased}
body>header,body>main{display:none!important}
#film{height:1350px;width:1080px;overflow:hidden;background:white}
#banner,#bar,#now,#bottom,#caption,#markers,#decision,#labels{display:flex;align-items:center;justify-content:space-between}
#banner{height:88px;padding:0 40px;font-size:24px;font-weight:600;letter-spacing:-.5px}
#banner div{display:flex;align-items:center;gap:10px}
#banner img{width:50px;height:50px}
#banner #wordmark{font-size:38px;letter-spacing:-1.8px}
#flag{color:#254fff;font-size:22px;letter-spacing:2px;text-transform:uppercase}
#flag:before{content:"";background:#254fff;border-radius:50%;width:12px;height:12px}
#bar{padding:0 40px;height:70px;gap:10px;background:#f5f7fc}
#bar span{font-weight:550;font-size:27px;letter-spacing:-.6px;color:#62708a;line-height:66px;border-bottom:5px solid transparent}
#bar span.on{border-color:#144be4;color:#144be4}
#window{height:498px;position:relative;background:#eff3ff;overflow:hidden}
#window #scene{width:100%;height:100%;left:0;top:0}
#now{position:absolute;left:32px;right:32px;bottom:23px;align-items:end}
#now span{background:#11223aeb;color:#fff;padding:11px 18px;border-radius:11px;font-size:24px;font-weight:550}
#now #timestamp{font:25px ui-monospace,Menlo,monospace}
#caption{height:109px;padding:0 37px;letter-spacing:-1.8px;font-size:47px;font-weight:600}
#timing{height:110px;padding:0 39px}
#markers{font-size:24px;margin-bottom:17px;font-weight:550;letter-spacing:-.4px;color:#52627b}
#markers b{color:#154ce3;font-weight:600}
#stripe{height:23px;border-radius:4px;background:#eff3fd;position:relative}
#stripe span{display:block;position:absolute;top:0;bottom:0;border-right:3px solid white;border-radius:4px;background:var(--color)}
#stripe span.overnight{bottom:52%}#stripe span.series{top:52%}
#stripe em{display:block;position:absolute;height:41px;width:4px;background:#111d34;box-shadow:0 0 0 2px white;top:-9px;border-radius:2px}
#bottom{display:grid;grid-template-columns:646px 338px;gap:22px;margin:0 37px;height:346px;align-items:stretch}
#listing{background:#111f38;border-radius:19px;overflow:hidden;font:20px/1.55 ui-monospace,Menlo,monospace;color:#e7efff;letter-spacing:-.45px}
#fileTitle{color:#b9cfff;background:#203451;padding:15px 20px;font-size:22px;display:flex;justify-content:space-between;letter-spacing:-.6px}
#listing .lines{padding:12px 0}
#listing .lines div{white-space:pre-wrap;padding:1px 10px 1px 61px;position:relative;line-height:1.48}
#listing .lines b{font-weight:500;color:#9cafd3;position:absolute;left:12px;font-size:18px}
#listing .lines .hit{color:white;background:#2351c8;box-shadow:inset 5px 0 #80aaff}
#listing .lines .hit b{color:white}
#listing i{font-style:normal;color:#89e5cf}
#listing .hit i{color:white}
#graphic{background:#f4f7fd;border-radius:19px;overflow:hidden;padding:19px 14px;display:flex;align-items:center;justify-content:space-between;flex-direction:column;font-size:22px;text-align:center;font-weight:550}
#graphic svg{display:block;width:100%;height:auto;max-height:226px;margin:0}
#graphic small{font-size:21px;color:#415777}
#graphic .big{font-size:60px;letter-spacing:-2.8px;color:#154ce3;line-height:1}
#graphic strong{font-size:27px;line-height:1.17}
#decision{display:block;line-height:1.4;font-size:22px}
#decision span{display:block;padding:12px;border:2px solid #154ce3;color:#154ce3;border-radius:13px;font-size:22px;margin-top:17px}
#decision span.ok{background:#106d64;border-color:#106d64;color:white}
#labels{height:119px;font-size:22px;letter-spacing:-.35px;color:#52627b;padding:0 39px}
#labels strong{color:#152033;font-size:24px}
#progress{height:10px;position:fixed;bottom:0;left:0;background:#164cdf}
#window #promo{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;background:#eef4ffed;text-align:center;font-size:37px;line-height:1.55}
#promo strong{font-size:56px;letter-spacing:-2px}
#window #analysis{position:absolute;inset:0;display:grid;grid-template-columns:39% 61%;align-items:center;background:#f2f6ff;padding:22px 36px}
#analysis h3{font-size:40px;margin:8px 0 22px}
#analysis span{font-size:22px;color:#164cdf;letter-spacing:1px;font-weight:600}
#analysis p{font-size:26px;line-height:1.4;color:#435369;max-width:355px}
#analysis .pick{display:flex;justify-content:space-between;max-width:318px;border-bottom:1px solid #ced7e6;padding:12px 0;font-size:28px;font-weight:600;font-variant-numeric:tabular-nums}
#analysis .pick b{color:#164cdf}
#analysis small{font-size:21px;color:#536988;display:block;margin-top:16px}
#analysis svg{display:block;width:100%;height:auto;background:white;border-radius:18px;padding:16px}

`

async function install(css){
  const $=id=>document.getElementById(id)
  const brand=document.querySelector('.brand img').src
  const style=document.createElement('style')
  style.textContent=css
  document.head.append(style)
  const root=document.createElement('div')
  root.id='film'
  root.innerHTML=`<div id="banner"><div id="wordmark"><img src="${brand}">OpenRSI</div><div id="flag">Simulation</div></div>
  <div id="bar"></div>
  <div id="window"><div id="now"><span id="where"></span><span id="timestamp"></span></div>
  <div hidden id="analysis"></div><div hidden id="promo"><div><strong>Run it yourself.</strong><br>OpenRSI · Source and demo on GitHub<br>Python &nbsp; / &nbsp; Protocol &nbsp; / &nbsp; JSON &nbsp; / &nbsp; CSV</div></div></div>
  <div id="caption"></div><div id="timing"><div id="markers"><b id="currentStep"></b><span id="course"></span></div><div id="stripe"></div></div>
  <div id="bottom"><div id="listing"><div id="fileTitle"><span>openrsi.py</span><span id="method"></span></div><div class="lines" id="textRows"></div></div><div id="graphic"></div></div>
  <div id="labels"><strong>PyLabRobot · Virtual plate tracking</strong><span>Python trace · Compressed time</span></div>
  <div id="progress"></div>`
  document.body.append(root)
  $('window').prepend($('scene'))
  const profiles=Array.from($('profiles').children)
  for(const b of profiles){
    const label=document.createElement('span')
    label.textContent=b.textContent
    $('bar').append(label)
  }
  const tab=id=>document.querySelector('[data-tab="'+id+'"]').click()
  let start,end,mode,lastMethod,action,slider,approved
  window.cut=({workflow,key,title,format,step,layout,proposal})=>{
    mode=format
    profiles.forEach((b,i)=>{
      const select=workflow===b.dataset.workflow
      $('bar').children[i].className=select?'on':''
      if(select) b.click()
    })
    $('scenario').value=workflow==='ipone'?'delay':'normal'
    $('scenario').onchange()
    tab('schedule')
    const rows=Array.from($('steps').children)
    const i=Array.from($('codeStep').options).findIndex(opt=>opt.value===key)
    if(i<0) throw Error(key)
    if(i+1<rows.length) {rows[i+1].click();end=Number($('scrub').value)}
    else end=Number($('scrub').max)
    rows[i].click()
    start=Number($('scrub').value)
    if(mode==='overview'&&$('camera').getAttribute('aria-pressed')!=='true') $('camera').click()
    action=$('action').textContent
    $('caption').textContent=title
    if($('caption').scrollHeight>$('caption').clientHeight) throw Error('Caption overflow '+title)
    $('currentStep').textContent=mode==='checks'?'Dispatcher · Check dependencies':mode==='dispatch'?'Dispatcher → SimSTAR':action
    $('course').textContent='Step '+(i+1)+' / '+rows.length+'   ·   384 wells'
    $('stripe').replaceChildren(...Array.from(document.querySelectorAll('#lanes .track button'),b=>{
      const node=document.createElement('span')
      node.className=b.className
      node.style.cssText=b.style.cssText
      return node
    }),document.createElement('em'))
    $('promo').hidden=mode!=='end'
    approved=false
    const decision=['rank','repeat','hold'].includes(mode)
    $('analysis').hidden=!decision
    if(decision){
      $('finish').click()
      const id=mode==='rank'?proposal.shortlist[0].code:mode==='repeat'?proposal.replay[0]:proposal.hold[0]
      const option=Array.from($('curve').options).find(o=>o.dataset.code===id)
      $('curve').value=option.value
      $('curve').onchange()
      const graph=$('chart').cloneNode(true)
      graph.removeAttribute('id')
      const picks=proposal.shortlist.map(c=>'<div class="pick">'+c.code+'<b>'+c.midpoint.toFixed(2)+'</b></div>').join('')
      const text=mode==='rank'?'<h3>Initial fits</h3>'+picks+'<small>Unitless midpoints</small>':
        mode==='repeat'?'<h3>'+id+' · Replay</h3><p>The trace misses a plateau. Try a different synthetic window after approval.</p>':
        '<h3>'+id+' · Hold</h3><p>The signal is flat. Leave it out of the ranking and send it to a scientist.</p>'
      $('analysis').innerHTML='<div><span>REVIEW AGENT</span>'+text+'</div>'
      $('analysis').append(graph)
      $('graphic').innerHTML='<strong>IP-One · '+id+'</strong><div class="big">'+({rank:'Fit',repeat:'Replay',hold:'Hold'})[mode]+'</div><small>32 synthetic curves</small>'
      $('currentStep').textContent='PHERAstar FSX → Review agent'
    } else if(['result','review','end'].includes(mode)){
      $('finish').click()
      if(mode==='result'){
        if(workflow!=='ipone'&&workflow!=='arrestin') {
          $('curve').selectedIndex=0
          $('curve').onchange()
        }
        const label=workflow==='arrestin'?'P01-07 · Frame 7':workflow==='camp'?'P01-01 · Well A13':workflow==='ipone'?'IP-One · Synthetic fit':'LC-MS · Signal'
        $('graphic').innerHTML='<span>'+label+'</span><div id="focusPlot" style="width:100%"></div><small>'+(workflow==='arrestin'?'Duplicate detected':'Synthetic readout')+'</small>'
        slider=$('traceFrame')
      } else {
        const n=proposal.replay.length
        $('graphic').innerHTML='<strong>Review agent</strong><div class="big">'+n+' / '+proposal.observed+'</div><div id="decision">'+proposal.hold.length+' held for review<span>Approve &amp; simulate</span></div>'
      }
    } else {
      tab('map')
      $('graphic').innerHTML='<span>P01 · 16 × 24</span><div id="focusMap" style="width:100%"></div><small>'+layout.occupied+' wells · '+layout.volume_uL+' µL mock</small>'
    }
    lastMethod=''
  }
  window.shot=async ({u,ratio,code,workflow})=>{
    if(mode==='result'){
      if(slider){
        slider.value=workflow==='arrestin'?7:workflow==='camp'?7:1+Math.round(u*10)
        slider.oninput()
      }
      $('focusPlot').replaceChildren($('chart').cloneNode(true))
    }else if(mode==='review'||mode==='end'){
      if(!approved&&workflow==='plasma'&&(mode==='end'||u>.52)){
        approved=true
        document.querySelector('#agentActions .jump').click()
        $('play').click()
        const b=$('decision').querySelector('span')
        b.classList.add('ok')
        b.textContent='R01 scheduled'
        $('currentStep').textContent='Approved replay · R01'
        $('course').textContent='4 traces · 4 held for review'
        const tracks=document.querySelectorAll('#lanes .track')
        const active=tracks[1]
        $('stripe').replaceChildren(...Array.from(active.querySelectorAll('button'),b=>{
          const node=document.createElement('span')
          node.style.cssText=b.style.cssText
          return node
        }),document.createElement('em'))
      }
    }else if(!['rank','hold','repeat'].includes(mode)){
      $('scrub').value=start+(end-start)*u
      $('scrub').oninput()
      const clone=$('wells').cloneNode(true)
      clone.removeAttribute('id')
      $('focusMap').replaceChildren(clone)
    }
    $('where').textContent=$('custody').textContent
    if(mode==='checks') $('where').textContent='Schedule → Dispatcher'
    if(mode==='dispatch') $('where').textContent='OpenRSI → Hamilton STAR'
    if(mode==='overview' && workflow==='ipone') $('where').textContent='IP-One · Two parallel bookings'
    $('timestamp').textContent=$('clock').textContent
    $('stripe').lastChild.style.left=100*Number($('scrub').value)/Number($('scrub').max)+'%'
    $('progress').style.width=ratio*100+'%'
    if(lastMethod!==code.label+code.first){
      $('method').textContent=code.label
      $('textRows').replaceChildren(...code.lines.map((line,index)=>{
        const el=document.createElement('div')
        const num=document.createElement('b')
        num.textContent=index+code.first
        el.append(num)
        const parts=line.split(/("[^"]*"|\b(?:def|return|in|for|if|None|not|is|and|True|False)\b)/g)
        parts.forEach((part,j)=>{
          if(j%2===0) el.append(part)
          else {const token=document.createElement('i');token.textContent=part;el.append(token)}
        })
        return el
      }))
      const box=$('listing')
      box.style.fontSize='20px'
      for (let size=19;size>=15 && box.scrollHeight>box.clientHeight;size--) box.style.fontSize=size+'px'
      if(box.scrollHeight>box.clientHeight)throw Error('Listing overflow '+code.label)
      lastMethod=code.label+code.first
    }
    Array.from($('textRows').children).forEach((el,i)=>el.className=i+code.first===code.line?'hit':'')
    if(!$('textRows').querySelector('.hit')) throw Error('No line in '+code.label)
    if($('graphic').scrollHeight>$('graphic').clientHeight+1) throw Error('Graphic overflow')
    await new Promise(requestAnimationFrame)
  }
}

const browser=await chromium.launch({channel:'chrome',args:['--enable-gpu','--ignore-gpu-blocklist',...(process.platform==='darwin'?['--use-angle=metal']:[])]})
let encoder
try{
  const p=await browser.newPage({offline:true,viewport:{width:1080,height:1350}})
  const errors=[]
  p.on('pageerror',e=>errors.push(e.message))
  p.on('console',m=>{if(m.type()==='warning'&&!m.text().includes('GPU'))console.warn(m.text().slice(0,140))})
  await p.goto(pathToFileURL(resolve(file)).href)
  await p.waitForFunction(()=>document.getElementById('scene').style.opacity==='1',null,{timeout:12000})
  await p.evaluate(install,css)
  if(video){
    encoder=spawn(process.env.FFMPEG||'ffmpeg',['-hide_banner','-loglevel','error','-n','-f','image2pipe','-framerate',String(framesPerSecond),'-vcodec','mjpeg','-i','-','-an','-c:v','libx264','-preset','fast','-crf','16','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-movflags','+faststart',output],{stdio:['pipe','ignore','inherit']})
  }
  let frame=0
  for(const [workflow,key,duration,title,format] of shots){
    const {run,plan}=plans[workflow]
    const step=plan.steps.find(s=>s.key===key)
    await p.evaluate(settings=>window.cut(settings),{workflow,key,title,format,step,layout:plan.layouts.P01,proposal:run.proposal})
    const n=duration*framesPerSecond
    for(let i=0;i<n;i++){
      const u=Math.min(.9999,(i+.1)/n)
      let phase=u
      if(workflow==='plasma'&&key==='frames') phase=format==='overview'?.35*u:.35+.65*u
      if(workflow==='ipone'&&key==='dose') phase=format==='checks'?.35*u:.35+.65*u
      const code=excerpt(workflow,key,step,format==='checks'||format==='dispatch'?u:phase,format)
      if(!video&&i!==0&&i!==Math.floor(.55*n)&&i!==n-1)continue
      await p.evaluate(data=>window.shot(data),{u:phase,ratio:(frame+1)/total,code,workflow})
      if(errors.length)throw Error(errors.join(' / '))
      if(mode==='--cover'){
        await p.waitForTimeout(450)
        await p.screenshot({path:output})
        break
      }
      if(!video)continue
      const jpeg=await p.screenshot({type:'jpeg',quality:94})
      if(!encoder.stdin.write(jpeg)) await once(encoder.stdin,'drain')
      frame++
    }
    console.log(workflow,key,format||'trace',frame+'/'+total)
    if(mode==='--cover')break
  }
  if(encoder){
    const exit=once(encoder,'exit')
    encoder.stdin.end()
    if((await exit)[0]!==0)throw Error('FFmpeg failed')
  }
} finally {
  if(encoder?.exitCode===null)encoder.kill()
  await browser.close()
}
