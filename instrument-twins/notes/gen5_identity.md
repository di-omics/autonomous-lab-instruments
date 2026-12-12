# BioTek read-only SDK checks

The two adapters use different SDKs. The host owns the selected connection and confirms the installed model. This software never launches Gen5, switches devices, acquires data, moves the tray or starts an experiment. No physical device or licensed software was used in the tests.

## Cytation 5 and related PyLabRobot readers

`await drivers.readbacks.gen5_identity.read_biotek_serial(reader, hall_id=hall_id, expected_serial=label)` checks the SDK class and requests the connected reader's serial. Enter the unit label as a string, preserving leading zeros. The local policy accepts 1 through 32 ASCII digits. A mismatch, missing response or SDK exception aborts the check. A serial match alone cannot establish optical quality or a hardware model independently of the inventory.

The pinned [reader interface](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/agilent/biotek/_reader.py#L252-L261) implements a fresh serial request. Using its last stored value would allow a stale match. The SDK may [close its transport on failure](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/agilent/biotek/_reader.py#L56-L79). Use an idle, host-approved session. The adapter does not reconnect.

| Hall ID | Exact class at the reviewed source revision |
| --- | --- |
| `agilent-cytation-5` | [Cytation5](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/agilent/biotek/cytation/cytation5.py#L12) |
| `agilent-biotek-cytation-1-cell-imaging-multi-mode-reader` | [Cytation1](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/agilent/biotek/cytation/cytation1.py#L6) |
| `agilent-synergy-h1` | [SynergyH1](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/agilent/biotek/synergy/synergy_h1.py#L19) |
| `agilent-synergy-ht` | [SynergyHT](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/agilent/biotek/synergy_ht.py#L16) |

The [Cytation base](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/agilent/biotek/cytation/base.py#L13) and Synergy H1 inherit [BioTekPlateReaderDriver](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/agilent/biotek/plate_reader_base.py#L26). Synergy HT inherits the reader interface directly. A matching SDK class path establishes support in the named source, subject to host verification of installed version and firmware.

## Epoch 2 status through Gen5

`drivers.readbacks.gen5_identity.read_epoch2_status(application, host_confirmed_hall_id="agilent-biotek-epoch-2")` calls only `GetReaderStatus()` on the already selected Gen5 application. [AD-SDL's Epoch 2 integration](https://github.com/AD-SDL/epoch2_module/blob/8d4263fe2e82f70e222cf1c16fd359c2c9f52bc1/src/epoch2_interface.py#L23-L65) documents this method and its return codes. Zero means ready. Negative one through negative three mean busy, communication unavailable and unconfigured respectively. Positive 16-bit values are reader errors. The return value carries no unit identity, so every result explicitly marks the host as the identity source.

The [Agilent guide](https://www.agilent.com/cs/library/usermanuals/public/D0003471_BioTek_Reader_DeviceGuide_RevD.pdf) describes VWorks diagnostics. A [separate Cytation 5 wrapper](https://github.com/AccelerationConsortium/North-Cytation/blob/ea6ed661f6aed717d4bd8ef7deafb08c99cf83dd/biotek_new.py#L143-L155) relies on a different library. Neither reference establishes a direct Gen5 COM serial-number contract for Cytation 5. A site offering only Gen5 on this model still needs a vendor-supported read method or operator-observed export.

## Checks

Run `python3 -m unittest discover -s tests -p test_gen5_identity.py -v` from the checkout. The synthetic SDK checks cover exact model binding, rejection of stale and mismatched data, unsupported inputs, errors and cancellation. For physical qualification compare the reader serial to the unit label or the Epoch 2 status to a contemporaneous operator observation. Record host time, installed software and firmware, raw result and discrepancies privately. The adapter timestamp describes the end of the host read.
