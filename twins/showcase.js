/* The first six scenarios also run in the Python and browser parity check. */
const BENCH_EXAMPLES = [
  ['hamilton-microlab-star', 'wrong_carrier', 'Hamilton', 'Microlab STAR'],
  ['tecan-fluent', 'slow', 'Tecan', 'Fluent'],
  ['opentrons-flex', 'nominal', 'Opentrons', 'Flex'],
  ['agilent-vspin', 'latch', 'Agilent', 'VSpin'],
  ['agilent-cytation-c10', 'stale_result', 'Agilent BioTek', 'Cytation C10'],
  ['molecular-devices-imagexpress-micro-confocal', 'instrument_fault', 'Molecular Devices', 'ImageXpress Micro Confocal']
];
const FEATURED = BENCH_EXAMPLES.concat([
  ['buchi-rotavapor-r-300', 'slow', 'BÜCHI', 'Rotavapor R-300']
]);

function galleryReplay(items, classes, buttons) {
  const traces = FEATURED.map(([id,problem],i) => {
    const make = () => new BenchTwin.World(id, classes[items.get(id)[4]],i % 4,problem);
    return {make,steps:BenchTwin.scripted(make()).log};
  });
  const run = document.getElementById('runAll'), status = document.getElementById('replayNote');
  let timer = null, paused = false;
  function halt() { clearInterval(timer); timer = null; }
  function reset() {
    halt(); paused = false;
    traces.forEach((t,i) => {
      t.world = t.make();
      buttons[i].querySelector('em').textContent = '↗';
      buttons[i].removeAttribute('data-outcome');
    });
    status.textContent = '';
    run.textContent = 'Replay seven simulations';
  }
  function tick() {
    let done = 0, correct = 0, held = 0;
    traces.forEach(({world,steps},i) => {
      const step = steps[world.steps];
      if (!world.done && step) world.do(step.action,step.value);
      const outcome = world.outcome, button = buttons[i];
      if (outcome) {
        done++;
        correct += Number(outcome.correct);
        held += Number(outcome.kind === 'justified_hold');
        button.dataset.outcome = outcome.kind;
      }
      button.querySelector('em').textContent = outcome ?
        (outcome.correct ? (outcome.kind === 'justified_hold' ? 'Held' : 'Passed') : 'Failed') : step.action;
    });
    if (done === traces.length) {
      halt(); run.textContent = 'Replay again';
      status.textContent = correct + ' of ' + done + ' decisions correct, including ' + held + ' justified stop.';
    }
  }
  run.onclick = () => {
    if (timer !== null) {
      halt(); paused = true; run.textContent = 'Resume'; status.textContent = 'Replay paused.'; return;
    }
    if (!paused) reset();
    paused = false;
    status.textContent = 'Seven independent scripted simulations.';
    run.textContent = 'Pause';
    timer = setInterval(tick,450);
    tick();
  };
  reset();
  return reset;
}
