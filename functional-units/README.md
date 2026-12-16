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

## Source

[index.html](index.html) is the page. [hall.bin](hall.bin) holds the lab's geometry, light and motion. [layouts.js](layouts.js) lists the studies and catalog IDs. [stills](stills/) holds the pictures that show while the lab loads. The [film](workcells.mp4) is available as an MP4.
