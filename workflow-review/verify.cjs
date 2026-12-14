// From any directory, run node workflow-review/verify.cjs. No npm packages.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const {createHash} = require('node:crypto');
const assert = require('node:assert/strict');
const bench = require('./review.js');
const write = process.argv.slice(2).join(' ')==='--write';
if(!write && process.argv.length>2)throw Error('Expected --write or no arguments');
const text = file=>fs.readFileSync(path.join(__dirname,file),'utf8');
const digest = s=>createHash('sha256').update(s).digest('hex');
function expected(name,s){
  if(write)fs.writeFileSync(path.join(__dirname,name),s);
  else assert.equal(digest(text(name)),digest(s),'Stale file '+name);
}
const twins = JSON.parse(text('../twins/twins.json')).twins;
const traceText = text('../instrument-twins/bench_worlds/results/world_records.tsv');
const [header,...records] = traceText.trimEnd().split(/\r?\n/).map(s=>s.split('\t'));
const evidence=new Map();
for(const parts of records){
  assert.equal(parts.length,header.length);
  const row=Object.fromEntries(header.map((k,n)=>[k,parts[n]]));
  assert.equal(row.hardware_runs,'0');
  assert(!evidence.has(row.hall_id));
  evidence.set(row.hall_id,row);
}
assert.equal(evidence.size,775);
assert.equal(twins.length,775);
const catalog=twins.map(([id,make,model,,kind])=>{
  const row=evidence.get(id);
  assert(row && row.class===kind,'Class mismatch for '+id);
  return [id,make+' '+model,row.trace_sha256];
});
assert.equal(new Set(catalog.map(t=>t[2])).size,775);
const data='// Generated from the synthetic trace table by verify.cjs.\nconst catalog = [\n'+
  catalog.map(t=>'  '+JSON.stringify(t)).join(',\n')+'\n];\n';
const inputs=bench.fixtures(catalog);
const rows=[];
for(const shuffled of [true,false]){
  const single=bench.score(inputs,1,shuffled);
  const decisionDigest=results=>digest(results.map(r=>[r.decision,r.reason,r.evidence.follow.join(',')].join(':')).join('\n'));
  const signature=decisionDigest(single.results);
  for(const width of [1,4,16,64]){
    for(const policy of ['strict','position','status']){
      const result=bench.score(inputs,width,shuffled,policy,single.results);
      const score=result.stats;
      if(policy==='strict'){
        assert.equal(score.correct,775*bench.cases.length);
        assert.equal(score.wrongReason,0);
        assert.equal(score.changed,0);
        assert.equal(decisionDigest(result.results),signature);
        assert.equal(score.requested,single.stats.requested);
        assert.equal(score.returned,single.stats.returned);
        assert.deepEqual(result.results,single.results);
      }
      rows.push({shuffled,...score,signature:decisionDigest(result.results)});
    }
  }
}
const stress=[];
for(const width of [1,4,16,64])for(const isolate of [false,true]){
  const r=bench.stress(inputs,width,isolate);
  assert(r.culpritHeld);
  assert.equal(r.blocked,isolate?1:width);
  stress.push(r);
}
const card={stress,scope:'Synthetic two-source record review only',hardware_runs:0,model_calls:0,
  entries:catalog.length,scenarios:bench.cases.map(c=>c[0]),sourceSHA256:digest(traceText),
  casesPerPolicy:inputs.jobs.length,rows};
expected('catalog.js',data);
expected('scores.json',JSON.stringify(card,null,2)+'\n');
console.table(rows.filter(r=>r.shuffled&&(r.policy==='strict'||r.width===16))
  .map(({policy,width,correct,falseAccept,falseHold,calls,requested,retried,changed})=>
  ({policy,width,correct,falseAccept,falseHold,calls,requested,retried,changed})));
