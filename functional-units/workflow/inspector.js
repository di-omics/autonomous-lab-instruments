import {bundle,calls,ref,declined} from './protocol.js'
import {names} from './model.js'

const $=id=>document.getElementById(id)
const labels={dispatch:'Reserve',take:'Pick',place:'Place',verify:'Verify'}

export function download(name,text,type) {
  const url=URL.createObjectURL(new Blob([text],{type}))
  const link=document.createElement('a')
  link.href=url
  link.download=name
  link.click()
  setTimeout(()=>URL.revokeObjectURL(url),10000)
}

// Use the actual downloadable file for both views, including its line numbers.
function snippet(lines,first,last,compact=false) {
  const fragment=document.createDocumentFragment()
  for (let index=first;index<last;index++) {
    const row=document.createElement('span')
    row.className='pyline'
    row.dataset.number=index+1
    const line=compact?lines[index].slice(4):lines[index]
    const parts=line.split(/(#.*|"[^"]*"|\b(?:def|class|return|import|from|in|if|for|None|elif|is|and|or|not|else|True|False)\b)/g)
    parts.forEach((part,i)=>{
      if (!(i%2)) return row.append(part)
      const token=document.createElement('span')
      token.className=part.startsWith('#')?'comment':part.startsWith('"')?'string':'keyword'
      token.textContent=part
      row.append(token)
    })
    fragment.append(row)
  }
  return fragment
}

const classes={el406:'SimEL406',stx220:'SimLiCONiC',star:'SimSTAR',arm:'VirtualPF400',
  lcms:'SimLCMS',hotel:'SimHotel',pherastar:'SimPHERAstar',qc:'SimReview'}

// The file contains several classes. Bound searches by class and indentation,
// so changing the order of handlers or adding a blank line is harmless.
export function block(lines,cls,method) {
  const base=cls?lines.findIndex(l=>l.startsWith('class '+cls+'(')||l===`class ${cls}:`):-1
  const indent=cls?'    ':''
  for(let i=base+1;i<lines.length;i++){
    if(cls && lines[i].trim() && !lines[i].startsWith(indent)) break
    if(!lines[i].startsWith(indent+'def '+method+'(')) continue
    let end=i+1
    while(end<lines.length && (!lines[end].trim()||lines[end].startsWith(indent+' '))) end++
    while(!lines[end-1].trim()) end--
    return [i,end]
  }
  throw Error('Missing Python method '+cls+'.'+method)
}

export function inspector(seek,pause,clock) {
  let plan,source,lines,steps,active,method,phases,loading=false,sorted,byId,lastChanges
  const file=$('file')
  let view='handler',fn='start',rule='propose'
  const selection=()=>view==='agent'?['ReviewAgent',rule]:view==='handler'?[classes[active.device],method]:['Dispatcher',fn]
  function render(){
    if(!method) return
    const [cls,name]=selection()
    $('route').textContent=view==='queue'?'All plates · sorted by dispatch time':cls+'.'+name+'()'
    if(!source || view==='queue') return
    const [first,last]=block(lines,cls,name)
    $('lineRef').textContent='openrsi.py · L'+(first+1)+'–'+last
    $('snippet').replaceChildren(snippet(lines,first,last,true))
    $('snippet').scrollTop=0
  }
  function prepare(){
    lines=bundle(source,plan).split('\n')
    render()
  }
  async function load(){
    if(loading) return
    loading=true
    $('sourceError').hidden=true
    try {
      const res=await fetch(new URL('protocol.py',import.meta.url))
      if(!res.ok) throw Error('Source unavailable')
      source=await res.text()
      prepare()
      for(const b of document.querySelectorAll('.python, #expand')) b.disabled=false
    } catch(err){
      source=null
      $('sourceError').hidden=false
      $('snippet').textContent='Could not load openrsi.py.'
    } finally {
      loading=false
    }
  }
  $('retrySource').onclick=load
  for(const b of document.querySelectorAll('.python')) b.onclick=()=>download('openrsi.py',lines.join('\n'),'text/x-python')
  function jump(a,b){
    const panel=$('fullCode')
    for (const row of panel.querySelectorAll('.focus')) row.classList.remove('focus')
    const rows=panel.children
    for(let i=a;i<b;i++) rows[i].classList.add('focus')
    panel.scrollTop=Math.max(0,rows[a].offsetTop-40)
    panel.scrollLeft=0
  }
  $('jumpMethod').onclick=()=>jump(...block(lines,classes[active.device],method))
  $('jumpRun').onclick=()=>jump(...block(lines,'Dispatcher','run'))
  $('jumpRoutes').onclick=()=>jump(...block(lines,'Dispatcher','bind_routes'))
  $('jumpTransfer').onclick=()=>jump(...block(lines,null,'transfer'))
  $('jumpStep').onclick=()=>{
    const entry=JSON.stringify(active,null,2).split('\n')
    const start=lines.findIndex((l,i)=>l.trim()===entry[1].trim() && lines[i+1]?.trim()===entry[2].trim())-1
    jump(start,start+entry.length)
  }
  $('expand').onclick=()=>{
    pause()
    $('fullCode').replaceChildren(snippet(lines,0,lines.length))
    file.showModal()
    jump(...block(lines,...selection()))
  }
  $('closeFile').onclick=()=>file.close()
  $('codeStep').onchange=()=>navigate(steps[$('codeStep').selectedIndex])
  function navigate(s){
    seek(s.start,s.plate)
    switchView('handler')
    $('body').scrollTop=0
  }
  function switchView(next){
    view=next
    for(const b of $('views').children) b.setAttribute('aria-pressed',b.dataset.view===view)
    for(const b of $('functions').children) b.setAttribute('aria-pressed',b.dataset.fn===fn)
    for(const b of $('policy').children) b.setAttribute('aria-pressed',b.dataset.rule===rule)
    $('policy').hidden=view!=='agent'
    $('functions').hidden=view!=='dispatcher'
    $('phases').hidden=view!=='handler'||!active?.target
    $('sourceView').hidden=view==='queue'
    $('queue').hidden=view!=='queue'
    if(view==='queue') focusQueue()
    render()
  }
  for(const b of $('views').children) b.onclick=()=>switchView(b.dataset.view)
  for(const b of $('policy').children) b.onclick=()=>{rule=b.dataset.rule;switchView('agent')}
  for(const b of $('functions').children) b.onclick=()=>{fn=b.dataset.fn;switchView('dispatcher')}

  function focusQueue(){
    const row=$('queue').querySelector('[aria-current]')
    if(row) $('queue').scrollTop=row.offsetTop-48
  }
  function configure(next){
    plan=next
    active=method=lastChanges=null
    const locations=Object.keys(plan.teach_points)
    $('coverage').textContent=locations.length+' virtual · 0 calibrated'
    $('anchors').replaceChildren(...locations.map(name=>{
      const row=document.createElement('li')
      row.textContent=name
      return row
    }))
    sorted=[...plan.steps].sort((a,b)=>a.start-b.start || (b.key==='qc')-(a.key==='qc'))
    byId=new Map(sorted.map(s=>[ref(s),s]))
    $('queue').replaceChildren(...sorted.map(s=>{
      const row=document.createElement('button')
      row.innerHTML='<time></time><span></span><small></small>'
      row.firstChild.textContent=clock(s.start)
      row.children[1].textContent=s.plate+' · '+names[s.device]
      row.lastChild.textContent=s.action+'()'
      row.onclick=()=>navigate(s)
      return row
    }))
    if(source) prepare()
    else load()
  }
  function select(plate){
    steps=plan.steps.filter(s=>s.plate===plate.id)
    $('codeStep').replaceChildren(...plate.events.map((e,i)=>new Option(
      plate.id+' · '+String(i+1).padStart(2,'0')+'  '+e.title,e.key)))
  }
  function info(now){
    const running=sorted.filter(s=>s.start<=now&&now<s.end)
    const token=ref(active)+'|'+running.map(ref).join(',')
    if(lastChanges===token) return
    lastChanges=token
    for(const [i,row] of [...$('queue').children].entries()){
      const step=sorted[i]
      row.classList.toggle('running',running.includes(step))
      row.classList.toggle('past',step.end<=now)
      if(step===active) row.setAttribute('aria-current','step')
      else row.removeAttribute('aria-current')
    }
    if(view==='queue') focusQueue()
    const dl=$('dispatchInfo')
    dl.replaceChildren()
    function line(term,value){
      const dt=document.createElement('dt'), dd=document.createElement('dd')
      dt.textContent=term
      if(Array.isArray(value)) for(const s of value){
        const b=document.createElement('button')
        b.textContent=(s.plate===active.plate?'':s.plate+' · ')+names[s.device]+' / '+s.key
        b.onclick=()=>navigate(s)
        dd.append(b)
      } else dd.textContent=value
      dl.append(dt,dd)
    }
    const {start,end,source,target,reply,after,locks}=active
    line('Dispatch',clock(start)+' → '+names[active.device])
    const response=declined(active)?start:end
    line(now>=response?'Reply':'Expected',clock(response)+' · '+reply)
    if(declined(active)) line('Retry',clock(end)+' · Plate stays parked')
    line('Plate',target?source+' → '+target:source)
    if(after.length) line('After',after.map(key=>byId.get(key)))
    const others=running.filter(s=>s!==active)
    if(others.length) line('In parallel',others)
    line('Reserved',locks.join(' · ')||'No shared device')
    const next=sorted.filter(s=>s.after.includes(ref(active)))
    if(next.length) line('Next',next)
  }
  function paint(event,now){
    if(active?.plate!==event.plate || active.key!==event.key){
      active=byId.get(ref(event))
      $('codeStep').value=event.key
      for(const row of $('anchors').children) row.classList.toggle('used',row.textContent===active.source||row.textContent===active.target)
      phases=calls(active)
      $('phases').hidden=view!=='handler'||!active.target
      $('phases').replaceChildren(...(active.target?phases:[]).map(({at,method})=>{
        const b=document.createElement('button')
        b.textContent=labels[method]
        b.dataset.method=method
        b.title=method+'() · +'+(at-active.start).toFixed(2)+' s'
        b.onclick=()=>seek(at)
        return b
      }))
      method=null
    }
    const current=phases.findLast(c=>c.at<=now).method
    if(current!==method){
      method=current
      for(const b of $('phases').children) b.setAttribute('aria-pressed',b.dataset.method===method)
      render()
    }
    info(now)
  }
  return {configure,select,paint}
}
