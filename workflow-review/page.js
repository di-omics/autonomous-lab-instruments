'use strict';
(() => {
 const B=WorkflowReview, $=id=>document.getElementById(id);
 const el=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n};
 const fmt=n=>n.toLocaleString('en-US');
 const rows=B.fixtures(catalog),methods=['Individual · ID check','Grouped · ID check','Grouped · by position','Grouped · status only'];
 const find=(id,which)=>rows.jobs.findIndex(j=>j.ticket.id===id&&j.which===which);
 let width=16, target=0, split=false, generation=0, runs=null, failure=null;
 function stress(){
   const base=B.stress(rows,width,false,target),fixed=B.stress(rows,width,true,target);
   const r=split?fixed:base;
   const boxes=$('tiles');
   boxes.dataset.many=String(width===64);
   const label=r.blocked===1?'ticket':'tickets';
   $('state').textContent=width===1?'Individual review':split?'After isolating the error':'Before isolating the error';
   $('headline').textContent=r.blocked+' '+label+' on hold';
   $('explain').textContent=width===1?'Each reply has its own request. There are no other tickets in the affected group.':
    split?'Only the misrouted reply stays on hold. The other '+(width-1)+' tickets have complete evidence. Group sizes checked along the faulty path were '+Array.from({length:fixed.splits+1},(_,i)=>width/(2**i)).join(' → ')+'.':
     'Ticket '+(target+1)+' has an unrecognized reply. A blanket hold also blocks '+base.collateral+' valid tickets. Split the group in half and recheck only the affected source.';
   $('hint').textContent=width===1?'Select a larger group to test shared requests.':'Choose a number to move the faulty reply.';
   $('tradeoff').textContent=width===1?'Across all 775 tickets, separate log and review requests take '+fmt(base.calls)+' calls.':
    'Across all 775 tickets, splitting the affected group takes '+fmt(fixed.calls)+' simulated calls instead of '+fmt(base.calls)+'. The extra '+(fixed.calls-base.calls)+' calls free '+base.collateral+' valid tickets. No measurement is repeated.';
   $('split').textContent=split?'Show blanket hold':'Split and recheck';
   $('split').disabled=width===1;$('move').disabled=width===1;
   boxes.replaceChildren(...Array.from({length:width},(_,i)=>{
     const cls=i===target?'bad':r.affected.includes(i)?'held':'ok';
     const b=el('button',String(i+1).padStart(2,'0'),cls);
     b.setAttribute('aria-pressed',String(i===target));
     b.setAttribute('aria-label','Ticket '+(i+1)+', '+({bad:'misrouted',held:'also held',ok:'cleared'})[cls]);
     b.onclick=()=>{target=i;stress();boxes.children[i].focus({preventScroll:true})};return b;
   }));
 }
 function chooseWidth(n){
   width=n;target=Math.min(target,width-1);split=false;
   for(const b of $('sizes').children)b.setAttribute('aria-pressed',String(Number(b.textContent)===n));
   stress();run();
 }
 for(const b of $('sizes').children)b.onclick=()=>chooseWidth(Number(b.textContent));
 $('split').onclick=()=>{split=!split;stress()};
 $('move').onclick=()=>{target=(target+1)%width;stress()};
 $('reset').onclick=()=>{target=0;split=false;stress()};
 function stat(count,label){const a=el('article');a.append(el('strong',count),el('span',label));return a}
 function table(){
   const base=runs[0].stats,group=runs[1].stats;
   const saving=100*(1-group.calls/base.calls);
   $('metrics').replaceChildren(
      stat(fmt(group.correct)+' / '+fmt(group.decisions),'Correct decisions by ticket'),
      stat(fmt(group.changed),'Changes in verdict or reason'),
      stat(saving.toFixed(1)+'%','Fewer simulated requests'));
   $('strategies').replaceChildren(...runs.map(({stats:s},i)=>{
     const tr=el('tr');if(s.falseAccept)tr.dataset.warn='';
     const th=el('th',methods[i]);th.scope='row';tr.append(th);
     for(const key of ['correct','falseAccept','falseHold','calls']) tr.append(el('td',fmt(s[key])));
     return tr;
   }));
   const pos=runs[2].stats;
   $('diagnosis').textContent='Both strict methods requested '+fmt(group.requested)+' records, including '+fmt(group.retried)+' follow-ups. '+
     (width===1?'At a batch size of one, grouped and individual requests are identical.':
     'At '+width+' tickets per request, the grouped method needed '+fmt(group.calls)+' calls. ')+
     (pos.falseAccept?'Matching by position falsely accepted '+fmt(pos.falseAccept)+(pos.falseAccept===1?' ticket.':' tickets.'):
       'This ordering produced no false accepts by position.');
   failure=null;
   for(const method of [2,3]) {
    const ix=runs[method].results.findIndex((r,i)=>r.decision==='accept'&&runs[0].results[i].decision==='hold');
    if(ix>=0){failure={method,ix};break;}
   }
   $('failure').disabled=!failure;
   $('failure').textContent=failure?'Inspect a false accept ↓':'No false accepts';
 }
 function inspect(){
   if(!runs)return;
   const pos=Number($('policy').value);
   const index=find($('instrument').value,Number($('scenario').value));
   const job=rows.jobs[index],ticket=job.ticket,outcome=runs[pos].results[index],expected=runs[0].results[index];
   const ev=outcome.evidence,logs=ev.log,reviews=ev.qc;
   const card=$('verdict'),ok=expected.decision===outcome.decision;
   card.replaceChildren(el('div',ticket.ref+' / '+methods[pos],'eyebrow'),
      el('h3',(ok?'Correct · ':'Incorrect · ')+(outcome.decision==='accept'?'Accept':'Hold')));
   let detail=B.why[outcome.reason];
   if(pos===3)detail='This rule checks only the first completion and review flags.';
   if(pos===2&&expected.reason==='duplicate'&&outcome.decision==='accept'){
     detail='The positional join separated two replies for this ticket. The conflicting evidence landed in another slot.';
   }
   if(!ok||expected.reason!==outcome.reason)detail+=' Ticket matching gives '+expected.decision+'. '+B.why[expected.reason];
   if(ev.follow.length)detail+=' One follow-up for '+ev.follow.join(' and ')+'.';
   card.append(el('p',detail));
   const fields=[
    ['Ticket','ref'],['Unit','unit'],['Run','run'],['Item','item'],['Timestamp','time'],
    ['State','state'],['Source','owner'],['Fingerprint','digest']
   ];
   const short=d=>d.slice(0,6)+'…'+d.slice(-4);
   $('detail').querySelector('tbody').replaceChildren(...fields.map(([name,key])=>{
     const tr=el('tr'),title=el('th',name);title.scope='row';tr.append(title);
     const want=key==='time'?ticket.from+' to '+ticket.until:key==='owner'?'Distinct':key==='state'?'Complete + pass':
       key==='digest'?short(ticket[key]):ticket[key];
     tr.append(el('td',want));
     [logs,reviews].forEach((rr,i)=>{
       const vv=rr.map(r=>r[key]),bad=rr.length!==1||vv.some(v=>key==='time'?v<ticket.from||v>ticket.until:
         key==='state'?v!==(i?'pass':'complete'):key==='owner'?logs[0]?.owner===reviews[0]?.owner:v!==ticket[key]);
       const td=el('td',vv.length?vv.map(v=>key==='digest'?short(v):v).join('\n'):'Missing',bad?'flag':'');
       if(key==='digest')td.title=vv.join('\n');tr.append(td);
     });
     return tr;
   }));
   $('contrast').textContent=pos===1?'Compare with position matching':'Compare with ticket matching';
   $('openTwin').href='../twins/?i='+encodeURIComponent(job.ticket.id)+'&seed=0';
 }
 function busy(state){
   for(const id of ['save','run','failure','contrast','policy','scenario','instrument'])$(id).disabled=state;
   if(!state)$('failure').disabled=!failure;
   $('compare').setAttribute('aria-busy',String(state));
 }
 async function run(){
   const stamp=++generation;
   busy(true);$('progress').textContent='Checking…';$('error').hidden=true;
   const shuffled=$('shuffled').checked;
   const next=[];
   try{
     for(const [batch,policy] of [[1,'strict'],[width,'strict'],[width,'position'],[width,'status']]){
       await new Promise(resolve=>setTimeout(resolve,1));
       if(stamp!==generation)return;
       next.push(B.score(rows,batch,shuffled,policy,next[0]?.results));
     }
     if(next[1].stats.changed||next[1].stats.wrongReason||next[0].stats.wrongReason)throw Error('Decision drift');
     runs=next;
     table();inspect();
     $('progress').textContent='Complete · '+width+' per call';busy(false);
   }catch(e){
     $('error').hidden=false;$('progress').textContent='Incomplete';
     $('metrics').replaceChildren();$('strategies').replaceChildren();$('diagnosis').textContent='';
     $('run').disabled=false;console.error(e);
   }
 }
 for(const [id,name] of catalog)$('instrument').add(new Option(name,id));
 B.cases.forEach(([,name],i)=>$('scenario').add(new Option(name,String(i))));
 $('instrument').value=catalog.some(r=>r[0]==='opentrons-flex')?'opentrons-flex':catalog[0][0];
 $('scenario').value='11';
 for(const id of ['instrument','scenario','policy'])$(id).onchange=inspect;
 $('contrast').onclick=()=>{$('policy').value=$('policy').value==='1'?'2':'1';inspect()};
 $('failure').onclick=()=>{
   if(!failure)return;
   const job=rows.jobs[failure.ix];
   $('instrument').value=job.ticket.id;$('scenario').value=job.which;$('policy').value=failure.method;
   inspect();location.hash='cases';$('cases').scrollIntoView({block:'start'});
 };
 $('run').onclick=run;$('shuffled').onchange=run;
 $('save').onclick=()=>{
   const data={scope:'Synthetic records only',hardware_runs:0,model_calls:0,entries:catalog.length,
      shuffled:$('shuffled').checked,scenarios:B.cases.map(c=>c[0]),methods:runs.map(r=>r.stats),
      oneBadReply:[false,true].map(iso=>B.stress(rows,width,iso,target))};
   const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)+'\n'],{type:'application/json'}));
   const a=el('a');a.href=url;a.download='openrsi-review-'+width+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),5000);
 };
 stress();run();
})();
