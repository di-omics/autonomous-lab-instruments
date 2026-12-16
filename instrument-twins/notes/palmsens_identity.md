# PalmSens SDK serial check

The adapter compares one serial reported by an already-connected, synchronous PyPalmSens `InstrumentManager` with an independent host record. It does not discover devices, connect, start work, send arbitrary commands or close sessions. A match verifies the SDK value against the supplied record. The host establishes the exact model and installed firmware. No live hardware behavior has been verified.

## Supported models

The [PyPalmSens 1.11.0 compatibility table](https://dev.palmsens.com/python/1.11.0/_attachments/installation/#compatible-devices-and-firmware) lists all nine instrument models and their minimum firmware versions. This readback does not query firmware. The host must confirm the version and the appropriate vendor runtime and transport dependencies before selecting a handle.

| Host-confirmed model | Minimum firmware | Scope of comparison |
| --- | --- | --- |
| EmStat4R | 1.307 | Instrument serial |
| EmStat4S | 1.307 | Instrument serial |
| EmStat4X | 1.307 | Instrument serial |
| MultiEmStat4 | 1.307 | Selected channel handle only |
| MultiPalmSens4 | 1.7 | Selected channel handle only |
| Nexus | 1.100 | Instrument serial |
| PalmSens3 | 2.8 | Instrument serial |
| PalmSens4 | 1.7 | Instrument serial |
| Sensit BT | 1.601 | Instrument serial |

## Inputs and interpretation

Call `read_identity(handle, hall_id=key, host_confirmed_hall_id=host_id, expected_model=model, expected_device_id=device_id, expected_serial=serial, expected_channel=channel)`. An existing registered binding supplies `hall_id` automatically. Take the identity fields from a trusted host inventory. The returned receipt omits the device ID and serial.

- Use the exact host model string in the table. The SDK display name can be ambiguous. A serial alone cannot establish the model.
- For a single instrument, omit `expected_channel`. The SDK must expose channel `-1`. For grouped equipment, provide the nonnegative channel index and the serial expected for that channel's handle. The check does not establish that serials are unique across channels or identify the chassis.
- The [vendor's Instrument and InstrumentManager reference](https://dev.palmsens.com/python/1.11.0/_attachments/reference/instrument/) documents the device ID and channel, `is_connected()` and `get_instrument_serial()`. The implementation reads a communication object property, so a successful lookup does not prove a fresh round trip to the device. An absent session, changed selection, missing serial, timeout or mismatch fails the check. Keep the host session exclusive throughout.

## Reproduction

The [PyPalmSens 1.11.0 wheel](https://pypi.org/project/pypalmsens/1.11.0/#files) requires Python 3.10 or newer. The reviewed wheel was `pypalmsens-1.11.0-py3-none-any.whl`, SHA-256 `437e3bb16608e1cfd951ec8ec810483f6eaee98ff037a411986c77d8e1224028`. Static source inspection confirmed the synchronous manager class and both no-argument methods in `pypalmsens/_instruments/instrument_manager.py`. The vendor package was neither installed nor executed for these tests.

Run `python3 -B -m unittest tests.test_palmsens_identity` from the `instrument-twins` folder. The standard-library fixtures simulate all 9 IDs and failure conditions. A future host check still needs independent model, firmware, connection and serial evidence.
