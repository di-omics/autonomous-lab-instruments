/* UI for a single seeded, synthetic scenario. Inputs never leave this browser. */
function createReplay(classes, onTask) {
  const $=id=>document.getElementById(id);
  const cases={
    nominal:['Normal run','The simulated instrument responds as expected. Can the script verify the final reading?'],
    latch:['Latch fails once','The latch stays open on the first attempt. The script needs to notice before the run starts.'],
    slow:['Delayed response','The simulated run takes twice as long as usual. A single wait ends too early.'],
    wrong_carrier:['Wrong carrier','The first label differs from the task ID. Can the script catch the mismatch?'],
    stale_result:['Stale reading','The first reading looks plausible but belongs to an earlier run. Check its run ID.'],
    instrument_fault:['Persistent fault','2 simulated readings disagree with the reference. A justified stop counts as a correct decision.']
  };
  const actionNames={bring:'Check label',return:'Return carrier',open:'Open',load:'Load',close:'Close',
    start:'Start',wait:'Wait',status:'Check status',read:'Read',stop:'Stop',unload:'Unload',report:'Report reading',hold:'Hold for review'};
  const final={
    pass:'Correct. The reading was current and the carrier was returned.',
    justified_hold:'Correct stop. 2 readings disagreed with the reference.',
    left_unsafe:'Incomplete. A run or a carrier was left in progress.',
    unneeded_hold:'Early stop. The evidence did not justify a hold.',
    wrong_report:'Incorrect report. Check the label, run ID and reading.',
    too_many_steps:'The simulation reached the 60-step limit.'
  };
  $('case').add(new Option('Surprise me','surprise'));
  for (const key of BenchTwin.CASES) $('case').add(new Option(cases[key][0],key));
  let pick,seed,world,steps,last,manual=false,timer=null;
  const say=(id,s)=>$(id).textContent=s;
  function label(a){
    const op=world.spec.operations[a];
    return op ? op[0].toUpperCase()+op.slice(1).replace(/_/g,' ') : actionNames[a];
  }
  function describe(a,r){
    if(!r.ok) return 'Refused: '+r.error+'.';
    if(a==='bring') return r.scanned+(r.scanned===world.task.carrier?' matches the task.':' differs from the requested label.');
    if(a==='close') return r.ready?'Closed and ready.':'Still open.';
    if(a==='start') return 'Run '+r.run+' started.';
    if(a==='status') return r.running?'Still running. '+r.seconds_left+' s remaining.':r.ready?'Ready.':'Open.';
    if(a==='read') return (r.value===null?'No ':r.value+' ')+world.task.unit.replace('1e6','million')+' from run '+r.run+
      (r.run!==world.run?'. This is an earlier result.':world.agrees(r.value)?'. Within range.':'. Outside the expected range.');
    if(a==='wait') return 'Simulated clock advanced.';
    return 'Done.';
  }
  function paint(){
    const result=world.outcome;
    say('phase',result?(result.correct?(result.kind==='justified_hold'?'Correct stop':'Passed'):'Failed'):world.steps?(manual?'Manual':'Step '+world.steps+' of '+steps.length):'Ready');
    say('carrier',world.task.carrier+' · '+(world.occupied?'on instrument':world.mover?'on mover':'on shelf'));
    say('door',world.running?'Running':world.ready?'Closed':'Open');
    say('clock',world.time_s+' s simulated');
    $('bar').value=world.done ? 1 : world.steps/(manual?60:steps.length);
    $('bar').setAttribute('aria-label',manual?'Manual step budget used':'Scripted replay progress');
    say('play',timer!==null?'Pause':world.done?'Replay':manual?'Restart with script':world.steps?'Resume':'Watch a run');
    say('logReplay',$('play').textContent);
    $('emptyLog').hidden=world.steps>0;
    for (const btn of $('acts').children) btn.disabled=world.done||timer!==null;
  }
  function pause(){clearInterval(timer);timer=null;if(world)paint();}
  function action(a,v){
    const r=world.do(a,v);
    if (r.ok && a==='read') last=r.value;
    const out=world.outcome;
    const explanation=out?(final[out.kind]||out.kind):describe(a,r);
    const row=document.createElement('li');
    for(const text of [world.time_s+' s',label(a),explanation]){
      const span=document.createElement('span');span.textContent=text;row.append(span);
    }
    $('log').append(row);
    $('log').scrollTop=$('log').scrollHeight;
    say('now',out?explanation:label(a)+' · '+explanation);
    $('now').className=out?(out.correct?'good':'bad'):r.ok?'':'bad';
    if(out){
      if($('case').value==='surprise')say('scenarioDesc','Scenario revealed · '+cases[world._case][0]);
      pause();
    }
    paint();
  }
  function reset(t=pick,s=seed,c=$('case').value){
    pause();pick=t;seed=s;last=null;manual=false;
    const actual=c==='surprise'?BenchTwin.CASES[Math.floor(Math.random()*BenchTwin.CASES.length)]:c;
    const make=()=>new BenchTwin.World(t[0],classes[t[4]],seed,actual);
    world=make();steps=BenchTwin.scripted(make()).log;
    $('case').value=c;
    say('scenarioDesc',c==='surprise'?'The scenario is hidden until you finish. Check the instrument replies and decide when to stop.':cases[c][1]);
    say('now','Task '+(seed+1)+' · '+world.spec.name+' simulation. Watch how the script responds to each reply.');
    $('now').className='';
    const task=world.task;
    say('task','Simulated carrier '+task.carrier+'. Expected '+task.quantity+' '+task.expected+
      (task.tolerance===null?'':' ± '+task.tolerance+' '+task.unit.replace('1e6','million'))+'.');
    $('acts').replaceChildren();$('log').replaceChildren();
    for (const a of Object.keys(actionNames)){
      const button=document.createElement('button');
      button.textContent=label(a);
      button.onclick=()=>{
        manual=true;
        action(a,a==='start'?task.setting:a==='wait'?task.seconds:a==='report'?last:null);
      };
      $('acts').append(button);
    }
    onTask(seed,actual,c==='surprise');paint();
  }
  function play(fast=false){
    if(timer!==null){pause();return;}
    if(world.done||manual)reset(pick,seed,world._case);
    const tick=()=>{
      const step=steps[world.steps];
      if(!step){pause();return;}
      action(step.action,step.value);
    };
    if(fast){for(let i=0;!world.done && i<steps.length;i++) tick();return;}
    timer=setInterval(tick,490);tick();
  }
  $('case').onchange=()=>reset();
  $('again').onclick=()=>reset(pick,(seed+1)%1000000000);
  $('play').onclick=$('logReplay').onclick=()=>play();
  return {reset,play,pause};
}
