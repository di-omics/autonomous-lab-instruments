# TA Instruments TRIOS JSON identity check

**Scope.** The [offline parser](../drivers/readbacks/trios_identity.py) checks a single exported instrument declaration against the host's exact model, serial number and inclusive run window. It cannot identify a device independently, control one, verify the full export or demonstrate that an experiment succeeded. Keep all nine Hall entries in model-match review for device access.

## What the sources establish

- [TA Instruments' TRIOS release notes, page 4](https://www.tainstruments.com/wp-content/uploads/NewFeaturesTRIOS.pdf#page=4) list Discovery DSC 25, 250, 2500, HR 10, 20, 30 and TGA 55, 550, 5500. These nine names match the Hall.
- The vendor's [tadatakit loader](https://github.com/TA-Instruments/tadatakit/blob/b5efbc2e55fde67d492d49a3e396433ab71d4f17/tadatakit/class_generator/schema_loader.py) reads the [published TRIOS JSON schema](https://pypi.org/project/tainstruments-triosdataschema/0.1.17/). The inspected schema SHA-256 is `f3816848510b9d2369529e636598516c5c2711d7e083ff26a707f9b88e159e6d`. Instrument Type is a string without an enumerated code list. SerialNumber and StartTime are optional in the schema and required here.
- The vendor's [JSON-to-XML notebook output](https://github.com/TA-Instruments/tadatakit/blob/b5efbc2e55fde67d492d49a3e396433ab71d4f17/examples/xml.ipynb#L185) shows `DSC2500` as a Type. This is the only exact export token verified in that example. The source JSON itself was unavailable. The [vendor test JSON](https://github.com/TA-Instruments/tadatakit/blob/b5efbc2e55fde67d492d49a3e396433ab71d4f17/tests/test_classes_data/dataset.json) supplies the nested field layout and a seven-digit UTC fractional timestamp. Its unrelated AresG2 type was correctly rejected.
- Literal product labels with or without the word Discovery are accepted conditionally for all nine entries. The other eight have no verified native Type spelling yet. The parser holds on unknown codes, missing identifiers and ambiguous configurations. A host export is needed to check which names actually occur.

## Reproduce

Call `drivers.readbacks.trios_identity.read_identity(payload, *, hall_id, expected_serial, earliest, latest)` with UTF-8 JSON bytes up to 8 MiB and two timezone-aware datetimes. Supply the known unit and run window independently. A local redacted projection can keep just `Schema.Url`, `StartTime`, and `Procedure.Configuration.InstrumentConfigurations` with one `Type` and `SerialNumber`. Use a host-approved, inert reference export. No sample or operator details are required.

The output contains only Hall ID, UTC start, scope and the basis for the type match. Errors raise `core.ProtocolError`. Run `python3 -B -m unittest tests.test_trios_identity` for six offline fixture checks.
