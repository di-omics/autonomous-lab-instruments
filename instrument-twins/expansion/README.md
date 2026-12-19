# OpenRSI drug discovery instrument simulations

The December 11 run exercised 171 instrument profiles across 21 simulation families. It adds 116 individually indexed models or marketed configurations to the public hall's 553 entries and brings a reference task to 55 existing entries. The combined inventory had 669 entries that day and has 775 now. A model may share its controller, sensor physics and test with several other profiles. Some newly indexed models previously appeared by name in a related hall entry's family notes.

**December 12 update.** [Shared core-lab instruments](core_lab/README.md) add 106 entries and 19 fixture families. The scorecard now covers 277 profiles, 2,010 model and scenario combinations and 64,320 episodes, all matching the expected decision. The figures below describe the December 11 run.

[Combined inventory and driver evidence](results/coverage.tsv) | [Per-model scorecard](results/scorecard.json) | [Pinned public hall](https://github.com/di-omics/autonomous-lab-instruments/blob/72eed81a29aa6abeb9f336df4bef75f9e5cb73cb/data/inventory.json)

## What ran

| Work area | Profiles | New entries | Reference operation |
| --- | ---: | ---: | --- |
| [Chemistry and medicinal chemistry](chemistry/README.md) | 42 | 38 | Read a chromatogram, optical spectrum, calorimetry trace, mass change, rheology trace or dummy-load current. |
| [Biophysics](biophysics/README.md) | 42 | 35 | Check binding sensorgrams, calorimetry or intrinsic fluorescence references. |
| [Absorbance plate readers](plate_readers/README.md) | 37 | 0 | Match the request to a fresh 96-well export and detect rotation, swapped wells and optical bias. |
| [Imaging, including organoid and preclinical platforms](imaging/README.md) | 28 | 25 | Score images of synthetic targets from light-sheet, longitudinal brightfield, planar optical or ultrasound acquisitions. |
| JULABO circulators | 10 | 10 | Exercise one shared CORIO CD controller protocol and compare its readback to a virtual reference probe during settling, bias and transport faults. |
| Organ-chip and in vivo monitoring | 7 | 7 | Check resistance against virtual electrical standards or compare beam tracking with a moving target's encoder. |
| Flow cytometry | 4 | 1 | Read a NovoExpress-style event CSV and check 2 synthetic bead peaks for shift, collapse, broadening or incomplete acquisition. |
| [Heracell incubator](gap_readback/README.md) | 1 | 0 | Read setpoint, actual and device-reference temperature on the documented inverted-XOR protocol. The hall groups the 160i and 250i together. |

The 1,268 model/scenario combinations were each run with 32 seeded variations. Every model saw both acceptable and fault conditions. The family rules received the instrument profile and observations. The grader kept the injected scenario and expected decision separately.

| Scoring result | Count |
| --- | ---: |
| Correct accept | 12,128 |
| Correct hold | 28,448 |
| False accept | 0 |
| False hold | 0 |
| Total episodes | 40,576 |

A rule that held every result would match 28,448 cases (70.1%). These scores measure agreement with constructed fixtures and their specified faults. The full run took 12.07 seconds elapsed, including trace compression, on the local CPU with Python 3.9.6. GPU training and physical measurements are separate stages. The 10 profiles on the CORIO CD protocol share a thermal response model. The position and resistance fixtures model sensors observing inert targets. The CellXpress.ai profile exercises transmitted-light image QC. Biological response, automation of culture operations and unit-specific noise remain unmeasured.

## Driver and API coverage

The pinned hall classifies 192 entries as open driver, 51 as vendor remote API and 36 as vendor SDK. It classifies 203 as vendor software only and 71 as no interface found. The TSV keeps those classifications alongside the evidence from this build.

| Best evidenced external route in the combined inventory | Distinct entries |
| --- | ---: |
| Instrument command, SDK, driver or readback | 315 |
| Stored-result export API only | 6 |
| External callable route still unverified | 348 |
| Total | 669 |

The first count is the union of the hall's 279 callable entries, 32 additions with an instrument interface, 3 previously listed entries with newly sourced command or readback evidence, and the earlier Metrohm 899 status driver. The 3 newly sourced entries are the BioTek Cytation 7 and Synergy Neo2 with Agilent's VWorks Gen5 device driver, and the Heracell VIOS 160i / 250i. API availability can depend on software, licensing, firmware or installed modules. 8 Waters additions have documented vendor acquisition drivers inside compatible chromatography software. Their external APIs still need confirmation. [Agilent Gen5 compatibility](https://automation.help.agilent.com/AutomationSolutionsKB14/BioTek%20devices/DDList_vw14.1.html) | [Metrohm 899 status driver](../notes/metrohm_899.md)

The new code includes 2 temperature-query drivers, a serial-checked OceanDirect spectrum read, a licensed Biacore stored-run adapter, a NovoExpress-style event CSV reader and a Luxendo captured-message decoder. The last 2 work on exported or recorded data. The Heracell driver was exercised over a real OS pseudoterminal. Hardware validation is pending for every new adapter.

To assign remaining work, filter the TSV by stable instrument ID. A blank `batch_profile` means this run has no episode for the entry. The earlier multi-step environments cover 10 hall IDs, including 2 also in this batch. That gave 179 distinct entries with an executable task on December 11. All 775 entries now have a reference task in the [fleet](../fleet/README.md). The hall's own twin and hardware classifications are preserved for finding other evidence.

## Reproduce the run

From the `instrument-twins` folder, use Python 3.9 or newer. The benchmark runs offline and uses the standard library.

```sh
python3 -I run.py profiles list
python3 -I run.py profiles demo mimetas-organoteer --scenario channel_swap
python3 -I run.py profiles demo julabo-corio-cd-200f --scenario probe_bias --index 3
python3 -I run.py profiles bench --n 32 --salt openrsi-round1-dec11 --scorecard scorecard-local.json --traces episodes-local.jsonl.gz
python3 -I run.py profiles coverage /tmp/openrsi-hall-72eed81.json > coverage-local.tsv
python3 -I run.py test
```

The coverage command needs the pinned 553-entry inventory. [Download it first](../fleet/interfaces/README.md#reproduce-and-verify).

The bench command writes the complete compressed JSON Lines observations and a scorecard. The published [scorecard](results/scorecard.json) and [inventory TSV](results/coverage.tsv) are in this repository. The scorecard records a SHA-256 digest of the **uncompressed** JSON Lines and a separate digest of the expansion Python files. Each line contains the model, scenario, index, seed, observation, reference decision and scripted decision. A policy should receive only the model profile and observation. The scenario, seed, index and expected decision are grader data. A different salt produces a fresh draw within these same fault families. Held-out hardware or unseen fault families require separate evaluation.

For the JULABO adapter, supply a dedicated transport implementing the repository's byte interface. The included `VirtualComTransport` accepts a caller-opened virtual COM port with a finite write timeout. A failed transaction ends that connection's use because a late numeric reply has no request identifier. The manufacturer's CD controller manual documents the byte framing and query. [JULABO protocol, pp. 83-85](https://julabo.us/wp-content/uploads/2026/08/30001664_f-us-corio-cd_071626.pdf#page=83)

## Community hardware pilot

> Have access to a drug discovery instrument? We are looking for labs to test one operation on one identified model. A plate reader and a reference plate, a bath and a calibrated temperature probe, or an imager and a reference target are good first matches. Please send the manufacturer, exact model, installed module and software version, the interface your lab uses, and the independent measurement you can share. Your operator can run the check locally. We will return the matched simulation, measured result and discrepancy for your lab to review.

Before a run, freeze the operation, reference, units, tolerance and software version. Pair the simulation and bench export by a common run ID. Keep the driver log, native observations, independent reference and operator decision, including any failed or inconclusive attempt. At the next policy update, use calibration runs to fit discrepancies in the simulator, then train on that revision. Reserve separate instruments or laboratories for evaluating the frozen policy against the scripted baseline. Report false accepts, unnecessary holds and the physical measurement error for the named operation. A second site provides the first test of transfer across units.
