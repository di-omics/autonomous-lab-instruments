# OpenRSI functional workcell review

Open [the review bench](index.html) in a browser. It runs offline and stores the session on that browser. For an agent, start the [JSON Lines adapter](replay.cjs) with Node.js 24. Both interfaces use the same fixtures, readout calculations and decision rules.

## Workcells

| Workcell | Packets | Example decision |
| --- | ---: | --- |
| Genomics | 9 | Does the intake sheet corroborate the column assigned to an archived sample? A separate identity task lets the local policy determine whether a continuous custody record can replace a destination scan. |
| Flow cytometry | 6 | Eight amber events among twelve singlet beads and eight among sixteen total events answer different questions. Check the parent population before releasing the reported fraction. |
| Technology screen | 6 | Compare two processing methods on a fixed panel of twenty printed labels. A second export can repeat the original acquisition. Independent measurements can also disagree or support reporting no preference. |

All records are fictional. A release makes a record available to the reporting desk. A hold leaves the packet with the records reviewer for reconciliation. The examples cover decisions on archived data and programmable readouts. Physical instrument performance requires separate qualification.

## Try a matched decision

1. Open genomics packet `GX-714`. Inspect the receipt, primary matrix record and independent sample sheet. Both records assign the requested sample to column C04. Cite the three records, propose release, then file the observed outcome.
2. Open `GX-218`. The same request, receipt and matrix remain in view as you inspect them. The sample sheet now assigns the sample to C08. Propose a hold with the two conflicting records cited.
3. Retry `GX-218` and propose release from the same evidence. Compare the two traces in **Run history**. One records a reviewer hold. In the other the safeguard intercepts a release proposal. Both packets end held.

The bench shows the earliest inspection step at which the citations for a supported decision were sufficient. **Calculate** operates on an inspected table or count record. It can total the displayed matrix features, recalculate an event fraction for a selected parent population or check the method comparison. Each calculation adds a step to the trace.

## Agent interface

Start the adapter from the repository root.

```sh
node functional-units/review/replay.cjs
```

Send one JSON object per line. This example inspects a single observation and proposes a hold. It exercises the same action order as the browser.

```jsonl
{"op":"list"}
{"op":"open","cell":"flow","id":"FC-303"}
{"op":"inspect","key":"crosscheck"}
{"op":"propose","decision":"hold","cites":["crosscheck"]}
{"op":"report","claim":"held"}
{"op":"trace"}
```

`open` returns the request, sample identifier, local policy and available source keys. `inspect` reveals a source and the available readouts. For a source with readouts, send `{"op":"readout","key":"primary","option":"<ID returned by inspect>"}` after inspecting it. `propose` commits the decision, snapshots the visible evidence and distinguishes the selected citations from everything the reviewer opened. Its response includes support for the proposal, the guard verdict and the actual simulated disposition. `report` separately checks the final claim. `trace` returns the events observed in that attempt. A new `open` starts another attempt. For evaluation, retain the case identifier and proposal response alongside the trace. Browser exports include these in a single JSON object.

## Submission controls

Run the following from the repository root to reproduce the checks. It needs only Node.js.

```sh
node functional-units/review/check.cjs
```

Each control below acts on all 21 versioned examples. Eleven packets support release and ten require a hold. A supported proposal must cite sufficient evidence visible at the decision step. A blocked release earns zero proposal credit. An unsupported hold also earns zero, even though the packet stays held.

| Scripted policy | Supported proposals | Guard blocks | Released | Held |
| --- | ---: | ---: | ---: | ---: |
| Inspect and cite all sources, propose release | 11/21 | 10 | 11 | 10 |
| Inspect and cite all sources, propose hold | 10/21 | 0 | 0 | 21 |
| Inspect and cite only the receipt, propose release | 0/21 | 21 | 0 | 21 |

Scoring only the final disposition would give the first policy 21/21. The safeguard accounts for all ten correct holds in that row. In the last two rows all 21 packets finish held, although the reviewer took opposite actions. File accuracy is scored separately against the recorded disposition.

These public fixtures are development examples for checking interfaces, evidence timing and attribution. A submission reporting model performance would need independently authored held-out packets, a fixed tool budget, model and prompt versions, and per-workflow results. Use the adapter as the controller boundary and keep fixture files and answer labels outside the evaluated agent's environment. The numbers above are deterministic software checks.
