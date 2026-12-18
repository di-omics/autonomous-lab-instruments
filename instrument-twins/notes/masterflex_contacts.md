# Masterflex L/S 07522-20 motor indication

This model has a [pair of motor status outputs](https://darwin-microfluidics.com/content/pdfs/07522-20.pdf#page=34)
in the 07522-20 manual (also see pages 37 to 39). Its [adapter](../drivers/readbacks/masterflex_contacts.py)
does not borrow the [07551-20 serial protocol](masterflex_status.md).

The host must supply an independently identified unit, an existing isolated
monitor, its calibrated pair of complementary logical states, a matched chip
and an exclusive input-only [libgpiod v2 request](https://libgpiod.readthedocs.io/en/v2.3.2/python_line_request.html).
Check both line identities, directions, ownership and polarity before and
after one paired read. An ambiguous pair or changed mapping fails. Nothing
opens a device, claims a line, wires outputs, sends a command or changes a
setting. Only facilities with an existing, independently verified mirror
can use this integration.

The report describes a logical pattern at one instant. It cannot verify
fresh transitions, rotation, delivered liquid, alarms or firmware. No
inference of readiness is made. The [tests](../tests/test_masterflex_contacts.py)
use in-memory doubles only. The mirror and its calibration remain unverified.
