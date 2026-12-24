// The plate numbers and port names are shared with the recorded hall. Each table
// is calculated from completed station measurements visible at the playhead.
globalThis.WorkcellProfiles = (() => {
  "use strict";

  function source(plate, to, title, data, describe) {
    return { plate, to, title, data, describe };
  }

  function profile({ id, unit, name, description, readoutLabel, capture, changedReading, notes = [], calculate }) {
    // Public lookup uses the carrier as well as the endpoint. Several recorded
    // routes send independent carriers through neighboring nests.
    const matches = (record, plate, to) => record.plate === plate && record.to === to;
    return Object.freeze({
      id, unit, name, description, readoutLabel,
      observe(plate, to, scenario = "standard") {
        const measurement = capture.find(record => matches(record, plate, to));
        if (measurement) {
          const raw = structuredClone(measurement.data);
          if (scenario === "readout" && matches(changedReading, plate, to)) changedReading.edit(raw);
          return { title: measurement.title, detail: measurement.describe(raw), raw };
        }
        const note = notes.find(record => matches(record, plate, to));
        return note ? { title: note.title, detail: note.detail } : null;
      },
      read(measurements) {
        const completed = capture.map(record => measurements.find(event =>
          event.type === "measurement" && event.raw != null && matches(record, event.plate, event.to)));
        if (completed.some(event => !event)) return null;
        return calculate(...completed.map(event => event.raw));
      }
    });
  }

  function opticalScan(plate, to, name, data) {
    return source(plate, to, name, data, ({ dark, bright, wells }) =>
      `Dark reference ${dark}, bright reference ${bright}. Raw signals ${Object.entries(wells).map(([key, n]) => key + ' ' + n).join(', ')}.`);
  }

  const small = profile({
    id: "small", unit: "small", name: "Small-molecule reference screen",
    description: "Compare two optical readings of the same reference wells on the small-molecule workcell.",
    readoutLabel: "Optical agreement",
    notes: [
      { plate: 0, to: "star.E4", title: "Well map registration", detail: "Carrier 0 maps A01, A02 and A03 to the comparison panel." },
      { plate: 0, to: "exchange.nest0", title: "Panel identity check", detail: "Exchange nest 0 received the reference panel for the imaging bench." }
    ],
    changedReading: {
      plate: 0, to: "cytation10.plate",
      edit(raw) {
        raw.wells.A01 += 10;
      }
    },
    capture: [
      opticalScan(0, "cytation10.plate", "Cytation C10 reading", { dark: 20, bright: 120, wells: { A01: 42, A02: 75, A03: 101 } }),
      opticalScan(0, "imagexpress.plate", "ImageXpress reading", { dark: 10, bright: 210, wells: { A01: 56, A02: 118, A03: 174 } })
    ],
    calculate(first, second) {
      const index = (scan, well) => 100 * (scan.wells[well] - scan.dark) / (scan.bright - scan.dark);
      const rows = Object.keys(first.wells).map(well => {
        const a = index(first, well), b = index(second, well);
        return [well, first.wells[well], second.wells[well], a, b, Math.abs(a - b)];
      });
      const maximum = Math.max(...rows.map(row => row[5]));
      return {
        headline: `Largest gap of ${maximum} index point${maximum === 1 ? '' : 's'}`,
        detail: `Each index is 100 × (raw − dark) / (bright − dark). Cytation references are ${first.dark} and ${first.bright}. ImageXpress references are ${second.dark} and ${second.bright}.`,
        columns: ["Well", "C10 raw", "IX raw", "C10 index", "IX index", "Gap"], rows
      };
    }
  });

  const paint = profile({
    id: "paint", unit: "paint", name: "Cell Painting image review",
    description: "Recount labeled objects in archived image fields and compare each count with the field manifest.",
    readoutLabel: "Image feature count",
    changedReading: {
      plate: 0, to: "imagexpress.plate",
      edit(raw) {
        raw.F03[1] = 8;
      }
    },
    capture: [
      source(0, "star.E4", "Field manifest registration", { F01: 2, F02: 3, F03: 1 }, data =>
        Object.entries(data).map(([field, n]) => `${field} expects ${n}`).join(', ') + ' labeled objects.'),
      source(0, "imagexpress.plate", "Archived mask readout", { F01: [0, 2, 2, 7, 0, 7], F02: [3, 4, 4, 0, 6, 6], F03: [0, 0, 5, 5, 0, 0] }, data =>
        Object.entries(data).map(([field, labels]) => `${field} [${labels.join(' ')}]`).join(', ') + '. Zero denotes background.')
    ],
    calculate(manifest, masks) {
      const rows = Object.keys(manifest).map(field => {
        const count = new Set(masks[field].filter(value => value > 0)).size;
        return [field, masks[field].join(" "), manifest[field], count];
      });
      const agree = rows.filter(row => row[2] === row[3]).length;
      return {
        headline: `${agree} of ${rows.length} field counts agree`,
        detail: "Every positive label identifies one object within its field. Repeated pixels share that label. The STAR manifest supplies the expected count.",
        columns: ["Field", "Mask labels", "Expected", "Counted"], rows
      };
    }
  });

  function captureMatrix(plate, to, label, data) {
    return source(plate, to, label, data, matrix => matrix.map(([feature, n]) => `${feature} = ${n}`).join(', ') + ' synthetic counts.');
  }

  const seq = profile({
    id: "seq", unit: "seq", name: "Genomics matrix reconciliation",
    description: "Join two anonymous count exports by feature identifier across the NextSeq and AVITI destinations.",
    readoutLabel: "Feature reconciliation",
    notes: [
      { plate: 0, to: "pherastar.plate", title: "Reference carrier check", detail: "Carrier 0 identifies the matrix comparison panel. The two export carriers have separate IDs." },
      { plate: 8, to: "exchange.nest0", title: "NextSeq carrier indexing", detail: "The handoff manifest assigns carrier 8 to the first matrix export." },
      { plate: 9, to: "exchange.nest1", title: "AVITI carrier indexing", detail: "The handoff manifest assigns carrier 9 to the second matrix export." }
    ],
    changedReading: {
      plate: 9, to: "aviti.load",
      edit(raw) {
        raw.find(([feature]) => feature === "F32")[1] = 31;
      }
    },
    capture: [
      captureMatrix(8, "nextseq.load", "NextSeq matrix import", [["F17", 12], ["F24", 7], ["F32", 31], ["F45", 0]]),
      captureMatrix(9, "aviti.load", "AVITI matrix import", [["F32", 30], ["F45", 0], ["F17", 12], ["F24", 7]])
    ],
    calculate(a, b) {
      const first = new Map(a), second = new Map(b);
      const features = new Set([...first.keys(), ...second.keys()]);
      const rows = Array.from(features, feature => {
        const x = first.get(feature), y = second.get(feature);
        return [feature, x ?? "Missing", y ?? "Missing", x === undefined || y === undefined ? "Missing" : y - x];
      });
      const agree = rows.filter(row => row[3] === 0).length;
      return {
        headline: `${agree} of ${rows.length} feature counts agree`,
        detail: "Join exports by feature ID. The difference is the AVITI count on carrier 9 minus the NextSeq count on carrier 8. A recorded zero is a count.",
        columns: ["Feature", "NextSeq · 8", "AVITI · 9", "Difference"], rows
      };
    }
  });

  function beadRecord(plate, to, name, events) {
    return source(plate, to, name, events, readings => readings.join(" ") + ". Each code records the parent class and amber call.");
  }

  const flow = profile({
    id: "flow", unit: "flow", name: "Flow cytometry bead classification",
    description: "Compare amber fractions using each archived bead acquisition’s singlet population.",
    readoutLabel: "Bead-event fraction",
    notes: [
      { plate: 0, to: "star.E4", title: "Population rule registration", detail: "S denotes a singlet bead and D denotes a doublet. A plus sign marks an amber event." },
      { plate: 1, to: "exchange.nest1", title: "Second acquisition registration", detail: "Carrier 1 has its own event list at the SH800 destination." }
    ],
    changedReading: {
      plate: 1, to: "sh800.plate",
      edit(raw) {
        raw[0] = "S−";
      }
    },
    capture: [
      beadRecord(0, "cytoflex.plate", "CytoFLEX event acquisition", ["S+", "S+", "D+", "S−", "S+", "D−"]),
      beadRecord(1, "sh800.plate", "SH800 event acquisition", ["S+", "D+", "S−", "S+", "S+", "S+", "D−", "S−", "S+", "S+"])
    ],
    calculate(a, b) {
      const acquisitions = [["CytoFLEX · 0", a], ["SH800 · 1", b]];
      const rows = acquisitions.map(([station, events]) => {
        const singlets = events.filter(event => event.startsWith("S"));
        const amber = singlets.filter(event => event === "S+").length;
        return [station, events.length, singlets.length, amber, (100 * amber / singlets.length).toFixed(1) + '%'];
      });
      const singlets = rows.reduce((sum, row) => sum + row[2], 0);
      const amber = rows.reduce((sum, row) => sum + row[3], 0);
      return {
        headline: `${amber}/${singlets} singlet beads classified amber`,
        detail: "Count S+ events in the singlet parent, which includes S+ and S−. Each station records its own event list. Doublets are labeled D.",
        columns: ["Acquisition", "All events", "Singlets", "Amber singlets", "Fraction"], rows
      };
    }
  });

  const cell = profile({
    id: "cell", unit: "cell", name: "Peptide plate readback",
    description: "Match a plate reader export with the separate analytical carrier using the archived sample labels.",
    readoutLabel: "Paired archive records",
    notes: [
      { plate: 0, to: "star.E4", title: "Sample label registration", detail: "The simulated reader plate carries archive labels P12, P35 and P57." },
      { plate: 0, to: "hotel.slot5", title: "Reader queue check", detail: "The hotel receipt tracks carrier 0 before the PHERAstar acquisition." }
    ],
    changedReading: {
      plate: 0, to: "pherastar.plate",
      edit(raw) {
        raw.wells.find(([label]) => label === "P12")[1] += 10;
      }
    },
    capture: [
      source(0, "pherastar.plate", "PHERAstar plate export", { blank: 10, wells: [["P12", 38], ["P35", 62], ["P57", 44]] }, data =>
        `Reader blank ${data.blank}. Raw signals ${data.wells.map(([id, v]) => id + ' ' + v).join(', ')}.`),
      source(3, "lcms.plate", "LC-MS witness index", [["P35", 234], ["P57", 190], ["P12", 151]], data =>
        "Archive trace areas in arbitrary units " + data.map(([id, v]) => id + ' ' + v).join(', ') + '.')
    ],
    calculate(reader, witness) {
      const witnessByLabel = new Map(witness);
      const rows = reader.wells.map(([id, raw]) => [id, raw, raw - reader.blank, witnessByLabel.get(id) ?? "Missing"]);
      const matched = rows.filter(row => row[3] !== "Missing").length;
      return {
        headline: `${matched} of ${rows.length} reader labels have a witness`,
        detail: `Subtract the reader blank of ${reader.blank} from each raw signal on carrier 0. Join the separate LC-MS record on carrier 3 by archive label. Its area is reported in its own units.`,
        columns: ["Label", "Reader raw", "Corrected", "LC-MS area"], rows
      };
    }
  });

  const reference = "A B C A B C A B";
  function opticalPanel(to, title, methodA, methodB) {
    return source(0, to, title, { reference, A: methodA, B: methodB }, record =>
      `Reference [${record.reference}]. Calls from method A [${record.A}] and method B [${record.B}].`);
  }

  const screen = profile({
    id: "screen", unit: "small", name: "Optical method comparison",
    description: "Score two offline classification methods against the same printed labels on two independent captures.",
    readoutLabel: "Reference-label accuracy",
    notes: [
      { plate: 0, to: "star.E4", title: "Reference panel indexing", detail: "The fixed panel carries eight printed targets. Two software methods will classify each recorded capture." }
    ],
    changedReading: {
      plate: 0, to: "imagexpress.plate",
      edit(raw) {
        const calls = raw.A.split(" ");
        calls[7] = "B";
        raw.A = calls.join(" ");
      }
    },
    capture: [
      opticalPanel("cytation10.plate", "First labeled capture", "A B C A B C A B", "A C C A B A A B"),
      opticalPanel("imagexpress.plate", "Second labeled capture", "A B C A B C A A", "A B B A C C B B")
    ],
    calculate(first, second) {
      const rows = [];
      const scores = { A: 0, B: 0 };
      const captures = [["Cytation", first], ["ImageXpress", second]];
      for (const [station, capture] of captures) {
        const targets = capture.reference.split(" ");
        for (const method of ["A", "B"]) {
          const calls = capture[method].split(" ");
          const matches = targets.filter((target, index) => calls[index] === target).length;
          scores[method] += matches;
          rows.push([station, method, capture[method], matches + '/' + targets.length]);
        }
      }
      const total = captures.reduce((sum, [, record]) => sum + record.reference.split(" ").length, 0);
      return {
        headline: `Method A ${scores.A}/${total} · method B ${scores.B}/${total}`,
        detail: `Each capture uses the same eight targets [${first.reference}]. Score one match per target per capture, keeping each method’s calls in position order.`,
        columns: ["Capture", "Method", "Predicted labels", "Correct"], rows
      };
    }
  });

  return Object.freeze([small, paint, seq, flow, cell, screen]);
})();
