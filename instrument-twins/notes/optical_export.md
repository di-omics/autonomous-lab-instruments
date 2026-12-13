# Sony MA900 export identity

[Reader](../drivers/readbacks/optical_export.py) · [Offline tests](../tests/test_optical_export.py) · [Shared FCS metadata parser](../drivers/readbacks/fcs_identity.py)

The reader checks the declared model and serial on an existing FCS 3.1 export for `sony-biotechnology-ma900`. It never opens a device or decodes event records. A match says only that two metadata fields agree with the expected model and an independently supplied serial. It establishes neither run identity nor hardware performance.

## Evidence and limits

- The [Sony MA900 operator guide, page 86](https://www.rockefeller.edu/fcrc/uploads/www.rockefeller.edu/sites/147/2021/01/Sony_MA900_Operators_Guide_EN_Rev02.pdf#page=86) documents FCS 3.0 and 3.1 exports. This reader accepts only 3.1.
- The [FCS 3.1 specification, pages 6 to 10 and 14](https://flowcytometry.gwu.edu/sites/g/files/zaskib311/files/2021-11/Data%20File%20Standard%20for%20Flow%20Cytometry%281%29.pdf#page=14) defines optional model and serial keywords. Both are required here. The [OpenReadout format reference](https://openreadout.github.io/openreadout/formats/fcs.html) recognizes the exact model names `MA900` and `LE-MA900`. A [public user report](https://www.reddit.com/r/flowcytometry/comments/1kh6opl/) includes the additional model token `LE-MA900FP`. That token is based on a reported header. It is not a vendor guarantee. All three names require a matching independent serial.
- Existing hosts may omit the serial or use different labels. The check fails on missing fields, adjacent model names, duplicate keywords and serial mismatches. It preserves leading zeros. No model is inferred by substring or manufacturer alone.

## Contract

Pass approved bytes from the start of the export through the end of primary TEXT, preserving offsets. The TEXT start and length each have a limit of 1 MiB. No additional segments are needed. Only the fixed header and primary TEXT are inspected, even when trailing bytes are supplied. Supplemental TEXT and additional datasets are outside scope. The parser does not verify file completeness or authenticity. Do not place source files, labels or private metadata in the repository.

The call is `read_identity(data, hall_id=key, host_confirmed_hall_id=key, expected_serial=unit)`. The caller supplies an independently confirmed key and unit. A success receipt includes no serial, free text or payload, and records `hardware_verified=False`. Fixtures are synthetic. No host export or installed unit was validated.

Run `python3 -B -m unittest tests.test_optical_export tests.test_fcs_identity` from the instrument-twins directory.
