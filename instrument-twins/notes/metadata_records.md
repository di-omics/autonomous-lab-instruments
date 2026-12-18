# Archived JSON identity checks

[Readers](../drivers/readbacks/metadata_records.py) · [Synthetic tests](../tests/test_metadata_records.py)

Each check accepts a host-redacted UTF-8 JSON object of at most 4096 bytes.
Only the selected fields are allowed. Compare them with separate host records.
No file discovery, data collection, controller session or biological interpretation.
These are file-only readers. They cannot confirm fresh state, authenticate an
archive or establish the current firmware of a device.

## Allotrope Simple Model (ASM)

Keep the original aggregate document key. Select just the following two objects
from the same record. Never merge values across exports.

* `device system document` contains `model number` and `equipment serial number`.
  Use `device identifier` in place of the serial for the T200.
* `data system document` contains `software name`, `software version`,
  `ASM converter name` and `ASM converter version`.

| Profile | Aggregate document | What is checked |
| --- | --- | --- |
| [Biacore T200](https://github.com/Benchling-Open-Source/allotropy/blob/c33d5d0fb92c5198e80baa14877bb47245a7b679/src/allotropy/parsers/cytiva_biacore_t200_control/cytiva_biacore_t200_control_structure.py) | binding affinity analyzer | Instrument ID and Control Software metadata. No serial number inferred. |
| [EnSight](https://github.com/Benchling-Open-Source/allotropy/blob/c33d5d0fb92c5198e80baa14877bb47245a7b679/src/allotropy/parsers/revvity_kaleido/kaleido_structure.py) | plate reader | EnSight serial and the Kaleido profile. |
| [Varioskan LUX](https://github.com/Benchling-Open-Source/allotropy/blob/c33d5d0fb92c5198e80baa14877bb47245a7b679/src/allotropy/parsers/thermo_skanit/thermo_skanit_structure.py) | plate reader | SkanIt profile and single model name. Missing or merged names fail. |
| [EnVision 2105](https://github.com/Benchling-Open-Source/allotropy/blob/c33d5d0fb92c5198e80baa14877bb47245a7b679/src/allotropy/parsers/perkin_elmer_envision/perkin_elmer_envision_structure.py) | plate reader | Workstation format. Only the family is in this field. The host must separately confirm that the serial belongs to a 2105. |

The pinned software and converter pairs come from the corresponding
[public Allotropy examples](https://github.com/Benchling-Open-Source/allotropy/tree/c33d5d0fb92c5198e80baa14877bb47245a7b679/tests/parsers).
For a parser check, the fixture itself provided the expected values. Of 27 JSON
examples in these four directories, 25 had supported projections. One SkanIt
record lacked required metadata and another did not have a single model label.
Changing the expected unit led to 25 rejections. This exercises formats only.
The bundled tests contain fictional identifiers.

## Xenium Analyzer

Project exactly six [experiment manifest fields](https://www.10xgenomics.com/support/software/xenium-onboard-analysis/1.9/analysis/outputs/xoa-output-understanding-outputs)
from a single record. Keep `instrument_sn`, `instrument_sw_version`,
`analysis_sw_version`, `experiment_uuid`, `analysis_uuid` and `calibration_uuid`.
Only distinct canonical lowercase UUIDs and dotted numeric version strings are
supported. Instrument and analysis versions have different meanings. This
projection has only been exercised with fictional metadata.
