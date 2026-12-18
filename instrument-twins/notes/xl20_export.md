# XL20 saved output

[Reader](../drivers/readbacks/xl20_export.py) · [Synthetic checks](../tests/test_xl20_export.py) · [Community format reference](https://github.com/helixyte/TheLMA/blob/ac330a0005da4fea2f1387da9ff9938611ad1481/thelma/tools/parsers/tubehandler.py#L14-L32)

The reference describes a 13-field, headerless output format. This reader accepts a strict subset for a single deidentified record. A separate host ticket provides the job and step as text, an unambiguous local timestamp, two distinct rack IDs with positions, a label, and a digest of the redacted bytes. Preserve leading zeroes. Only the two measurement columns may be cleared for redaction. Leave the error field intact. Any reported error, missing label, mismatch, extra line or ambiguity rejects the comparison.

The source represents two-digit years. This profile limits full reference dates to 2000 through 2068 and excludes ambiguous clock transitions. The caller must resolve the time zone and independently verify the source, format and redaction. The output omits identifiers and measurement fields. A match concerns one saved record only. It cannot establish device identity, location, freshness or a successful physical transfer.

The XL20 remains outside the device-facing total. Run `python3 -B -m unittest tests.test_xl20_export tests.test_result_routes` from the instrument-twins directory. Fixtures use fictional values only.
