/* A ticket identifies the request. The fields inside each reply must also match.
   No device calls, network requests or input files are available to the policy. */
'use strict';
const WorkflowReview = (() => {
  const cases = [
    ['clean','Complete pair','match'],
    ['rename','Renamed export','match'],
    ['lateLog','Run log arrives late','match'],
    ['lateQC','Review arrives late','match'],
    ['missing','Review never arrives','missing'],
    ['stale','Stale timestamp','time'],
    ['wrongRun','Different run','run'],
    ['wrongUnit','Different unit','unit'],
    ['swapped','Different item','item'],
    ['digest','Changed fingerprint','digest'],
    ['duplicate','Duplicate run log','duplicate'],
    ['conflict','Conflicting reviews','duplicate'],
    ['stopped','Run stopped early','incomplete'],
    ['failed','Review failed','quality'],
    ['self','Same reviewer','reviewer'],
    ['prior','Previously credited','replay']
  ];
  const why = {
    match:'A single log and a single independent review match the ticket.',
    missing:'One source is still missing after the allowed follow-up.',
    duplicate:'Multiple replies for one ticket make the evidence ambiguous. No row can silently overwrite another.',
    time:'At least one reply falls outside the ticket window.',
    run:'The reported run differs from the ticket.',
    unit:'The unit or catalog entry differs from the ticket.',
    item:'The reviewed item differs from the recorded item.',
    digest:'The trace fingerprint does not match the reference.',
    incomplete:'The run is incomplete, even if the other fields match.',
    quality:'The quality record does not say pass.',
    reviewer:'The two source aliases must be distinct and present.',
    replay:'A prior receipt already claims this unit and run.',
    routing:'A reply is missing its routing key or belongs to a different ticket.',
    invalid:'The ticket or reply is malformed.'
  };
  const pad=(n,k)=>String(n).padStart(k,'0');
  const validID=v=>typeof v==='string' && /^[a-zA-Z0-9][a-zA-Z0-9_.-]*$/.test(v);
  const digest=v=>typeof v==='string' && /^[0-9a-f]{64}$/.test(v) && new Set(v).size>1;
  const key=t=>JSON.stringify([t.id,t.unit,t.run]);
  const answer=reason=>({decision:reason==='match'?'accept':'hold',reason});
  const validRow=r=>r!==null && typeof r==='object' && !Array.isArray(r);

  // Vary the fault for each entry once per round. Shared run labels make a
  // join on run alone ambiguous, including across different request batches.
  function fixtures(catalog) {
    const jobs=[], prior=new Set(), register=new Map();
    if (!catalog.length || catalog.length>775 ||
        new Set(catalog.map(t=>t[0])).size!==catalog.length)
      throw Error('Expected a nonempty catalog of up to 775 distinct IDs.');
    for(let round=0;round<cases.length;round++) {
      for(const [i,[id,model,hash]] of catalog.entries()) {
        if(!validID(id)||!digest(hash))throw Error('Invalid catalog evidence');
        const which=(i+round)%cases.length, variant=cases[which][0];
        const ticket={ref:'T'+pad(round*catalog.length+i,5),id,unit:'U'+pad(i,4),
          run:'R'+pad(round,2)+'-'+pad(i%7,2),item:'B'+pad(i+round*catalog.length,5),
          digest:hash,from:20,until:80};
        const {ref,unit,run,item}=ticket;
        const fields={ref,id,unit,run,item,digest:hash};
        const log={...fields,time:32,owner:'station',state:'complete',file:'entry.json'};
        const qc={...fields,time:55,owner:'audit',state:'pass'};
        const sources={log:[log],qc:[qc]}, retry={log:[],qc:[]};
        switch(variant) {
          case 'rename': qc.file='copy.json';break;
          case 'lateLog': retry.log=sources.log; sources.log=[];break;
          case 'lateQC': retry.qc=sources.qc; sources.qc=[];break;
          case 'missing': sources.qc=[];break;
          case 'stale': qc.time=ticket.from-1;break;
          case 'wrongRun': log.run='R99-00';break;
          case 'wrongUnit': qc.unit='U9001';break;
          case 'swapped': qc.item='B99999';break;
          case 'digest': qc.digest=(hash[0]==='a'?'b':'a')+hash.slice(1);break;
          case 'duplicate': sources.log.push({...log});break;
          case 'conflict': sources.qc.push({...qc,state:'fail'});break;
          case 'stopped': log.state='stopped';break;
          case 'failed': qc.state='fail';break;
          case 'self': qc.owner=log.owner;break;
          case 'prior': prior.add(key(ticket));break;
        }
        // No fault labels, expected answers or lookup functions in tickets.
        register.set(ref,{sources,retry});
        jobs.push({ticket,which,model});
      }
    }
    function lookup(source,refs,again,unordered) {
      const rows=refs.flatMap(ref=>register.get(ref)[again?'retry':'sources'][source]);
      if(unordered && refs.length>1){
        if(source==='log')rows.reverse();
        else if(rows.length>1)rows.push(rows.shift());
      }
      return rows;
    }
    return {jobs,prior,lookup};
  }

  function ticketOK(t){
    return validRow(t)&&[t.ref,t.id,t.unit,t.run,t.item].every(validID)&&digest(t.digest)&&
      Number.isSafeInteger(t.from)&&Number.isSafeInteger(t.until)&&t.from<t.until;
  }
  function check(t,logs,reviews,prior){
    if(!ticketOK(t)||!Array.isArray(logs)||!Array.isArray(reviews)||!(prior instanceof Set))
      return answer('invalid');
    if(logs.length>1||reviews.length>1)return answer('duplicate');
    for(const r of [...logs,...reviews]){
      if(!validRow(r))return answer('invalid');
      if(r.ref!==t.ref)return answer('routing');
      if(r.id!==t.id||r.unit!==t.unit)return answer('unit');
      if(r.run!==t.run)return answer('run');
      if(r.item!==t.item)return answer('item');
      if(r.digest!==t.digest)return answer('digest');
      if(!Number.isSafeInteger(r.time)||r.time<t.from||r.time>t.until)return answer('time');
      if(!validID(r.owner))return answer('reviewer');
    }
    if(logs.length && logs[0].state!=='complete')return answer('incomplete');
    if(reviews.length && reviews[0].state!=='pass')return answer('quality');
    if(prior.has(key(t)))return answer('replay');
    if(!logs.length||!reviews.length)return answer('missing');
    if(logs[0].owner.toLowerCase()===reviews[0].owner.toLowerCase())return answer('reviewer');
    return answer('match');
  }

  function groups(tickets,width){
    const out=[];
    for(let i=0;i<tickets.length;i+=width)out.push(tickets.slice(i,i+width));
    return out;
  }
  function process(tickets,prior,lookup,width=1,unordered=true,policy='strict',isolate=false) {
    if(!Number.isInteger(width)||width<1||width>64||!['strict','position','status'].includes(policy))
      throw Error('Invalid comparison settings');
    if(!(prior instanceof Set))throw Error('Expected a prior receipt index');
    if(!tickets.every(ticketOK)||new Set(tickets.map(t=>t.ref)).size!==tickets.length)
      throw Error('Each ticket needs its own valid reference');
    const calls={first:0,follow:0,requested:0,returned:0,retried:0,splits:0};
    const byRef=new Map(tickets.map(t=>[t.ref,{log:[],qc:[],follow:[],invalid:false}]));
    const seen=new Set(prior), duplicates=new Set();
    for(const t of tickets) {
      if(seen.has(key(t)))duplicates.add(key(t));
      seen.add(key(t));
    }
    function fetchRows(source,items,again,chunk=width){
      for(const pack of groups(items,chunk)){
        const refs=pack.map(t=>t.ref), allowed=new Set(refs);
        const rows=lookup(source,refs,again,unordered);
        calls[again?'follow':'first']++;calls.requested+=refs.length;
        if(again)calls.retried+=refs.length;
        if(Array.isArray(rows))calls.returned+=rows.length; // Includes rejected envelopes.
        if(!Array.isArray(rows)||rows.some(r=>!validRow(r)||!allowed.has(r.ref))){
          // Never retry a contradictory keyed record. Only split a response
          // containing a routing error and a gap, with no duplicate or other
          // conflict on any key that was returned. Input snapshots are frozen.
          if(isolate&&pack.length>1&&Array.isArray(rows)&&rows.length===refs.length &&
              rows.every(validRow)&&new Set(rows.map(r=>r.ref)).size===rows.length){
            const present=new Map(rows.map(r=>[r.ref,r]));
            const consistent=pack.every(t=>{
              const r=present.get(t.ref);
              if(!r)return true;
              return check(t,source==='log'?[r]:[],source==='qc'?[r]:[],duplicates).reason==='missing';
            });
            if(consistent){
              calls.splits++;
              fetchRows(source,pack,again,Math.ceil(pack.length/2));
              continue;
            }
          }
          for(const ref of refs)byRef.get(ref).invalid=true;
          continue;
        }
        for(const [j,row] of rows.entries()){
          // The positional control deliberately assumes return order. Surplus
          // rows still count and are put back under their real reference.
          const dest=policy==='position'&&j<refs.length?refs[j]:row.ref;
          byRef.get(dest)[source].push(row);
        }
      }
    }
    for(const src of ['log','qc'])fetchRows(src,tickets,false);
    const follow={log:[],qc:[]};
    for(const t of tickets){
      const e=byRef.get(t.ref);
      if(!e.invalid && check(t,e.log,e.qc,duplicates).reason==='missing'){
        for(const src of ['log','qc'])if(!e[src].length){
          follow[src].push(t);e.follow.push(src);
        }
      }
    }
    for(const src of ['log','qc'])fetchRows(src,follow[src],true);
    const results=tickets.map(t=>{
      const e=byRef.get(t.ref);
      let outcome=e.invalid?answer('routing'):check(t,e.log,e.qc,duplicates);
      if(policy==='status'&&!e.invalid)
        outcome=answer(e.log[0]?.state==='complete'&&e.qc[0]?.state==='pass'?'match':'incomplete');
      return {...outcome,evidence:e};
    });
    return {results,calls};
  }

  // The fixture key is consulted only after both sources have been processed.
  function score(dataset,width,unordered=true,policy='strict',baseline=null){
    const {jobs,prior,lookup}=dataset;
    const {results,calls}=process(jobs.map(j=>j.ticket),prior,lookup,width,unordered,policy);
    const m={width,policy,decisions:jobs.length,calls:calls.first+calls.follow,...calls,
      correct:0,accept:0,hold:0,falseAccept:0,falseHold:0,wrongReason:0,changed:0};
    for(const [i,r] of results.entries()){
      const want=answer(cases[jobs[i].which][2]);
      m[r.decision]++;
      if(r.decision===want.decision)m.correct++;
      else if(r.decision==='accept')m.falseAccept++;
      else m.falseHold++;
      if(r.reason!==want.reason)m.wrongReason++;
      if(baseline && (r.decision!==baseline[i].decision || r.reason!==baseline[i].reason))m.changed++;
    }
    return {stats:m,results};
  }
  // Independent stress test. Change only the routing key of one QC reply
  // in a clean snapshot. All other tickets must remain reviewable.
  function stress(dataset,width,isolate=false,target=0){
    const clean=dataset.jobs.filter(job=>cases[job.which][0]==='clean');
    const tickets=clean.map(j=>j.ticket);
    if(!Number.isInteger(target)||target<0||target>=tickets.length)throw Error('Invalid target');
    const bad=tickets[target].ref;
    const lookup=(src,refs,again,unordered)=>dataset.lookup(src,refs,again,unordered)
      .map(row=>src==='qc'&&row.ref===bad?{...row,ref:'unknown-ticket'}:row);
    const {results,calls}=process(tickets,dataset.prior,lookup,width,true,'strict',isolate);
    const affected=results.flatMap((result,i)=>result.decision==='hold'?[i]:[]);
    return {width,isolate,total:tickets.length,target,blocked:affected.length,
      culpritHeld:affected.includes(target),collateral:affected.filter(i=>i!==target).length,
      calls:calls.first+calls.follow,requested:calls.requested,splits:calls.splits,affected};
  }
  return {cases,why,fixtures,check,process,score,stress};
})();
if(typeof module!=='undefined'&&module.exports)module.exports=WorkflowReview;
