import {bundle,calls} from './protocol.js'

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
    const parts=line.split(/(#.*|"[^"]*"|\b(?:def|class|return|import|from|in|if|for|None|is|and|or|not|else|True|False)\b)/g)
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

export function inspector(seek,pause) {
  let plan,source,lines,steps,active,method,first,last,phases,loading=false
  const file=$('file')
  function render(){
    if(!source || !method) return
    first=lines.findIndex(l=>l.startsWith('    def '+method+'('))
    last=lines.indexOf('',first)
    if(first<0 || last<=first) throw Error('Missing method '+method)
    $('lineRef').textContent='openrsi.py · L'+(first+1)+'–'+last
    $('snippet').replaceChildren(snippet(lines,first,last,true))
    $('snippet').scrollLeft=0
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
  $('jumpMethod').onclick=()=>jump(first,last)
  function jumpFunction(name){
    const start=lines.findIndex(l=>l.startsWith('def '+name+'('))
    jump(start,lines.indexOf('',start))
  }
  $('jumpRun').onclick=()=>jumpFunction('replay')
  $('jumpTransfer').onclick=()=>jumpFunction('transfer')
  $('jumpStep').onclick=()=>{
    const entry=JSON.stringify(active,null,2).split('\n')
    const start=lines.findIndex((l,i)=>l.trim()===entry[1].trim() && lines[i+1]?.trim()===entry[2].trim())-1
    jump(start,start+entry.length)
  }
  $('expand').onclick=()=>{
    pause()
    $('fullCode').replaceChildren(snippet(lines,0,lines.length))
    file.showModal()
    jump(first,last)
  }
  $('closeFile').onclick=()=>file.close()
  $('codeStep').onchange=()=>seek(steps[$('codeStep').selectedIndex].start)

  function configure(next){
    plan=next
    active=method=null
    const names=Object.keys(plan.teach_points)
    $('coverage').textContent=names.length+' virtual · 0 calibrated'
    $('anchors').replaceChildren(...names.map(name=>{
      const row=document.createElement('li')
      row.textContent=name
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
  function paint(event,now){
    if(active?.plate!==event.plate || active.key!==event.key){
      active=steps.find(s=>s.key===event.key)
      const {source:from,target:to}=active
      $('codeStep').value=event.key
      $('route').textContent=to?from+' → '+to:from+' · '+event.key+' · '+(event.end-event.start)+' s'
      for(const row of $('anchors').children) row.classList.toggle('used',row.textContent===from||row.textContent===to)
      phases=calls(active)
      $('phases').hidden=!to
      $('phases').replaceChildren(...(to?phases:[]).map(({at,method})=>{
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
  }
  return {configure,select,paint}
}
