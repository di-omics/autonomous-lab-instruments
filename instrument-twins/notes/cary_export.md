# Agilent Cary 60 export identity

[Reader](../drivers/readbacks/cary_export.py) | [Synthetic tests](../tests/test_cary_export.py) | [Public example files](https://doi.org/10.5281/zenodo.21041480)

The offline reader accepts saved Cary Scan or Scanning Kinetics binary files with the reviewed 5.x layout. The operator independently confirms the model. It returns the catalog ID, declared model, application, software version, identity source and a false hardware verification flag. An export declaration alone cannot identify the installed unit, authenticate a file or validate measurement accuracy.

The [OpenReadout format description](https://openreadout.github.io/openreadout/formats/agilent-cary.html) and its [provenance notes](https://github.com/openreadout/openreadout/blob/main/docs/provenance/agilent-cary.md) document a layout inferred from public files. This is a narrow compatibility check. It walks the length-delimited store chain, requires version 149 in spectrum and baseline stores, skips the numeric arrays and checks exact model declarations and consistent application versions. It does not report specimen names, operator details, method logs or measurements. Auxiliary stores and the terminal four bytes are opaque. The reviewed Scan records also contain an opaque 100-byte trailer.

Each checked store must contain a single canonical model declaration. A second instrument declaration with a different separator is rejected. The Instrument Version field is separate from the model.

## Public file checks

All four CC0 examples from [Zenodo 21041480](https://zenodo.org/records/21041480) were checked in memory after comparison with the deposit's published checksums. All four declared Cary 60 and version 5.0.0.999. Changing the first model declaration in each file to another model of the same string length caused four rejections. These examples informed the implementation. They are development checks without independent site validation.

| Extension | Bytes | Application |
| --- | ---: | --- |
| BSW | 147624 | Scan |
| BSW | 84398 | Scan |
| DSW | 49995 | Scan |
| BSK | 115475 | Scanning Kinetics |

The reader caps input at 8 MiB and 512 stores, with up to 256 text fields of at most 4096 bytes per spectrum or baseline. Other layouts, software versions and vendor variants may be rejected. No files from the public deposit are bundled.

Run `python3 -B -I run.py test test_cary_export` from `instrument-twins` to replay the offline synthetic checks without network access or an SDK.
