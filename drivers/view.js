'use strict';
const $ = id => document.getElementById(id);
const kinds = ['device_facing','data_only','observation_only'];
const statusNames = ['Device-facing code','Data reader','Shared importer only'];
const plain=s=>s.toLowerCase().normalize('NFKD').replace(/[^a-z0-9]/g,'');
const base='https://github.com/di-omics/autonomous-lab-instruments/blob/main/instrument-twins/';
const template=(tag,txt,parent,css='')=>{
 const el=document.createElement(tag); if(css)el.className=css;
 el.textContent=txt; parent.append(el);return el;
};
const link=(parent,txt,url)=>{const a=template('a',txt,parent);a.href=url;return a;};
const first85=r=>r.recovery?.lead>0 && r.recovery.lead<=85;
const missing=r=>first85(r) && r.coverage!=='device_facing';
const route=r=>r.coverage==='observation_only' && r.interface_status==='device_route_listed';
const shortNames=['Compound\nmgmt','Storage','Liquid\nhandling','Dispense\n& wash','Cell\nculture','Incubate','Thermal\n& shake','Plate\nlogistics','Arms\n& rails','Plate\nreaders','Imaging','Flow\ncytometry','Protein\nscience','Genomics','Analytical\n& LC-MS','DMPK\n& more','Utilities'];
const pad=n=>String(n+1).padStart(2,'0');
// These families share a generic reference check. Their stored operation is the everyday use of the instrument.
const generic=new Set(['absorbance_standard','bead_population','binding_trace','block_temperature','chamber_temperature','check_weight','cryo_temperature','dispense_gravimetry','electrical_delivery','fluorescence_standard','fragment_ladder','holder_seating','image_target','mass_calibration','particle_count','rotation_speed','section_thickness','size_standard','water_resistivity'].map(f=>'additions/'+f));
const task=sim=>{
 const text=generic.has(sim.model_family)?'Check synthetic '+sim.model_family.split('/').pop().replace(/_/g,' ')+' readings against a reference.':sim.modeled_operation;
 return text.replace(/\b(one|two|four)\b/g,w=>({one:1,two:2,four:4}[w])).replace(/[^.]$/,'$&.');
};

