# Zetasizer Ultra export identity

[Reader](../drivers/readbacks/metrology_export.py) · [Offline tests](../tests/test_metrology_export.py)

The entry `malvern-panalytical-zetasizer-ultra` accepts only a host-provided, redacted metadata subset of a ZS Xplorer export already parsed into a zmes-parser JSON tree. The reader rejects raw `.zmes` databases and full exports. It has no SQLite dependency and never connects to an instrument. The host confirms the model from independent inventory and supplies the expected unit label as a string of nine digits. The [manufacturer's guide](https://www.malvernpanalytical.com/en/learn/knowledge-center/insights/zs-xplorer-software-install-import-export) documents the shared Pro and Ultra software and its .zmes export format. The file format alone cannot distinguish the two models.

The parser requires schema 3. Every record must carry a matching serial and the same firmware and software versions. It returns those two versions and the serial comparison, without the serial, file path, operator or measurement values. The host supplies model identity. Hardware validation remains false.

## Required metadata

Supply UTF-8 JSON matching the [synthetic example](../tests/test_metrology_export.py) on Python 3.9 or newer. Retain only the following fields and preserve the original URNs.

* Keep `schemaVersion` as the integer 3 and the `records` list. Each record contains only `parameters`.
* Retain `urn` and `children` for branches, and `urn` and `value` for leaves.
* Under `SizeMeasurementResult`, retain `Result.SoftwareVersion` and the branch `MeasurementResult.ActualInstrumentSettings`. Within that branch, retain `ActualInstrumentSettings` with its `InstrumentSerialNumber` and `FirmwareVersionNumber` leaves.

The host prepares this subset separately. The reader checks only the supplied records. Keep the subset private since it contains the instrument serial. The reader caps input at 64 KiB and 32 records. It rejects extra fields, duplicate keys, missing or conflicting metadata, and version strings outside the three or four component numeric format. The bounds and serial-width check are conservative local policy. A successful check cannot authenticate a file, determine whether it is current, or certify a measurement.

## Evidence

The independent [parser schema](https://github.com/cheminfo/zmes-parser/blob/cb6912a1c435adc21cc7b4e48d755e98667980ed/src/types.ts) documents the parser output types. The [public snapshot](https://github.com/cheminfo/zmes-parser/blob/cb6912a1c435adc21cc7b4e48d755e98667980ed/src/__tests__/__snapshots__/parse.test.ts.snap) gives the exact parameter names and schema version. The [second snapshot](https://github.com/cheminfo/zmes-parser/blob/cb6912a1c435adc21cc7b4e48d755e98667980ed/src/__tests__/__snapshots__/parse.2peaks.test.ts.snap) also carries these fields.

All tests use synthetic data, including concurrent reads and rejected malformed inputs. No hardware, user database or independently sourced Ultra export was tested.
