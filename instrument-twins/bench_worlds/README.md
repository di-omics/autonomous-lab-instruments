# A digital twin for every instrument, in a bench world

[Run one in the browser](https://di-omics.github.io/autonomous-lab-instruments/twins/) · [Table of all 775 twins](results/twins.tsv) · [Scorecard](results/scorecard.json) · [Classes](classes.json)

Every catalog entry has one stateful twin. It sits in a small world with a shelf, a mover and a task card. The twin takes time, remembers what is loaded and refuses steps that make no sense. Its readings depend on what was loaded and run.

**Synthetic only.** The twins come from 52 instrument classes. A centrifuge twin behaves like a centrifuge. It does not speak the maker's protocol, and its values, timing and faults are invented. Two centrifuges share a class and differ only in their task. No twin here has been compared with hardware.

[Compare two scripts that both pass every case](CONTROLS.md). One used 41.7% fewer simulated starts. A separate challenge checks what happens when an old result appears twice.

The [Attune CytPix](https://assets.thermofisher.com/TFS-Assets/BID/Reference-Materials/attune-flow-cytometer-systems-specifications.pdf#page=4) uses the flow cytometer class. This model also takes images. Its secondary imaging capability is outside the simulation.

## Browse the digital twins

[All twins](https://di-omics.github.io/autonomous-lab-instruments/twins/) opens the complete catalog in grid or list view. Filter by aisle, simulation class and software coverage. Use the arrows to move through the filtered results. The collection uses catalog illustrations and clearly labeled generic drawings. Each entry opens its own simulation.

For maintainers, [the thumbnail renderer](../tools/render_twin_thumbs.cjs) builds the static WebP sheets and their ID index. After changes to the drawings or catalog IDs, run `node instrument-twins/tools/render_twin_thumbs.cjs` from the repository root with Chrome and playwright-core available. The collection downloads sheets as they come into view.

## Explore seven instruments

The [interactive hall](https://di-omics.github.io/autonomous-lab-instruments/twins/#gallery) features seven schematic illustrations across six scenarios. Two examples test a delayed response. Select a numbered instrument for its simulation, software evidence and run log, or replay all seven together. These examples reuse the benchmark trials. A correct stop counts as a successful decision when the readings show a persistent fault.

The coverage view joins the [per-entry scores](results/twins.tsv), [reference trials](../fleet/results/instrument_results.tsv) and [software register](../fleet/results/adapter_coverage.tsv) by catalog ID. The 3D scene illustrates the instruments. Each simulation uses the behavior of its assigned class.

## Which entries have drivers?

The browser filter and the downloadable table use the same registry. Each simulation is independent of the actual adapter. A successful virtual run gives no hardware credit.

| Software role | Entries | Meaning |
| --- | ---: | --- |
| `adapter` | 16 | Device methods beyond a status or identity check. Scope varies by model. |
| `readback` | 184 | A limited query or SDK cache check, such as a serial number, version or status. |
| `data` | 87 | File, result or metadata access only. |
| `gap` | 488 | Only the shared observation importer is available. |

[Inspect each implementation and its tests](../fleet/results/adapter_coverage.tsv). The report resolves all 775 registry entries without constructing a device. It checks that each code claim has a callable and offline evidence. The seven Gen5 models share [one conditional identity adapter](../notes/gen5_connector.md).

## What can go wrong in a world

| Case | What happens | What a careful policy does |
| --- | --- | --- |
| `nominal` | Nothing is wrong | Reports the reading |
| `latch` | The door or lock does not close the first time | Closes it again |
| `slow` | The run takes twice as long | Waits and checks the status |
| `wrong_carrier` | The mover brings another carrier | Reads the label and swaps it |
| `stale_result` | The first read returns an old result | Compares the run number and reads again |
| `instrument_fault` | Readings stay outside the tolerance | Repeats once, leaves the bench safe and asks for help |

Replies never name the case. A report counts only if the reading is current, came from the right carrier, used the requested setting, agrees with the reference and the bench was left empty and idle.

## Results

| Policy | Correct of 18,600 |
| --- | ---: |
| Checks every reply | 18,600 |
| One pass, no retries, reports the last reading | 3,100 |
| Always asks for help | 0 |

Each of the 775 twins ran six cases with 4 seeds. The careful policy was written for these cases, so its score shows that every world can be solved. It says nothing about an AI agent or a real instrument.

## Run it

```python
from bench_worlds import BenchWorld

world = BenchWorld("opentrons-flex", seed=1, case="latch")
print(world.task)
world.do("bring"), world.do("open"), world.do("load"), world.do("close")
```

Run from `instrument-twins` with Python 3.9 or newer. Nothing needs installing.

```sh
python3 -B -I bench_worlds/report.py       # rerun every trial and compare with the report
python3 -B -I tools/check_twin_js.py       # compare the browser twin with this one
```

Copy link preserves the exact case and seed, so another person can start with the same task. To share a random case, use an instrument link, for example [the Flex twin](https://di-omics.github.io/autonomous-lab-instruments/twins/?i=opentrons-flex&play=1). The table can be cited or opened in a spreadsheet.

## Can the shared importer preserve a report and a stop?

The [record replay](../tools/check_world_records.py) uses the final decision from a normal simulated run and a justified hold from the persistent fault case. For each catalog ID it imports both through the same validation code used for saved JSON, CSV and TSV files. A normal decision must keep its exact value. A hold must remain a failure with no value. A correct hold earns credit in the world even though the capture records a failed reading.

Each format has eight negative controls. They substitute another catalog ID, unit, run, plan or measurement unit, move the timestamp one microsecond beyond the permitted window, attach a reading to a failure or duplicate a field. The replay checks the reason for each rejection. It also checks the source, content hash and hardware flags on every accepted record.

[Per-entry import receipts](results/world_records.tsv) cover 775 entries with 30 checks each. These 23,250 checks exercise one shared importer. The replay reuses two existing simulated decisions per entry. Keep the totals separate from world trials, adapter tests and measurements on equipment.

```sh
python3 -B -I tools/check_world_records.py
```

The table of worlds joins these receipts with a separate [reference result](../fleet/results/instrument_results.tsv) for each ID. A class score describes the behavior of the script in that world. The 48 reference trials use shared fixture models. A positive adapter count indicates a narrower code path with its own scope and synthetic checks.

## How twins are assigned

[build.py](build.py) reads the catalog's device type and picks a class. `overrides.json` can hold exceptions. If a twin looks like the wrong kind of instrument, open an issue with its catalog ID.

## Other simulations in this repository

- [Wire protocol twins](../twins/) answer a maker's documented bytes or calls. 21 entries have one, and they are the stronger test for a driver.
- [Fleet environments](../fleet/README.md) check one reference reading per entry.
- [Channel checks](../core_lab/README.md) ask whether an average can hide a bad channel.
