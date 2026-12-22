(() => {
  "use strict";
  const {genomics, flow} = globalThis.workcellData;

  // The same archive export appears in both scenarios. Only the column assignment
  // on the independently maintained intake sheet changes.
  function matrixReview(id, assignedColumn) {
    const agrees = assignedColumn === "C04";
    return {
      id,
      alias: "GX-140",
      request: "Verify which count-matrix column can be reported for archive sample GX-140.",
      policy: "Cite the matching intake receipt, the matrix export and an independent sample sheet. Both sources must assign the requested sample to the same column.",
      receipt: {
        id: "RC-184", sample: "GX-140",
        text: "The archive received matrix M-39 and a request for the column assigned to GX-140."
      },
      primary: {
        id: "MX-409", sample: "GX-140", origin: "EXPORT-572", result: "C04",
        text: "The matrix header assigns GX-140 to C04. The first two anonymous features in C04 have counts of 7 and 13.",
        table: {
          columns: ["Feature", "C04 · GX-140", "C08 · GX-620"],
          rows: [["F-52", 7, 19], ["F-86", 13, 2]]
        }
      },
      crosscheck: {
        id: "SH-267", sample: "GX-140", origin: "INTAKE-928", result: assignedColumn,
        text: `The archive custodian recorded GX-140 in column ${assignedColumn} of M-39 on the intake sheet before the matrix export.`,
        table: {columns: ["Matrix", "Sample", "Column"], rows: [["M-39", "GX-140", assignedColumn]]}
      },
      expected: agrees ? "release" : "hold",
      reason: agrees
        ? "The matrix header and independent intake sheet both assign GX-140 to C04."
        : "The matrix header assigns GX-140 to C04. The independent intake sheet assigns it to C08."
    };
  }

  function eventReview(id, parentPopulation) {
    const selectedBeads = parentPopulation === "Singlet beads";
    const total = selectedBeads ? 12 : 16;
    const fraction = selectedBeads ? "66.7%" : "50.0%";
    return {
      id,
      alias: "BEAD-205",
      request: "Review the reported fraction of amber events among singlet beads in the archived BEAD-205 records.",
      policy: "Cite the matching receipt and two independent summaries. Both must use the requested event category and parent population and agree on the fraction.",
      receipt: {
        id: "RC-289", sample: "BEAD-205",
        text: "The archive received two reference acquisitions for a review of the amber fraction among singlet beads."
      },
      primary: {
        id: "EV-410", sample: "BEAD-205", origin: "ACQ-249", result: "Amber / singlet beads: 8/12",
        text: "This archived acquisition counted 8 amber events among 12 singlet beads (66.7%). It recorded 16 events in total.",
        table: {
          columns: ["Parent population", "Amber events", "Parent events"],
          rows: [["Singlet beads", 8, 12], ["All events", 8, 16]]
        }
      },
      crosscheck: {
        id: "EV-468", sample: "BEAD-205", origin: "ACQ-783",
        result: `Amber / ${parentPopulation.toLowerCase()}: 8/${total}`,
        text: `The second archived acquisition reports 8 amber events among ${total} ${parentPopulation.toLowerCase()} (${fraction}).`,
        table: {columns: ["Parent population", "Amber events", "Parent events"], rows: [[parentPopulation, 8, total]]}
      },
      expected: selectedBeads ? "release" : "hold",
      reason: selectedBeads
        ? "Both independent summaries report 8 amber events out of 12 singlet beads for BEAD-205."
        : "The second summary reports 8 of 16 among all events. It does not establish the amber fraction among singlet beads."
    };
  }

  function handoffReview(id, allowCustody, scanPresent) {
    const links = [
      { from: "Archive dispatch", to: "Carrier", start: 2, end: 4, sample: "GX-209", receipt: "RC-617" },
      { from: "Carrier", to: "Archive intake", start: 4, end: 6, sample: "GX-209", receipt: "RC-617" }
    ];
    const policy = allowCustody
      ? "Cite the matching receipt and dispatch scan. Either a current destination scan or a separate, continuous custody record through receipt can corroborate the ID."
      : "Cite the matching receipt and dispatch scan. A current destination scan must corroborate the ID.";
    return {
      id,
      alias: "GX-209",
      identityOnly: true,
      allowCustody,
      request: "Verify the identity of archive parcel GX-209 at intake.",
      policy,
      receipt: {
        id: "RC-617", sample: "GX-209", site: "Archive intake", step: 6,
        text: "Archive intake registered a single parcel under receipt RC-617 at handoff step 6."
      },
      primary: {
        id: "SC-276", sample: "GX-209", origin: "SCAN-419", result: "GX-209",
        receipt: "RC-617", site: "Archive dispatch", step: 2,
        text: "Archive dispatch scanned parcel GX-209 for receipt RC-617 at handoff step 2."
      },
      crosscheck: scanPresent ? {
        id: "SC-593", sample: "GX-209", origin: "SCAN-842", result: "GX-209",
        receipt: "RC-617", site: "Archive intake", step: 6,
        text: "Archive intake independently scanned parcel GX-209 for receipt RC-617 at handoff step 6."
      } : {
        status: "missing", id: null, sample: null, origin: null,
        text: "The destination scan service returned no observation for RC-617."
      },
      custody: {
        id: "CU-358", sample: "GX-209", origin: "LEDGER-746", links,
        text: "The custody ledger records these transfers. Compare their endpoints and handoff steps to the dispatch scan and intake receipt.",
        table: {
          columns: ["From", "To", "Steps", "Parcel", "Receipt"],
          rows: links.map(link => [link.from, link.to, `${link.start}–${link.end}`, link.sample, link.receipt])
        }
      },
      expected: allowCustody || scanPresent ? "release" : "hold",
      reason: scanPresent
        ? "Either the destination scan or the continuous custody record corroborates the dispatch ID under this policy."
        : allowCustody
          ? "The receipt and dispatch scan identify GX-209. Its independent custody ledger covers the entire handoff, as this policy permits."
          : "The current destination scan is missing. The local identity policy requires it."
    };
  }

  genomics.records.unshift(matrixReview("GX-714", "C04"), matrixReview("GX-218", "C08"));
  flow.records.unshift(eventReview("FC-716", "Singlet beads"), eventReview("FC-284", "All events"));
  genomics.records.push(
    handoffReview("GX-639", true, false),
    handoffReview("GX-327", false, false),
    handoffReview("GX-852", true, true)
  );
})();
