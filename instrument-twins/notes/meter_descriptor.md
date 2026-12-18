# SevenExcellence USB identity

[Readback](../drivers/readbacks/meter_descriptor.py) · [Synthetic tests](../tests/test_meter_descriptor.py) · [Separate offline XML check](sevenexcellence.md)

A host must already have identified its S470 and confirmed the USB profile, serial text, language and descriptor release independently. The [S470 specification](https://www.mt.com/us/en/home/phased_out_products/Laboratory_Analytics_Browse/pH-meter/pH-meters/S470-Meter.html) lists USB. The [community reader](https://github.com/JeroenvO/mt-sevenexcellence-python/blob/75684d2cf82beec66f4e71cdbad3628114f2c201/db_mt7.py#L1-L3) gives a SevenExcellence family VID and PID. Neither source establishes that every S470 has those identifiers or a USB serial matching the unit label. Missing support blocks this comparison.

On an existing exclusive PyUSB session, check the selected bus, address and device identity before and after two standard input requests. The [device descriptor](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/usbspec/ns-usbspec-_usb_device_descriptor) must match the prior revision and reference a distinct nonzero serial string. Only an exact match to the independent serial is accepted. The receipt omits the serial. The revision is the four packed decimal digits of `bcdDevice`. It cannot establish a firmware version, device readiness or measurement accuracy.

The [shared descriptor reader](../drivers/readbacks/_usb_descriptors.py) has no discovery, configuration, endpoint polling, vendor request or write operation. The assumed language and fixture revisions are synthetic. A change or an expired session requires separate review. A [saved file](sevenexcellence.md) remains accessible via `BackendRegistry.export` even when no device is available. It cannot satisfy the USB check.

Run `python3 -B -m unittest tests.test_meter_descriptor tests.test_controller_identity` from the instrument-twins directory. With PyUSB 1.3.1 installed the tests also exercise its Device class over an in-memory backend. No meters were accessed.
