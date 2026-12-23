// Fictional evidence with no biological content, patient data, device commands or live model.
// A chapter is a fresh snapshot. The host adds the source receipt only at the final step.
const story=(()=>{
 const model='M07',first='O-14',subject='Case 07'
 const chapters=['Case','Reports','First call','Critique','Revision']
 const options=[{id:2,name:'Same source'},{id:0,name:'Distinct'},{id:1,name:'Wrong ID'},{id:4,name:'Missing'}]
 const notes=[
  ['A01','Case file','Case 07','Fictional N-of-1 study','Only the evidence in this example is in scope.',[]],
  ['A02','Model register','Review desk',model,'A matching case ID alone cannot identify the model.',['A01']],
  ['A03','Item receipt','Custody log','Item linked','A receipt records a handoff. It cannot verify a finding.',['A02']],
  ['A04','Source record','File index','One shared sample reference','The same source can appear in several reports.',['A03']],
  ['A05','File inventory','Report index','Two different methods','Method names alone cannot tell us how many samples there were.',['A04']],
  ['Q02','qPCR','QuantStudio 7 Pro','Summary only','This summary links to a case. The underlying file is missing, so the reported value cannot be checked.',['A05']],
  ['Q03','ddPCR','QX600','Same sample as Q02','Two methods refer to one sample. Keep both readouts and count the sample once.',['A04','A05']],
  ['A06','Profile reference','Profile index','Reference found','A reference identifies the file. It does not verify its interpretation.',['A03']],
  ['A07','Archive receipt','Index check','Profile linked','The archive matches the requested case.',['A06']],
  ['S03','RNA sequencing','AVITI24','Profile recorded','This profile alone cannot establish a change in function.',['A06','A07']],
  ['A08','Population index','Report index','Group label found','A group name can appear in several cases.',['A03']],
  ['F02','Flow cytometry','SH800S','Group label only','The label alone cannot establish which case the file belongs to.',['A08']],
  ['P01','Functional readout','Varioskan LUX','Two matching reports','The first report cites O-14. The second needs a source check.',['A03']],
  ['D01','Review packet','Review desk','Decision pending','The reviewer must check the claim against its original source.',['Q02','Q03','S03','F02','P01']]
 ]
 const readouts=['Q02','Q03','S03','F02','P01'].map(id=>{
   const [,name,source,status,reason]=notes.find(r=>r[0]===id)
   return {id,name,source,status,reason}
 })
 function check(receipt){
  if(!receipt||![receipt.observation,receipt.model,receipt.subject].every(x=>typeof x==='string'&&x.trim()===x&&x.length>0)||receipt.registration!=='matched')
    return ['wait','The source is missing.','The register has no linked observation. A missing link cannot prove duplication.','Leave the question open.','A current, attributable source record could resolve the count.']
  if(receipt.subject!==subject)
    return ['flag','The cases disagree.','The second record belongs to another case.','Hold the record for reconciliation.','Reconsider if the source record can be linked to this case.']
  if(receipt.model!==model)
    return ['flag','The IDs disagree.','The second record names '+receipt.model+'. This case requires '+model+'.','Set the second record aside for reconciliation.','Reconsider if a corrected source links the report to this case and model.']
  if(receipt.observation===first)
    return ['flag','One observation, counted twice.','Both reports point to '+first+'. The second report is a re-export.','Keep the original finding. Count it once.','A different original observation for this case and model would change the count.']
  return ['pass','Two distinct observations.','The archive links '+first+' and '+receipt.observation+' to this case and model.','Refer both records for expert review.','Distinct origins support the count. They do not establish statistical independence or treatment benefit.']
 }
 function snapshot(step,choice=2){
  if(!Number.isInteger(step)||step<0||step>4||!options.some(o=>o.id===choice))throw RangeError('Unknown replay state')
  const log={case:subject,model,version:1,kind:'Scripted N-of-1 ASO evidence review. All records are fictional.',time:'Display order only.',chapter:chapters[step],asOf:['T+13','T+13','T+14a','T+14b','T+16'][step],caseEvidence:notes.map(([id,kind,source,status,reason,parents],i)=>({id,t:'T+'+String(i).padStart(2,'0'),kind,source,status,reason,parents:[...parents]})),decisions:[],lookups:0}
  if(step>=1)log.reports={firstObservation:first,secondOrigin:'Unknown at first review'}
  if(step>=2)log.decisions.push({t:'T+14a',actor:'Scripted agent',claim:'Count the two files as distinct observations.',reason:'The summaries agree and appear in different files.',evidence:['P01'],supported:false,assessment:'Unsupported when proposed',uncertainty:'The second origin is still unknown.'})
  if(step>=3)log.decisions.push({t:'T+14b',actor:'Scripted reviewer',claim:'Withhold the count until the source is checked.',reason:'Two files can describe a single observation.',evidence:['P01'],request:'Inspect the original observation ID and check the case and model.'})
  if(step===4){
   const source={0:'O-62',1:'O-62',2:first,4:null}[choice]
   const receipt={id:'X01',t:'T+15',subject:source?subject:null,model:source?(choice===1?'M91':model):null,observation:source,registration:source?'matched':'unresolved',origin:source===first?'Re-export':source?'Separate observation':'Unavailable'}
   const [decision,title,reason,claim,whatWouldChangeIt]=check(receipt)
   log.lookups=1;log.receipt=receipt
   log.decisions.push({t:'T+16',actor:'Scripted revision',claim,reason,title,evidence:['P01','X01'],decision,supported:true,whatWouldChangeIt})
  }
  return log
 }
 return {snapshot,chapters,options,readouts,check}
})()
if(typeof module!=='undefined')module.exports=story
