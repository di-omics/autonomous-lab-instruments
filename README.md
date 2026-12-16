# Autonomous Lab Instruments

Search **775 catalog entries across 17 aisles** to see which interfaces are documented for an instrument, which operations they cover, and where the evidence ends. The inventory has **928 evidence rows**. An entry can describe a model, a family, a controller or a passive accessory.

[Instrument hall](https://di-omics.github.io/autonomous-lab-instruments/#hall) · [Five workcells](https://di-omics.github.io/autonomous-lab-instruments/functional-units/) · [Digital twins](https://di-omics.github.io/autonomous-lab-instruments/twins/) · [Drivers](https://di-omics.github.io/autonomous-lab-instruments/drivers/)

[![The instrument hall, a schematic view of the catalog arranged by laboratory function](hall.png)](https://di-omics.github.io/autonomous-lab-instruments/#hall)

## One lab, five workcells

[Explore the layouts](https://di-omics.github.io/autonomous-lab-instruments/functional-units/) · [Watch the 24-second film](https://di-omics.github.io/autonomous-lab-instruments/functional-units/workcells.mp4) · [Study links and source files](functional-units/)

Select a study to highlight its instruments, then choose an instrument to see which other studies share it. The five configurations are simulated. Hardware integration and physical results remain unverified.

## Run a class simulation for any catalog entry

[![775 catalog entries across 52 simulation classes. Seven instruments in the interactive 3D hall.](twins/card.png)](https://di-omics.github.io/autonomous-lab-instruments/twins/)

[Browse all 775 twins](https://di-omics.github.io/autonomous-lab-instruments/twins/) · [Visit the 3D hall](https://di-omics.github.io/autonomous-lab-instruments/twins/#gallery) · [Table of all 775 twins](instrument-twins/bench_worlds/results/twins.tsv) · [How they work](instrument-twins/bench_worlds/README.md)

Browse the illustrated collection by aisle, simulation class or software coverage. Select an entry to run its simulation or replay seven examples together in the 3D hall. The feedback script solved 18,600 of 18,600 trials. A single pass without retries solved 3,100. These scores describe two specific scripts.

[Compare the evidence for every entry](https://di-omics.github.io/autonomous-lab-instruments/twins/#coverage). The shared importer passed 23,250 [record checks](instrument-twins/bench_worlds/results/world_records.tsv). Each ID has a normal report, a stop and eight negative controls in each of three file formats. These checks reuse simulated decisions and carry no driver or hardware credit.

These are class twins, drawn from 52 kinds of instrument. They use generic operations, synthetic readings and simulated time. 21 entries also have a [twin of a documented wire protocol](instrument-twins/twins/). No class twin has been compared with hardware.

## Driver coverage

[![775 catalog entries grouped by aisle. 200 have device-facing code, 87 have a data reader only and 488 await dedicated adapters.](drivers/coverage.png)](https://di-omics.github.io/autonomous-lab-instruments/drivers/)

[Explore the drivers](https://di-omics.github.io/autonomous-lab-instruments/drivers/) · [Source and tests](instrument-twins/) · [Coverage by model](instrument-twins/fleet/results/adapter_coverage.tsv) · [Release checks](instrument-twins/fleet/results/release-check.json) · [Reference trials](instrument-twins/fleet/results/scorecard.json)

The registry covers **287 entries with dedicated code**. Of the 200 device-facing entries, 184 cover readbacks and 16 have broader adapter code. Several entries share one implementation. The [Gen5 identity check](instrument-twins/notes/gen5_connector.md) covers seven models. Data readers parse files or results. The other 488 entries accept standardized observations and still need dedicated adapters.

**Simulation only.** All 871 adapter checks across 287 entries passed. A separate scripted policy passed 37,200 reference trials across 775 entries. Those trials exercise simulated fixtures. Hardware compatibility, physical accuracy and agent performance require separate tests.

[New readback checks](instrument-twins/notes/session_status.md) also exercise nine pinned SDK methods with synthetic inputs. A serial match, status reply or exported record cannot establish physical control.

[What if feedback arrives late?](https://di-omics.github.io/autonomous-lab-instruments/drivers/#timing) Two scripts tied on all 37,200 original cases. In a separate **49,600-case timing challenge**, both stopped too early on all 12,400 delayed cases. Both scripts with a second wait passed every case. The comparison measures a tradeoff between waiting and inspecting under an artificial delay. [Timing results](instrument-twins/fleet/results/timing.json)

[Check saved metadata offline](instrument-twins/README.md#offline-metadata-checks) for 13 entries. The [HiG4 connector](instrument-twins/notes/hig_link.md) reports a link flag and the [linear track check](instrument-twins/notes/rail_identity.md) compares cached SDK status with a prior host record. Neither can establish hardware readiness.

To replay the release from this repository, use Python 3.9 or newer. No device, API key or vendor SDK is needed.

```sh
cd instrument-twins
python3 -B -I tools/check_identity.py --demo
python3 -B -I tools/check_world_records.py
python3 -B -I tools/check_release.py
python3 -B -I tools/check_timing.py
```

## Can an average hide a bad channel?

[Explore 127 equipment profiles](instrument-twins/core_lab/README.md) · [Model references](instrument-twins/core_lab/models.tsv) · [Synthetic results](instrument-twins/core_lab/receipt.json)

The channel checker made the expected decision in all 14,224 synthetic cases. The average alone missed 2,032 faulty reports. These are separate software fixtures. No hardware was connected and the profiles do not add to the 775-entry Hall count.

```sh
cd instrument-twins
python3 -B -I tools/check_core_lab.py
```

## Run a benchmark

Can an agent tell when a pipetting head should be held for inspection? One of the nine tasks in the companion [lab automation evaluation suite](https://github.com/di-omics/lab-automation-evals/tree/4a268cf9e4488ea89807d547cd14e8be8645b979) asks it to make that decision from a simulated dye plate and identify the failing channels. A whole-plate mean can hide a bad channel. The [task files](https://github.com/di-omics/lab-automation-evals/tree/4a268cf9e4488ea89807d547cd14e8be8645b979/evals/la05_dye_qc/workspace) contain the readings and the acceptance criteria.

Reproduce the grader check with Python 3.11 and [uv](https://docs.astral.sh/uv/).

```sh
git clone https://github.com/di-omics/lab-automation-evals.git
cd lab-automation-evals
git checkout --detach 4a268cf9e4488ea89807d547cd14e8be8645b979
PYTHONPATH=src uv run --no-project --python 3.11 --with pytest python -m pytest -q tests/test_controls.py -k la05_dye_qc
```

On December 11, 2026, all eight scripted controls produced their expected outcomes. The grader accepted three example answers and rejected five, including one that incorrectly released the head based on the plate average. This checks the grader on synthetic readings. The [control results](https://github.com/di-omics/lab-automation-evals/blob/4a268cf9e4488ea89807d547cd14e8be8645b979/results/controls.csv) record each decision. For a physical comparison, the [Flex replay](https://di-omics.github.io/flex-assay-bench/sim-to-real/) covers logged commands and motion timing. Independent well-volume measurements remain open.

## What the additions cover

The catalog has 222 entries beyond the original 553. The first 116 cover 38 chemistry instruments, 35 biophysics instruments, 25 imaging systems, 10 temperature circulators, seven monitoring systems and one flow cytometer. Each has a searchable record, an interface assessment with public evidence, and a labeled schematic in the hall. A device’s product page can establish its identity even when the maker has only documented a software interface for the broader product family.

The model-level access register classifies the best supported interface for each entry. A device route can require licensed software or vendor access. A readback provides a narrower observation. Reading an exported file or retrieving a stored result provides evidence about data access. The record identifies when live control of the device remains unresolved.

| Model-level access | Entries | What the record supports |
| --- | ---: | --- |
| Documented device route | 286 | At least one operation has a programmatic route described in the cited evidence. |
| Limited device readback | 4 | An interface exposes a specific device reading. |
| Standalone device interface unresolved | 481 | 196 maker-software-only, 206 unverified, 20 possible family matches, 18 licensed integrations, 13 unpublished contracts, six results APIs, 20 file readers, one monitoring API and one host exchange. |
| No native interface | 4 | Passive equipment or accessories with no native command interface. |

Another 106 cover instruments common in [shared core labs](instrument-twins/expansion/core_lab/README.md), including cell counters, cytometers, imagers, thermal cyclers, centrifuges, balances and cold storage. Four have a documented device route, 11 have an open parser for an exported result, two need a model match and 89 remain unverified.

Of the first 116 additions, 31 have a documented device route. The remainder comprise 61 unverified interfaces, nine maker-software-only entries, nine possible family matches, four results APIs, one unpublished contract and one file reader. The [Octet RH16 record](https://di-omics.github.io/autonomous-lab-instruments/?inst=sartorius-octet-rh16#hall) illustrates how a maker's model page and automation datasheet support different parts of the record.

## How to read the evidence

- **3D drawing.** Select an instrument or use the hall search. Each addition uses a representative instrument-class drawing. The shape and size of those 222 schematics are illustrative. Of the 553 earlier drawings, 183 use published dimensions, four use published dimensions with axes reordered, and 366 use estimates.
- **Synthetic reference task.** Each entry has a synthetic inspection task. These tasks share 110 fixture families. The evidence tracks whether a scripted policy accepts a ready fixture, rechecks a temporary discrepancy or holds a persistent fault. The fleet reference passed 37,200 of 37,200 seeded episodes across the catalog. Two simpler policies each passed 24,800. This scorecard contains zero physical runs. A separate Studio 45 case study documents nine dye-and-water starts on one Flex, including six completions and three stops. [Physical Flex replay](https://di-omics.github.io/flex-assay-bench/sim-to-real/)
- **Driver and hardware evidence.** The inventory links sources for the documented scope. Some older records include a hardware claim or a measured operation. They retain their original evidence and scope. A bench test of the named unit, interface, and operation would be needed to qualify the driver for that setting.
- **Lab worlds.** The three existing illustrated workflows show instrument placement, plate movement and the proposed interface at each step. The benchmark section describes the original proposal for evaluating an agent.

## Earlier inventory and closer reads

The first inventory covered 553 entries in 706 rows. Its broad access taxonomy identified 279 entries with an open driver (192), maker SDK (36) or maker remote API (51). The model-level register applies different criteria to all 775 entries, including model matching, readback-only interfaces and licensed integrations. The earlier 279 is a historical result for its original cohort. [Pinned 553-entry inventory](https://github.com/di-omics/autonomous-lab-instruments/blob/72eed81a29aa6abeb9f336df4bef75f9e5cb73cb/data/inventory.json)

| Earlier evidence step | Original entries | Scope of the closer read |
| --- | ---: | --- |
| Documented callable interface | 279 | A closer read could not confirm a public driver call for two entries. |
| Same driver calls accepted by a software twin | 112 | Of 107 reread, 72 supported the stateful assessment and 31 only echoed calls. Five entries added later were outside the closer read. |
| Independently measured physical outcome in the same evidence ladder | 9 | Five were graded operation by operation. None of those five met that test. |
| Comparison of twin and instrument | 1 | The measured outcome and the comparison concerned different operations. The review found no comparison numbers. |
| Sim-to-real gap within a stated tolerance | 0 | The historical cohort supplied no passing result. |

A second reader reviewed all 706 original rows, recording 360 confirmed, 320 corrected and 26 unconfirmed. The closer read covered 112 entries, including 91 evaluated operation by operation. Its 762 claim checks comprised 663 confirmed, 52 corrected and 47 unconfirmed. One confirmed item was later corrected. Seven split operations duplicate some check tags when counted directly in the underlying records. Two Cytation readers also have imaging rows. A category filter in the operation table can therefore include entries filed under a different instrument aisle. The earlier reviews used PyLabRobot at [7570815](https://github.com/PyLabRobot/pylabrobot/tree/757081535b9897dc0de94cd946c90e6ee9ab6d18).

Three legacy family records sit beside two named models in each family. One passive Opentrons Magnetic Block was counted as callable under the historical taxonomy because its deck position was addressable. Counts refer to catalog entries, and a source marked unverified can change as documentation becomes available.

## Files and local preview

| File | Contents |
| --- | --- |
| [data/inventory.json](data/inventory.json) | Entries, evidence rows, public citations, catalog metadata, and the original closer-read dossiers and benchmark draft. |
| [data/twins.json](data/twins.json) and [js/twins.js](js/twins.js) | The original drawing specifications and 3D drawing library. Each addition selects an illustrative instrument class at runtime. |
| [data/worlds/](data/worlds/) and [js/worlds.js](js/worlds.js) | Three illustrated workflows. |
| [index.html](index.html) and [js/page.js](js/page.js) | Search, instrument details, filters and 3D hall. |
| [js/three.min.js](js/three.min.js) | Vendored three.js r128, used for the 3D view. [Third-party license](THIRD_PARTY.md) |

From the repository root, run `python3 -m http.server 8000 --bind 127.0.0.1` and open [the local hall](http://127.0.0.1:8000/#hall). A direct instrument link uses `?inst=<catalog-id>#hall`. The table and search also work without WebGL.

The code and compiled data use the [MIT license](LICENSE). Linked and quoted sources retain their authors’ rights. Corrections with model-specific citations are welcome through repository issues.

Di Hu, December 13, 2026.
