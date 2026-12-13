# Harvard Apparatus version and serial checks

[Adapter](../drivers/readbacks/harvard_identity.py) | [Synthetic checks](../tests/test_harvard_identity.py)

The [PHD ULTRA manual, page 89](https://acmerevival.com/wp-content/uploads/2021/06/Harvard-Apparatus-PHD-Ultra-Syringe-PumpUserManual.pdf#page=89)
and [Pump 11 Elite manual, page 54](https://olivier.jossoud.pages.in2p3.fr/humgen/_downloads/cb4f27221e95330a6b855639a1d83dad/users_manual_5420-002REV1.0.pdf#page=54)
document different model tokens and firmware formats in the short version replies.
The adapter accepts three firmware components for the PHD ULTRA and four for
the Pump 11 Elite. It checks the full version reply against the short reply
and an independently recorded unit serial. The receipt omits the serial and device ID.

Each single-use session requires an exclusive, synchronized,
[pySerial-compatible port](https://pyserial.readthedocs.io/en/latest/pyserial_api.html#serial.Serial.read_until)
with finite timeouts and software flow control off. The host must confirm an
idle, standalone unit at address zero with echo and polling off. The adapter
supports only the documented unprefixed idle replies, including a six-digit
serial prefixed with C and an eight-digit device ID. Other firmware layouts,
chained devices, pending input, unsolicited prompts and mismatches are rejected.
The adapter sends only two version queries. It never opens the connection,
resets the device, changes a setting, retries or requests motion.

The [Pump 11 Elite communication conventions](https://olivier.jossoud.pages.in2p3.fr/humgen/_downloads/cb4f27221e95330a6b855639a1d83dad/users_manual_5420-002REV1.0.pdf#page=51)
and [PHD ULTRA pump chain documentation](https://acmerevival.com/wp-content/uploads/2021/06/Harvard-Apparatus-PHD-Ultra-Syringe-PumpUserManual.pdf#page=83)
describe addressing and prompts. A delayed but valid reply from the same unit
could still be stale. The serial check does not establish freshness, readiness,
or physical performance. The tested frames are synthetic. A host must compare
their exact unit, firmware and raw framing before relying on this readback.

Run `python3 -B -m unittest tests.test_harvard_identity` from instrument-twins.
