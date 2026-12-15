/* One link for every catalog ID, with no 3D renderers in the collection itself. */
function twinCollection({data,classes},roles,open){
  const $=id=>document.getElementById(id);
  const grid=$('twinGrid'), norm=text=>text.toLowerCase().normalize('NFKD').replace(/[^a-z0-9]/g,'');
  const collator=new Intl.Collator('en',{numeric:true,sensitivity:'base'});
  const controls={q:$('q'),aisle:$('aisle'),class:$('twinClass'),role:$('software'),order:$('order')};
  const featured=FEATURED.map(f=>f[0]).concat('agilent-lionheart-fx');
  const aliases={
    'agilent-cytation-c10':'cytation 10 citation 10 citation c10',
    'buchi-rotavapor-r-300':'rotavap rotovap rodeovap rotary evaporator',
    'molecular-devices-imagexpress-micro-confocal':'molecular devices confocal imager',
    'hamilton-microlab-star':'hamilton star'
  };
  const names=t=>t[1]+' '+t[2];
  const words=t=>[t[0],names(t),classes[t[4]].name,data.aisles[t[3]],aliases[t[0]]||''].map(norm);
  const entries=data.twins.map(t=>({t,tokens:words(t),rank:featured.indexOf(t[0])})).sort((a,b)=>
    (a.rank<0?featured.length:a.rank)-(b.rank<0?featured.length:b.rank));
  let filtered=[],compact=false,index,initial=true;
  data.aisles.forEach((title,i)=>controls.aisle.add(new Option(title,i)));
  for(const [key,v] of Object.entries(classes).sort((a,b)=>collator.compare(a[1].name,b[1].name))){
    controls.class.add(new Option(v.name,key));
  }
  for(const [k,text] of Object.entries(roles))controls.role.add(new Option(text+' ('+data.meta.software[k]+')',k));
  $('collectionInfo').textContent=data.twins.length+' catalog entries across '+data.aisles.length+
    ' aisles. Simulations use '+Object.keys(classes).length+' shared instrument classes.';
  const observer=window.IntersectionObserver&&new IntersectionObserver(entries=>{
    for(const e of entries)if(e.isIntersecting){
      observer.unobserve(e.target);
      draw(e.target);
    }
  },{rootMargin:'450px 0px'});
  function draw(node){
    if(!index)return;
    const {items,columns,rows}=index;
    const slot=items[node.dataset.id];
    if(!slot)return;
    const x=slot.index%columns, y=Math.floor(slot.index/columns);
    node.style.backgroundImage='url("thumbs/'+slot.sheet+'.webp?v=studio1")';
    node.style.backgroundSize=columns*100+'% '+rows*100+'%';
    node.style.backgroundPosition=(x*100/(columns-1))+'% '+(y*100/(rows-1))+'%';
  }
  function element(tag,cls,value){
    const node=document.createElement(tag);
    node.className=cls;
    if(value)node.textContent=value;
    return node;
  }
  function card(t){
    const id=t[0],generic=index?.items[id]?.generic;
    const li=document.createElement('li');
    const a=element('a','twinLink'+(generic?' generic':''));
    const scenario=FEATURED.find(f=>f[0]===id);
    a.href='?i='+encodeURIComponent(id)+'&seed=0'+(scenario?'&case='+scenario[1]:'');
    a.dataset.id=id;
    const image=element('span','thumbnail');
    image.dataset.id=id;
    image.setAttribute('aria-hidden','true');
    const maker=scenario?.[2]||t[1];
    const kind=element('span','twinKind',classes[t[4]].name);
    if(generic)image.title='Generic illustration for this instrument class';
    a.append(image,element('span','twinMaker',maker),element('span','twinModel',t[2]),kind,element('span','twinRole',roles[t[7]]));
    if(generic)a.append(element('span','sr','Generic class illustration'));
    a.onclick=e=>{
      if(e.button||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return;
      e.preventDefault();
      open(t,filtered,!!controls.role.value);
    };
    if(observer)observer.observe(image);
    else draw(image);
    li.append(a);
    return li;
  }
  function address(){
    const url=new URL(location.href);
    url.search='';url.hash='';
    for(const [k,c] of Object.entries(controls)){
      if(c.value)url.searchParams.set(k,c.value);
    }
    if(compact)url.searchParams.set('layout','list');
    return url;
  }
  function changeLayout(list,save=true){
    compact=list;
    grid.classList.toggle('compact',list);
    $('listMode').setAttribute('aria-pressed',String(list));
    $('gridMode').setAttribute('aria-pressed',String(!list));
    if(save)history.replaceState(null,'',address());
  }
  function search(save=true){
    const {q,aisle,role,order}=controls;
    const terms=q.value.toLowerCase().replace(/\btcan/g,'tecan').trim().split(/\s+/).map(norm).filter(Boolean);
    const exact=terms.join('');
    const match=entries.filter(({t,tokens})=>
      (!aisle.value||t[3]===+aisle.value)&&(!role.value||t[7]===role.value)
      &&(!controls.class.value||t[4]===controls.class.value)
      &&terms.every(s=>tokens.some(token=>token.includes(s))));
    const by=order.value;
    if(by||exact)match.sort((a,b)=>{
      if(by==='maker')return collator.compare(names(a.t),names(b.t));
      if(by==='model')return collator.compare(a.t[2],b.t[2]);
      if(by==='aisle')return a.t[3]-b.t[3]||collator.compare(names(a.t),names(b.t));
      const score=e=>e.tokens[0]===exact||e.tokens[1]===exact||norm(e.t[2])===exact?1:0;
      return score(b)-score(a);
    });
    filtered=match.map(e=>e.t);
    observer?.disconnect();
    grid.replaceChildren(...filtered.map(card));
    const n=filtered.length;
    $('count').textContent=n===data.twins.length?'All '+n+' twins':n+' of '+data.twins.length+' twins';
    $('noResults').hidden=n>0;
    $('clearFilters').hidden=!(q.value||aisle.value||controls.class.value||role.value);
    if(save)history.replaceState(null,'',address());
  }
  function show(params,state){
    for (const [key,node] of Object.entries(controls)){
      node.value=params.get(key)||'';
      if(node.selectedIndex===-1)node.selectedIndex=0;
    }
    changeLayout(params.get('layout')==='list',false);
    search(false);
    if(initial){
      initial=false;
      fetch('thumbs/index.json?v=studio1').then(r=>r.json()).then(manifest=>{
        if(!manifest.items||!manifest.columns||!manifest.rows)throw Error('Invalid thumbnail index');
        index=manifest;
        for (const node of grid.querySelectorAll('.thumbnail')){
          if(index.items[node.dataset.id]?.generic){
            node.parentNode.classList.add('generic');
            node.title='Generic illustration for this instrument class';
            node.parentNode.append(element('span','sr','Generic class illustration'));
          }
          if(observer)observer.observe(node);
          else draw(node);
        }
      }).catch(()=>{changeLayout(true,false);$('gridMode').disabled=true;});
    }
    if(state?.card){
      const a=grid.querySelector('a[data-id="'+CSS.escape(state.card)+'"]');
      if(a){a.focus({preventScroll:true});window.scrollTo(0,state.top);}
    }
  }
  $('gridMode').onclick=()=>changeLayout(false);
  $('listMode').onclick=()=>changeLayout(true);
  $('clearFilters').onclick=()=>{
    for(const node of [controls.q,controls.aisle,controls.role,controls.class])node.value='';
    search();controls.q.focus();
  };
  controls.q.onkeydown=e=>{
    if(e.key==='Enter'){e.preventDefault();grid.querySelector('a')?.click();}
    if(e.key==='ArrowDown'){e.preventDefault();grid.querySelector('a')?.focus();}
  };
  controls.q.oninput=()=>search();
  for(const c of [controls.aisle,controls.role,controls.class,controls.order])c.onchange=()=>search();
  return {show,current:()=>filtered};
}
