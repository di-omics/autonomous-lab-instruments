# Spectrometer identity from exported mzML metadata

**Evidence level.** Offline file parser. Eleven exact models have an identity term in [PSI-MS 4.2.23](https://github.com/HUPO-PSI/psi-ms-CV/blob/9792c02bf015a07cc23d54b05b5ca82ca53b950a/psi-ms.obo). The [mzML 1.1 schema](https://github.com/HUPO-PSI/mzML/blob/47c499dad822c63e86c0c2d030ccfffa9f6c28f5/schema/schema_1.1/mzML1.1.1.xsd#L523-L573) defines the run's default instrument reference and timestamp. The [instrument configuration](https://github.com/HUPO-PSI/mzML/blob/47c499dad822c63e86c0c2d030ccfffa9f6c28f5/schema/schema_1.1/mzML1.1.1.xsd#L360-L378) carries model and serial terms.

The [parser](../drivers/readbacks/spectrum_metadata.py) checks a declaration in a supplied export. A matching header says nothing about acquisition success, file completeness, authenticity, or per-scan overrides. No host exports have been tested. No vendor export capability, device control, or hardware measurement is established by these vocabulary terms. Keep the Hall's existing interface status and qualification blockers.

| Hall ID | Required PSI-MS model accession |
| --- | --- |
| agilent-6470b-triple-quadrupole-lc-ms | MS:1000936 |
| agilent-6495c-triple-quadrupole-lc-ms | MS:1000937 |
| agilent-6546-lc-q-tof | MS:1003536 |
| bruker-rapiflex-maldi-pharmapulse | MS:1003474 |
| bruker-timstof-pro-2 | MS:1003230 |
| sciex-triple-quad-6500 | MS:1002595 (6500+) |
| sciex-triple-quad-7500 | MS:1003144 |
| sciex-zenotof-7600 | MS:1003293 |
| shimadzu-lcms-2050 | MS:1003563 |
| waters-acquity-qda-mass-detector | MS:1003505 |
| waters-xevo-tq-xs | MS:1002730 |

## Local check

Call `drivers.readbacks.spectrum_metadata.read_identity(prefix, *, hall_id, expected_serial, expected_run, earliest, latest)` with a local metadata prefix ending at the opening run tag. Supply the serial, run ID and inclusive offset-aware datetime window from the independent host record. The return fields are `hall_id`, `model_accession`, `started_utc` and `scope=mzml_default_instrument_header`. Errors raise `core.ProtocolError`. The result excludes raw unit, run and sample identifiers.

The parser accepts up to 2 MiB of uncompressed mzML 1.1 bytes, including the indexed wrapper. It stops at the opening run tag. It checks the default configuration by ID and resolves direct terms and one level of referenced parameter groups. Required fields are the exact preferred model name and accession, instrument serial number (MS:1000529), run ID and start timestamp with a zone offset and up to six fractional digits. This strict profile permits the customization term and rejects other additional configuration-level CV terms. A valid export outside the profile can therefore be held for review. This is a partial header check, without full XSD validation.

Run `python3 -B -m unittest -v tests.test_spectrum_metadata` for the generated metadata fixtures. For the first site check, ask an operator to compare an approved, inert-reference export header with its independent unit and run record locally. Confirm whether the existing export preserves the exact model, serial, and timestamp. Record incompatible exports as unresolved. Retain only approved, de-identified evidence.
