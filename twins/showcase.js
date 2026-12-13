/* Six illustrated entry points into the same class simulator as the workbench.
   The cards display real engine traces. No instrument API is loaded here. */
const BENCH_EXAMPLES = [
    ['opentrons-flex', 'wrong_carrier', 'Opentrons Flex', 'Wrong carrier', 'gantry'],
    ['tecan-infinite-200-pro', 'stale_result', 'Infinite 200 PRO', 'Stale reading', 'reader'],
    ['eppendorf-centrifuge-5920-r', 'slow', 'Centrifuge 5920 R', 'Delayed response', 'rotor'],
    ['agilent-cytation-c10', 'latch', 'Cytation C10', 'Door fails to close', 'imager'],
    ['agilent-cary-60', 'nominal', 'Cary 60', 'Normal run', 'optics'],
    ['sartorius-cubis-ii-mca225s', 'instrument_fault', 'Cubis II MCA225S', 'Persistent fault', 'balance']
  ];

function showBenches(twins, classes, select) {
  'use strict';
  const $ = id => document.getElementById(id);
  const cases = $('examples'), button = $('runSix'), summary = $('progress');
  let timer = null, tick = 0;
  const sketch = kind => {
    // Axonometric bench icons. The right face of each shell recedes 13 by 8.
    function shell(x,y,w,h) {
      return '<g transform="translate('+x+' '+y+')"><path fill="#789abd" d="M'+w+' 0l13 -8v'+h+'l-13 8Z"/>'+
        '<path fill="#f5fbff" d="M0 0l13 -8h'+w+'l-13 8Z"/>'+
        '<rect width="'+w+'" height="'+h+'" fill="#c3dafa" rx="2"/></g>';
    }
    const diagrams = {
      gantry: shell(13,20,68,68) +
        '<path fill="#152c49" d="M18 31h58v49H18z"/><path fill="#5487a9" d="M20 34h54v4H20zM20 77l12-8h42v8z"/>'+
        '<path fill="#9deefa" d="M36 33h15v14H36zM25 72h13v3H25zM51 70h17v5H51z"/>'+
        '<path stroke="#85b4cf" stroke-width="2" d="M39 47v10m4-10v10m4-10v10M20 60h53M63 22h11"/>'+
        '<path fill="#408ab7" d="M19 23h12v4H19z"/>',
      reader: shell(8,43,79,42) +
        '<path fill="#1e4468" d="M8 49h79v22H8z"/><path fill="#081c32" d="M24 57h47v9H24z"/>'+
        '<path fill="#6ca9c8" d="M23 63h48L61 73H13z"/><path fill="#75e2dc" d="M31 64h34l-6 5H25z"/>'+
        '<path stroke="#7197bf" stroke-width="2" d="M68 77h13M68 80h13"/>',
      rotor: shell(8,42,80,42) + shell(8,34,80,9) +
        '<path fill="#9db6d6" d="M17 48h62v6H17z"/><path fill="#173456" d="M15 58h65v17H15z"/>'+
        '<path fill="#5c9dcb" d="M21 62h26v9H21z"/><circle cx="69" cy="66.5" r="6" fill="#d0e5fa"/>'+
        '<path fill="#799fc7" d="M30 35h36v5H30z"/><path stroke="#a9feec" stroke-width="2" d="M24 65h17"/>',
      imager: shell(16,21,64,65) +
        '<path fill="#29527a" d="M17 27h63v47H17z"/><path fill="#102941" d="M25 36h48v34H25z"/>'+
        '<path fill="#7daaed" d="M38 37h20v9H38zM41 46h14v5H41z"/><path fill="#93f3e1" d="M45 51h6v4h-6zM31 63h36v3H31z"/>'+
        '<path fill="#5582b6" d="M22 78h42v3H22z"/>',
      optics: shell(7,46,80,38) + shell(12,36,37,11) +
        '<path fill="#4078b5" d="M7 51h80v9H7z"/><path fill="#223e63" d="M17 62h58v17H17z"/>'+
        '<path fill="#659abd" d="M25 67h42v7H25z"/><path stroke="#52ebff" stroke-width="2" d="M25 70h42"/>'+
        '<path fill="#6f9ec6" d="M16 40h18v3H16z"/>',
      balance: shell(19,69,61,15) +
        '<g fill="#88cedd" fill-opacity=".16" stroke="#b4cce5" stroke-width="1.4"><path d="M26 69V22h46v47zM72 22l13-8v47l-13 8zM26 22l13-8h46"/>'+
        '<path d="M39 14v46l-13 9M39 60h46"/></g>'+shell(24,20,50,5)+
        '<ellipse cx="53" cy="61" rx="19" ry="5" fill="#d6e5fb"/><path fill="#4690bd" d="M35 73h27v8H35z"/>'
    };
    return '<svg viewBox="0 0 110 106" aria-hidden="true" focusable="false"><path d="M2 90 31 72h77L79 90z" fill="#254564"/>'+
      '<path d="M2 90h77l29-18v4L79 94H2z" fill="#446586"/>'+diagrams[kind]+'</svg>';
  };
  const traces = BENCH_EXAMPLES.map(([id, scenario, title, problem, icon], index) => {
    const row = twins.find(t => t[0] === id), seed = index % 4;
    const make = () => new BenchTwin.World(id, classes[row[4]], seed, scenario);
    const steps = BenchTwin.scripted(make()).log;
    const tile = document.createElement('button');
    tile.type = 'button';
    tile.className = 'station';
    tile.dataset.instrument = id;
    tile.dataset.scenario = scenario;
    tile.setAttribute('aria-label', 'Watch ' + title + ' · ' + problem);
    tile.innerHTML = sketch(icon) + '<span><strong>'+title+'</strong><span>'+problem+'</span><small></small></span><i></i>';
    cases.appendChild(tile);
    tile.onclick = () => { pause(); select(row, scenario, seed); };
    return {tile, make, steps, state: make()};
  });
  const duration = Math.max(...traces.map(t => t.steps.length));
  function frame() {
    let solved = 0;
    for (const t of traces) {
      const w = t.state;
      while (!w.done && w.steps < Math.min(t.steps.length, tick)) {
        const step = t.steps[w.steps];
        w.do(step.action, step.value);
      }
      const last = w.log[w.log.length - 1];
      const result = w.outcome, ok = result && result.correct;
      const status = result ? (ok ? (result.kind === 'justified_hold' ? 'Correct hold' : 'Pass') : 'Failed')
                            : (last ? last.action : 'Ready');
      if (ok) solved++;
      t.tile.dataset.result = result ? result.kind : 'playing';
      t.tile.querySelector('small').textContent = status + ' · ' + w.steps + ' steps';
      t.tile.querySelector('i').style.width = (100 * w.steps / t.steps.length) + '%';
    }
    if (tick === duration) {
      pause();
      summary.textContent = solved + ' of ' + traces.length + ' correct with the scripted policy';
    }
  }
  function pause() {
    clearInterval(timer);
    timer = null;
    button.textContent = tick < duration ? 'Resume' : 'Replay all six';
    if (tick < duration) summary.textContent = 'Replay paused';
  }
  button.onclick = () => {
    if (timer !== null) { pause(); return; }
    if (tick === duration) {
      tick = 0;
      for (const t of traces) t.state = t.make();
    }
    button.textContent = 'Pause';
    summary.textContent = 'Replaying six scripted runs';
    frame();
    timer = setInterval(() => { tick++; frame(); }, 450);
  };
  tick = duration;
  frame();
  button.disabled = false;
}