const svgNS='http://www.w3.org/2000/svg';
const state={rows:[],groups:[],filtered:[],shown:0};
function sessionReplay(parent, trace){
 const block=template('section','',parent,'session');
 const caption=template('small','',block);
 const steps=template('div','',block,'steps');
 const status=template('p','',block);status.setAttribute('aria-live','polite');
 const controls=template('div','',block,'buttons');
 const prev=template('button','Previous',controls), next=template('button','Next',controls);
 const cache=trace[0].result==='cache';
 const labels={reply:'SDK reply',cache:'Cached identity',rejected:'Read rejected',blocked:'Read blocked',
               timeout:'No reply',rebound:'New session'};
 const message=r=>{
   if(r.receipt){
     const v=r.receipt;
     if(cache)return 'Serial matched the setup cache. Firmware '+v.firmware+'. No new device query.';
     if(v.master_firmware)return 'Master firmware matched '+v.master_firmware+'. Unit identity still depends on the host.';
     if(v.status)return 'Reader reported '+v.status+'.';
     if(v.device_version)return 'Model and serial matched. Device version '+v.device_version+'.';
     if(v.model)return 'Reported configuration matched '+v.model+'.';
     return 'Reported serial matched the independent fixture.';
   }
   if(r.result==='blocked')return 'Session held. No call reached the adapter.';
   if(r.result==='rebound')return 'The simulated host supplied a new session. A fresh check is required.';
   if(r.result==='timeout')return 'The query timed out. The last reply cannot be reused.';
   return r.challenge||'The setup cache was unavailable.';
 };
 let i=0;
 const marks=trace.map(r=>template('i','',steps,r.result));
 function show(n){
   i=n; const r=trace[i];
   caption.textContent='Synthetic replay · '+(i+1)+' / '+trace.length+' · Session '+r.session;
   status.replaceChildren();template('strong',labels[r.result]+'. ',status);status.append(message(r));
   marks.forEach((el,k)=>el.classList.toggle('seen',k<=i));
   prev.disabled=!i;next.textContent=i===trace.length-1?'Restart':'Next';
 }
 prev.onclick=()=>show(i-1);next.onclick=()=>show((i+1)%trace.length);show(0);
}
function description(row){
 const p=document.createElement('div');p.className='desc';
 const line=(title,body)=>{template('small',title,p);template('p',body,p)};
 const fallback=row.interface_status==='no_native_interface' ?
  'This entry has no identified native interface. Only external observations are in scope.' :
  'Only the shared observation importer is available. An instrument-specific adapter is still missing.';
 line('Available code',row.adapter_scope || (row.scheduler || row.momentum ?
    'The primary backend accepts external records. No direct instrument adapter here.' : fallback));
 if(row.scheduler){
   const s=row.scheduler;
   line('Scheduler only · Cellario 4.5',s.driver+' · '+s.scope+
     ' Compared the configured asset, driver version and reported state. A scheduler match cannot verify the physical unit.');
   line('Synthetic scheduler checks','11 cases · 2 matching reports, 8 mismatches held and 1 timeout. A new driver version matched only with a separate reference.');
 }
 if(row.momentum){
   const m=row.momentum;
   line('Scheduler only · Momentum 7.3.0',m.driver+' · '+m.scope);
   line('Synthetic inventory checks','16 cases · 2 matching reports, 13 holds and 1 timeout. Compared the reported unit, software and firmware. No hardware verification.');
 }
 if(row.joint)line('Scheduler and device · simulated',row.joint);
 if(row.inventory_scope && row.inventory_method!==row.default_method)line('Alternate inventory check',row.inventory_scope);
 const evidence=[];
 if(+row.adapter_checks)evidence.push(row.adapter_checks+' synthetic adapter checks passed.');
 if(row.offline_scope==='serial_guard')evidence.push('Only the serial-number check was exercised. Spectrum acquisition has no result here.');
 if(row.offline_scope==='catalog')evidence.push('The catalog implementation passed a valid and an invalid input. Some models share a fixture.');
 if(row.hall_id==='keyence-bl-1300')evidence.push('The reply format is a synthetic assumption.');
 if(row.hall_id==='ika-rv-10')evidence.push('The fixture covers only the V-C variant.');
 if(row.hall_id==='opentrons-temperature-module')evidence.push('The fixture covers GEN2 only.');
 if(row.paired_sim==='reply_and_fault_pass')evidence.push('The readback passed a valid reply and a simulated fault.');
 if(row.batch_synthetic_matches) evidence.push('The inventory check accepted the expected reply, rejected '+ row.batch_expected_rejections +(row.batch_expected_rejections==='1'?' invalid case':' invalid cases')+' and handled '+row.batch_handled_errors+' simulated '+(row.batch_handled_errors==='1'?'error.':'errors.'));
 if(row.coverage==='data_only')evidence.push('The reader passed checks with synthetic data and an invalid input. Installed export support still needs verification.');
 if(row.coverage==='observation_only')evidence.push('The shared importer accepted the matching record and rejected the wrong instrument ID.');
 if(!evidence.length)evidence.push('This entry is outside the supplemental readback checks. The shared importer passed both ID checks.');
 line('Offline evidence',evidence.join(' '));
 if(row.recovery){
   const r=row.recovery;
   if(r.result==='repeat_confirmed'){
     const label=r.read_scope==='serial_guard'?'Serial check only. ':r.read_scope==='inventory'?'Inventory check only. ':'';
     line('Repeatability · simulated',label+'Two reads matched. A bad reply and an old ticket both kept the twin on hold. Two fresh matching reads cleared it.');
   }else{
     line('Repeatability · held',r.result==='held_file_only'?
       'A file reader cannot confirm a device session. No device read was attempted.':
       'No supported device readback. The twin stayed on hold.');
   }
 }
 if(row.trace)sessionReplay(p,row.trace);
 const sim=row.sim;
 line('Simulated operation',task(sim));
 line('Fixture assumptions',sim.model_assumptions);
 line('Scripted reference',sim.passed+' of '+sim.seeded_episodes+' trials passed. The simulation uses a shared fixture model and can cover a different operation from the adapter.');
 if(row.version){
   const v=row.version;
   const scope=v.simulated_version_scope==='host_only'?'host API only':'virtual firmware and API';
   line('Version replay',scope+' · '+v.version_checks+' checks. Across two simulated profiles, '+
     v.expected_reports+' expected reports and '+v.justified_holds+' justified holds.');
 }
 if(row.change){
   const c=row.change;
   const type={session_cache:'cached version',api:'API',sdk:'SDK',server:'server',
               software_and_hardware:'hardware revision',device_and_api:'device and API',software:'software',firmware:'firmware',
               usb_descriptor:'USB release',component:'component',controller:'controller'}[c.version_scope];
   const check=c.change_observed==='reader_rejected' ?
     'The driver rejected the change.' : 'The response parsed, but the version differed from the expected value.';
   const outcome=c.virtual_outcome==='held' ?
     'The new version stayed blocked.' : 'Only the simulator switched profiles after retesting.';
   if(type)line('Simulated '+type+' change',check+' '+outcome);
 }
 if(row.pair){
   const c=row.pair;
   const name=c.operation.replaceAll('_',' ').replaceAll('+',' + ');
   line('Independent comparison',name+(c.unit==='category'?'':' ('+c.unit+')')+
     '. Pin a prediction first, then compare a separate observation of the same unit. Only simulated records tested.');
 }
 line('Still needed',row.review?.remaining_evidence || row.next_evidence);
 const links=template('div','',p,'buttons');
 link(links,'Run simulation ↗','../twins/?i='+encodeURIComponent(row.hall_id));
 link(links,'View in hall ↗','../?inst='+encodeURIComponent(row.hall_id)+'&sheet=open#hall');
 if(row.default_method){
   let m=row.default_method, path;
   if(m.startsWith('drivers.readbacks.'))path=m.split('.').slice(0,3).join('/')+'.py';
   else if(m.startsWith('expansion.'))path=m.split('.').slice(0,3).join('/')+'.py';
   else path='drivers/'+m+'.py';
   link(links,'Source code ↗',base+path);
 }
 if(row.scheduler){
   link(links,'Cellario check ↗',base+'notes/cellario.md');
   link(links,'Cellario listing ↗',row.scheduler.reference);
 }
 if(row.momentum){
   link(links,'Momentum check ↗',base+'notes/momentum.md');
   link(links,'Momentum guide ↗',row.momentum.reference);
 }
 if(row.joint)link(links,'Paired reports ↗','../instrument-twins/fleet/results/scheduler_pairing.tsv');
 if(row.pair)link(links,'Compare records ↗',base+'notes/compare_readbacks.md');
 if(row.recovery)link(links,'Repeatability ↗',base+'fleet/results/readback_recovery.tsv');
 if(row.change)link(links,'Version test ↗',base+'tools/check_readback_changes.py');
 if(row.readback_notes)link(links,'Scope notes ↗',base+row.readback_notes);
 if(row.readback_notes==='notes/gen5_connector.md')link(links,'Connector API ↗','https://docs.unitelabs.io/devices/biotek-gen5/');
 if(row.inventory_notes && row.inventory_notes!==row.readback_notes)link(links,'Inventory notes ↗',base+row.inventory_notes);
 if(row.review && row.review.source!==row.interface_source && /^https:\/\//.test(row.review.source))
   link(links,'Route evidence ↗',row.review.source);
 if(/^https?:\/\//.test(row.interface_source))link(links,'Reference ↗',row.interface_source);
 return p;
}
function appendRows(){
 const frag=document.createDocumentFragment();
 // Keep the last few matches together instead of hiding a single row on another page.
 const remaining=state.filtered.length-state.shown;
 const end=remaining<=30?state.filtered.length:state.shown+25;
 while(state.shown<end){
  const r=state.filtered[state.shown++];
  const details=template('details','',frag);details.dataset.id=r.hall_id;
  const head=template('summary','',details);
  template('span',r.manufacturer,head,'maker');
  template('span',r.model,head);
  template('span',statusNames[kinds.indexOf(r.coverage)],head,'tag').dataset.kind=r.coverage;
  details.addEventListener('toggle',()=>{
   if(details.open && details.children.length===1)details.append(description(r));
  });
 }
 $('rows').append(frag);$('more').hidden=end===state.filtered.length;
 const left=state.filtered.length-end;
 $('more').textContent='Show '+(left<=30?left:25)+' more';
}
function hint(g){
 const n=g.reduce((v,r)=>{v[kinds.indexOf(r.coverage)]++;return v},[0,0,0]);
 return g.length?state.titles[g[0].aisle]+' · '+g.length+' entries · '+n[0]+' device · '+n[1]+' data only · '+n[2]+' shared importer only':'';
}
function render(){
 const s=$('scope').value, a=$('aisle').value, terms=$('query').value.split(/\s+/).map(plain);
 state.filtered=state.rows.filter(r=>{
  const group=!s||r.coverage===s||(s==='route'&&route(r))||(s==='ready'&&r.coverage!=='observation_only')||(s==='sessions'&&!!r.trace)||(s==='scheduler'&&!!(r.scheduler||r.momentum))||(s==='leads'&&first85(r))||(s==='missing'&&missing(r));
  const hit=group&&(a===''||r.aisle===Number(a))&&terms.every(t=>r.search.includes(t));
  r.square.classList.toggle('faded',!hit);return hit;
 });
 state.hint=s==='missing'?'Initial candidates still missing a device readback. Open a row to see the evidence needed.':s==='leads'?'The first 85 candidates. Open a model to see the repeatability check or the reason for a hold.':s==='scheduler'?'Search for Cellario or Momentum. Scheduler reports overlap the primary categories and cannot verify hardware.':a===''?'Choose an aisle or a coverage group to filter the directory.':hint(state.groups[Number(a)]);
 $('hint').textContent=state.hint;
 document.querySelectorAll('.key button,.aisle').forEach(btn=>{
  const on=btn.dataset.kind?s===btn.dataset.kind:a===btn.dataset.aisle;
  btn.classList.toggle('on',on);btn.setAttribute('aria-pressed',String(on));
 });
 $('rows').replaceChildren();state.shown=0;appendRows();
 $('count').textContent=state.filtered.length;
 $('state').textContent=state.filtered.length?state.filtered.length+' of '+state.rows.length+' entries. Select a row for code, evidence and simulation assumptions.':'No matching entry. Try a shorter name or reset the filters.';
}
function draw(){
 state.groups.forEach((g,i)=>{
  const btn=template('button','',$('map'),'aisle');btn.dataset.aisle=i;
  const title=hint(g);btn.setAttribute('aria-label',title);btn.title=title;
  const s=document.createElementNS(svgNS,'svg');
  const cols=5, rows=Math.ceil(g.length/cols);
  s.setAttribute('viewBox','0 0 49 '+(rows*10-1));s.setAttribute('aria-hidden','true');
  g.forEach((r,j)=>{
   const sq=document.createElementNS(svgNS,'rect');sq.dataset.kind=r.coverage;
   sq.setAttribute('x',(j%cols)*10);sq.setAttribute('y',(rows-1-Math.floor(j/cols))*10);
   sq.setAttribute('width',8.3);sq.setAttribute('height',8.3);sq.setAttribute('rx',1.4);
   s.append(sq);r.square=sq;
  });
  btn.append(s);template('span',pad(i),btn);template('small',shortNames[i],btn);
  btn.onclick=()=>{$('aisle').value=$('aisle').value===String(i)?'':String(i);render()};
  btn.onmouseenter=btn.onfocus=()=>{$('hint').textContent=title};
  btn.onmouseleave=btn.onblur=()=>{$('hint').textContent=state.hint};
 });
}
async function load(){
 const get=async url=>{const r=await fetch(url,{cache:"no-cache"});if(!r.ok)throw Error(url);return r};
 const results='../instrument-twins/fleet/results/';
 const optionalTable=async (path,key=entry=>entry.hall_id)=>{
  const text=await get(path).then(r=>r.text()).catch(()=>'');
  const [columns,...rows]=text.trimEnd().split(/\r?\n/).map(s=>s.split('\t'));
  const byId=new Map();
  for(const values of rows){
   const entry=Object.fromEntries(columns.map((key,i)=>[key,values[i]]));
   const id=key(entry);
   if(!entry.hall_id||!id||byId.has(id)||columns.length!==values.length)return new Map();
   byId.set(id,entry);
  }
  return byId;
 };
 const [tsv,meta,sim,lab,worlds,versions,reviews,changes,scheduler,sources,momentum,docs,recovery,pairs,joint]=await Promise.all([
  get(results+'adapter_coverage.tsv').then(x=>x.text()),get('aisles.json').then(x=>x.json()),
  get(results+'instrument_results.tsv').then(x=>x.text()),
  get(results+'readback_lab.json').then(x=>x.json()).catch(()=>null),
  get('../instrument-twins/bench_worlds/results/twins.tsv').then(x=>x.text()).catch(()=>''),
  optionalTable(results+'session_checks.tsv'),
  optionalTable('../instrument-twins/fleet/interfaces/route_review.tsv'),
  optionalTable(results+'readback_changes.tsv'),
  optionalTable(results+'scheduler_checks.tsv'),
  optionalTable('../instrument-twins/fleet/interfaces/cellario.tsv'),
  optionalTable(results+'momentum_checks.tsv'),
  optionalTable('../instrument-twins/fleet/interfaces/momentum.tsv'),
  optionalTable(results+'readback_recovery.tsv'),
  optionalTable('../instrument-twins/fleet/interfaces/comparison_fields.tsv'),
  optionalTable(results+'scheduler_pairing.tsv',e=>['cellario','momentum'].includes(e.platform)&&e.platform+'/'+e.hall_id)
 ]);
 const types=new Map(worlds.split(/\r?\n/).map(s=>s.split('\t')).map(c=>[c[0],c[4]||'']));
 const [fields,...records]=sim.trimEnd().split(/\r?\n/).map(s=>s.split('\t'));
 const fixtures=new Map();
 for(const values of records){
  if(values.length!==fields.length)throw Error('simulation width');
  const f=Object.fromEntries(fields.map((name,i)=>[name,values[i]]));
  if(fixtures.has(f.id)||!f.modeled_operation||!f.model_assumptions||!f.seeded_episodes||!f.passed)throw Error('invalid simulation row');
  fixtures.set(f.id,f);
 }
 if(fixtures.size!==775)throw Error('simulation inventory');
 const [header,...lines]=tsv.trimEnd().split(/\r?\n/).map(s=>s.split('\t'));
 state.titles=meta.aisles;state.groups=meta.aisles.map(()=>[]);
 state.rows=lines.map(values=>{
  if(values.length!==header.length)throw Error('coverage width');
  const r=Object.fromEntries(header.map((key,i)=>[key,values[i]]));r.aisle=meta.lookup[r.hall_id];
  if(!kinds.includes(r.coverage)||!Number.isInteger(r.aisle))throw Error(r.hall_id);
  r.sim=fixtures.get(r.hall_id);
  r.version=versions.get(r.hall_id);
  const pair=pairs.get(r.hall_id);
  if(r.coverage==='device_facing' && pair?.operation && pair.unit && pair.encoding)r.pair=pair;
  const check=scheduler.get(r.hall_id),source=sources.get(r.hall_id);
  if(check && source && check.primary_coverage===r.coverage && check.driver===source.driver_name &&
     /^[1-9]$|^1[0-8]$/.test(source.list_page) &&
     check.reference==='https://www.highres.com/hubfs/hr-driver-list-03.02.2026.pdf#page='+source.list_page &&
     check.original==='match' && check.updated==='match' && check.timeout==='timeout' &&
     ['swapped','wrong_driver','disabled','simulated','reassigned','state_changed','drift','rollback'].every(k=>check[k]==='hold')){
    r.scheduler={driver:check.driver,reference:check.reference,scope:source.scope};
  }
  const report=momentum.get(r.hall_id),guide=docs.get(r.hall_id);
  const dir='https://apps.thermofisher.com/apps/lahr/LA_Online_Help_Resource/en-us/Content/Topics/Drivers/';
  if(report && guide && report.primary_coverage===r.coverage && report.driver===guide.documented_name &&
     report.reference===guide.reference && guide.reference?.startsWith(dir) &&
     /^(?:[A-Za-z0-9_/-]|%[0-9A-F]{2})+\.htm$/.test(guide.reference.slice(dir.length)) &&
     report.original==='match' && report.updated==='match' && report.timeout==='timeout' &&
     ['suite_change','global_sim','unit_sim','missing','different_model','duplicate','reassigned','changed_software',
      'swapped','status_change','suite_end','drift','rollback'].every(k=>report[k]==='hold')){
    r.momentum={driver:report.driver,reference:report.reference,scope:guide.scope};
  }
  const change=changes.get(r.hall_id);
  if(r.coverage==='device_facing' && ['reader_rejected','version_changed'].includes(change?.change_observed) &&
     ['virtual_profile_updated','held'].includes(change.virtual_outcome))r.change=change;
  const trial=recovery.get(r.hall_id);
  const recoveryScope={device_facing:['repeat_confirmed','5'],data_only:['held_file_only','0'],observation_only:['held_no_reader','0']};
  if(trial && trial.primary_coverage===r.coverage && trial.result===recoveryScope[r.coverage][0] &&
     trial.synthetic_reads===recoveryScope[r.coverage][1])r.recovery=trial;
  const jointRows=['cellario','momentum'].filter(k=>k==='cellario'?r.scheduler:r.momentum)
    .map(k=>joint.get(k+'/'+r.hall_id));
  if(jointRows.length && jointRows.every(e=>e?.coverage===r.coverage)){
    if(r.coverage==='device_facing' && jointRows.every(e=>e.initial==='consistent_reports' &&
       e.bad_reply==='device_rejected' && e.scheduler_drift==='scheduler_rejected' && e.rebound==='binding_changed' &&
       e.absent==='missing_device_reply' && e.stale==='old_window' && e.restored==='consistent_reports' &&
       (r.change?(['reader_rejected','version_changed'].includes(e.adapter_drift)&&e.device_reads==='11'):
         (e.adapter_drift===''&&e.device_reads==='10'))))
      r.joint='A missing reply, stale confirmation or changed binding stopped the comparison. Fresh reports matched again.';
    else if(r.coverage==='data_only' && jointRows.every(e=>e.initial==='file_only' && e.file_pair==='checked' && e.device_reads==='0'))
      r.joint='Held. The scheduler and file checks passed, but neither supplied a device readback.';
    else if(r.coverage==='observation_only' && jointRows.every(e=>e.initial==='no_device_reader' && e.device_reads==='0'))
      r.joint='Held. The scheduler replied, but no device readback is available.';
  }
  const review=reviews.get(r.hall_id);
  if(review?.coverage===r.coverage)r.review=review;
  const trace=lab?.traces?.[r.hall_id];
  if(lab?.evidence==='synthetic'&&lab.hardware_runs===0&&Array.isArray(trace)&&trace.length&&
     trace.every(t=>!t.receipt||(t.receipt.hall_id===r.hall_id&&t.receipt.hardware_verified===false)))r.trace=trace;
  if(!r.sim)throw Error('missing simulation');
  r.search=[r.manufacturer,r.model,r.hall_id,meta.aisles[r.aisle],types.get(r.hall_id)||'',r.scheduler?'Cellario '+r.scheduler.driver:'',r.momentum?'Momentum '+r.momentum.driver:'',task(r.sim)].map(plain).join(' ');return r;
 });
 if(state.rows.length!==775||new Set(state.rows.map(r=>r.hall_id)).size!==775)throw Error('coverage inventory');
 state.rows.sort((x,y)=>kinds.indexOf(x.coverage)-kinds.indexOf(y.coverage)||x.manufacturer.localeCompare(y.manufacturer)||x.model.localeCompare(y.model));
 state.rows.forEach(r=>state.groups[r.aisle].push(r));
 meta.aisles.forEach((name,i)=> $('aisle').add(new Option(pad(i)+'  '+name,i)));
 draw();
 document.querySelectorAll('.key button').forEach(b=>{
  const k=b.dataset.kind;if(state.rows.filter(r=>r.coverage===k).length!==Number(b.querySelector('b').textContent))throw Error('stale count');
  b.onclick=()=>{$('scope').value=$('scope').value===k?'':k;render()};
 });
 $('reset').onclick=()=>{$('scope').value=$('aisle').value=$('query').value='';render()};
 $('more').onclick=appendRows;
 for(const id of ['query','scope','aisle'])$(id).oninput=render;
 const option=$('scope').querySelector('option[value="scheduler"]');
 const mapped=state.rows.filter(r=>r.scheduler||r.momentum).length;
 if(mapped)option.textContent+=' ('+mapped+')';
 else option.disabled=true;
 const initial=state.rows.filter(first85);
 const gaps=$('scope').querySelector('option[value="missing"]');
 if(initial.length===85)gaps.textContent+=' ('+initial.filter(missing).length+')';
 else gaps.disabled=true;
 $('scope').querySelector('option[value="leads"]').disabled=initial.length!==85;
 const q=new URLSearchParams(location.search);$('query').value=q.get('q')||'';
 if(q.has('scope'))$('scope').value=q.get('scope');
 render();
 const exact=Array.from($('rows').children).find(r=>r.dataset.id===q.get('q'));
 if(exact)exact.open=true;
 else if(state.filtered.length===1)$('rows').firstChild.open=true;
 document.body.dataset.loaded='true';
 if(['#timing','#methods','#directory'].includes(location.hash))$(location.hash.slice(1)).scrollIntoView();
}
load().catch(()=>{$('state').textContent='Could not load the current table. Download the TSV above or open the GitHub repository.'});
