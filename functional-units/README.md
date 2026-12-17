# OpenRSI simulated workcells

**5 workcells in 1 simulated lab, part of the [OpenRSI Instrument Hall](https://github.com/di-omics/autonomous-lab-instruments).**

[Open the live 3D lab](https://di-omics.github.io/autonomous-lab-instruments/functional-units/) / [Watch the 24-second film](https://di-omics.github.io/autonomous-lab-instruments/functional-units/workcells.mp4) / [Browse the instrument catalog](https://di-omics.github.io/autonomous-lab-instruments/#hall)

[![9 plate handoffs: at the Hamilton STAR, VSpin, dark hotel, exchange, mobile robot, ImageXpress, NextSeq 2000 and CytoFLEX](handoffs.jpg)](https://di-omics.github.io/autonomous-lab-instruments/functional-units/)

Pick a study and watch its protocol run in 3D. 1 scripted agent runs the whole workcell: it tells each instrument and robot what to do, waits for the answer, and moves the plate on. Drag to look around. Press Whole hall to see the instruments' names, and select a name to open its catalog record.

| Study | Research focus | Instruments in the lab | Handoffs |
| --- | --- | --- | ---: |
| [Cell assays](https://di-omics.github.io/autonomous-lab-instruments/functional-units/#cell) | Peptide therapeutics | EL406, LiCONiC STX220, Hamilton STAR, dark hotel, PHERAstar FSX, LC-MS | 7 |
| [Small molecules](https://di-omics.github.io/autonomous-lab-instruments/functional-units/#small) | Hallmarks of aging | EL406, LiCONiC STX220, Hamilton STAR, Cytation C10, ImageXpress Confocal | 9 |
| [Cell Painting](https://di-omics.github.io/autonomous-lab-instruments/functional-units/#paint) | Perturbations in cancer | LiCONiC STX220, Hamilton STAR, ImageXpress Confocal | 6 |
| [Sequencing](https://di-omics.github.io/autonomous-lab-instruments/functional-units/#seq) | Perturbation genomics | Hamilton STAR, PHERAstar FSX, AVITI, NextSeq 2000 | 8 |
| [Flow cytometry](https://di-omics.github.io/autonomous-lab-instruments/functional-units/#flow) | Directed differentiation | Hamilton STAR, VSpin, SH800S, CytoFLEX | 8 |

## Local workcell preview

This branch is for review only. It has no deployment target. Keep it separate from the public IP-One site. The three new workflows are candidates for a later OpenRSI v3 port.

| Study | Recorded equipment represented | Synthetic records |
| --- | --- | --- |
| β-arrestin | EL406, STX220, Hamilton STAR, hotel and PHERAstar FSX | Relative light frames with a separate reporter wait |
| cAMP | The same instruments with a shorter recorded path | Paired reference and signal frames |
| Plasma stability | Hamilton STAR F4 and the LC-MS view linked to the Agilent 6470B catalog entry | Declining fictional signal across frame indices |

These are demonstrations of scheduling and data review. The timings are arbitrary. No instrument is qualified here, and none of the examples supplies a physical assay method.

Build a private, self-contained HTML file with Node 24. It embeds the Python source, compressed hall, artwork and modules. It makes no network requests on load. The optional catalog links are online. The Python download needs its dependency the first time it runs.

```sh
node tools/workcells/build-preview.mjs /path/to/OpenRSI-v3.html
uv run --python 3.12 --with pylabrobot==0.2.2 node tools/workcells/check-suite.mjs
```

Open the file in a modern browser. Choose a study and **Inspect at QC**. The [review agent](workflow/agent.js) groups the completed records and proposes replaying only the flagged series. In the new examples it identifies duplicate frame IDs and excludes frozen traces. The IP-One example uses the existing synthetic fit classification. **Decline** preserves the primary run without adding a plate. **Approve & simulate** books R01 after every primary review and keeps its original trace IDs. **Results** compares the originals and the replay. The agent is a local rule, with no model call or hardware access. Switching profiles or changing settings resets the decision.

**Code → Agent** opens the Python review policy. The preview uses schema `openrsi.sim.v3`. Download the script for the selected decision state and use `uv run openrsi.py --decision` to inspect its review packet. The browser generates the signals. Python checks the plan against the simulated evidence. The separate public demo described below uses v2 and includes a projected repeat.

## Public IP-One workflow

[Open the scheduled workflow](https://di-omics.github.io/autonomous-lab-instruments/functional-units/workflow/). Choose a layout and one to four primary plates, then press **Play**. Click a step or a schedule bar to seek. **Skip to QC** advances to the initial results. **Run repeats** follows the repeat plate. **Run JSON** exports the complete synthetic projection, including future events, source mappings, timed replies, readings and decisions.

| Layout | 96-well sources per full plate | Fictional series | Copies per point |
| --- | ---: | ---: | ---: |
| 96 wells | 1 | 8 | 1 |
| 384 wells | 4 | 32 | 1 |
| 96 to 384 | 1 | 8 | 4 |

The [scheduler](workflow/model.js) reserves one arm, each device port, and a separate waiting slot for each plate. It moves an entire route to the earliest available start that preserves the holds. Source preparation overlaps the end of the overnight hold. The two fault scenarios delay the first plate and reserve the affected device until it is available. The clock reports simulated elapsed time. The player compresses holds and displays one plate at a time.

The 3D view reuses the first six recorded transfers from Cell assays. The seventh transfer in the original tour moves a different plate. A generic rail arm illustrates the simulated PF400 handoffs. The recording shows a 96-well plate for all formats. The selected layout appears on **Plate map**. The wash and buffer steps update the model at the STAR deck without their own motion recordings.

The [Revvity IP-One Gq manual](https://resources.revvity.com/pdfs/rvty_ls_manual_62IPAPEB-62IPAPEC-62IPAPEJ.pdf) describes an inverse signal and a one-hour room-temperature detection hold. The proposed 37 °C detection hold was excluded. Other timing and handling choices are illustrative. This software has no device transport, validated lab method or experimental measurements.

The [curve model](workflow/curves.js) generates 11 synthetic channel pairs per series and averages copies after normalization. A least-squares search compares fixed-endpoint sigmoid curves. The midpoint is an arbitrary level index. The three lowest passing initial midpoints enter a mock stability queue. Flat and poorly fitted signals stay under review. Missing plateaus trigger one repeat with a different simulated window, preserving the original trace. Repeat midpoints stay outside the initial ranking because the scales differ.

## Follow the Python dispatcher

[Open Code during parallel work](https://di-omics.github.io/autonomous-lab-instruments/functional-units/workflow/?view=code). **Handler** shows the selected station method from the downloadable script. **Dispatcher** shows how it checks dependencies, reserves resources and publishes replies. **Queue** lists all plate calls in dispatch order. Select a row to seek to its handler.

The STAR creates virtual labels while the plate remains with LiCONiC. [The next transfer](https://di-omics.github.io/autonomous-lab-instruments/functional-units/workflow/?view=code&step=move1) waits for both replies. **Reserve**, **Pick**, **Place** and **Verify** seek to the four arm callbacks. In **Full file**, choose **Routes** for the binding table, **Step data** for the selected booking or **PyLabRobot** for the ownership change.

Choose **Download .py** and run the following in your download directory with [uv](https://docs.astral.sh/uv/) installed. The first run may download Python and [PyLabRobot 0.2.2](https://pypi.org/project/PyLabRobot/0.2.2/).

```sh
uv run openrsi.py
uv run openrsi.py --json
```

On the public site the [browser projection](workflow/protocol.js) includes every plate and the projected repeat, regardless of the playhead. The [Python replay](workflow/protocol.py) reads the embedded schedule or the `protocol` field in a **Run JSON** download. To use the repository copy, pass the exported file as an argument, for example `uv run functional-units/workflow/protocol.py openrsi-ip-one-384-normal.json`.

The OpenRSI station classes simulate the instruments. PyLabRobot manages the plate and holder objects. Use a fresh export for the `openrsi.sim.v2` schema. The earlier custody-only format lacks the instrument inputs.

| Python class | Work performed in memory |
| --- | --- |
| `Dispatcher` | Bind methods from a fixed registry. Check device identity, dependency replies, port and slot availability, and plate ownership. Publish results before simultaneous starts. |
| `SimEL406`, `SimLiCONiC` | Register the virtual plate and track timed holds in separate waiting slots. |
| `SimSTAR`, `SimHotel` | Pass labels and plate metadata through each synthetic step and report availability. |
| `VirtualPF400` | Reserve one arm, move PyLabRobot plates between virtual holders and verify delivery. |
| `SimPHERAstar`, `SimReview` | Check labels, total synthetic signals and count browser QC outcomes. The browser generates the curves and fits. |

A declined reservation appears at the start of its wait. The affected resource stays reserved until the retry boundary. Each completed step exports an `output` record in the Python JSON log. All primary reviews must complete before the repeat starts.

The five names under **PF400 teach points** identify scene locations. All five physical values are `null`. The incubator and hotel have a separate virtual slot for each plate. The replay rejects unknown endpoints, conflicting arm reservations and occupied destinations. It runs on elapsed simulation time without sleeping. It has no PF400 driver, commissioned poses, liquid-handling commands or device connection.

## How a plate changes hands

The instruments never talk to each other. The agent sends each command to 1 device. A robot can set off while an instrument is still opening, but the agent sends Take, Place, Stow and Close only after every earlier answer is in.

| Command | Goes to | Answer |
| --- | --- | --- |
| Reserve | the next instrument | Nest free |
| Release | the instrument that has the plate | Head parked, Drawer out |
| Go, Dock | the rail arm or the mobile robot | In front, Docked |
| Take | the arm or robot | Holding |
| Check | the instrument that had the plate | Empty |
| Open | the next instrument | Gate open, Tray out |
| Place, Stow | the arm or robot | Clear, On board |
| Close | the next instrument | Plate in |

Every answer was measured in the simulation at that moment: how far a door is open, how far the fingers are closed, where the plate is. The agent follows fixed rules, with no AI model, and the page plays back its 5 recorded runs.

These are proposed layouts in a simulation. They do not establish device compatibility, real plate transfers or experimental results. Check [software coverage](https://di-omics.github.io/autonomous-lab-instruments/drivers/) separately.

## Open locally

Run `python3 -m http.server 8000 --bind 127.0.0.1` from the repository root and open [the local copy](http://127.0.0.1:8000/functional-units/). The page needs a browser with WebGL 2 and loads 14 MB.

## Source and checks

[Editable page sources](../tools/workcells/) and [workflow modules](workflow/) are included. The [renderer](gl.js) and [recording](hall.bin) are shared. The build regenerates [index.html](index.html) and [scene-data.js](scene-data.js) from the checked-in recording and annotations. It does not retrace the lab or modify the film. [layouts.js](layouts.js) maps stations to catalog records.

From the repository root, use Node 24. No package installation is needed.

```sh
node tools/workcells/build.mjs
node tools/workcells/build.mjs --check
node tools/workcells/check-handoffs.mjs
node tools/workcells/check-workflow.mjs --benchmark
```

The checks cover the five recordings, all 36 combinations of layout, plate count and scenario, and an optional 100,000-curve software benchmark. The benchmark measures synthetic generation and classification on the local CPU. It does not predict laboratory throughput.

The additional Python check compares all 36 schedules against the browser callback times, dependencies, replies, per-step outputs and virtual plate owners. It exercises both download formats and rejects invalid plans.

```sh
uv run --python 3.12 --with pylabrobot==0.2.2 node tools/workcells/check-protocol.mjs
```
