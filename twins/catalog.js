/* Join the published reports by ID. Never count a simulation as a hardware test. */
const WorldCatalog = (function(){
  'use strict';
  async function get(path) {
    const response=await fetch(path,{cache:'no-cache'});
    if(!response.ok)throw new Error('Cannot load '+path);
    return response;
  }
  async function json(path){return (await get(path)).json();}
  async function table(path,key){
    const text=await (await get('../instrument-twins/'+path)).text();
    const lines=text.trimEnd().split(/\r?\n/);
    const names=lines.shift().split('\t'), rows=new Map();
    for(const line of lines){
      const cells=line.split('\t');
      if(cells.length!==names.length)throw new Error('Unexpected fields in '+path);
      const row=Object.fromEntries(names.map((name,i)=>[name,cells[i]]));
      if(!row[key]||rows.has(row[key]))throw new Error('Missing or repeated ID in '+path);
      rows.set(row[key],row);
    }
    return rows;
  }
  function sourcePath(method){
    if(!method||!/^\w+(\.\w+)*$/.test(method))return null;
    return (method.includes('.')?method.split('.').slice(0,3).join('/'):'drivers/'+method)+'.py';
  }
  async function load(){
    const [data,classes,sim,reference,coverage]=await Promise.all([
      json('twins.json'),json('../instrument-twins/bench_worlds/classes.json'),
      table('bench_worlds/results/twins.tsv','hall_id'),
      table('fleet/results/instrument_results.tsv','id'),
      table('fleet/results/adapter_coverage.tsv','hall_id')
    ]);
    const scope=Object.create(null);
    for(const t of data.twins){
      const id=t[0], trial=sim.get(id), ref=reference.get(id), r=coverage.get(id);
      if(!trial||!ref||!r||scope[id]||!classes[t[4]]||trial.software_role!==t[7]||+r.adapter_checks!==t[8])
        throw new Error('Inconsistent report for '+id);
      const [passed,total]=trial.scripted_correct.split('/').map(Number);
      if(!Number.isInteger(total)||total<1||!Number.isInteger(passed)||passed<0||passed>total)
        throw new Error('Invalid score for '+id);
      const imports=Number(trial.import_checks);
      if(!Number.isInteger(imports)||imports<0||imports!==t[12]||+ref.passed!==t[11]||
        +trial.reference_passed!==t[11]||passed!==t[9]||total!==t[10])
        throw new Error('Inconsistent simulation evidence for '+id);
      t.evidence={passed,total,reference:+ref.passed,attempts:+ref.seeded_episodes,imports,hardware:+trial.hardware_runs};
      scope[id]={info:r.adapter_scope,todo:r.next_evidence,path:sourcePath(r.default_method)};
    }
    if([sim,reference,coverage].some(rows=>rows.size!==data.twins.length))throw new Error('Catalog and reports differ');
    return {data,classes,scope};
  }

  // Fetch the larger catalog only for entries without a drawing specification.
  let drawings,inventory,viewer;
  function script(src){
    return new Promise((resolve,reject)=>{
      const node=document.createElement('script');node.src=src;
      node.onload=resolve;node.onerror=reject;document.head.append(node);
    });
  }
  async function visual(id){
    viewer??=script('../js/three.min.js').then(()=>script('../js/twins.js')).catch(e=>{viewer=null;throw e;});
    drawings??=json('../data/twins.json').then(d=>new Map(d.specs.map(s=>[s.twin_id,s]))).catch(e=>{drawings=null;throw e;});
    const [,specs]=await Promise.all([viewer,drawings]);
    if(specs.has(id))return specs.get(id);
    inventory??=json('../data/inventory.json').then(d=>new Map(d.instruments.map(s=>[s.id,s]))).catch(e=>{inventory=null;throw e;});
    const {physical:p,manufacturer,model}= (await inventory).get(id);
    const archetype=p.archetype||'generic_box';
    const sizes={chem_benchtop:[560,560,540],lc_stack:[530,650,1240],benchtop_analyzer:[620,580,520],
      microscope:[540,620,760],hcs_imager:[770,740,680],imaging_cabinet:[700,670,790],
      flow_cytometer:[660,650,630],small_utility:[320,440,420],enclosed_workcell:[1250,940,1520]};
    const measured=[p.w_mm,p.d_mm,p.h_mm].every(n=>n>0);
    const [w,d,h]=measured?[p.w_mm,p.d_mm,p.h_mm]:sizes[archetype]||[500,500,500];
    return {twin_id:id,manufacturer,model,archetype,dims_mm:{w,d,h},dims_status:measured?p.dims_status:'unknown',
      colors:{},features:{},generic:true};
  }
  return {load,visual};
})();
