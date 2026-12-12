# KEYENCE SR-1000

Hall id: keyence-sr-1000

This slice reads the firmware version through the documented ASCII command channel on an exact SR-1000. It supports the three request and reply framing combinations specified in the manual. Use an authorized, preconfigured, single-reader command connection. A model mismatch, malformed response, or timeout requires a fresh connection. The synthetic fixture uses an example version string.

Run the offline tests with `python3 -I run.py test test_keyence_sr_1000`. The qualification check on a real unit would compare the adapter result with the version shown by the vendor software on the same reader. This is an identity readback with physical verification pending.

[Exact model](https://www.keyence.com/products/barcode/barcode-readers/sr-1000/models/sr-1000/) · [KEYENCE User's Manual mirror, command framing](https://data.spangler-automation.org/GERMAN/OPERATING-INSTRUCTIONS/Keyence/KEYE.T.SR-1000.pdf#page=54) · [Firmware query](https://data.spangler-automation.org/GERMAN/OPERATING-INSTRUCTIONS/Keyence/KEYE.T.SR-1000.pdf#page=55)
