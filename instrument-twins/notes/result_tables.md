# Values from results that instruments have already exported

[This reader](../drivers/readbacks/result_tables.py) parses one result file as bytes. It has no device access, so it cannot disturb an instrument. Sample names and user names are never returned.

| Hall ID | Export | Identity in the file | Contradiction it rejects |
| --- | --- | --- | --- |
| `agilent-4150-tapestation`, `agilent-4200-tapestation` | TapeStation Analysis XML | Instrument serial | Several instruments in one report |
| `beckman-coulter-vi-cell-xr` | Vi-CELL XR text report | Unit serial | Viable plus nonviable differs from total, or viability disagrees |
| `chemometec-nucleocounter-nc-200` | NucleoView CSV | Instrument serial | Live plus dead differs from total |
| `chemometec-nucleocounter-nc-202` | NC-View CSV | Instrument serial | Live plus dead differs from total |
| `luminex-xmap-intelliflex` | INTELLIFLEX CSV | Instrument serial | Another instrument type |
| `meso-scale-diagnostics-meso-quickplex-sq-120` | MSD Workbench CSV | None | Unexpected plate columns |
| `meso-scale-diagnostics-meso-quickplex-sq-120mm` | Methodical Mind text report, one single-spot plate per file | Instrument serial | Incomplete plate |
| `qiagen-qiacuity` | QIAcuity Software Suite CSV | None | Positive plus negative differs from valid partitions |
| `revvity-cellaca-mx`, `revvity-cellometer-k2` | Matrix cell count CSV | None | Live plus dead differs from total, or viability disagrees |
| `thermo-fisher-scientific-nanodrop-one`, `thermo-fisher-scientific-nanodrop-onec` | NanoDrop One nucleic acid CSV | None | Absorbance times factor differs from concentration |
| `thermo-fisher-scientific-quantstudio-absolute-q` | Absolute Q CSV | Instrument label | More positives than microchambers |
| `thermo-fisher-scientific-qubit-4-fluorometer` | Qubit 4 CSV | None | Tube reading times dilution differs from the stock concentration |

The column layouts follow example exports in the MIT-licensed [allotropy](https://github.com/Benchling-Open-Source/allotropy/tree/99469e2fd092934173e1937026dbf921c985e6c9) project. During development each layout also parsed at least one of those examples, except Methodical Mind, whose example holds two plates and is refused. The examples are not included here. The tests use synthetic files. Software versions differ, so a file from the installed version decides whether a layout fits. The 4150 TapeStation and NanoDrop OneC share a layout with a sibling model, which still needs one real file to confirm. The Cellaca MX and Cellometer K2 reader accepts only the flat Matrix CSV that starts `Well Name,Live Count,Live Cells/mL`. A Cellaca export with a header block and an instrument serial is not supported yet.

Where the export prints a serial, pass the serial from the label as `expected_instrument`. Where it prints times, pass the run window from an independent record as `earliest` and `latest`. The window also settles day-month order.

A missing, ambiguous or out-of-window time raises an error, and so does a contradiction between numbers. A result the export leaves blank or prints as text, such as out of range, is returned as `None` and counted in `missing_values`. So is an NC-View row whose status is not OK. The consistency check cannot run on those rows, so look at `missing_values` before using the list.

```python
from drivers.readbacks import binding_for

read = binding_for("thermo-fisher-scientific-qubit-4-fluorometer").operation
receipt = read(path.read_bytes(), host_confirmed_hall_id="thermo-fisher-scientific-qubit-4-fluorometer",
               earliest=run_start, latest=run_end)
```
