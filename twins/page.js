(function(){
  'use strict';
  const $=id=>document.getElementById(id);
  const root='https://github.com/di-omics/autonomous-lab-instruments';
  const roles={adapter:'Device adapter',readback:'Read-only interface',data:'File reader',gap:'No dedicated code'};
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
  const normalize=s=>s.toLowerCase().normalize('NFKD').replace(/[^a-z0-9]/g,'');
  function setupCatalog({data,classes},select){
    const aliases={
      'agilent-cytation-c10':'cytation 10 citation 10 citation c10',
      'buchi-rotavapor-r-300':'rotavap rotovap rodeovap rotary evaporator',
      'molecular-devices-imagexpress-micro-confocal':'molecular devices confocal imager',
      'hamilton-microlab-star':'hamilton star'
    };
    const entries=data.twins.map(t=>[t,normalize([t[0],name(t),classes[t[4]].name,data.aisles[t[3]],aliases[t[0]]||''].join(' '))]);
    const dialog=$('catalog');
    data.aisles.forEach((title,i)=>$('aisle').add(new Option(title,i)));
    for(const [role,text] of Object.entries(roles)) $('software').add(new Option(text+' ('+data.meta.software[role]+')',role));
    function search(){
      const words=$('q').value.toLowerCase().replace(/\btcan/g,'tecan').split(/\s+/).map(normalize).filter(Boolean);
      const aisle=$('aisle').value, role=$('software').value;
      const list=document.createDocumentFragment();
      let n=0;
      for(const [t,index] of entries){
        if((aisle!==''&&+aisle!==t[3])||(role&&t[7]!==role)||!words.every(s=>index.includes(s))) continue;
        const li=el('li'), button=el('button');
        button.dataset.id=t[0];
        button.append(el('strong',name(t)),el('small',data.aisles[t[3]]),el('em',roles[t[7]]));
        button.onclick=()=>{dialog.close();select(t,role?'code':'sample');};
        li.append(button);
        if(words.join('')===normalize(name(t))||words.join('')===normalize(t[0]))list.prepend(li);
        else list.append(li);
        n++;
      }
      $('list').replaceChildren(list);$('list').scrollTop=0;
      $('count').textContent=n ? n+' of '+data.twins.length+' entries':'No matches. Try a shorter name or clear a filter.';
    }
    $('q').oninput=$('aisle').onchange=$('software').onchange=search;
    dialog.addEventListener('click',e=>{
      if(e.target!==dialog)return;
      const r=dialog.getBoundingClientRect();
      if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)dialog.close();
    });
    $('q').onkeydown=e=>{
      if(e.key==='Enter'){e.preventDefault();$('list').querySelector('button')?.click();}
      if(e.key==='ArrowDown')$('list').querySelector('button')?.focus();
    };
    function browse(i=''){
      $('q').value=$('software').value='';$('aisle').value=i;
      search();dialog.showModal();$('q').focus();
    }
    $('browse').onclick=$('allEntries').onclick=()=>browse();
    document.addEventListener('keydown',e=>{
      if(e.key==='/'&&!dialog.open&&!e.altKey&&!e.metaKey&&!e.ctrlKey){
        e.preventDefault();browse();
      }
    });
    return browse;
  }
  function results(data){
    const n=data.meta.trials_per_policy;
    for(const [key,title] of [['scripted','Check each reply'],['blind','One pass'],['always_hold','Always stop']]){
      const score=data.meta.correct[key], box=el('div','','meter'), span=el('span',title);
      span.append(el('strong',num(score)+' / '+num(n)));
      const line=el('i'), fill=el('b');fill.style.width=(score/n*100)+'%';
      line.append(fill);box.append(span,line);$('comparisons').append(box);
    }
    const sum=i=>num(data.twins.reduce((a,t)=>a+t[i],0));
    fact('proofList','Catalog entries',num(data.twins.length));
    fact('proofList','Shared simulation classes',data.meta.classes);
    fact('proofList','Synthetic reference trials passed',num(data.twins.reduce((n,t)=>n+t.evidence.reference,0)));
    fact('proofList','Software checks on dedicated code',sum(8));
    fact('proofList','Protocol simulations',data.meta.protocol_twins);
    fact('proofList','Hardware runs in this benchmark',num(data.twins.reduce((n,t)=>n+t.evidence.hardware,0)));
    $('proofList').append(el('p','These results come from scripted tests. Agent and hardware performance remain unmeasured in this benchmark.','fine'));
  }
  function start(atlas){
    const {data,classes,scope}=atlas, src=root+'/blob/main/instrument-twins/';
    const items=new Map(data.twins.map(t=>[t[0],t]));
    const stops=FEATURED.map(f=>f[0]), tour=$('tour'), frame=$('room');
    let active=null,drawing=null,ready=false,view,stopAll,copyTimer,caseKey,seed;
    const single=createReplay(classes,(s,c,hidden)=>{seed=s;caseKey=c;sync(hidden);});
    function sync(hidden=false){
      const link=new URL('https://di-omics.github.io/autonomous-lab-instruments/twins/');
      if(active){
        link.searchParams.set('i',active[0]);link.searchParams.set('seed',seed);link.searchParams.set('case',caseKey);
        $('copy').dataset.url=link.href;
      }
      if(location.protocol!=='file:'){
        const here=new URL(location.href);here.search=link.search;here.hash='';
        if(hidden)here.searchParams.delete('case');
        history.replaceState(null,'',here);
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
        if(!frame.hasAttribute('src'))frame.src='hall/';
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
      $('drawingNote').textContent=(useRoom?'Schematic 3D illustration.':spec?.generic?'Generic illustration for this instrument class.':'Illustration based on the catalog drawing.')+' The simulation models responses only.';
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
      if(id===''||stops.includes(id))select(items.get(id),'sample',{fromRoom:true});
    });
    function show(id){
      if(view!==id){single.pause();if(stopAll)stopAll();}
      view=id;
      for (const [v,link] of [['gallery','hallLink'],['coverage','mapLink'],['results','methodLink']]){
        $(v).hidden=id!==v;
        if(id===v)$(link).setAttribute('aria-current','page');else $(link).removeAttribute('aria-current');
      }
      window.scrollTo(0,0);
    }
    function select(t,target='sample',opts={}){
      show('gallery');single.pause();stopAll();active=t||null;
      $('intro').hidden=!!t;$('stage').hidden=!t;$('overview').hidden=!t;
      if(tour.length>stops.length+1)tour.remove(stops.length+1);
      if(t){
        if(!stops.includes(t[0]))tour.add(new Option(name(t),t[0]));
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

    tour.add(new Option('All seven instruments',''));
    const buttons=FEATURED.map(([id,problem,maker,model],i)=>{
      const b=el('button','','station'), title=el('span');
      title.append(el('b',maker),' '+model);
      b.append(el('small',String(i+1).padStart(2,'0')),title,el('em','↗'));
      b.dataset.id=id;b.onclick=()=>select(items.get(id));
      $('stations').append(b);tour.add(new Option(maker+' '+model,id));
      return b;
    });
    stopAll=galleryReplay(items,classes,buttons);
    tour.onchange=()=>select(items.get(tour.value));
    function move(delta){
      const i=tour.selectedIndex;
      const size=stops.length+1;
      const next=i>=size?(delta>0?1:stops.length):(i+delta+size)%size;
      select(items.get(tour.options[next].value));
    }
    $('previous').onclick=()=>move(-1);$('next').onclick=()=>move(1);
    $('overview').onclick=()=>select();
    const browse=setupCatalog(atlas,select);
    showCoverage(data,select,browse);
    results(data);
    $('repo').href=root+'/tree/main/instrument-twins/bench_worlds';
    $('loading').hidden=true;
    function navigate(){
      const target=location.hash.slice(1), params=new URLSearchParams(location.search);
      if(target==='coverage'||target==='results'){show(target);return;}
      if(target==='bench'){select();browse();return;}
      const startItem=items.get(params.get('i'));
      if(startItem&&target!=='gallery'){
        const key=params.get('case'), s=Number(params.get('seed'));
        select(startItem,'sample',{seed:Number.isSafeInteger(s)&&s>=0&&s<1e9?s:0,
          caseKey:BenchTwin.CASES.includes(key)?key:'surprise',
          play:params.get('play')==='1',fast:params.get('fast')==='1'});
      }else{
        select();
        if(params.has('i')&&!startItem){
          browse();$('count').textContent='Unknown instrument. Choose a catalog entry below.';
        }
      }
    }
    window.addEventListener('hashchange',navigate);
    for(const a of document.querySelectorAll('a[href="#gallery"]')){
      a.onclick=e=>{e.preventDefault();select();};
    }
    navigate();
  }
  WorldCatalog.load().then(start).catch(e=>{
    console.error(e);$('loading').hidden=false;$('loading').textContent='The instrument data could not load. Reload to try again.';
  });
})();
