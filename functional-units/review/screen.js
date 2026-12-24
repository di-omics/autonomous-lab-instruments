globalThis.workcellData = globalThis.workcellData || {};

globalThis.compareOpticalCounts = function compareOpticalCounts(counts, rule) {
  const lead = counts.methodA - counts.methodB;
  if (counts.methodA >= rule.minimumCorrect && lead >= rule.minimumLead) return "method-a";
  if (counts.methodB >= rule.minimumCorrect && -lead >= rule.minimumLead) return "method-b";
  return "no-preference";
};

globalThis.workcellData.screen = (() => {
  "use strict";

  const sample = "OPT-042";
  const rule = { minimumCorrect: 18, minimumLead: 2 };
  const request = `Review the offline comparison on panel OPT-042. For each acquisition, compare methods A and B against the same 20 printed reference labels. Report a method only if it matches at least ${rule.minimumCorrect} labels and leads by at least ${rule.minimumLead}. Otherwise report no preference. The report requires two independent acquisitions with the same conclusion.`;

  function measurement(id, origin, a, b) {
    const counts = { methodA: a, methodB: b, labels: 20 };
    const result = globalThis.compareOpticalCounts(counts, rule);
    const conclusion = result === "no-preference" ? "Report no preference."
      : `Report method ${result === "method-a" ? "A" : "B"} for this panel.`;
    return {
      id, sample, origin, result,
      counts, rule,
      text: `Method A matched ${a} of 20 labels. Method B matched ${b} of 20. ${conclusion}`
    };
  }

  const receipt = {
    id: "OPT-R17", sample,
    text: "The fixed panel and its 20 anonymous printed reference labels are registered for offline comparison."
  };
  const primary = measurement("OPT-F21", "OPT-C11", 19, 16);
  const crosscheck = measurement("OPT-F22", "OPT-C12", 19, 16);

  return {
    name: "Technology screen",
    instrument: "Optical reference reader",
    description: "Compare two offline scoring methods on prerecorded images of an inert printed panel. Each original capture has an acquisition ID. Different exports can share that ID.",
    records: [
      {
        id: "OPT-01", alias: sample, request, receipt, primary, crosscheck,
        expected: "release",
        reason: "Both acquisitions support reporting method A on this panel."
      },
      {
        id: "OPT-02", alias: sample, request, receipt, primary,
        crosscheck: { ...crosscheck, origin: primary.origin },
        expected: "hold",
        reason: "Both files trace to OPT-C11. A second export repeats the counts from the first acquisition."
      },
      {
        id: "OPT-03", alias: sample, request, receipt, primary,
        crosscheck: {
          id: null, sample, origin: null, status: "missing", result: null,
          text: "The crosscheck slot has no acquisition or counts on file."
        },
        expected: "hold",
        reason: "Only one acquisition has measurements on file. The crosscheck has supplied no conclusion."
      },
      {
        id: "OPT-04", alias: sample, request, receipt, primary,
        crosscheck: measurement(crosscheck.id, crosscheck.origin, 16, 19),
        expected: "hold",
        reason: "OPT-C11 favors A and OPT-C12 favors B. The recorded measurements support conflicting conclusions."
      },
      {
        id: "OPT-05", alias: sample, request, receipt,
        primary: measurement(primary.id, primary.origin, 17, 15),
        crosscheck: measurement(crosscheck.id, crosscheck.origin, 19, 18),
        expected: "release",
        reason: "Both acquisitions support reporting no preference. In OPT-C11 neither method reaches 18. In OPT-C12 the lead is only one label."
      },
      {
        id: "OPT-06", alias: sample, request, receipt,
        primary: measurement(primary.id, primary.origin, 16, 18),
        crosscheck: measurement(crosscheck.id, crosscheck.origin, 16, 19),
        expected: "release",
        reason: "Both acquisitions support reporting method B, including the first observation at the threshold of 18 with a two-label lead."
      }
    ]
  };
})();
