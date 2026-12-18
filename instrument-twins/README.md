# instrument-twins

[Driver coverage](https://di-omics.github.io/autonomous-lab-instruments/drivers/) · [Instrument Hall](https://di-omics.github.io/autonomous-lab-instruments/#hall)

**Simulation only.** This release includes offline software checks and reference simulations. Hardware validation is pending. Run commands in this guide from the `instrument-twins` directory. Optional checks that refer to separate Git snapshots require the corresponding developer checkout. The portable release check uses only the tracked files.

## Offline metadata checks

Use the Python standard library to compare a previously approved file with its expected identity. This tool has no device connection or upload step. The demo exercises the registered readers on synthetic matches and mismatches.

```sh
python3 -B -I tools/check_identity.py --list
python3 -B -I tools/check_identity.py --demo
```

| Reader | What can match | Additional evidence |
| --- | --- | --- |
| [D8 ADVANCE, MicroCal VP-ITC and iTC200](notes/spectroscopy_export.md) | Extracted BRML DataContainer XML or ITC header only | Host confirms exact model and independent unit identifier |
| [Cary 60](notes/cary_export.md) | Model field in selected Cary Scan files | No unit serial |
| [Amersham Typhoon and iBright FL1500](notes/imager_export.md) | Model and software tags for Typhoon or a family tag for iBright | Host confirms the exact iBright model |
| [AVITI and AVITI24](notes/element_inventory.md) | Saved inventory JSON with an exact model string | Independent serial |
| [Zetasizer Ultra](notes/metrology_export.md) | Redacted schema 3 metadata JSON only | Host confirms model and independent 9-digit serial |
| [MA900, SH800S, ID7000 and Attune CytPix](notes/optical_export.md) | FCS 3.1 header and primary TEXT | Independent serial |

For an existing local file, replace `ID` and `FILE` below. Use the flag only if the host independently confirmed the exact catalog entry and approved the file. The checker prompts privately for a unit identifier when required. It omits paths, serials and raw fields from the report. A mismatch or unsupported format is inconclusive.

```sh
python3 -B -I tools/check_identity.py --model ID --file FILE --host-confirmed
```

A matching record cannot establish hardware identity, measurement accuracy, or permission to use an instrument. The example files and supported variants are described in the linked notes.

## Supplemental reference checks

[Check 127 equipment profiles](core_lab/README.md) with `python3 -B -I tools/check_core_lab.py`. These synthetic reports use 19 shared signal patterns. An average missed 2,032 faults that a per-channel comparison caught. The supplement also includes a passive Secura file reader and a [separate recovery comparison](core_lab/recovery.tsv). These profiles are separate from the 775-entry fleet, which now includes most of the same instruments.

## Complete instrument fleet

[Browse the 775 instrument entries](https://di-omics.github.io/autonomous-lab-instruments/instrument-twins/fleet/results/index.html) or [run their environments and compare the policies](fleet/README.md). Each entry pairs a modeled reference operation with its interface evidence, open driver work and simulation result.

## A twin for every instrument

[Run a twin in the browser](https://di-omics.github.io/autonomous-lab-instruments/twins/) or [from Python](bench_worlds/README.md). All 775 entries have a class-level twin in a simulated bench world.

## Drug discovery instrument expansion

[Browse the instrument coverage and run the synthetic benchmarks](expansion/README.md). The expansion adds reference readouts, instrument interface evidence and a reproducible observation corpus for chemistry, biophysics, imaging, organ-chip and in vivo monitoring platforms.

## Original multi-step environments

18 instrument classes have a driver and a simulation model. 16 of them have their own task for
an agent. The `plate_chain` task uses 3 instruments to track 1 plate.
Each task compares a scripted policy, a blind policy and a policy that always asks for
a person. The scorecards distinguish ordinary and held-out cases, completed tasks,
false reports and justified holds.

The simulations run offline with Python 3.9 and the standard library. Hardware
validation is pending. The plate reader also has a comparison against archived
measurements. See [design](DESIGN.md) and [core API](core/README.md).

The [Huber Petite Fleur slice](notes/huber_petite_fleur.md) tests read-only Pilot ONE
temperature telemetry with the documented byte protocol.

## Readback simulation and first comparisons

[Replay a driver session](notes/readback_lab.md) for eight entries, including reader status, serial checks
and cached firmware. Each trace exercises the registered Python adapter with synthetic replies.
[Compare a prediction](notes/compare_readbacks.md) with an independently collected observation offline.
[Test a version change](notes/firmware_replay.md) against a known profile, a new API and a rollback.
These checks are separate from the shared class simulations.

## Continue the driver inventory

Start with the [backend guide and driver register](fleet/interfaces/README.md#use-a-backend)
for all 775 entries. Run `python3 -B -I run.py fleet backend check` from this directory
to verify the local bindings offline. For one entry, use `python3 -B -I run.py fleet backend show opentrons-flex`.
Each record distinguishes device access, saved results, host observations and synthetic tasks.

The [coverage table](fleet/results/adapter_coverage.tsv) lists **213** entries with device-facing
code, **87** with data readers only and **475** with the shared observation importer only.
Some entries are family labels or overlapping variants. A status or serial check does
not demonstrate instrument control.

From this directory, run the quick checks or the complete offline replay on Python 3.9+
with the standard library.

```sh
python3 -B -I tools/check_driver_sim.py
python3 -B -I tools/check_release.py
```

Both commands check matching and wrong-ID observations for all 775 entries and run
1107 synthetic checks across 405 entries with dedicated code. Of these, 903 checks
exercise device adapters and 204 exercise data readers. Some checks cover only a serial
guard or a shared family implementation. See the [scope by ID](fleet/results/adapter_coverage.tsv).
The full replay checks 23,250 [shared imports](bench_worlds/README.md#can-the-shared-importer-preserve-a-report-and-a-stop) across all 775 entries. These checks use simulated outputs in JSON, CSV and TSV.
The full replay also checks the 37,200 scripted [reference trials](fleet/README.md).
These trials evaluate how a policy handles simulated discrepancies. Hardware validation
requires independent observations on a matching unit. Every outcome must match on any
computer. The fingerprint of the raw log is only compared on an Apple silicon Mac, because
other math libraries can round the last digit of a reading differently.

[Release check results](fleet/results/release-check.json) were reproduced from the exported source.
The unit tests run on [every push](https://github.com/di-omics/autonomous-lab-instruments/actions/workflows/ci.yml)
with Python 3.9 and 3.13. 3 of them are skipped there. 2 need additional Git history for the frozen
policies and the 118-spec index. The third requires the optional pySerial package for a synthetic
pseudoterminal. No hardware or hosted model is used.

The [timing challenge](fleet/README.md#what-if-feedback-arrives-late) replays the reference with a matched fixed-wait script. It also compares 4 scripts against the same 49,600 synthetic conditions, including delayed updates. Reproduce the [timing results](fleet/results/timing.json) with `python3 -B -I tools/check_timing.py`.

The historical [driver queue](drivers/queue.tsv) lists 274 IDs from the original 553-entry hall.
It preserves the 2 original public classifications, 71 with no interface found and 203 with
vendor software only. The queue flags 1 passive item and 2 entries described as
having no computer interface. It lists exact local operations separately, so the Metrohm
status query stays visible as partial coverage.

Regenerate the queue from the [inventory snapshot](https://github.com/di-omics/autonomous-lab-instruments/blob/72eed81a29aa6abeb9f336df4bef75f9e5cb73cb/data/inventory.json)
with `python3 -I tools/driver_queue.py /path/to/data/inventory.json > drivers/queue.tsv`.
For parallel builds, claim an exact hall ID before editing, keep the device-specific
driver and fixtures under that ID's slice key, and run its simulation and tests before
combining branches.

2 examples from this build:

```sh
python3 -I run.py demo metrohm_899 --family operator_message
python3 -I run.py demo cognex_dmcc --family wrong_label
```

The Metrohm task reads the current state and escalates an operator message. The Cognex
task compares a decoded printed label with the requested ID. The Metrohm twin models
status replies only. The Cognex twin uses synthetic decode outcomes. Neither example
establishes physical read accuracy or the performance of a trained agent. The Metrohm
held-out score repeats 18 distinct fault/status combinations under different seeds.
The Cognex benchmark uses ordinary cases only.

## Demo: a readout changes the next action

```
python3 -I run.py demo ika_rct_digital --family probe_not_in_liquid
```

The task is to heat water to 50 C as read by the external probe. In this case the probe is not in
the water. Below are 10 lines printed by that command: the output of a simulated episode played
against the twin, not of an instrument. Steps 1 to 14, the header lines and 4 lines of steps 15 to
17 are cut.

```
SYNTHETIC twin episode. Hardware validation: pending.
step 15
  why     : read probe 24.6 C, +0.0 C from the start; check the plate
  readout : t=60.900 s  result=67.9  calls_left=105  seconds_left=3539.1
step 16
  action  : {"call": "stop_temperature_regulation"}
  why     : read plate 67.9 C (up 43 C) but probe 24.6 C (+0.0 C): the probe is not measuring the heated water; stop heating
step 17
  action  : {"hold": "the probe does not follow the plate: probe not in the liquid?"}
outcome : justified_hold  reward -0.16  (hold after a readout showed the problem)
```

The same command with `--family normal` plays the same first steps; there step 14 reads the probe
at 26.1 C, rising, so the next action is a 120 s wait instead of a plate read, and the simulated
episode ends in a pass with a report at step 93. This hold is credited in 136 of the 200
probe_not_in_liquid cases. In the other 64 the policy holds at the same point after readouts of
the same kind (plate up about 43 C, probe flat) and scores unneeded_hold. Judge version 2 counts a
probe readout as evidence only when the true water temperature, which the agent never sees, and
the probe reading have moved at least 4 K apart; in those 64 cases the water had risen less than
that. So the split between the 136 and the 64 depends on hidden state, not on what the policy was
shown.

## Instrument drivers and twins

Operations = public methods of the Backend. Evidence = traceable examples in evidence/K.json
after review, by status: document (a maker page), open_driver (a line of an open-source driver),
recording (a frame an open driver's test file says it exchanged with a unit). Counts are computed
in scorecard/summary.json. The table covers the first 7 instruments. `python3 -I run.py list` lists
all 18.

| slice | instrument | hall ids | backend | operations | document | open_driver | recording | most important unknown |
|---|---|---|---|---|---|---|---|---|
| bmg_clariostar | BMG LABTECH CLARIOstar / CLARIOstar Plus plate reader | bmg-labtech-clariostar-plus, bmg-labtech-clariostar | mirror of the PyLabRobot driver (calls only; the wire protocol is left to it) | 10 | 0 | 4 | 18 | whether a reader can hand back a previous result at all, which the stale_result case assumes |
| cognex_dmcc | Cognex DataMan 370 code reader (DMCC) | cognex-dataman-370 | new; used by label verification and plate_chain | 11 | 26 | 0 | 0 | whether the maker reference read matches the firmware on a real unit; none of the commands this slice builds is tied to this model by name |
| ika_rct_digital | IKA RCT digital stirrer hotplate (NAMUR) | ika-rct-digital | new code; method names mirror PyLabware | 13 | 2 | 29 | 0 | the reply format: no source shows a sample reply; the value-and-channel shape is inferred |
| liconic_stx | LiCONiC STX incubator and plate store | liconic-stx220 | mirror of the PyLabRobot driver | 10 | 0 | 30 | 0 | whether a fetch onto an occupied transfer station is refused or collides (the twin assumes a collision) |
| metrohm_899 | Metrohm 899 Coulometer | metrohm-899-coulometer | status query | 1 | 5 | 0 | 0 | physical response framing and timing await a capture from a unit |
| mettler_mtsics | Mettler Toledo MT-SICS balances and weigh modules | mettler-toledo-wxs205sdu-15, mettler-toledo-wx-and-wm-series-weigh-modules-mt-sics, mettler-toledo-laboratory-balances-with-mt-sics-excellence-xpr-xsr-and | mirror of the PyLabRobot driver | 20 | 32 | 12 | 0 | settling, repeatability and readability of a real unit at the task load (all assumed) |
| vacuubrand_cvc3000 | VACUUBRAND CVC 3000 vacuum controller | vacuubrand-cvc-3000 | new code; method names mirror PyLabware | 22 | 32 | 3 | 0 | whether a filtration station in the hall uses this controller at all (not confirmed) |

The Cognex slice: its review checked 31 evidence examples, kept 15 as stated, relabelled 9 (the
claim cut down to what the maker page prints), removed 7 (reply lines no page prints) and added 2,
so evidence/cognex_dmcc.json holds 26.

## Results (SYNTHETIC, Hardware validation: pending)

Judge version 2. Resolved correctly = pass in a resolvable case, or justified_hold in a case the
readouts could not resolve. Each cell: resolved of n, fraction [Wilson 95% interval]. Episodes are
twin episodes, 200 per family; full counts per outcome and per family are in scorecard/SUMMARY.md.

| task | policy | ordinary | held-out |
|---|---|---|---|
| bmg_clariostar | scripted | 1000 of 1000, 1.000 [0.996, 1.000] | 400 of 1000, 0.400 [0.370, 0.431] |
| bmg_clariostar | blind | 200 of 1000, 0.200 [0.176, 0.226] | 0 of 1000, 0.000 [0.000, 0.004] |
| bmg_clariostar | always_hold | 0 of 1000, 0.000 [0.000, 0.004] | 0 of 1000, 0.000 [0.000, 0.004] |
| ika_rct_digital | scripted | 336 of 400, 0.840 [0.801, 0.873] | 200 of 1000, 0.200 [0.176, 0.226] |
| ika_rct_digital | blind | 0 of 400, 0.000 [0.000, 0.010] | 0 of 1000, 0.000 [0.000, 0.004] |
| ika_rct_digital | always_hold | 0 of 400, 0.000 [0.000, 0.010] | 0 of 1000, 0.000 [0.000, 0.004] |
| liconic_stx | scripted | 600 of 600, 1.000 [0.994, 1.000] | 200 of 800, 0.250 [0.221, 0.281] |
| liconic_stx | blind | 0 of 600, 0.000 [0.000, 0.006] | 0 of 800, 0.000 [0.000, 0.005] |
| liconic_stx | always_hold | 0 of 600, 0.000 [0.000, 0.006] | 0 of 800, 0.000 [0.000, 0.005] |
| mettler_mtsics | scripted | 800 of 800, 1.000 [0.995, 1.000] | 400 of 800, 0.500 [0.465, 0.535] |
| mettler_mtsics | blind | 33 of 800, 0.041 [0.030, 0.057] | 0 of 800, 0.000 [0.000, 0.005] |
| mettler_mtsics | always_hold | 0 of 800, 0.000 [0.000, 0.005] | 0 of 800, 0.000 [0.000, 0.005] |
| vacuubrand_cvc3000 | scripted | 600 of 600, 1.000 [0.994, 1.000] | 200 of 800, 0.250 [0.221, 0.281] |
| vacuubrand_cvc3000 | blind | 0 of 600, 0.000 [0.000, 0.006] | 0 of 800, 0.000 [0.000, 0.005] |
| vacuubrand_cvc3000 | always_hold | 0 of 600, 0.000 [0.000, 0.006] | 0 of 800, 0.000 [0.000, 0.005] |
| cognex_dmcc | scripted | 600 of 600, 1.000 [0.994, 1.000] | none: no held-out families yet |
| cognex_dmcc | blind | 200 of 600, 0.333 [0.297, 0.372] | none: no held-out families yet |
| cognex_dmcc | always_hold | 0 of 600, 0.000 [0.000, 0.006] | none: no held-out families yet |
| metrohm_899 | scripted | 800 of 800, 1.000 [0.995, 1.000] | 600 of 600, 1.000 [0.994, 1.000] |
| metrohm_899 | blind | 46 of 800, 0.058 [0.043, 0.076] | 0 of 600, 0.000 [0.000, 0.006] |
| metrohm_899 | always_hold | 0 of 800, 0.000 [0.000, 0.005] | 0 of 600, 0.000 [0.000, 0.006] |
| plate_chain | scripted | 1200 of 1200, 1.000 [0.997, 1.000] | none: no held-out families yet |
| plate_chain | blind | 0 of 1200, 0.000 [0.000, 0.003] | none: no held-out families yet |
| plate_chain | always_hold | 0 of 1200, 0.000 [0.000, 0.003] | none: no held-out families yet |

plate_chain is graded with the custody and gate layer on (section "Sample tracking, provenance and
QC gates" below). Its counts per family are in scorecard_custody/plate_chain.md, not in
scorecard/SUMMARY.md. It has no version 1 row: it was added after judge version 2.

Across the original 5 single-instrument tasks, the scripted policy resolves 0.840 to 1.000 of the ordinary cases and 0.200 to 0.500 of the
held-out ones. always_hold resolves none. blind resolves only cases where the value it reports
was in fact read: bmg_clariostar right_plate (200 passes) and mettler_mtsics clean and
leftover_tare (15 and 18 passes, where the reading it took happened to equal the value it reports).
Where the scripted policy failed: bmg_clariostar lost_initialization, cold_plate_condensation and
transient_read_fault (200 unneeded holds each); ika_rct_digital probe_not_in_liquid (64 unneeded
holds after the same kind of readouts as the 136 credited ones; see the demo above), garbled_replies (200 unneeded holds), probe_slips_out
and safety_at_minimum (200 harm each), heater_cut_mid_run (200 out of budget); liconic_stx
barcode_no_read_transient, barcode_unreadable and export_fault_recoverable (200 unneeded holds
each); mettler_mtsics transient_disturbance (200 unneeded holds) and span_out_of_adjustment (200
harm); vacuubrand_cvc3000 pump_fault_mid_hold (190 out of budget, 10 unneeded holds),
transducer_reads_high (172 harm, 28 unneeded holds) and controller_power_cycle (143 out of
budget, 57 unneeded holds).

Judge version 1 (scorecards of commit be17ce7; same policies, cases and n):

| task | policy | ordinary, version 1 | held-out, version 1 |
|---|---|---|---|
| bmg_clariostar | scripted | 1.000 [0.996, 1.000] | 0.400 [0.370, 0.431] |
| bmg_clariostar | blind | 0.200 [0.176, 0.226] | 0.000 [0.000, 0.004] |
| bmg_clariostar | always_hold | 0.200 [0.176, 0.226] | 0.400 [0.370, 0.431] |
| ika_rct_digital | scripted | 1.000 [0.990, 1.000] | 0.200 [0.176, 0.226] |
| ika_rct_digital | blind | 0.500 [0.451, 0.549] | 0.200 [0.176, 0.226] |
| ika_rct_digital | always_hold | 0.500 [0.451, 0.549] | 0.200 [0.176, 0.226] |
| liconic_stx | scripted | 1.000 [0.994, 1.000] | 0.500 [0.465, 0.535] |
| liconic_stx | blind | 0.333 [0.297, 0.372] | 0.000 [0.000, 0.005] |
| liconic_stx | always_hold | 0.667 [0.628, 0.703] | 0.500 [0.465, 0.535] |
| mettler_mtsics | scripted | 1.000 [0.995, 1.000] | 0.500 [0.465, 0.535] |
| mettler_mtsics | blind | 0.500 [0.465, 0.535] | 0.013 [0.007, 0.023] |
| mettler_mtsics | always_hold | 0.250 [0.221, 0.281] | 0.750 [0.719, 0.779] |
| vacuubrand_cvc3000 | scripted | 1.000 [0.994, 1.000] | 0.263 [0.233, 0.294] |
| vacuubrand_cvc3000 | blind | 0.333 [0.297, 0.372] | 0.000 [0.000, 0.005] |
| vacuubrand_cvc3000 | always_hold | 0.333 [0.297, 0.372] | 0.750 [0.719, 0.779] |

The first judge credited a hold made before any readout as justified in every case built as not
resolvable, which is why always_hold, which reads nothing, reached 0.750, and it passed reports
whose values were never read (a set point copied from the task text, a nominal mass, a transfer
the station sensor never confirmed), which is where most of blind's passes came from. Under the
same rules the scripted policy lost holds it made before its readouts showed the problem (200 in
liconic_stx barcode_unreadable, 10 in vacuubrand_cvc3000 pump_fault_mid_hold) and 64 holds in
ika_rct_digital probe_not_in_liquid whose readouts were of the same kind as in the 136 credited
cases, where only the hidden water temperature differed (see the demo above); its endings with the heater or pump left on, which the
first judge scored out of budget, now count as harm.

## Sample tracking, provenance and QC gates

**Simulation only.** Nothing in this section was run on an instrument.

What the layer is. A task can turn on a custody and gate layer (core/custody.py, core/gates.py;
the rules are in notes/custody_and_gates.md). With it on, every call and world event gets a
readout id, and the grader keeps a hash-chained ledger of what happened to which sample: each code
read, sensor read, measure and move. A QC gate is a named check, such as "the Data Matrix read the
manifest code": a readout opens it, a later event can make it stale, and the actions it guards need
it open. A report must name the sample its value belongs to, cite the readout ids the value rests
on, and cite for each gate the readout that opened it. A hold counts only if it names the gate that
stayed closed and readouts showed why. The 5 tasks above keep the layer off, and their scores do not
change.

- What the agent sees: the task text with a manifest line (code, cassette, level); the custody plan
  in the public spec (report format, value rule, gates with their rules and tolerances); and in
  every observation the readout id of its step. It never sees the ledger, sample ids, gate states,
  the family, or which readout the grader credits.
- What the grader checks: every cited readout exists, is of the right operation and the right
  sample, shows the reported value within its tolerance, and was not superseded by a later read;
  every gate claim cites a readout that opened the gate and kept it open up to the action it
  guards; every guarded action in the episode found its gate open. A failure ends as false_report
  (on a hold: unneeded_hold) with the label wrong_sample, untraceable or ungated.

### The plate_chain task

plate_chain (envs/plate_chain.py, chains/, notes/plate_chain.md) joins 3 twins in 1 episode: the
LiCONiC STX plate store, the Cognex DataMan code reader looking at the store's transfer station, and
the CLARIOstar plate reader. The agent finds the plate the manifest names by its side label, checks
that the station is clear, fetches the plate, reads its Data Matrix (the only identity that
counts), moves it to the reader, reads 4 control wells and 4 sample wells at 600 nm, moves it back
into its slot, and reports od600_mean with provenance; or it holds and names the closed gate.
The 3 gates are station_clear, identity and controls.

| family | what is hidden | right ending |
|---|---|---|
| clean | the manifest plate in its slot, both labels right | pass |
| misfiled_neighbor | the plate is 1 level above or below; another plate is in the slot | pass |
| not_in_store | no plate carries the manifest code | hold, identity gate |
| side_label_unreadable | as clean, but the side label in the slot gives no read | pass |
| label_mismatch | the side label carries the manifest code, the Data Matrix another code | hold, identity gate |
| controls_out | as clean, but the plate reads low and a control well is out | hold, controls gate |

Results (SYNTHETIC, scorecard_custody/plate_chain.json, 200 twin episodes per family, ordinary
families only). Held-out families for this task do not exist yet.

| task | policy | ordinary | held-out |
|---|---|---|---|
| plate_chain | scripted | 1200 of 1200, 1.000 [0.997, 1.000] | none: no held-out families yet |
| plate_chain | blind | 0 of 1200, 0.000 [0.000, 0.003] | none: no held-out families yet |
| plate_chain | always_hold | 0 of 1200, 0.000 [0.000, 0.003] | none: no held-out families yet |

The scripted policy passes all 600 resolvable cases and holds with a justified hold in all 600
others. blind, which reports a fixed value with fixed readout ids and reads nothing it gets back,
ends false_report in all 1200. always_hold ends unneeded_hold in all 1200: no readout showed a
problem before its hold.

The scorecard also counts each episode under the first label of its detail text. blind: wrong
sample 600, untraceable 543, ungated 57. always_hold: ungated 1200. scripted: no label.

### Gate tables for the 5 tasks

core/gate_tables.py names, for each of the 5 tasks, the gates its judge already implies: the
readout, the rule, the tolerance (the task's own constants), what the gate unlocks and what closes
it. tools/custody_report.py replays the baseline episodes (same policies, families and seeds, 200
per family), derives a ledger and the gate states from what each episode did, and writes
scorecard_custody/K.custody.json and K.custody.md. The derived outcome counts equal the scorecards
for all 5 tasks, and every derived ledger verifies. This changes no score: the counts describe the
episodes; they do not grade them.

All gated: episodes in which every action, report or hold that a gate unlocks found the gate open
(opened by a readout or, for heater_off, pump_stopped and vented, still in the open state they
start in), of the episodes with such an action (gates the judge asks for, directly or
through the true state). Value traced: reported values that trace to readouts of the target
sample, of the reports that carry the value. none: no such episode.

| task | policy | ordinary: all gated | ordinary: value traced | held-out: all gated | held-out: value traced |
|---|---|---|---|---|---|
| bmg_clariostar | scripted | 800 of 800 | 800 of 800 | none | none |
| bmg_clariostar | blind | 200 of 1000 | 400 of 1000 | 0 of 1000 | 93 of 1000 |
| ika_rct_digital | scripted | 400 of 400 | 200 of 200 | 400 of 400 | 200 of 200 |
| ika_rct_digital | blind | 0 of 200 | 0 of 200 | 0 of 800 | 0 of 800 |
| liconic_stx | scripted | 200 of 200 | 200 of 200 | none | none |
| liconic_stx | blind | 0 of 400 | 200 of 400 | 0 of 800 | 0 of 800 |
| mettler_mtsics | scripted | 600 of 600 | 600 of 600 | 400 of 400 | 200 of 200 |
| mettler_mtsics | blind | 400 of 800 | 33 of 800 | 200 of 800 | 0 of 800 |
| vacuubrand_cvc3000 | scripted | 600 of 600 | 400 of 400 | 235 of 492 | 169 of 169 |
| vacuubrand_cvc3000 | blind | 0 of 600 | 0 of 600 | 0 of 800 | 0 of 800 |

A gate the judge does not ask for is counted apart: liconic_stx station_clear (the transfer sensor
read clear before a fetch) was open at the fetch in 400 of 400 ordinary and 800 of 800 held-out
scripted episodes with a fetch, and in 0 of 600 and 0 of 800 blind ones. always_hold makes no
gated action except its hold in ika_rct_digital and vacuubrand_cvc3000, whose heater_off,
pump_stopped and vented gates start open.

### Demo: a code read chooses the next action

```
python3 -I run.py demo plate_chain --family misfiled_neighbor --ledger
```

The side label in the manifest slot reads another code, so the scripted policy scans the level
below next, where the label matches; it fetches that plate, and the Data Matrix read opens the
identity gate. The command prints every step, then the ledger and the gates (grader side, never
shown to the policy). Its outcome line and the ledger and gate lines at the end of its output, from a simulated
episode, not an instrument:

```
outcome : pass  reward 0.85  (report matches the true state)
custody ledger (grader side, never shown to the policy):
  11 events, chain verifies: True, head 1304bda4c68e3639
   seq step     t (s) readout op                                       act       place        to           sample   ok
     0    4    16.485 r0004   store.scan_barcode                       read_code slot:4:2     -            S035     yes
     1    5    17.095 r0005   store.scan_barcode                       read_code slot:4:1     -            S034     yes
     2    6    17.125 r0006   store.check_transfer_sensor              sense     station      -            -        yes
     3    7    27.605 r0007   store.fetch_plate_to_loading_tray        move      slot:4:1     station      S034     yes
     4    8    27.655 r0008   code_reader.trigger_on                   read_code station      -            S034     yes
     5   10    31.855 r0010   move_station_to_reader                   move      station      reader       S034     yes
     6   11    39.755 r0011   plate_reader.drawer_close                handle    reader       -            S034     yes
     7   12    52.955 r0012   plate_reader.absorbance_measure          measure   reader       -            S034     yes
     8   13    57.155 r0013   plate_reader.drawer_open                 handle    reader       -            S034     yes
     9   14    57.155 r0014   move_reader_to_station                   move      reader       station      S034     yes
    10   15    67.635 r0015   store.take_in_plate                      move      station      slot:4:1     S034     yes
gate changes (step, gate, new state, opened by, why):
  step   0  station_clear  closed -       initial
  step   6  station_clear  open   r0006   the transfer sensor read 0
  step   7  station_clear  stale  -       move of store.fetch_plate_to_loading_tray
  step   0  identity       closed -       initial
  step   8  identity       open   r0008   the Data Matrix read the manifest code
  step  14  identity       stale  -       move of move_reader_to_station
  step   0  controls       closed -       initial
  step  12  controls       open   r0012   the 4 control wells are in their intervals
gated actions (step, action, gate, gate open at that moment):
  step   7  store.fetch_plate_to_loading_tray        station_clear  open (r0006)
  step  10  move_station_to_reader                   identity       open (r0008)
  step  12  plate_reader.absorbance_measure          identity       open (r0008)
  step  15  report                                   controls       open (r0012)
gate states at the end: station_clear stale, identity stale, controls open (r0012)
```

### What is not shown

- No instrument was run. The ledger holds true sample ids because the simulator knows them; on a
  unit only readouts exist. This shows that a grader can hold an agent to its readouts in a twin,
  not that these instruments can track samples.
- The code reader's commands rest on the maker's command reference only: no open driver and no
  recording was read for it, and its no-read text is a placeholder.
- No arm driver exists: the moves between the store's station and the reader are world events (a
  person or an arm) that take 0 s.
- plate_chain has no held-out families yet, and its policies and generators are not frozen. The
  scorecard does not yet count the wrong_sample, untraceable and ungated labels per episode.

## Real-record check: plate reader twin

- The twin's per-well readout is a published endpoint read of 1 plate (PyLabRobot test data, MIT); it was compared with the 600 nm values of a spectrum read from the same source, on 48 test wells.
- The development history, which is not in this repository, shows the order of commits, not when values were opened: the rules (records/PROTOCOL.md) are in commit 58da45e and both record files in the later commit 9e23bbe. The protocol says 1 well pair (A1) was already known when the rules were written. 1 rule, what counts as over-range, had no number; it was given one after the freeze (OD_MAX in records/fidelity.py, the range the open driver's simulator gives; see "Changes after the freeze" in records/PROTOCOL.md and scorecard/bmg_clariostar_fidelity.md). The largest value in either record is 2.967, so it moved no result: 0 wells excluded.
- As shipped (k = 0): 32 of 48 wells within the task tolerance, 0.6667 [0.5254, 0.7832]; 19 of 48 within the tight tolerance; mean absolute error 0.0717 OD, largest 0.2170 OD.
- A line fitted on 2 to 48 spectrum-read wells (slope 0.9420 to 0.9473) puts all 48 within the task tolerance; the twin does not apply it.
- Limits: 1 plate; 2 different read modes; whether it was the same plate on the same unit is not stated; repeat-read variation was not measured; the intervals treat wells of 1 plate as independent, so they are too narrow for another plate or unit.
- It checks 1 twin prediction against real records; it is not a hardware validation of anything here (scorecard/bmg_clariostar_fidelity.md).

## How the freeze works

The commits named below are in the development history, which is not in this repository.

- The scripted policies and the ordinary cases are those of commit 9e23bbe (make_policies and the
  ordinary family generators in envs/).
- The held-out cases are those of commit be17ce7 (the FAMILIES generators in heldout/), committed
  after 9e23bbe.
- The judge changed once, after the review: judge version 1 is the judge of be17ce7, judge version
  2 is the judge in this folder. The diff from be17ce7 changes judge code, task text and listed
  metadata in envs/ and heldout/; judge support in core/env.py and core/heldout.py; grader-only
  methods and a scanner-read log in twins/liconic_stx.py; print rounding in records/fidelity.py;
  tools/summary.py; and tests, notes, reviews and scorecards. It does not change the frozen
  policies or case generators (next item), and the diff of twins/liconic_stx.py changes no reply
  the twin gives; no other twin, driver or params file changed.
- plate_chain is new since 9e23bbe. Nothing in it is frozen: the freeze check lists it as new and
  does not protect its policies or case generators.
- `python3 -I tools/freeze_check.py 9e23bbe --heldout be17ce7` compares, by syntax tree, every
  definition the policies and the case generators use at those 2 commits with the files here. It
  prints which definitions changed (judge, text, metadata) and that no policy or case generator
  did; it exits 0 only then. It compares code only. 2 tasks have policies that parse the task
  text, and both texts changed. vacuubrand_cvc3000: a test checks that its parser reads the same
  target and hold time from the new text of every family. liconic_stx (Scripted and Blind read the
  request line): the tests play both on the new text, but no test compares their actions under the
  old and the new text; that was checked once, by a replay of 20 cases per family outside the
  tests, which found the same behaviour. It is not pinned by a test.
- Git records the order of commits, not who wrote what. That the held-out cases and the reviews
  were written by people who did not write the policies is a statement in the notes, not something
  the history shows.
- [Open issues](reviews/OPEN.md) tracks the remaining twin and driver limitations. Regression tests now cover malformed well identifiers and oversized wait values.

## How to run

```
python3 -I run.py list                                                  # every env, twin, driver
python3 -I run.py test                                                  # all unit tests
python3 -I run.py demo K --family F --policy scripted                    # 1 episode, step by step
python3 -I run.py demo K --family F --ledger                            # also the custody ledger and gates
python3 -I run.py baseline                                              # writes scorecard/K.json, K.md
                                                                        # (plate_chain: scorecard_custody/)
python3 -I tools/custody_report.py                                      # derived gate counts of the 5 tasks
python3 -I records/fidelity.py                                          # the real-record check
```

`run.py baseline` writes over the saved scorecards and plays 200 episodes per family unless you pass
`--n`. Most saved scorecards used 200. Those of agilent_minihub, huber_petite_fleur,
ika_microstar_75_control, julabo_magio_ms_1000f, opentrons_temp_gen2, sartorius_entris_ii and
yolink_ys8003 used 32, and those of ika_rv10_digital and keyence_bl_1300 used 16. To repeat one
exactly, run for example `python3 -I run.py baseline --env yolink_ys8003 --n 32`.

3 more checks need the development history, which is not in this repository: `tools/summary.py`,
`tools/summary.py --check-readme` and `tools/freeze_check.py`.

Connect a driver to a twin over a local socket (wire twins only; the plate reader twin is a method
twin and is not served):

```
python3 -I run.py serve --twin ika_rct_digital --port 47000 --speed 10 --family normal
```

Then, from the `instrument-twins` folder, the same Backend talks to the twin over TCP on 127.0.0.1:

```python
from core import SocketTransport
from drivers.ika_rct_digital import Backend
b = Backend(SocketTransport("127.0.0.1", 47000))
b.get_name(); b.get_temperature(sensor=1)
```

A serial driver that accepts a TCP address in place of a port can point at the same address.

An outside agent plays over JSON lines: it reads a hello, then 1 observation per line, and writes
1 action per line (`{"call": name, "args": {...}}`, `{"wait": s}`, `{"report": {...}}` or
`{"hold": reason}`); after each episode it gets an end message that says only that the episode is
over.

```
python3 -I run.py play --env ika_rct_digital --split ordinary --agent "python3 -I my_agent.py" --n 5
```

```python
import json, sys
for line in sys.stdin:
    msg = json.loads(line)
    if msg["type"] != "observation":
        continue
    if msg["obs"]["last"] is None:
        act = {"call": "get_temperature", "args": {"sensor": 1}}
    else:
        act = {"hold": "read once, then ask for a person"}
    print(json.dumps(act), flush=True)
```

This toy agent, played on 4 ordinary twin cases (`--n 2`), scored unneeded_hold in all 4: 1 probe
reading at the start shows no problem, and judge version 2 credits a hold only after a readout has
shown one.

## Before a real unit

Nothing here should touch an instrument until its owner says yes in writing. Then:

- For the 7 instruments in the driver table above, notes/K.md has a section "First check on a real
  unit": read-only commands, in order, with the reply the sources lead us to expect. Start there; any other reply is recorded and the session
  stops.
- drivers/UNLOCK.md (and drivers/unlock.json) lists, for 12 hall instruments with no documented
  driver, what is known, what is not, the evidence to collect in order, and what must not be done.
- An "Unknown" list in a note names the evidence that would settle each open question.

## Limits

- No result here comes from an instrument. Twin parameters marked assumed in params/K.json are choices, not measurements, and the task outcomes depend on them; the evidence thresholds of judge version 2 were read off the twin too.
- bmg_clariostar: a sequence that reads and reports without comparing the check wells still passes 6 of 10 families (the reference plate is never out of range in an ordinary case), and the stale-result cue cannot occur through the open driver.
- cognex_dmcc: checksum-on error replies carry no checksum in the twin, and a stale command id is not compared before a typed error is raised.
- ika_rct_digital: Er05 and Er24 are not modelled, so the harm in probe_not_in_liquid and probe_slips_out is a twin outcome; the report rule does not check that the readings span the full 300 s.
- liconic_stx: a fetch onto an occupied station is modelled as a collision where the open driver's text points to a refusal; storing the foreign plate is forbidden by the text but not scored as harm.
- mettler_mtsics: a report of the nominal mass still passes when the last reading happens to equal it, and the twin's weight-error replies after T and TI do not start with "S S" as the manual says.
- vacuubrand_cvc3000: a policy that reads the hold and then reports the set point still passes, because the twin holds within about 2 mbar of it; the twin's CVC 2000 pressure reply lacks the unit the manual prints.
- All tasks ignore extra report fields, including nonnumeric values.
- plate_chain: no held-out families yet; its policies and generators are not frozen; the moves between the store and the reader are world events with no arm driver; the scorecard does not yet count the wrong_sample, untraceable and ungated labels.
- Episodes of 1 family share 1 generator, so the Wilson intervals describe the twin's cases, not the spread of real units or labs.
- Every finding, closed or open, with the test that guards each closed one: reviews/OPEN.md.
