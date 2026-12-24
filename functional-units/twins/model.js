// Every time in this model is an illustrative replay second.
globalThis.WorkcellTwin = (() => {
  'use strict';

  const transportNames = {
    arm: 'Rail arm', mob: 'Mobile arm', mobile: 'Mobile carrier rack', exchange: 'Exchange station'
  };

  function station(endpoint) {
    const [id, slot] = endpoint.split('.');
    const name = globalThis.WorkcellStationNames[id] || transportNames[id] || id;
    if (!slot || slot === 'plate' || slot === 'load') return name;
    return name + ' · ' + slot;
  }

  function create(profile, scenario = 'standard') {
    const route = globalThis.WorkcellRoutes[profile.unit];
    if (!route) throw new Error('Unknown recorded workcell');
    if (!['standard', 'busy', 'conflict', 'readout'].includes(scenario)) throw new Error('Unknown twin scenario');
    const pauseStart = route.jobs[0].start;
    const pause = scenario === 'busy' ? 8 : 0;
    const sceneKnots = new Map();
    function clock(sceneTime) {
      const time = sceneTime < pauseStart ? sceneTime : sceneTime + pause;
      sceneKnots.set(time, sceneTime);
      return time;
    }
    const events = [];
    const operations = [];
    const jobs = route.jobs.map((raw, index) => {
      const { plate, from, to, by } = raw;
      const job = { index, plate, from, to, by, start: clock(raw.start), pick: clock(raw.pick),
        set: clock(raw.set), end: clock(raw.end) };
      function add(time, type, endpoint, detail, fields = {}) {
        events.push({ time, type, jobIndex: index, plate, from, to, station: endpoint, detail, ...fields });
      }
      if (index === 0 && pause) {
        add(pauseStart, 'busy', to, station(to) + ' has a prior reservation. The carrier waits at ' + station(from) + '.');
        add(job.start, 'available', to, 'The prior reservation ended. ' + station(to) + ' is available.');
      }
      add(job.start, 'request', to, 'Requested a transfer of carrier ' + plate + ' from ' + station(from) + ' to ' + station(to) + '.');
      add(job.start, 'reserved', to, 'Reserved the destination for carrier ' + plate + '.');
      add(job.pick, 'pick', from, station(by) + ' took carrier ' + plate + ' from ' + station(from) + '.', { by });
      add(job.set, 'place', to, 'The simulated nest sensor observed carrier ' + plate + ' at ' + station(to) + '.', {
        source: 'nest-sensor', evidenceId: 'N' + (index + 1), observedPlate: plate
      });
      const observation = profile.observe?.(plate, to, scenario);
      if (observation) {
        // Bound processing by this carrier's recorded dwell at the instrument.
        // Separate carriers may process records concurrently at different stations.
        const nextPick = route.jobs.slice(index + 1).find(next => next.plate === plate && next.from === to);
        const dwell = (nextPick?.pick ?? route.duration) - raw.set;
        const finish = clock(raw.set + Math.min(5, 0.7 * dwell));
        const operation = { jobIndex: index, plate, station: to, title: observation.title, start: job.set, end: finish };
        operations.push(operation);
        add(job.set, 'operation-start', to, station(to) + ' started the simulated record operation.', {
          title: operation.title, end: finish
        });
        const reading = { title: operation.title, evidenceId: 'M' + (index + 1), source: 'station-readout' };
        if (Object.hasOwn(observation, 'raw')) reading.raw = observation.raw;
        add(finish, 'measurement', to, observation.detail, reading);
      }
      const reportedPlate = scenario === 'conflict' && index === route.jobs.length - 1 ? plate + 100 : plate;
      add(job.end, 'receipt', to, 'The transfer service recorded carrier ' + reportedPlate + ' at ' + station(to) + '.', {
        source: 'transfer-service', evidenceId: 'R' + (index + 1), reportedPlate
      });
      return job;
    });
    const carriers = route.carriers.map(item => ({ ...item }));
    for (const { plate, location } of carriers) {
      events.push({ time: 0, type: 'intake', jobIndex: null, plate, station: location,
        detail: 'Registered carrier ' + plate + ' at ' + station(location) + '.' });
    }
    for (const movement of route.internal) {
      events.push({ ...movement, time: clock(movement.time), type: 'internal', jobIndex: null, station: movement.to,
        detail: 'Carrier ' + movement.plate + ' moved within ' + station(movement.to.split('.')[0]) +
          ' from ' + movement.from + ' to ' + movement.to + '.' });
    }
    events.sort((a, b) => a.time - b.time);
    return { profile, scenario, duration: clock(route.duration), jobs, operations, events, decisions: [], carriers, pauseStart, pause, sceneKnots };
  }

  function activeJob(jobs, time) {
    const carrying = jobs.find(job => time >= job.pick && time < job.set);
    if (carrying) return carrying;
    // Some mobile bookings begin while a rail handoff is still completing.
    // After placement, keep the camera on the destination through its receipt.
    const landing = jobs.find(job => time >= job.set && time < job.end);
    if (landing) return landing;
    const waiting = jobs.filter(job => time >= job.start && time < job.pick);
    if (waiting.length) return waiting.reduce((first, job) => job.pick < first.pick ? job : first);
    return jobs.find(job => job.pick >= time) || jobs.at(-1);
  }

  function inspect(run, seconds) {
    const time = Math.min(run.duration, Math.max(0, Number.isFinite(seconds) ? seconds : 0));
    const events = [...run.events.filter(event => event.time <= time), ...run.decisions.filter(event => event.time <= time)];
    const positions = new Map(run.carriers.map(carrier => [carrier.plate, carrier.location]));
    const arrivals = [];
    const measurements = [];
    for (const event of events) {
      if (event.type === 'pick') positions.set(event.plate, event.by);
      if (event.type === 'place') {
        positions.set(event.plate, event.to);
        arrivals.push(event);
      }
      if (event.type === 'internal') positions.set(event.plate, event.to);
      if (event.type === 'measurement') measurements.push(event);
    }
    const operations = run.operations.filter(operation => operation.start <= time).map(operation => {
      const completed = measurements.find(event => event.jobIndex === operation.jobIndex);
      if (!completed) return { ...operation, status: 'running' };
      const record = { ...operation, status: 'complete', detail: completed.detail, evidenceId: completed.evidenceId };
      if (Object.hasOwn(completed, 'raw')) record.raw = completed.raw;
      return record;
    });
    const carriers = Array.from(positions, ([plate, location]) => ({ plate, location }));
    const occupancy = Object.fromEntries(carriers.map(({ plate, location }) => [location, plate]));
    const job = activeJob(run.jobs, time);
    const waiting = run.pause > 0 && time >= run.pauseStart && time < run.pauseStart + run.pause;
    const runningSceneTime = time < run.pauseStart ? time : time - run.pause;
    const sceneTime = waiting ? run.pauseStart : (run.sceneKnots.get(time) ?? runningSceneTime);
    const reservations = run.jobs.filter(item => time >= item.start && time < item.set)
      .map(item => ({ station: item.to, plate: item.plate, booking: 'transfer' }));
    if (waiting) reservations.push({ station: run.jobs[0].to, plate: null, booking: 'prior booking' });
    const finalIndex = run.jobs.length - 1;
    const delivery = arrivals.find(event => event.jobIndex === finalIndex);
    const receipt = events.find(event => event.type === 'receipt' && event.jobIndex === finalIndex);
    let receiptStatus = 'pending';
    if (delivery && receipt) receiptStatus = delivery.observedPlate === receipt.reportedPlate ? 'matched' : 'conflict';
    if (events.some(event => event.type === 'correction')) receiptStatus = 'reconciled';
    let reviewStatus = time === run.duration ? 'awaiting review' : 'running';
    const lastOutcome = events.findLast(event => event.type === 'outcome' || event.type === 'correction');
    if (lastOutcome) reviewStatus = lastOutcome.type === 'correction' ? 'awaiting review' : lastOutcome.outcome;
    const canReview = reviewStatus === 'awaiting review';
    const canReconcile = time === run.duration && receiptStatus === 'conflict';
    const actions = canReview ? ['hold', 'release'] : [];
    if (canReconcile) actions.push('reconcile');
    let stage = 'At source';
    if (waiting) stage = 'Waiting for destination';
    else if (time === run.duration) stage = 'Review';
    else if (operations.some(item => item.jobIndex === job.index && item.status === 'running')) stage = 'Station processing';
    else if (time >= job.set) stage = 'At destination';
    else if (time >= job.pick) stage = 'In transit';
    else if (time >= job.start) stage = 'Preparing transfer';

    return { time, sceneTime, jobIndex: job.index, stage, waiting, carriers, occupancy, reservations, operations, events,
      handoffsDone: arrivals.length, receiptStatus, reviewStatus, canReview, canReconcile, actions,
      result: run.profile.read(measurements), receipt, delivery };
  }

  function act(run, seconds, action) {
    const state = inspect(run, seconds);
    if (!state.actions.includes(action)) return { ok: false, reason: 'This action is unavailable at the current playhead.' };
    const at = { time: state.time, jobIndex: state.jobIndex, plate: state.delivery.observedPlate, station: state.delivery.to };
    function log(type, detail, fields = {}) {
      run.decisions.push({ ...at, type, detail, ...fields });
    }
    const references = [state.receipt.evidenceId, state.delivery.evidenceId];
    if (action === 'reconcile') {
      log('correction', 'Reconciled the transfer receipt to carrier ' + at.plate +
        ' using the independent nest observation. Original receipt retained.', {
        source: 'review-desk', evidenceId: 'C1', references, correctedPlate: at.plate
      });
      return { ok: true, reason: 'Receipt reconciled. The finding is ready for review.' };
    }
    if (state.receiptStatus === 'reconciled') references.push('C1');
    log('proposal', 'Reviewer proposed ' + action + '.', { decision: action, references });
    const blocked = action === 'release' && (state.receiptStatus === 'conflict' || !state.result);
    const reason = blocked ? 'The safeguard held the record because the release lacks verified evidence.' :
      action === 'hold' ? 'The reviewer held the record.' : 'The reviewer released the verified finding.';
    log('guard', blocked ? 'Safeguard blocked the release.' : 'Safeguard allowed the proposal.', { verdict: blocked ? 'blocked' : 'allowed' });
    const outcome = blocked || action === 'hold' ? 'held' : 'released';
    log('outcome', reason, { outcome, actor: blocked ? 'safeguard' : 'reviewer' });
    return { ok: !blocked, reason };
  }

  function exportTrace(run, seconds) {
    const state = inspect(run, seconds);
    return structuredClone({
      schema: 'openrsi.workcell-twin.v1', workflow: run.profile.id, unit: run.profile.unit,
      time: state.time, sceneTime: state.sceneTime, carriers: state.carriers, occupancy: state.occupancy,
      reservations: state.reservations, operations: state.operations,
      receiptStatus: state.receiptStatus, reviewStatus: state.reviewStatus, result: state.result, events: state.events
    });
  }

  return Object.freeze({ create, inspect, act, exportTrace, station });
})();
