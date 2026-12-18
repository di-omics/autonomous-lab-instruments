# FreeZone legacy base monitor

[Comparison](../drivers/readbacks/freezone_monitor.py) · [Tests](../tests/test_freezone_monitor.py) · [Labconco 6 Liter Benchtop manual, cover and PDF page 35](https://www.nist.gov/system/files/documents/ncnr/FreezeDryer_Labconco.pdf#page=35)

Only the six codes on the cited cover qualify. The catalog links to Lyo-Works.
This narrow comparison covers an earlier benchtop family. It cannot be used
to infer support for a Lyo-Works controller or any other generation.

The caller must already have confirmed the unit, product code, framing,
line suffix and an isolated copy of the periodic output. No port is opened,
no interval is set and no request is transmitted. One short window may time
out. The check never retries or consumes another application's input.

Only one complete base message with both required integer fields and the
documented absent accessory markers is accepted. The suffix is a separate
host observation because the example shows the message body only. The host
provides the matching display observations in their native integer units.
The adapter compares them exactly and suppresses the values. A different
shape, possible sentinel, extra accessory output, disagreement or timing
failure is insufficient evidence. Numeric limits in the parser describe a
subset of the message grammar. They are not operating or quality limits.

A match cannot establish serial number, firmware, calibration, freshness,
controller readiness or physical performance. The simulated inputs are
fictional. Run `python3 -B -m unittest tests.test_freezone_monitor`.
