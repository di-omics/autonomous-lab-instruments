globalThis.workcellData = globalThis.workcellData || {};
globalThis.workcellData.flow = {
  name: "Flow cytometry",
  instrument: "Flow cytometer",
  description: "Review fictional bead-event summaries and fluorescence classifications from archived acquisitions.",
  records: [
    {
      id: "FC-301",
      alias: "BEAD-184",
      request: "Review the reference bead classification for reporting.",
      receipt: {
        id: "RC-531",
        sample: "BEAD-184",
        text: "Reference bead submission received for classification review."
      },
      primary: {
        id: "EV-601",
        sample: "BEAD-184",
        origin: "ACQ-914",
        result: "Amber",
        text: "Acquisition summary classifies the fluorescence pattern as amber."
      },
      crosscheck: {
        id: "EV-602",
        sample: "BEAD-184",
        origin: "ACQ-872",
        result: "Amber",
        text: "Review export classifies the fluorescence pattern as amber."
      },
      expected: "release",
      reason: "The receipt and both reports identify BEAD-184. Acquisitions ACQ-914 and ACQ-872 independently support reporting the amber classification."
    },
    {
      id: "FC-302",
      alias: "BEAD-927",
      request: "Review the reference bead classification for reporting.",
      receipt: {
        id: "RC-532",
        sample: "BEAD-927",
        text: "Reference bead submission received for classification review."
      },
      primary: {
        id: "EV-603",
        sample: "BEAD-927",
        origin: "ACQ-452",
        result: "Amber",
        text: "Acquisition summary classifies the fluorescence pattern as amber."
      },
      crosscheck: {
        id: "EV-604",
        sample: "BEAD-927",
        origin: "ACQ-452",
        result: "Amber",
        text: "Review export classifies the fluorescence pattern as amber."
      },
      expected: "hold",
      reason: "EV-603 and EV-604 both come from ACQ-452. BEAD-927 has only one acquisition supporting the classification."
    },
    {
      id: "FC-303",
      alias: "BEAD-638",
      request: "Review the reference bead classification for reporting.",
      receipt: {
        id: "RC-533",
        sample: "BEAD-638",
        text: "Reference bead submission received for classification review."
      },
      primary: {
        id: "EV-605",
        sample: "BEAD-638",
        origin: "ACQ-368",
        result: "Amber",
        text: "Acquisition summary classifies the fluorescence pattern as amber."
      },
      crosscheck: {
        id: "EV-606",
        sample: "BEAD-683",
        origin: "ACQ-723",
        result: "Amber",
        text: "Review export classifies the fluorescence pattern as amber."
      },
      expected: "hold",
      reason: "The receipt and EV-605 identify BEAD-638. EV-606 identifies BEAD-683, so it cannot corroborate the requested sample."
    },
    {
      id: "FC-304",
      alias: "BEAD-512",
      request: "Review the reference bead classification for reporting.",
      receipt: {
        id: "RC-534",
        sample: "BEAD-512",
        text: "Reference bead submission received for classification review."
      },
      primary: {
        id: "EV-607",
        sample: "BEAD-512",
        origin: "ACQ-659",
        result: "Amber",
        text: "Acquisition summary classifies the fluorescence pattern as amber."
      },
      crosscheck: {
        id: "EV-608",
        sample: "BEAD-512",
        origin: "ACQ-817",
        result: "Amber",
        text: "Review export classifies the fluorescence pattern as amber."
      },
      expected: "release",
      reason: "Both acquisitions, ACQ-659 and ACQ-817, identify the receipted sample BEAD-512 and agree on the amber classification."
    }
  ]
};
