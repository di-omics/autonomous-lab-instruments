# FCS 3.1 file identity for Sony and Attune CytPix

[Reader](../drivers/readbacks/optical_export.py) · [Offline tests](../tests/test_optical_export.py) · [Shared FCS metadata parser](../drivers/readbacks/fcs_identity.py)

The reader checks the declared model and serial on an existing FCS 3.1 export. It never opens a device or decodes event records. A match says only that two metadata fields agree with the host-confirmed model and an independently supplied serial. It establishes neither run identity nor hardware performance.

## Evidence and limits

The sources below document FCS 3.1 output. They do not guarantee that any particular export contains these literal labels or serial numbers. The [FCS 3.1 specification, pages 10 and 14](https://flowcytometry.gwu.edu/sites/g/files/zaskib311/files/2021-11/Data%20File%20Standard%20for%20Flow%20Cytometry%281%29.pdf#page=10) makes `$CYT` and `$CYTSN` optional. This reader requires both.

| Catalog ID | Exact accepted `$CYT` values | Format evidence |
| --- | --- | --- |
| `sony-biotechnology-sh800s` | `SH800S` | [Sony SH800S brochure, PDF page 2](https://stagingv2.sonybiotechnology.com/wordpress/wp-content/uploads/2017/08/April_SH800S_Cell_Sorter_4rsweb.pdf#page=2) |
| `sony-biotechnology-id7000` | `ID7000` | [Sony ID7000 output formats](https://www.sony.co.jp/Products/LifeScience/lineup/products/id7000/) |
| `thermo-fisher-scientific-attune-cytpix` | `Attune CytPix Flow Cytometer` | [Thermo Fisher system specifications, page 4](https://assets.thermofisher.com/TFS-Assets/BID/Reference-Materials/attune-flow-cytometer-systems-specifications.pdf#page=4) |
| `sony-biotechnology-ma900` | `MA900`, `LE-MA900`, `LE-MA900FP` | [Sony MA900 operator guide, page 86](https://www.rockefeller.edu/fcrc/uploads/www.rockefeller.edu/sites/147/2021/01/Sony_MA900_Operators_Guide_EN_Rev02.pdf#page=86) |

The [OpenReadout format reference](https://openreadout.github.io/openreadout/formats/fcs.html) recognizes `MA900` and `LE-MA900`. A [public user report](https://www.reddit.com/r/flowcytometry/comments/1kh6opl/) includes `LE-MA900FP`. The three newer model labels are synthetic acceptance criteria pending approved sample headers.

The check fails on missing fields, duplicate keywords, serial mismatches and any alternative model name. It preserves leading zeros. An `SH800` label cannot match `SH800S`. Neither `Attune` nor `Attune NxT Flow Cytometer` can match CytPix. The separate [NxT reader](fcs_identity.md) has its own requirements.

## Contract

Pass approved bytes from the start of the export through the end of primary TEXT, preserving offsets. The TEXT start and length each have a limit of 1 MiB. No additional segments are needed. Only the fixed header and primary TEXT are inspected, even when trailing bytes are supplied. Supplemental TEXT and additional datasets are outside scope. The parser does not verify file completeness or authenticity. Do not place source files, labels or private metadata in the repository.

The call is `read_identity(data, hall_id=key, host_confirmed_hall_id=key, expected_serial=unit)`. The caller supplies an independently confirmed key and unit. A success receipt includes no serial, free text or payload, and records `hardware_verified=False`. Fixtures are synthetic. No host export or installed unit was validated.

Run `python3 -B -m unittest tests.test_optical_export tests.test_fcs_identity tests.test_check_identity` from the instrument-twins directory. The [offline CLI](../README.md#offline-metadata-checks) accepts the exact catalog IDs above.
