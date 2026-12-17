import {report} from './agent.js'

const $=id=>document.getElementById(id)
function button(label,action,primary=false){
  const b=document.createElement('button')
  b.textContent=label
  b.onclick=action
  if(primary) b.className='jump'
  $('agentActions').append(b)
}

export function reviewPanel(clock,observe,decide){
  let previous,stage
  return (run,now)=>{
    const current=now<run.ready?'observing':now<run.end?'running':'complete'
    if(previous===run && current===stage) return
    previous=run
    stage=current
    const status=report(run,now)
    const title=$('agentTitle'), info=$('agentInfo')
    $('agentActions').replaceChildren()
    $('evidence').hidden=current==='observing'
    if(current==='observing'){
      title.textContent='Waiting for primary results'
      info.textContent='After every plate reports, the agent separates repeat candidates from records that need review.'
      button('Inspect at QC →',observe,true)
      return
    }
    const {observed,pass,hold,replay,rule,reservation}=status.proposal
    const frames=[...new Set(status.proposal.changes.flatMap(c=>c.frames||[]))]
    const reason=run.workflow==='ipone'?'Recheck out-of-range fits on a different synthetic scale.':'Rebuild frame '+frames.join(', ')+' for each flagged trace. Keep '+hold.length+' frozen traces on hold.'
    if(run.revision==='pending'){
      title.textContent='Proposed replay · '+replay.length+' of '+observed+' traces'
      info.textContent=reason+' Approval adds one virtual plate after '+clock(run.ready)+'.'
      button('Decline',()=>decide('declined'))
      button('Approve & simulate',()=>decide('approved'),true)
    } else if(run.revision==='declined'){
      title.textContent='Replay declined'
      info.textContent='The primary results are unchanged. No follow-up was scheduled.'
      button('Reopen proposal',()=>decide('pending'))
    } else if(current==='running'){
      title.textContent='R01 · Simulating the approved replay'
      info.textContent='The schedule now includes '+replay.length+' traces. '+hold.length+' remain on hold.'
    } else {
      title.textContent=status.recovered.length+' of '+replay.length+' replayed traces passed'
      info.textContent=status.held.length+' still need review. Compare the original and replayed signals in Results.'
      button('Reset review',()=>decide('pending'))
    }
    const dl=$('evidenceData')
    dl.replaceChildren()
    for(const [term,value] of [
      ['Policy',rule],['Primary',pass.length+' pass · '+replay.length+' repeat · '+hold.length+' review'],
      ...(run.proposal.shortlist.length?[['Initial shortlist',run.proposal.shortlist.map(c=>c.code+' · '+c.midpoint.toFixed(2)).join(' / ')]]:[]),
      ['Replay IDs',replay.join(' · ')],['Hold IDs',hold.join(' · ')],
      ['Schedule',reservation?reservation.reply+' · '+reservation.seconds+' s wait':'No declined reservation'],
      ['Decision',status.events.map(e=>clock(e.at)+' '+e.event).join(' → ')],
      ['Scope','One simulation revision at most. No physical action.']
    ]){
      const dt=document.createElement('dt'),dd=document.createElement('dd')
      dt.textContent=term
      dd.textContent=value
      dl.append(dt,dd)
    }
  }
}
