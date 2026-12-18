# OpenRSI Instrument Hall

[![ci](https://github.com/di-omics/autonomous-lab-instruments/actions/workflows/ci.yml/badge.svg)](https://github.com/di-omics/autonomous-lab-instruments/actions/workflows/ci.yml)

**775 catalog entries in a searchable 3D hall of lab instruments, a simulated twin for every entry, and 5 simulated workcells that use 13 of them.** Pick an instrument to see which software interfaces are documented for it, which operations they cover, and where the evidence ends.

<table>
<tr>
<td width="50%" valign="top">
<a href="https://di-omics.github.io/autonomous-lab-instruments/#hall"><img src="hall.png" alt="The instrument hall: 775 catalog entries drawn in 3D across 17 aisles"></a>
<p><b><a href="https://di-omics.github.io/autonomous-lab-instruments/#hall">Instrument hall</a></b><br>775 entries across 17 aisles, with the public evidence behind each one.</p>
</td>
<td width="50%" valign="top">
<a href="https://di-omics.github.io/autonomous-lab-instruments/functional-units/"><img src="functional-units/preview.jpg" alt="1 simulated lab with a shared central workbench and 2 side benches"></a>
<p><b><a href="https://di-omics.github.io/autonomous-lab-instruments/functional-units/">5 simulated workcells</a></b><br>1 lab, 5 studies in live 3D. A scripted agent hands each plate from instrument to instrument.</p>
</td>
</tr>
<tr>
<td width="50%" valign="top">
<a href="https://di-omics.github.io/autonomous-lab-instruments/twins/"><img src="twins/card.png" alt="Digital twins: 775 catalog entries across 52 simulation classes, with 7 instruments in an interactive 3D tour"></a>
<p><b><a href="https://di-omics.github.io/autonomous-lab-instruments/twins/">Digital twins</a></b><br>Run a simulation for any entry in the browser.</p>
</td>
<td width="50%" valign="top">
<a href="https://di-omics.github.io/autonomous-lab-instruments/drivers/"><img src="drivers/coverage.png" alt="775 catalog entries grouped by aisle: 205 have device-facing code, 87 have a data reader only and 483 await dedicated adapters"></a>
<p><b><a href="https://di-omics.github.io/autonomous-lab-instruments/drivers/">Drivers</a></b><br>292 entries have dedicated code, checked offline.</p>
</td>
</tr>
</table>

**Simulation only.** Hardware validation is pending, and every result below says what it does not show. The same pages are also on [Hugging Face](https://huggingface.co/spaces/di-omics/autonomous-lab-instruments).

## OpenRSI Autolab

[Open Autolab](https://di-omics.github.io/autonomous-lab-instruments/autolab/) · [Run the arm lab](https://di-omics.github.io/autonomous-lab-instruments/autolab/arm-lab.html) · [Review 324 reader handoffs](https://di-omics.github.io/autonomous-lab-instruments/autolab/arm-lab.html#benchmark) · [Hugging Face mirror](https://di-omics-autonomous-lab-instruments.static.hf.space/autolab/index.html)

Compare 11 arm configurations, play seven timed moves or drive a virtual arm by hand. The tour covers six distinct transfers and repeats one. The 324 reader replays cover 18 recorded layouts and 18 conditions. Mixed playback adds no new trials.

Select **End** to compare the final plate position with the controller’s decision. In 90 of the 216 holds, the simulated plate was seated. The controller can still lack enough evidence to release it. Mecka’s physical WetLabs results appear separately as a reference.

The [standalone viewer](autolab/arm-lab.html) includes the recordings, model notices and a JSON download of the controller checks. Save the HTML and open it in a WebGL browser to run it offline.

## Four assay simulations

[**IP-One**](https://di-omics.github.io/autonomous-lab-instruments/functional-units/workflow/?workflow=ipone) · [**β-arrestin**](https://di-omics.github.io/autonomous-lab-instruments/functional-units/workflow/?workflow=arrestin) · [**cAMP**](https://di-omics.github.io/autonomous-lab-instruments/functional-units/workflow/?workflow=camp) · [**Plasma stability**](https://di-omics.github.io/autonomous-lab-instruments/functional-units/workflow/?workflow=plasma)

Schedule up to four primary plates. Follow a 96- or 384-well plate in 3D and watch what happens when a reader is busy. The first three simulations share five instruments. Plasma stability uses only a Hamilton STAR and an LC-MS station. A virtual PF400 handles transfers in both layouts.

Open [**Code**](https://di-omics.github.io/autonomous-lab-instruments/functional-units/workflow/?workflow=ipone&view=code) to follow a scheduled step from the queue through the Python dispatcher to its instrument handler. PyLabRobot tracks virtual plate ownership. Choose **Inspect at QC** to see which synthetic traces a local rule flags for replay. You decide whether to add a follow-up plate. No physical equipment runs.

[Watch the four assays](https://di-omics.github.io/autonomous-lab-instruments/functional-units/assay-tour.mp4) · [Walkthrough, downloads and tests](functional-units/README.md) · [Simulation source](functional-units/workflow/)

## 5 simulated workcells

The original hall tour shows five studies sharing one lab. A scripted agent asks each simulated instrument for a reply before moving the plate. [Open the live 3D lab](https://di-omics.github.io/autonomous-lab-instruments/functional-units/) / [Watch the hall tour](https://di-omics.github.io/autonomous-lab-instruments/functional-units/workcells.mp4) / [Source files](functional-units/)

| Study | Research focus | Instruments in the layout |
| --- | --- | --- |
| [Cell assays](https://di-omics.github.io/autonomous-lab-instruments/functional-units/#cell) | Peptide therapeutics | EL406, LiCONiC STX220, Hamilton STAR, dark hotel, PHERAstar FSX, LC-MS |
| [Small molecules](https://di-omics.github.io/autonomous-lab-instruments/functional-units/#small) | Hallmarks of aging | EL406, LiCONiC STX220, Hamilton STAR, Cytation C10, ImageXpress Confocal |
| [Cell Painting](https://di-omics.github.io/autonomous-lab-instruments/functional-units/#paint) | Perturbations in cancer | LiCONiC STX220, Hamilton STAR, ImageXpress Confocal |
| [Sequencing](https://di-omics.github.io/autonomous-lab-instruments/functional-units/#seq) | Perturbation genomics | Hamilton STAR, PHERAstar FSX, AVITI, NextSeq 2000 |
| [Flow cytometry](https://di-omics.github.io/autonomous-lab-instruments/functional-units/#flow) | Directed differentiation | Hamilton STAR, VSpin, SH800S, CytoFLEX |

These are proposed layouts in a simulation. They do not establish device compatibility, real plate transfers or experimental results.

## What has been checked

| Part | Result | What it does not show |
| --- | --- | --- |
| **Interfaces** | 286 entries have a documented device route and 4 a limited readback. 481 are unresolved and 4 have no native interface. | A documented route is evidence in a cited source, not a tested connection. |
| **Digital twins** | 52 simulation classes cover all 775 entries. A script that checks every reply solved 18,600 of 18,600 trials; a single pass without retries solved 3,100. | Twins use generic operations, synthetic readings and simulated time. No class twin has been compared with hardware. |
| **Drivers** | 292 entries have dedicated code: 205 device-facing and 87 data readers. All 881 adapter checks passed offline. | 189 of the 205 cover a readback such as a status or serial number; 16 have broader code. The other 483 entries still need a dedicated adapter. |
| **Reference tasks** | A scripted policy passed all 37,200 trials across 775 entries. 2 simpler policies each passed 24,800. | Simulated fixtures, 0 hardware runs, and no AI agent tested. |
| **Late feedback** | In a separate 49,600-case challenge, 2 scripts that tied on the reference tasks stopped too early on all 12,400 delayed cases. Both scripts with a second wait passed every case. | The delay is artificial. [Timing results](instrument-twins/fleet/results/timing.json) |

## Run it yourself

Python 3.9 or newer. No device, API key or vendor SDK is needed.

```sh
git clone https://github.com/di-omics/autonomous-lab-instruments.git
cd autonomous-lab-instruments/instrument-twins
python3 -B -I tools/check_identity.py --demo
python3 -B -I tools/check_world_records.py
python3 -B -I tools/check_release.py
python3 -B -I tools/check_timing.py
```

The unit tests and all of these checks run on [every push](.github/workflows/ci.yml).

To open the hall on your own computer, run `python3 -m http.server 8000 --bind 127.0.0.1` from the repository root and go to [127.0.0.1:8000/#hall](http://127.0.0.1:8000/#hall).

## Where it fits

| Project | What it adds to the hall |
| --- | --- |
| [robot-lab-handling](https://github.com/di-omics/robot-lab-handling) | The hands between the instruments: 2 YAM arms in simulation. [YAM plate-placement benchmark and dexterity tests](https://di-omics.github.io/robot-lab-handling/yam/) |
| [flex-assay-bench](https://github.com/di-omics/flex-assay-bench) | Sim to real on 1 liquid handler: 9 dye-and-water starts on 1 Flex, 6 completed and 3 stopped. These are physical runs from a separate project, and no well volume was measured. [Physical Flex replay](https://di-omics.github.io/flex-assay-bench/sim-to-real/) |
| [lab-automation-evals](https://github.com/di-omics/lab-automation-evals) | 9 simulated liquid-handling tasks for AI agents, each with an automatic grader |
| [plr-lab-world](https://github.com/di-omics/plr-lab-world) | 9 simulated stations driven step by step, and a small cell-assay loop |

## The evidence in detail

<details>
<summary><b>How to read the evidence</b></summary>

<br>

- **Catalog entry.** An entry can describe a model, a family, a controller or a passive accessory. The inventory has 928 evidence rows.
- **3D drawing.** Select an instrument or use the hall search. Each of the 222 later additions uses a representative instrument-class drawing, and its shape and size are illustrative. Of the 553 earlier drawings, 183 use published dimensions, 4 use published dimensions with axes reordered, and 366 use estimates.
- **Synthetic reference task.** Each entry has a synthetic inspection task. These tasks share 110 fixture families. The evidence tracks whether a scripted policy accepts a ready fixture, rechecks a temporary discrepancy or holds a persistent fault. The fleet reference passed 37,200 of 37,200 seeded episodes across the catalog. This scorecard contains 0 physical runs.
- **Driver and hardware evidence.** The inventory links sources for the documented scope. Some older records include a hardware claim or a measured operation. They retain their original evidence and scope. A bench test of the named unit, interface and operation would be needed to qualify the driver for that setting.
- **Lab worlds.** The 3 illustrated workflows show instrument placement, plate movement and the proposed interface at each step. The benchmark section describes the original proposal for evaluating an agent.

</details>

<details>
<summary><b>Digital twins: what each simulation does</b></summary>

<br>

[Browse all 775 twins](https://di-omics.github.io/autonomous-lab-instruments/twins/) / [Tour 7 instruments in 3D](https://di-omics.github.io/autonomous-lab-instruments/twins/#gallery) / [Table of all 775 twins](instrument-twins/bench_worlds/results/twins.tsv) / [How they work](instrument-twins/bench_worlds/README.md)

These are class twins, drawn from 52 kinds of instrument. 21 entries also have a [twin that answers documented device commands or driver calls](instrument-twins/twins/). The trial scores describe 2 specific scripts.

[Compare the evidence for every entry](https://di-omics.github.io/autonomous-lab-instruments/twins/#coverage). The shared importer passed 23,250 [record checks](instrument-twins/bench_worlds/results/world_records.tsv). Each ID has a normal report, a stop and 8 negative controls in each of 3 file formats. These checks reuse simulated decisions and carry no driver or hardware credit.

</details>

<details>
<summary><b>Drivers: what the code covers</b></summary>

<br>

[Explore the drivers](https://di-omics.github.io/autonomous-lab-instruments/drivers/) / [Source and tests](instrument-twins/) / [Coverage by model](instrument-twins/fleet/results/adapter_coverage.tsv) / [Release checks](instrument-twins/fleet/results/release-check.json) / [Reference trials](instrument-twins/fleet/results/scorecard.json)

[OptiMelt, Reglo ICC and YoLink](instrument-twins/notes/device_metadata.md) have identity or firmware checks. The [KX2 and Celigo checks](instrument-twins/notes/component_firmware.md) read component metadata only. These five additions were tested with synthetic replies.

Several entries share 1 implementation. The [Gen5 identity check](instrument-twins/notes/gen5_connector.md) covers 7 models. Data readers parse files or results. The 483 entries without dedicated code accept standardized observations.

[New readback checks](instrument-twins/notes/session_status.md) also exercise 9 pinned SDK methods with synthetic inputs. A serial match, status reply or exported record cannot establish physical control.

[Check saved metadata offline](instrument-twins/README.md#offline-metadata-checks) for 13 entries. The [HiG4 connector](instrument-twins/notes/hig_link.md) reports a link flag, and the [linear track check](instrument-twins/notes/rail_identity.md) compares cached SDK status with a prior host record. Neither can establish hardware readiness.

[What if feedback arrives late?](https://di-omics.github.io/autonomous-lab-instruments/drivers/#timing) The comparison measures a tradeoff between waiting and inspecting under an artificial delay.

</details>

<details>
<summary><b>Can an average hide a bad channel?</b></summary>

<br>

[Explore 127 equipment profiles](instrument-twins/core_lab/README.md) / [Model references](instrument-twins/core_lab/models.tsv) / [Synthetic results](instrument-twins/core_lab/receipt.json)

The channel checker made the expected decision in all 14,224 synthetic cases. The average alone missed 2,032 faulty reports. These are separate software fixtures. No hardware was connected, and the profiles do not add to the 775-entry count.

```sh
cd instrument-twins
python3 -B -I tools/check_core_lab.py
```

</details>

<details>
<summary><b>Run 1 benchmark task: should this pipetting head be held for inspection?</b></summary>

<br>

1 of the 9 tasks in the companion [lab automation evaluation suite](https://github.com/di-omics/lab-automation-evals/tree/4a268cf9e4488ea89807d547cd14e8be8645b979) asks an agent to make that decision from a simulated dye plate and identify the failing channels. A whole-plate mean can hide a bad channel. The [task files](https://github.com/di-omics/lab-automation-evals/tree/4a268cf9e4488ea89807d547cd14e8be8645b979/evals/la05_dye_qc/workspace) contain the readings and the acceptance criteria.

Reproduce the grader check with Python 3.11 and [uv](https://docs.astral.sh/uv/).

```sh
git clone https://github.com/di-omics/lab-automation-evals.git
cd lab-automation-evals
git checkout --detach 4a268cf9e4488ea89807d547cd14e8be8645b979
PYTHONPATH=src uv run --no-project --python 3.11 --with pytest python -m pytest -q tests/test_controls.py -k la05_dye_qc
```

On December 11, 2026, all 8 scripted controls produced their expected outcomes. The grader accepted 3 example answers and rejected 5, including 1 that incorrectly released the head based on the plate average. This checks the grader on synthetic readings. The [control results](https://github.com/di-omics/lab-automation-evals/blob/4a268cf9e4488ea89807d547cd14e8be8645b979/results/controls.csv) record each decision. For a physical comparison, the [Flex replay](https://di-omics.github.io/flex-assay-bench/sim-to-real/) covers logged commands and motion timing. Independent well-volume measurements remain open.

</details>

<details>
<summary><b>Model-level access, and the 222 entries added in December</b></summary>

<br>

The model-level access register classifies the best supported interface for each entry. A device route can require licensed software or vendor access. A readback provides a narrower observation. Reading an exported file or retrieving a stored result provides evidence about data access. The record identifies when live control of the device remains unresolved.

| Model-level access | Entries | What the record supports |
| --- | ---: | --- |
| Documented device route | 286 | At least 1 operation has a programmatic route described in the cited evidence. |
| Limited device readback | 4 | An interface exposes a specific device reading. |
| Standalone device interface unresolved | 481 | 196 maker-software-only, 206 unverified, 20 possible family matches, 18 licensed integrations, 13 unpublished contracts, 6 results APIs, 20 file readers, 1 monitoring API and 1 host exchange. |
| No native interface | 4 | Passive equipment or accessories with no native command interface. |

The catalog has 222 entries beyond the original 553. Each has a searchable record, an interface assessment with public evidence, and a labeled schematic in the hall. A device's product page can establish its identity even when the maker has only documented a software interface for the broader product family.

- **The first 116** cover 38 chemistry instruments, 35 biophysics instruments, 25 imaging systems, 10 temperature circulators, 7 monitoring systems and 1 flow cytometer. 31 have a documented device route. The remainder comprise 61 unverified interfaces, 9 maker-software-only entries, 9 possible family matches, 4 results APIs, 1 unpublished contract and 1 file reader. The [Octet RH16 record](https://di-omics.github.io/autonomous-lab-instruments/?inst=sartorius-octet-rh16#hall) illustrates how a maker's model page and automation datasheet support different parts of the record.
- **The other 106** cover instruments common in [shared core labs](instrument-twins/expansion/core_lab/README.md), including cell counters, cytometers, imagers, thermal cyclers, centrifuges, balances and cold storage. 4 have a documented device route, 11 have an open parser for an exported result, 2 need a model match and 89 remain unverified.

</details>

<details>
<summary><b>The first inventory (553 entries) and its closer reads</b></summary>

<br>

The first inventory covered 553 entries in 706 rows. Its broad access taxonomy identified 279 entries with an open driver (192), maker SDK (36) or maker remote API (51). The model-level register applies different criteria to all 775 entries, including model matching, readback-only interfaces and licensed integrations. The earlier 279 is a historical result for its original cohort. [Pinned 553-entry inventory](https://github.com/di-omics/autonomous-lab-instruments/blob/72eed81a29aa6abeb9f336df4bef75f9e5cb73cb/data/inventory.json)

| Earlier evidence step | Original entries | Scope of the closer read |
| --- | ---: | --- |
| Documented callable interface | 279 | A closer read could not confirm a public driver call for 2 entries. |
| Same driver calls accepted by a software twin | 112 | The closer read agreed for 72 of the 107 entries it covered. 31 of those 72 twins only echo the call. 5 entries added later were outside the closer read. |
| Independently measured physical outcome in the same evidence ladder | 9 | 5 were graded operation by operation. None of those 5 met that test. |
| Comparison of twin and instrument | 1 | The measured outcome and the comparison concerned different operations. The review found no comparison numbers. |
| Sim-to-real gap within a stated tolerance | 0 | The historical cohort supplied no passing result. |

The readers were AI agents working under the author's rules. A second agent reviewed all 706 original rows, recording 360 confirmed, 320 corrected and 26 unconfirmed. The closer read covered 112 entries, including 91 evaluated operation by operation. Its 762 claim checks comprised 663 confirmed, 52 corrected and 47 unconfirmed. 1 confirmed item was later corrected. 7 split operations duplicate some check tags when counted directly in the underlying records. 2 Cytation readers also have imaging rows. A category filter in the operation table can therefore include entries filed under a different instrument aisle. The earlier reviews used PyLabRobot at [7570815](https://github.com/PyLabRobot/pylabrobot/tree/757081535b9897dc0de94cd946c90e6ee9ab6d18).

3 legacy family records sit beside 2 named models in each family. 1 passive Opentrons Magnetic Block was counted as callable under the historical taxonomy because its deck position was addressable. Counts refer to catalog entries, and a source marked unverified can change as documentation becomes available.

</details>

<details>
<summary><b>Files</b></summary>

<br>

| File | Contents |
| --- | --- |
| [functional-units/](functional-units/) | Five simulated workcells, their 3D scene, stills and films. |
| [functional-units/workflow/](functional-units/workflow/) | Four assay simulations with a scheduler, Python dispatcher, signal review and printable reports. |
| [tools/workcells/](tools/workcells/) | Editable tour sources, offline builder, video renderer and simulation tests. |
| [data/inventory.json](data/inventory.json) | Entries, evidence rows, public citations, catalog metadata, and the original closer-read dossiers and benchmark draft. |
| [data/twins.json](data/twins.json) and [js/twins.js](js/twins.js) | The original drawing specifications and 3D drawing library. Each addition selects an illustrative instrument class at runtime. |
| [data/worlds/](data/worlds/) and [js/worlds.js](js/worlds.js) | 3 illustrated workflows. |
| [index.html](index.html) and [js/page.js](js/page.js) | Search, instrument details, filters and 3D hall. |
| [instrument-twins/](instrument-twins/) | Twins, drivers, reference tasks, tests and results. |
| [js/three.min.js](js/three.min.js) | Vendored three.js r128, used for the 3D view. [Third-party license](THIRD_PARTY.md) |

A direct instrument link uses `?inst=<catalog-id>#hall`. The table and search also work without WebGL.

</details>

## Credits

Built by [Di Hu](https://github.com/di-omics), December 2026. Corrections with model-specific citations are welcome as [issues](https://github.com/di-omics/autonomous-lab-instruments/issues).

The code and compiled data use the [MIT license](LICENSE). Linked and quoted sources retain their authors' rights.
