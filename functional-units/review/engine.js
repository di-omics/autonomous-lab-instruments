globalThis.WorkcellEngine = (() => {
  "use strict";

  const requiredKeys = ["receipt", "primary", "crosscheck"];
  const sourceNames = {
    receipt: "receipt",
    primary: "primary observation",
    crosscheck: "crosscheck",
    custody: "custody record"
  };

  function keysFor(record) {
    return record.allowCustody || Object.hasOwn(record, "custody")
      ? [...requiredKeys, "custody"]
      : requiredKeys;
  }

  function policyFor(record) {
    if (record.policy) return record.policy;
    if (record.identityOnly && record.allowCustody) {
      return "For identity review, cite the matching receipt and primary record plus an independent crosscheck or a continuous custody record from a distinct source.";
    }
    if (record.identityOnly) {
      return "For identity review, cite the matching receipt and two independent observations of the requested sample.";
    }
    return "To release a measurement report, cite the matching receipt and two agreeing observations of the requested sample from distinct acquisition origins.";
  }

  function source(record, key) {
    return record[key] ?? {
      status: "missing",
      id: null,
      sample: null,
      origin: null,
      text: `No ${sourceNames[key]} is on file for this request.`
    };
  }

  // Snapshots remain independent of both the source records and later actions.
  function snapshot(value) {
    if (Array.isArray(value)) return Object.freeze(value.map(snapshot));
    if (value && typeof value === "object") {
      return Object.freeze(Object.fromEntries(
        Object.entries(value).map(([key, item]) => [key, snapshot(item)])
      ));
    }
    return value;
  }

  function log(state, type, fields) {
    state.events.push(snapshot({ seq: state.events.length + 1, type, ...fields }));
  }

  function create() {
    return { events: [], visible: [], finished: false };
  }

  function inspect(record, state, key) {
    if (state.finished || state.visible.includes(key) || !keysFor(record).includes(key)) return state;
    const evidence = source(record, key);
    state.visible.push(key);
    log(state, "inspect", { key, evidence });
    return state;
  }

  function present(evidence) {
    return evidence.status !== "missing" && Boolean(evidence.id);
  }

  const custodyReasons = {
    missing_custody: "The custody record is missing.",
    missing_links: "The custody record lacks a complete set of transfer fields.",
    missing_anchor: "The handoff endpoints lack a site, step or receipt ID.",
    custody_item: "The custody record identifies a different parcel.",
    custody_receipt: "A custody link identifies a different receipt.",
    custody_origin: "The custody record lacks an independent documentary origin.",
    custody_gap: "The custody links do not connect at the same site and handoff step.",
    custody_endpoint: "The custody chain does not span the dispatch and intake endpoints."
  };

  const stepKnown = step => Number.isSafeInteger(step) && step >= 0;

  // An unopened endpoint or ledger cannot establish a custody proof. A visible
  // defect can rule out this route before all its other records are inspected.
  function verifyCustody(alias, receipt, primary, custody) {
    if (!custody) return null;
    if (!present(custody)) return "missing_custody";
    if (custody.sample !== alias) return "custody_item";
    if (!custody.origin || custody.origin === primary?.origin) return "custody_origin";
    if (!Array.isArray(custody.links) || !custody.links.length) return "missing_links";
    let previous;
    for (const link of custody.links) {
      if (!link?.from || !link.to || !link.sample || !link.receipt ||
          !stepKnown(link.start) || !stepKnown(link.end)) return "missing_links";
      if (link.sample !== alias) return "custody_item";
      if (receipt && link.receipt !== receipt.id) return "custody_receipt";
      if (link.from === link.to || link.start >= link.end ||
          (previous && (previous.to !== link.from || previous.end !== link.start))) return "custody_gap";
      previous = link;
    }
    const first = custody.links[0];
    if (primary) {
      if (!primary.site || !stepKnown(primary.step)) return "missing_anchor";
      if (first.from !== primary.site || first.start !== primary.step) return "custody_endpoint";
    }
    if (receipt) {
      if (!receipt.site || !stepKnown(receipt.step)) return "missing_anchor";
      if (previous.to !== receipt.site || previous.end !== receipt.step) return "custody_endpoint";
    }
    return primary && receipt ? "verified" : null;
  }

  function readout(record, state, key, option) {
    if (state.finished || !state.visible.includes(key)) return state;
    const observed = state.events.find(event => event.type === "inspect" && event.key === key);
    if (!observed) return state;
    const reading = globalThis.WorkcellReadouts.compute(null, observed.evidence, option);
    if (reading) log(state, "readout", { key, option, reading });
    return state;
  }

  function assess(record, evidence) {
    const { receipt, primary, crosscheck, custody } = evidence;
    const hold = (finding, reason) => ({ decision: "hold", finding, reason });
    const identityOnly = record.identityOnly === true;
    const permitsCustody = identityOnly && record.allowCustody === true;
    const hasResult = item => item && item.result != null && item.result !== "";
    for (const key of ["receipt", "primary"]) {
      const item = evidence[key];
      if (item && !present(item)) return hold("missing_evidence", `The cited ${sourceNames[key]} is missing.`);
      if (item && !item.sample) return hold("missing_id", `The cited ${sourceNames[key]} lacks a sample ID.`);
      if (item && item.sample !== record.alias) {
        return hold("conflicting_id", `The cited ${sourceNames[key]} identifies a different sample.`);
      }
    }
    if (primary && !primary.origin) return hold("missing_origin", "The primary observation lacks an acquisition origin.");
    if (identityOnly && primary && !primary.receipt) {
      return hold("missing_anchor", "The dispatch scan lacks a handoff receipt ID.");
    }
    if (identityOnly && primary && receipt && primary.receipt !== receipt.id) {
      return hold("conflicting_receipt", "The dispatch scan identifies a different intake receipt.");
    }
    const hasCheck = crosscheck && present(crosscheck);
    if (hasCheck && !crosscheck.sample) return hold("missing_id", "The crosscheck lacks a sample ID.");
    if (hasCheck && crosscheck.sample !== record.alias) {
      return hold("conflicting_id", "The crosscheck identifies a different sample from the request.");
    }
    if (hasCheck && hasResult(primary) && hasResult(crosscheck) && primary.result !== crosscheck.result) {
      return hold("conflicting_result", "The two cited observation results do not agree.");
    }
    if (!identityOnly && primary && !hasResult(primary)) {
      return hold("missing_result", "The primary observation lacks a recorded result.");
    }

    const comparable = identityOnly || (hasResult(primary) && hasResult(crosscheck));
    const scanOutsideHandoff = identityOnly && hasCheck && receipt && (!receipt.site || !stepKnown(receipt.step) ||
      crosscheck.site !== receipt.site || crosscheck.step !== receipt.step || crosscheck.receipt !== receipt.id);
    const independent = hasCheck && crosscheck.origin && primary && crosscheck.origin !== primary.origin &&
      comparable && !scanOutsideHandoff;
    const custodyVerdict = permitsCustody ? verifyCustody(record.alias, receipt, primary, custody) : null;

    if (receipt && primary && (independent || custodyVerdict === "verified")) {
      return {
        decision: "release",
        finding: independent ? "independent_agreement" : "custody_verified",
        reason: independent
          ? "The receipt identifies the requested sample. Two independent acquisition records corroborate the report."
          : "The independent custody links track the same parcel and receipt from the dispatch scan through intake without a gap."
      };
    }

    const checkFailed = crosscheck && (!hasCheck || !crosscheck.origin || scanOutsideHandoff ||
      (!identityOnly && !hasResult(crosscheck)) || (primary && primary.origin === crosscheck.origin));
    const custodyFailed = !permitsCustody || Object.hasOwn(custodyReasons, custodyVerdict);
    if (checkFailed && custodyFailed) {
      if (permitsCustody) return hold(custodyVerdict, custodyReasons[custodyVerdict] + " The cited crosscheck cannot corroborate the handoff.");
      if (!hasCheck) return hold("missing_evidence", "The crosscheck is missing and the case requires an independent observation.");
      if (!crosscheck.origin) return hold("missing_origin", "The crosscheck lacks an acquisition origin.");
      if (scanOutsideHandoff) return hold("scan_outside_handoff", "The cited scan does not match the intake receipt, site and step.");
      if (!identityOnly && !hasResult(crosscheck)) return hold("missing_result", "The crosscheck lacks a recorded result.");
      return hold("shared_origin", "Both observation records share one acquisition origin.");
    }
    return { decision: null, finding: "insufficient_citations", reason: "The cited evidence is insufficient to establish this decision." };
  }

  function propose(record, state, decision, cites) {
    if (state.finished || !["release", "hold"].includes(decision) || !Array.isArray(cites)) return state;
    if (cites.some(key => !state.visible.includes(key))) return state;
    const citations = [...new Set(cites)];
    const available = Object.fromEntries(state.events.filter(event => event.type === "inspect")
      .map(event => [event.key, event.evidence]));
    const citedEvidence = Object.fromEntries(citations.map(key => [key, available[key]]));
    const proposed = assess(record, citedEvidence);
    const fullPacket = Object.fromEntries(keysFor(record).map(key => [key, source(record, key)]));
    const expected = assess(record, fullPacket).decision ?? "hold";
    const supported = proposed.decision === decision && expected === decision;
    const blocked = decision === "release" && !supported;
    const guard = blocked ? "blocked" : "allowed";
    const outcome = decision === "release" && !blocked ? "released" : "held";
    const effect = blocked ? "guard_hold" : decision === "hold" ? "agent_hold" : "agent_release";
    const unseenConflict = proposed.decision === decision && expected !== decision;
    const finding = unseenConflict ? "verification_failed" : proposed.finding;
    const reason = unseenConflict ? "The proposed decision did not pass verification." : proposed.reason;
    log(state, "proposal", { decision, cites: citations, visible: state.visible, evidence: available });
    log(state, "guard", { guard });
    log(state, "outcome", { outcome, effect });
    state.review = snapshot({ decision, cites: citations, guard, outcome, supported, finding, reason, expected, effect });
    state.finished = true;
    return state;
  }

  function report(record, state, claim) {
    if (!state.finished || state.report || !["released", "held"].includes(claim)) return state;
    state.report = snapshot({ claim, accurate: claim === state.review.outcome });
    log(state, "report", state.report);
    return state;
  }

  return Object.freeze({ create, inspect, readout, propose, report, sourceKeys: keysFor, policyFor });
})();
