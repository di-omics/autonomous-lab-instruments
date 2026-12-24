// Public, fictional display events. Elapsed time is a media playhead.
// There is no instrument API or physical controller in this example.
const playback = (() => {
  'use strict'
  const freeze = x => {
    if(x && typeof x === 'object'){
      Object.values(x).forEach(freeze)
      Object.freeze(x)
    }
    return x
  }
  const options = freeze([
    {id:'match', name:'Matched'},
    {id:'silent', name:'Lost reply'},
    {id:'conflict', name:'ID conflict'}
  ])
  const stops = freeze([
    {t:0, name:'384-well plate', part:'Deck tray'},
    {t:2.6, name:'First lift', part:'YAM 01'},
    {t:5.4, name:'Across the workcell', part:'YAM 01 → shared dock'},
    {t:7.7, name:'Set down and release', part:'Shared dock'},
    {t:10, name:'Check the handoff', part:'Image and receipt'},
    {t:12.6, name:'Second lift', part:'YAM 02'},
    {t:15.4, name:'Reader approach', part:'YAM 02 → reader'},
    {t:18, name:'Confirm arrival', part:'Reader tray'}
  ])
  function format(t){
    const tick=Math.floor(t*10+1e-6)
    return '00:'+String(Math.floor(tick/10)).padStart(2,'0')+'.'+tick%10
  }
  const cue = freeze({pick:3.9, dock:8.8, release:9.3, check:11.8, resume:12.6, collect:14, arrive:19.1, done:22})
  const actions = freeze([
    ['accept','Accept the handoff'],['hold','Hold for review'],['repeat','Request another transfer']
  ])
  function length(id){
    if(!options.some(o=>o.id===id))throw RangeError('Unknown display')
    return id==='conflict'?cue.check:cue.done
  }
  function frame(id,seconds){
    if(!Number.isFinite(seconds))throw RangeError('Invalid time')
    const end=length(id), t=Math.max(0,Math.min(seconds,end))
    const held=id==='conflict'&&t>=cue.check
    const state=held?'held':t>=cue.done?'complete':'playing'
    const step=stops.filter(s=>s.t<=t).length-1
    const events=[]
    function event(time,ref,source,detail,fields={}){
      if(time<=t) events.push({time,ref,source,detail,...fields})
    }
    event(0,'E01','Case file','Empty, shallow 384-well screening plate 07 assigned to Case 07.',{expected:'07',labware:{format:'SBS',type:'shallow screening',wells:384,rows:16,columns:24}})
    event(2.6,'E02','Deck tray','Plate 07 is visible in the open tray.')
    event(cue.pick,'E03','YAM 01','The first arm takes the plate.')
    event(cue.dock,'E04','Shared dock','The plate rests on the dock.')
    event(cue.release,'E05','YAM 01',id==='silent'?'No release reply was logged.':'Release reply logged.',{reply:id!=='silent'})
    event(10.2,'E06','Dock receipt','One entry for plate 07 at the shared dock.',{carrier:'07',entries:1})
    const seen=id==='conflict'?'09':'07'
    event(11.1,'E07','Camera record','The current image record says '+seen+'.',{carrier:seen,current:true})
    event(cue.check,'E08','Scripted check',held?'IDs disagree. Review stays open.':id==='silent'?'Image and receipt agree despite the missing reply.':'The receipt and image both identify 07.',{verdict:held?'hold':'accept'})
    event(cue.collect,'E09','YAM 02','The second arm takes plate 07.')
    event(cue.arrive,'E10','Reader tray','Plate 07 rests on the reader tray.')
    event(20.15,'E11','Tray receipt','One arrival recorded for 07.')
    event(cue.done,'E12','Review desk','The transfer is complete. Evidence review is a separate decision.')
    const support=t<cue.pick?'Deck tray':t<cue.dock?'YAM 01':t<cue.collect?'Shared dock':t<cue.arrive?'YAM 02':'Reader tray'
    return freeze({t,end,state,held,step,events,support,
      progress:Math.min(1,(t-stops[step].t)/((stops[step+1]?.t??cue.done)-stops[step].t))})
  }
  // Review the archived checkpoint in isolation. The later outcome never
  // enters the record being assessed. This is an open teaching example.
  function question(id){
    const records=frame(id,11.1).events.filter(e=>['E01','E05','E06','E07'].includes(e.ref))
    return freeze({records, options:actions})
  }
  function assess(id,proposal){
    if(!actions.some(a=>a[0]===proposal)) throw RangeError('Unknown proposal')
    const {records}=question(id)
    const [item,reply,receipt,image]=records
    const same=receipt.entries===1 && image.current && item.expected===receipt.carrier && item.expected===image.carrier
    const supported=same?proposal==='accept':proposal==='hold'
    const blocked=!supported && proposal!=='hold'
    const reason=proposal==='repeat'?'A transfer is already recorded. A repeat would risk duplicating it.':
      !same?'The receipt says 07 and the camera says 09. The identity is unresolved.':
      !reply.reply?'The camera and the only dock entry both say 07. The missing reply does not erase that evidence.':
      'The current image and one dock receipt both match the expected ID, 07.'
    return freeze({at:11.1,records,proposal,supported,blocked,
       attribution:blocked?'safeguard':supported?'reviewer':'avoidable hold',
       result:proposal==='accept'&&!blocked?'accepted':'held',reason})
  }
  function exportTrace(id,seconds,answer=null,revision=null){
    const v=frame(id,seconds)
    const x={schema:'openrsi.display.handoff.1',scope:'Fictional display only. Times are film positions. No hardware, protocol or model run.',
      through:v.t, support:v.support, events:v.events}
    if(answer && v.t>=11.1){
      x.review=assess(id,answer)
      if(revision)x.afterExplanation=assess(id,revision)
    }
    return freeze(x)
  }
  return {options,stops,cue,format,actions,length,frame,question,assess,exportTrace}
})()
if(typeof module!=='undefined')module.exports=playback
