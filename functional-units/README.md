# OpenRSI simulated workcells

[Watch the four assays](assay-tour.mp4) · [Explore the 3D hall](https://di-omics.github.io/autonomous-lab-instruments/functional-units/) · [Browse the instrument catalog](https://di-omics.github.io/autonomous-lab-instruments/#hall)

Inspect simulated genomics, flow cytometry and optical comparison records, then decide which findings qualify for release in the [review bench](review/index.html).

## Run a workflow twin

[Open the small-molecule workflow](twins/index.html?workflow=small). The twin uses the original instrument meshes, moving robot and recorded carriers. Each instrument starts and finishes its simulated record operation while the carrier is at its station. The measurements table uses the raw values that have become available at the playhead.

| Workflow | Recorded handoffs | Measurement |
| --- | ---: | --- |
| [Small-molecule reference screen](twins/index.html?workflow=small) | 9 | Normalize two optical acquisitions against their dark and bright references, then compare the same three wells. |
| [Cell Painting image review](twins/index.html?workflow=paint) | 6 | Count distinct objects in archived label masks and compare each field with its manifest. |
| [Genomics matrix reconciliation](twins/index.html?workflow=seq) | 8 | Match features by ID across the two export carriers arriving at NextSeq and AVITI. |
| [Flow cytometry bead classification](twins/index.html?workflow=flow) | 8 | Calculate the amber fraction within the singlet parent in each instrument’s archived event list. |
| [Peptide plate readback](twins/index.html?workflow=cell) | 7 | Compare blank-corrected reader signals on one carrier with the separate LC-MS witness by sample label. |
| [Optical method comparison](twins/index.html?workflow=screen) | 9 | Score the two methods against printed reference labels in two acquisitions. This uses the same small-molecule room and carrier route. |

**Room** shows the complete 3D layout. Press **Play**, choose **Follow carrier** or select a row in **Route** to see the transfer. **Instruments** shows reservations, current custody and the record operations observed so far. Expand a completed operation to inspect its raw data. **Measurements** shows the calculated finding. **Go to review** seeks to the final transfer, where the reviewer can release or hold the finding.

**Destination busy** delays the first reservation by eight simulated seconds and then resumes the same move. **Conflicting receipt** gives the final transfer service and simulated nest sensor different carrier IDs. Try releasing the finding, reconcile the receipt against the nest observation, then release again. The event log retains the original proposal, the safeguard intervention and the correction. **Changed reading** alters one synthetic input and recalculates the result while preserving the recorded robot motion.

A JSON trace contains the custody, reservations, completed readings and decisions visible at the chosen instant. Rewinding also rewinds the exported evidence. The timing and measurement data exercise the simulator. Physical instrument behavior requires independent qualification.

To run from a checkout, start `python3 -m http.server 8000 --bind 127.0.0.1` in the repository root and visit `http://127.0.0.1:8000/functional-units/twins/` in a WebGL 2 browser. Opening `twins/index.html` directly also supports selecting the adjacent `functional-units/hall.bin`. For a single-file offline copy with the 3D recording embedded, run `node tools/workcells/build-twin-offline.mjs /path/to/workflow-twins.html`.

Run `node tools/workcells/build-twin-routes.mjs --check` and `node tools/workcells/check-twin-runs.cjs` to verify the extracted routes and all workflow scenarios against the original recording.

## Pick an assay

Each simulation has a 3D workcell, a shared schedule, a plate map, synthetic results and a downloadable Python program. The counts below describe one primary plate in **Standard run**. Steps include instrument calls, transfers and the final software review.

| Open a simulation | What to inspect | Steps | Handoffs |
| --- | --- | ---: | ---: |
| [IP-One](https://di-omics.github.io/autonomous-lab-instruments/functional-units/workflow/?workflow=ipone) | Watch two bookings overlap, then open **Results** and select a shortlisted curve to inspect its fit. | 17 | 6 |
| [β-arrestin](https://di-omics.github.io/autonomous-lab-instruments/functional-units/workflow/?workflow=arrestin) | Find the extra reporter wait in **Schedule**. Compare the relative light frames before and after an approved replay. | 15 | 6 |
| [cAMP](https://di-omics.github.io/autonomous-lab-instruments/functional-units/workflow/?workflow=camp) | Follow the shorter route through the same five instruments. Inspect both numbers behind a signal ratio in **Results**. | 12 | 4 |
| [Plasma stability](https://di-omics.github.io/autonomous-lab-instruments/functional-units/workflow/?workflow=plasma) | Select **LC-MS busy**. Watch the plate wait at the STAR, then inspect the declining synthetic trace. | 5 | 1 |

IP-One, β-arrestin and cAMP share the EL406, LiCONiC STX220, Hamilton STAR, dark hotel and PHERAstar FSX. Plasma stability uses only the **Hamilton STAR and LC-MS** stations. The LC-MS view links to the Agilent 6470B catalog entry. Both layouts use a virtual PF400 for transport and a software review step.

**Simulation only.** The clock, instrument replies, signals and volumes are fictional. The examples test scheduling, software dispatch and review. They provide no physical assay method, hardware qualification, measured potency or stability prediction.

## Follow a run

1. Choose **Assay plate**, **Plates** and **Scenario**, then press **Play**. Select a plate or schedule bar to seek. The 3D view follows one plate while the timeline and **Instrument log** cover all plates.
2. Choose **Plate map**. Select an occupied well, then **See simulated result** to connect the well, trace, point and copy to the underlying signal pair.
3. Open **Code**. Select **Queue** for the order of calls across plates, **Dispatcher** for the checks that start each call and **Handler** for the selected instrument method.
4. Choose **Inspect at QC** to jump to the end of the primary reviews. Open **Decision record** to see the rule, replay IDs, held IDs and any declined reservation.
5. **Decline** keeps the primary results. **Approve & simulate** adds one virtual plate, `R01`, containing only the proposed traces. Choose **See replay** or let playback finish. In **Results**, compare the original records with the replay under their original trace IDs. Changing the assay, layout, plate count or scenario resets the decision.

### What the review agent checks

The [review agent](workflow/agent.js) applies local rules once all primary plates report. It can propose one software replay. A person decides whether to schedule it. The agent makes no model calls or physical changes.

- **IP-One** uses 11 synthetic levels. The [browser fit](workflow/curves.js) normalizes each pair of channels, averages copies and compares fixed-endpoint sigmoid curves by least squares. The **Agent shortlist** contains up to three passing fits from the same initial scale, ordered by lowest midpoint and then trace ID. Midpoints are level indices. A missed plateau can trigger a proposal to try another synthetic window. Those replay fits stay outside the initial ranking. Flat or poorly fitted traces remain under review. The shortlist does not launch plasma stability.
- **β-arrestin, cAMP and plasma stability** use [illustrative traces](workflow/examples.js) with 11 unitless frames. A repeated frame, including all copies, makes the trace a replay candidate. A frozen trace with identical frames stays on hold. Approval rebuilds only the flagged frames. Passing this check establishes that the frames are distinct.

### How the schedule and 3D plate agree

The [scheduler](workflow/model.js) books one to four primary plates, a shared arm, one port per station and separate virtual waiting slots. It shifts each route to the earliest available start that preserves the waits. A **Reader busy**, **LC-MS busy** or **Nest occupied** scenario adds a wait to the first plate. The clock shows elapsed simulation time. Playback and the schedule bars compress long waits.

| Assay plate | Moving plate | Traces per full plate | Copies per point | Occupied | Reserved |
| --- | --- | ---: | ---: | ---: | ---: |
| 96 wells | 8 × 12 | 8 | 1 | 88 | 8 |
| 384 wells | 16 × 24 | 32 | 1 | 352 | 32 |
| 384 · 4 copies | 16 × 24 | 8 | 4 | 352 | 32 |

The [moving plate](workflow/plate-geometry.js) and [well map](workflow/layouts.js) use the selected geometry. Four copies interleave on a single 384-well plate. Each trace has 11 occupied positions and one reserved position per copy. A smaller replay can leave unused wells. The same illustrative volume applies to every occupied well across all four assays. It is only a check on the totals. IP-One includes synthetic source labels. The other maps index trace frames.

All formats follow the same recorded path for each transfer. The first three simulations use parts of the first six **Cell assays** transfers. Plasma stability uses the seventh transfer, which follows a separate plate. Background deck props keep their original shapes. For station calls without a motion recording, the camera shows a recorded pose. The [IP-One reference](https://resources.revvity.com/pdfs/rvty_ls_manual_62IPAPEB-62IPAPEC-62IPAPEJ.pdf) provides context for the inverse signal. The timings and signal scales in this model are illustrative.

## Follow the Python dispatcher

[Inspect parallel bookings](https://di-omics.github.io/autonomous-lab-instruments/functional-units/workflow/?workflow=ipone&view=code&step=series). The STAR handler creates virtual labels while LiCONiC retains the plate. [The next transfer](https://di-omics.github.io/autonomous-lab-instruments/functional-units/workflow/?workflow=ipone&view=code&step=move1) waits for both replies. Select **Reserve**, **Pick**, **Place** and **Verify** to seek to each callback. In **Full file**, **Routes** shows the method bindings, **Step data** the booking and **PyLabRobot** the ownership change.

| [Python class](workflow/protocol.py) | Work performed in memory |
| --- | --- |
| `Dispatcher` | Bind registered methods and check dependencies, station identity, resource reservations and plate ownership. Publish completed replies before simultaneous starts. |
| `SimEL406`, `SimLiCONiC` | Register a virtual plate and track waits in separate slots. |
| `SimSTAR`, `SimHotel` | Carry labels, frame indices and plate metadata through the booked steps. |
| `VirtualPF400` | Reserve the arm and transfer the PyLabRobot plate between virtual holders. Verify delivery. |
| `SimPHERAstar`, `SimLCMS` | Read synthetic signal pairs and reconstruct the plotted values for each trace. |
| `SimReview`, `ReviewAgent` | Tally the browser's quality labels, check the review packet against the records and verify which IDs can enter the replay. |

A declined reservation appears at the beginning of the wait. Its resource stays booked until the retry time. **Code → Agent** shows the proposal, evidence checks and authorization logic. The Python replay runs on a virtual clock without sleeping. The browser generates the synthetic inputs and fits. Python checks the IP-One fit summary against the primary trace IDs and quality labels, then rebuilds the shortlist from those midpoints.

**PF400 teach points** lists the scene endpoints for the selected route. Every physical pose is `null`. The recorded rail arm illustrates transfers. Its motion has no calibrated PF400 kinematics. PyLabRobot tracks empty plate and holder objects. The maps and mock volumes are separate records. There are no hardware drivers or liquid-handling commands in the replay.

## Download and replay a simulation

| Control | Contents |
| --- | --- |
| **Protocol** | A printable standalone HTML report for all scheduled plates, with elapsed times, handlers, handoffs, dependencies, well maps, volume totals and mock results. |
| **Plate map → Download map CSV** | The selected plate's well, trace, copy and mock volume records. |
| **Run JSON** | The full schedule for the current decision, including future events, replies, signals and the `openrsi.sim.v3` plan under `protocol`. |
| **Code → Download .py** | `openrsi.py` with the current plan embedded. Download again after approving a replay to include `R01`. |

Use [uv](https://docs.astral.sh/uv/) in the download folder. The first run may download Python and [PyLabRobot 0.2.2](https://pypi.org/project/PyLabRobot/0.2.2/). Run without a flag to read the dispatch and custody log. Choose one output flag per invocation.

```sh
uv run openrsi.py
uv run openrsi.py --json
uv run openrsi.py --signals
uv run openrsi.py --maps
uv run openrsi.py --decision
```

| Flag | JSON output |
| --- | --- |
| `--json` | Timed calls, virtual holders, replies and step outputs |
| `--signals` | Raw signal pairs by copy and reconstructed plotted values by plate |
| `--maps` | Checked layouts, occupied and unused positions, reserved counts and mock volume reconciliation |
| `--decision` | Review status, IP-One shortlist, replay and hold IDs, and proposed changes |

Both the downloaded program and [repository source](workflow/protocol.py) accept a **Run JSON** file as a positional argument. The repository copy needs that file. For a standard 384-well IP-One download, run this from the repository root with the JSON path adjusted to match your download.

```sh
uv run functional-units/workflow/protocol.py openrsi-ipone-384-normal.json --decision
```

## Five recorded workcells

[Open the lab](https://di-omics.github.io/autonomous-lab-instruments/functional-units/) · [Watch the original hall tour](workcells.mp4)

[![Nine plate handoffs across the five simulated workcells](handoffs.jpg)](https://di-omics.github.io/autonomous-lab-instruments/functional-units/)

The original tour plays five recorded studies. Drag to look around. Choose **Whole hall** to see the instrument names and select one to open its catalog record.

| Study | Research focus | Instruments in the lab | Handoffs |
| --- | --- | --- | ---: |
| [Cell assays](https://di-omics.github.io/autonomous-lab-instruments/functional-units/#cell) | Peptide therapeutics | EL406, LiCONiC STX220, Hamilton STAR, dark hotel, PHERAstar FSX, LC-MS | 7 |
| [Small molecules](https://di-omics.github.io/autonomous-lab-instruments/functional-units/#small) | Hallmarks of aging | EL406, LiCONiC STX220, Hamilton STAR, Cytation C10, ImageXpress Confocal | 9 |
| [Cell Painting](https://di-omics.github.io/autonomous-lab-instruments/functional-units/#paint) | Perturbations in cancer | LiCONiC STX220, Hamilton STAR, ImageXpress Confocal | 6 |
| [Sequencing](https://di-omics.github.io/autonomous-lab-instruments/functional-units/#seq) | Perturbation genomics | Hamilton STAR, PHERAstar FSX, AVITI, NextSeq 2000 | 8 |
| [Flow cytometry](https://di-omics.github.io/autonomous-lab-instruments/functional-units/#flow) | Directed differentiation | Hamilton STAR, VSpin, SH800S, CytoFLEX | 8 |

### How a plate changes hands in the hall tour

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

The scripted agent sends each command to one simulated device. The scene records an answer from the state of the door, gripper or plate. These handoffs illustrate proposed layouts. Check [software coverage](https://di-omics.github.io/autonomous-lab-instruments/drivers/) separately.

## Source and local builds

Run commands from the repository root with Node 24. [Tour sources](../tools/workcells/) generate [index.html](index.html) and [scene-data.js](scene-data.js) from the recorded hall and annotations. The [renderer](gl.js), [recording](hall.bin) and [catalog links](layouts.js) are shared with the assay player.

| [Workflow source](workflow/) | Purpose |
| --- | --- |
| [index.html](workflow/index.html), [style.css](workflow/style.css), [app.js](workflow/app.js) | Player controls, timeline and downloads |
| [model.js](workflow/model.js), [stations.js](workflow/stations.js), [protocol.js](workflow/protocol.js) | Routes, station lists, scheduling and the serialized simulation plan |
| [world.js](workflow/world.js), [geometry.js](workflow/geometry.js), [plate-geometry.js](workflow/plate-geometry.js) | Recorded camera views, bench visibility and moving plate geometry |
| [layouts.js](workflow/layouts.js), [curves.js](workflow/curves.js), [examples.js](workflow/examples.js) | Well records, synthetic signals and fitting |
| [agent.js](workflow/agent.js), [review.js](workflow/review.js), [panels.js](workflow/panels.js) | Replay proposals, decisions and result panels |
| [protocol.py](workflow/protocol.py), [inspector.js](workflow/inspector.js), [report.js](workflow/report.js) | Python replay, code navigation and printable HTML |

### Run locally or make an offline copy

```sh
node tools/workcells/build.mjs
node tools/workcells/build-preview.mjs ./OpenRSI-assays.html
python3 -m http.server 8000 --bind 127.0.0.1
```

Open the [local assay player](http://127.0.0.1:8000/functional-units/workflow/) or the [five-workcell tour](http://127.0.0.1:8000/functional-units/) in a WebGL 2 browser. Alternatively, open `OpenRSI-assays.html` directly. The offline file includes the workflow, Python source, 3D scene and artwork. It makes no network requests on load. The catalog, film and external links need a connection.

### Render the assay tour

The [video renderer](../tools/workcells/assay-tour.mjs) requires the Playwright package available to Node, Google Chrome, `uv` and FFmpeg with libx264. Put `ffmpeg` on the executable path or set `FFMPEG` to its path. The renderer checks that the input HTML exactly matches the current offline build. It traces Python calls and captures the corresponding player views. Choose a new MP4 path because FFmpeg will preserve an existing file.

```sh
node tools/workcells/build-preview.mjs ./OpenRSI-assays.html
node tools/workcells/assay-tour.mjs ./OpenRSI-assays.html ./assay-tour.mp4
```

### Verify the build

```sh
node tools/workcells/build.mjs --check
node tools/workcells/check-handoffs.mjs
node tools/workcells/check-geometry.mjs
node tools/workcells/check-plates.mjs
node tools/workcells/check-workflow.mjs
node functional-units/review/check.cjs
uv run --python 3.12 --with pylabrobot==0.2.2 node tools/workcells/check-protocol.mjs
uv run --python 3.12 --with pylabrobot==0.2.2 node tools/workcells/check-suite.mjs
(cd instrument-twins && python3 -BI tools/check_front_page.py)
```

The checks cover the five recordings, station visibility and lights, both moving plate sizes and well fills. The IP-One tests compare 36 combinations of layout, plate count and scenario. The additional suite compares 324 schedules across the other three assays and checks downloads for all four. Tests compare simulated replies, dependencies, custody, review choices, signals and maps.

For an optional CPU benchmark, run `node tools/workcells/check-workflow.mjs --benchmark`. It generates and classifies 100,000 synthetic curves. It measures software performance only.
