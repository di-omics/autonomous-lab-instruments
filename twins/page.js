(function(){
  'use strict';
  const $=id=>document.getElementById(id);
  const root='https://github.com/di-omics/autonomous-lab-instruments';
  const roles={adapter:'Device adapter',readback:'Read-only interface',data:'Data reader',gap:'No dedicated code'};
  const num=n=>n.toLocaleString('en-US');
  const name=t=>t[1]+' '+t[2];
  function el(tag,text,cls){
    const e=document.createElement(tag);
    if(text!==undefined)e.textContent=text;
    if(cls)e.className=cls;
    return e;
  }
  function fact(id,what,value){
    const row=el('div',what,'fact');
    row.append(el('b',value));$(id).append(row);
  }
  function results(data){
    const n=data.meta.trials_per_policy;
    for(const [key,title] of [['scripted','Check each reply'],['blind','1 pass'],['always_hold','Always stop']]){
      const score=data.meta.correct[key], box=el('div','','meter'), span=el('span',title);
      span.append(el('strong',num(score)+' / '+num(n)));
      const line=el('i'), fill=el('b');fill.style.width=(score/n*100)+'%';
      line.append(fill);box.append(span,line);$('comparisons').append(box);
    }
    const sum=i=>num(data.twins.reduce((a,t)=>a+t[i],0));
    fact('proofList','Catalog entries',num(data.twins.length));
    fact('proofList','Shared simulation classes',data.meta.classes);
    fact('proofList','Synthetic reference trials passed',num(data.twins.reduce((n,t)=>n+t.evidence.reference,0)));
    fact('proofList','Shared record checks',num(data.twins.reduce((n,t)=>n+t.evidence.imports,0)));
    fact('proofList','Software checks on dedicated code',sum(8));
    fact('proofList','Protocol simulations',data.meta.protocol_twins);
    fact('proofList','Hardware runs in this benchmark',num(data.twins.reduce((n,t)=>n+t.evidence.hardware,0)));
    $('proofList').append(el('p','These results come from scripted tests. Agent and hardware performance remain unmeasured in this benchmark.','fine'));
  }
  function start(atlas){
    const {data,classes,scope}=atlas, src=root+'/blob/main/instrument-twins/';
    const items=new Map(data.twins.map(t=>[t[0],t]));
    const stops=FEATURED.map(f=>f[0]), tour=$('tour'), frame=$('room');
    let active=null,drawing=null,ready=false,view,stopAll,copyTimer,caseKey,seed,sequence=null;
    const single=createReplay(classes,(s,c,hidden)=>{seed=s;caseKey=c;sync(hidden);});
    function sync(hidden=false){
      const link=new URL(location.protocol==='https:'?location.origin+location.pathname:'https://di-omics.github.io/autonomous-lab-instruments/twins/');
      if(active){
        link.searchParams.set('i',active[0]);link.searchParams.set('seed',seed);link.searchParams.set('case',caseKey);
        $('copy').dataset.url=link.href;
      }
      if(location.protocol!=='file:'){
        const here=new URL(location.href);here.search=link.search;here.hash=active?'':'gallery';
        if(hidden)here.searchParams.delete('case');
        history.replaceState(history.state,'',here);
      }
    }
    $('copy').onclick=async()=>{
      const url=$('copy').dataset.url;
      try {
        await navigator.clipboard.writeText(url);$('copy').textContent='Link copied';
        clearTimeout(copyTimer);copyTimer=setTimeout(()=>$('copy').textContent='Copy link',1600);
      } catch(_){window.prompt('Copy the public simulation link',url);}
    };
    $('copy').title='Copy the public simulation link for this task';
    function tab(target){
      for(const [id,btn] of [['sample','sampleTab'],['code','codeTab'],['logPanel','logTab']]){
        $(id).hidden=target!==id;$(btn).setAttribute('aria-pressed',String(target===id));
      }
      if(target==='logPanel')$('log').scrollTop=$('log').scrollHeight;
    }
    $('sampleTab').onclick=()=>tab('sample');
    $('codeTab').onclick=()=>tab('code');
    $('logTab').onclick=()=>tab('logPanel');
    function software(t){
      const s=scope[t[0]]||{}, gap=t[7]==='gap';
      $('role').textContent=roles[t[7]];
      $('scope').textContent=s.info||(gap?'This entry uses a shared class simulation and observation importer.':'See the linked coverage record for the exact scope of this code.');
      $('missing').textContent=gap?s.todo||'A model-specific interface still needs verification.':'No hardware validation is included for this entry.';
      $('evidenceCounts').replaceChildren();
      fact('evidenceCounts','Scripted trials passed',t.evidence.passed+' / '+t.evidence.total);
      fact('evidenceCounts','Reference trials passed',t.evidence.reference+' / '+t.evidence.attempts);
      $('directory').href='../drivers/?q='+encodeURIComponent(t[0])+'#directory';
      fact('evidenceCounts','Shared record checks',t.evidence.imports);
      fact('evidenceCounts','Dedicated software checks',t[8]);
      $('source').href=src+(s.path||'fleet/results/adapter_coverage.tsv');
      $('source').textContent=gap||!s.path?'See the coverage register ↗':'See the implementation ↗';
      $('protocol').textContent=t[6]?'A separate protocol simulation is available.':'This entry uses a shared behavior class. No separate protocol simulation is counted.';
    }
    function focusHall(instant=false){
      if(ready&&!frame.hidden)frame.contentWindow.postMessage({type:'focus-instrument',id:active?.[0]||'',instant},location.origin);
    }
    async function renderDrawing(fromRoom=false){
      const id=active?.[0], useRoom=!active||stops.includes(id);
      let spec;
      frame.hidden=!useRoom;$('drawing').hidden=!!useRoom;
      $('noDrawing').hidden=true;$('resetView').hidden=true;
      if(useRoom){
        if(!frame.hasAttribute('src'))frame.src='hall/?v=studio1';
        if(!fromRoom)focusHall();
        $('viewLabel').textContent=frame.contentWindow.hallReady==='fallback'?'Still illustration':active?'Drag to rotate':'Select an instrument';
      }else{
        $('viewLabel').textContent='Loading illustration…';
        $('drawingNote').textContent='';
        $('drawing').setAttribute('aria-busy','true');
        try {spec=await WorldCatalog.visual(id);} catch(err){ console.warn('Drawing unavailable',err); }
        if(active?.[0]!==id)return;
        $('drawing').removeAttribute('aria-busy');
        if(!drawing&&spec)drawing=instrumentDrawing($('drawing'));
        const ok=spec&&drawing?.show(spec);
        $('drawing').hidden=!ok;$('resetView').hidden=!ok;$('noDrawing').hidden=!!ok;
        $('viewLabel').textContent=ok?'Drag to rotate':'';
      }
      const note=$('drawingNote');
      if(useRoom)note.textContent='Illustrated workcell.';
      else if(!spec)note.textContent='Drawing unavailable.';
      else if(id==='agilent-lionheart-fx'){
        const link=document.createElement('a');
        link.href='https://www.agilent.com/cs/library/specifications/public/Lionheart-FX-technical-details-5994-3591EN-agilent.pdf#page=2';
        link.textContent='Agilent dimensions';
        link.target='_blank';
        link.rel='noopener noreferrer';
        note.replaceChildren('Open-cover illustration. Interior details are approximate. ',link,'.');
      }else if(spec.generic)note.textContent='Generic illustration for this instrument class.';
      else note.textContent=spec.dims_status==='published'?'Illustration with published dimensions.':'Illustration with estimated dimensions.';
      note.append(' The simulation models responses only.');
    }
    $('resetView').onclick=()=>drawing?.reset();
    window.addEventListener('message',e=>{
      if(e.source!==frame.contentWindow||e.origin!==location.origin)return;
      if(e.data?.type==='hall-ready'){
        ready=true;focusHall(true);
        if(!frame.hidden&&frame.contentWindow.hallReady==='fallback')$('viewLabel').textContent='Still illustration';
        return;
      }
      if(e.data?.type!=='select-instrument')return;
      const {id}=e.data;
      if(id===''&&sequence){returnToCollection();return;}
      if(id===''||stops.includes(id))visit(id,'sample',{fromRoom:true,sequence});
    });
    function show(id){
      if(view!==id){single.pause();if(stopAll)stopAll();}
      view=id;
      document.body.dataset.view=id;
      for (const [v,link] of [['collection','twinsLink'],['gallery','hallLink'],['coverage','mapLink'],['results','methodLink']]){
        $(v).hidden=id!==v;
        if((id==='gallery'&&sequence?'collection':id)===v)$(link).setAttribute('aria-current','page');else $(link).removeAttribute('aria-current');
      }
      window.scrollTo(0,0);
    }
    function select(t,target='sample',opts={}){
      sequence=opts.sequence||(t&&!stops.includes(t[0])?data.twins:null);
      show('gallery');single.pause();stopAll();active=t||null;
      $('intro').hidden=!!t;$('stage').hidden=!t;$('overview').hidden=!t;
      const inCollection=!!sequence;
      $('overview').textContent=inCollection?'All twins':'All 7 instruments';
      $('previous').disabled=$('next').disabled=inCollection&&sequence.length===1;
      if(tour.entriesFor!==sequence){
        tour.entriesFor=sequence;
        tour.replaceChildren();
        if(inCollection){
          for(const row of sequence)tour.add(new Option(name(row),row[0]));
        }else{
          tour.add(new Option('All 7 instruments',''));
          for(const [id,,maker,model] of FEATURED)tour.add(new Option(maker+' '+model,id));
        }
      }
      if(!inCollection&&tour.length>stops.length+1)tour.remove(stops.length+1);
      if(t){
        if(!inCollection&&!stops.includes(t[0]))tour.add(new Option(name(t),t[0]));
        tour.value=t[0];
        $('maker').textContent=FEATURED.find(f=>f[0]===t[0])?.[2]||t[1];$('model').textContent=t[2];
        $('category').textContent=data.aisles[t[3]]+' · '+roles[t[7]];
        $('copy').textContent='Copy link';$('manual').open=false;
        const c=opts.caseKey||FEATURED.find(f=>f[0]===t[0])?.[1]||'surprise';
        single.reset(t,opts.seed||0,c);software(t);tab(target);
      }else{tour.value='';sync();}
      renderDrawing(opts.fromRoom);
      if(t&&opts.play)single.play(opts.fast);
    }

    const buttons=FEATURED.map(([id,problem,maker,model],i)=>{
      const b=el('button','','station'), title=el('span');
      title.append(el('b',maker),' '+model);
      b.append(el('small',String(i+1).padStart(2,'0')),title,el('em','↗'));
      b.dataset.id=id;b.onclick=()=>{visit(id);$('stage').focus({preventScroll:true});};
      $('stations').append(b);
      return b;
    });
    stopAll=galleryReplay(items,classes,buttons);
    /* opening an instrument from the 7 is a step in the history, so Back returns to them */
    function visit(id,target,opts){
      if(id&&!active)history.pushState(null,'','?i='+encodeURIComponent(id));
      select(items.get(id),target,opts);
    }
    function selectTour(id){visit(id,active&&!$('code').hidden?'code':'sample',{sequence});}
    tour.onchange=()=>selectTour(tour.value);
    function move(delta){
      const i=tour.selectedIndex;
      const size=sequence?sequence.length:stops.length+1;
      const next=i>=size?(delta>0?1:stops.length):(i+delta+size)%size;
      selectTour(tour.options[next].value);
    }
    $('previous').onclick=()=>move(-1);$('next').onclick=()=>move(1);
    function returnToCollection(){
      if(sequence&&history.state?.fromCollection){history.back();return;}
      route('');
    }
    $('overview').onclick=()=>sequence?returnToCollection():select();
    const collection=twinCollection(atlas,roles,(t,rows,code)=>{
      history.replaceState({card:t[0],top:window.scrollY},'',location.href);
      history.pushState({fromCollection:true},'','?i='+encodeURIComponent(t[0])+'&seed=0');
      select(t,code?'code':'sample',{sequence:rows});
      $('stage').focus({preventScroll:true});
    });
    function route(to){
      history.pushState(null,'',location.pathname+to);
      navigate();
    }
    function browse(i){
      if(i!==undefined)route('?aisle='+i);
      else if(view!=='collection')route('');
      else window.scrollTo(0,0);
      $('q').focus({preventScroll:true});
    }
    $('browse').onclick=()=>browse();
    $('allEntries').onclick=()=>route('');
    document.addEventListener('keydown',e=>{
      if(e.key==='/'&&!e.ctrlKey&&!e.altKey&&!e.metaKey&&!e.target.matches('input,textarea,select')){
        e.preventDefault();browse();
      }
    });
    showCoverage(data,(t,tabName)=>{
      history.pushState(null,'','?i='+encodeURIComponent(t[0]));
      select(t,tabName);
      $('stage').focus({preventScroll:true});
    },browse);
    results(data);
    $('repo').href=root+'/tree/main/instrument-twins/bench_worlds';
    $('loading').hidden=true;
    history.scrollRestoration='manual';
    function navigate(){
      const target=location.hash.slice(1), params=new URLSearchParams(location.search);
      if(target==='coverage'||target==='results'){show(target);return;}
      if(target==='gallery'){select();return;}
      const startItem=items.get(params.get('i'));
      if(startItem&&!['twins','bench'].includes(target)){
        const key=params.get('case'), s=Number(params.get('seed'));
        const rows=history.state?.fromCollection?collection.current():null;
        select(startItem,'sample',{seed:Number.isSafeInteger(s)&&s>=0&&s<1e9?s:0,
          caseKey:BenchTwin.CASES.includes(key)?key:'surprise',
          sequence:rows?.includes(startItem)?rows:null,
          play:params.get('play')==='1',fast:params.get('fast')==='1'});
      }else{
        active=null;sequence=null;show('collection');
        collection.show(params,history.state);
        if(target==='bench')$('q').focus({preventScroll:true});
        if(params.has('i')&&!startItem)$('count').textContent='Unknown instrument. Choose a twin below.';
      }
    }
    window.addEventListener('popstate',navigate);
    for(const a of document.querySelectorAll('a[href^="#"]')){
      a.onclick=e=>{
        if(e.button||e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;
        e.preventDefault();
        if(a.hash==='#twins'){
          if(view==='collection'){window.scrollTo(0,0);return;}
          returnToCollection();
        }else route(a.hash);
      };
    }
    navigate();
  }
  WorldCatalog.load().then(start).catch(e=>{
    console.error(e);$('loading').hidden=false;$('loading').textContent='The instrument data could not load. Reload to try again.';
  });
})();
