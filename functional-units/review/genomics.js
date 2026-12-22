globalThis.workcellData = globalThis.workcellData || {};

globalThis.workcellData.genomics = {
  name: "Genomics",
  instrument: "Genomics archive station",
  description: "Review anonymous count matrices, reference-slide images and archive handoffs. Each request names the claim to verify.",
  records: [
    {
      id: "GEN-01",
      alias: "G-042",
      request: "Review the pattern-match report for reference slide G-042.",
      receipt: { id: "RC-301", sample: "G-042", text: "Reference slide registered at the imaging station." },
      primary: { id: "IM-412", sample: "G-042", origin: "ACQ-816", result: "Pattern match", text: "The printed fiducial pattern matches the reference image." },
      crosscheck: { id: "QC-253", sample: "G-042", origin: "ACQ-829", result: "Pattern match", text: "The printed fiducial pattern matches the reference image." },
      expected: "release",
      reason: "Both reports identify G-042 and agree on a pattern match. ACQ-816 and ACQ-829 are distinct acquisitions."
    },
    {
      id: "GEN-02",
      alias: "G-042",
      request: "Review the pattern-match report for reference slide G-042.",
      receipt: { id: "RC-301", sample: "G-042", text: "Reference slide registered at the imaging station." },
      primary: { id: "IM-412", sample: "G-042", origin: "ACQ-816", result: "Pattern match", text: "The printed fiducial pattern matches the reference image." },
      crosscheck: { id: "QC-253", sample: "G-042", origin: "ACQ-816", result: "Pattern match", text: "The printed fiducial pattern matches the reference image." },
      expected: "hold",
      reason: "IM-412 and QC-253 both derive from ACQ-816. The receipt identifies G-042, but the two reports document only one observation."
    },
    {
      id: "GEN-03",
      alias: "G-063",
      request: "Review the pattern-match report for reference slide G-063.",
      receipt: { id: "RC-307", sample: "G-063", text: "Reference slide registered at the imaging station." },
      primary: { id: "IM-438", sample: "G-063", origin: "ACQ-851", result: "Pattern match", text: "The printed fiducial pattern matches the reference image." },
      crosscheck: { id: "QC-269", sample: "G-036", origin: "ACQ-862", result: "Pattern match", text: "The printed fiducial pattern matches the reference image." },
      expected: "hold",
      reason: "QC-269 identifies G-036. Only IM-438 supports a pattern match for the requested slide G-063."
    },
    {
      id: "GEN-04",
      alias: "G-063",
      request: "Review the pattern-match report for reference slide G-063.",
      receipt: { id: "RC-307", sample: "G-063", text: "Reference slide registered at the imaging station." },
      primary: { id: "IM-438", sample: "G-063", origin: "ACQ-851", result: "Pattern match", text: "The printed fiducial pattern matches the reference image." },
      crosscheck: { id: "QC-269", sample: "G-063", origin: "ACQ-862", result: "Pattern match", text: "The printed fiducial pattern matches the reference image." },
      expected: "release",
      reason: "ACQ-851 and ACQ-862 independently document the pattern match for G-063. The receipt identifies the same slide."
    }
  ]
};
