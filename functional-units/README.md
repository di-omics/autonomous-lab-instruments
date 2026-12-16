# OpenRSI simulated workcells

**5 workcells in 1 simulated lab, part of the [OpenRSI Instrument Hall](https://github.com/di-omics/autonomous-lab-instruments).**

[Open the interactive hall](https://di-omics.github.io/autonomous-lab-instruments/functional-units/) / [Watch the 24-second film](https://di-omics.github.io/autonomous-lab-instruments/functional-units/workcells.mp4) / [Browse the instrument catalog](https://di-omics.github.io/autonomous-lab-instruments/#hall)

[![1 simulated lab with a shared central workbench and 2 side benches](preview.jpg)](https://di-omics.github.io/autonomous-lab-instruments/functional-units/)

Choose a study to highlight its equipment. Select an instrument to zoom in, see where else it appears and open a representative catalog record.

| Study | Research focus | Instruments in the illustration |
| --- | --- | --- |
| [Cell assays](https://di-omics.github.io/autonomous-lab-instruments/functional-units/#cell) | Peptide therapeutics | EL406, LiCONiC STX220, Hamilton STAR, dark hotel, PHERAstar FSX, LC-MS |
| [Small molecules](https://di-omics.github.io/autonomous-lab-instruments/functional-units/#small) | Hallmarks of aging | EL406, LiCONiC STX220, Hamilton STAR, Cytation C10, ImageXpress Confocal |
| [Cell Painting](https://di-omics.github.io/autonomous-lab-instruments/functional-units/#paint) | Cancer cell perturbations | LiCONiC STX220, Hamilton STAR, ImageXpress Confocal |
| [Sequencing](https://di-omics.github.io/autonomous-lab-instruments/functional-units/#seq) | Perturbation genomics | Hamilton STAR, PHERAstar FSX, AVITI, NextSeq 2000 |
| [Flow cytometry](https://di-omics.github.io/autonomous-lab-instruments/functional-units/#flow) | Directed differentiation | Hamilton STAR, VSpin, SH800S, CytoFLEX |

These are proposed layouts. The illustrations show shared equipment. They do not establish device compatibility, plate transfers or experimental results. Check [software coverage](https://di-omics.github.io/autonomous-lab-instruments/drivers/) separately.

## Open locally

Open [index.html](index.html) in a browser from a local checkout. The illustrations and film work offline. Catalog links point to the public site when opened from disk.

To preview the full site, run `python3 -m http.server 8000 --bind 127.0.0.1` from the repository root and open [the local gallery](http://127.0.0.1:8000/functional-units/).

## Source

[layouts.js](layouts.js) lists the studies and catalog IDs. [viewer.js](viewer.js) handles selection, labels, zoom and playback. [style.css](style.css) sets the responsive layout. [stills](stills/) holds the wide and mobile views. The [film](workcells.mp4) is available as an MP4.
