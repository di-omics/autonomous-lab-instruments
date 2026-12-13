/* Each mark represents a catalog ID. The three layers have separate criteria. */
function showCoverage(data, select, browse) {
  const byId = id => document.getElementById(id);
  const labels = {
    adapter:'Device adapter', readback:'Read-only interface', data:'File reader',
    gap:'No dedicated code', sim:'Passed scripted trials', hardware:'Includes hardware runs'
  };
  const roles = Object.keys(labels);
  const layers = [
    {name:'Dedicated software', mark:t=>t[7],
     note:'Device adapters, read-only interfaces and file readers are counted separately. A file reader works on an export. It cannot operate a device.'},
    {name:'Simulation', mark:t=>t.evidence.passed===t.evidence.total && t.evidence.reference===t.evidence.attempts ? 'sim':'gap',
     note:'Each entry uses one of 52 shared behavior classes. The checks cover synthetic readings and reference tasks.'},
    {name:'Hardware validation', mark:t=>t.evidence.hardware>0?'hardware':'gap',
     note:'This benchmark contains no independently verified runs on hardware. Prior field work is outside this score.'}
  ];
  const all=data.twins, matrix=byId('matrix'), legend=byId('legend'), views=byId('views');
  const rows=[], marks=[];
  let current, layer=0;
  function el(type,text,cls) {
    const node=document.createElement(type);
    node.textContent=text||'';
    if (cls) node.className=cls;
    return node;
  }
  function inspect(button) {
    if (current) { current.removeAttribute('aria-current'); current.tabIndex=-1; }
    current=button;
    current.setAttribute('aria-current','true');
    current.tabIndex=0;
    byId('hoverName').textContent=current.title;
  }
  byId('openMark').onclick=()=>current.click();
  data.aisles.forEach((name,i)=>{
    const row=el('div','','aisleRow'), title=el('button',name,'aisleName'), count=el('small');
    title.append(count);
    title.onclick=()=>browse(i);
    const strip=el('div','','marks');
    const entries=all.filter(t=>t[3]===i).sort((a,b)=>roles.indexOf(a[7])-roles.indexOf(b[7])||a[0].localeCompare(b[0]));
    const buttons=entries.map(t=>{
      const b=el('button','','mark');
      b.tabIndex=-1;
      b.dataset.id=t[0];
      b.onclick=()=>select(t,layer===1?'sample':'code');
      b.onfocus=b.onpointerenter=()=>inspect(b);
      b.onkeydown=e=>{
        const dir={ArrowRight:1,ArrowLeft:-1,ArrowDown:1,ArrowUp:-1}[e.key];
        if (!dir) return;
        e.preventDefault();
        const next=marks[marks.indexOf(b)+dir];
        if (next) next.focus();
      };
      marks.push(b);
      strip.append(b);
      return b;
    });
    rows.push({entries,buttons,count});
    row.append(title,strip);
    matrix.append(row);
  });
  function display(idx) {
    layer=idx;
    const {mark,note}=layers[idx];
    [...views.children].forEach((b,i)=>b.setAttribute('aria-pressed',String(idx===i)));
    legend.replaceChildren();
    const names={...labels};
    if(idx===1) names.gap='Incomplete simulation checks';
    if(idx===2) names.gap='Awaiting hardware validation';
    for (const key of roles) {
      const n=all.filter(t=>mark(t)===key).length;
      if(!n) continue;
      const legendName = key==='gap'&&idx===0 ? 'without dedicated code' : names[key].toLowerCase();
      const item=el('span',n+' '+legendName+(['adapter','readback','data'].includes(key)?'s':''));
      item.dataset.mark=key;
      item.prepend(el('i'));
      legend.append(item);
    }
    for(const {entries,buttons,count} of rows) {
      count.textContent=entries.filter(t=>mark(t)!=='gap').length+' / '+entries.length;
      entries.forEach((t,i)=>{
        const b=buttons[i];
        b.dataset.mark=mark(t);
        b.title=t[1]+' '+t[2]+' · '+names[mark(t)];
        b.setAttribute('aria-label',b.title);
      });
    }
    byId('scopeNote').textContent=note;
    inspect(current||marks[0]);
  }
  layers.forEach(({name,mark},idx)=>{
    const count=all.filter(t=>mark(t)!=='gap').length;
    const b=el('button',name), value=el('b',String(count));
    value.append(el('small',' / '+all.length));
    b.append(value);
    b.onclick=()=>display(idx);
    views.append(b);
  });
  display(0);
}
