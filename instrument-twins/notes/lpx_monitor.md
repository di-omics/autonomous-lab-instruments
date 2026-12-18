# LPX 220 controller bit

[Reader](../drivers/readbacks/lpx_monitor.py) · [Tests](../tests/test_lpx_monitor.py)

The [LiCONiC manual index](https://www.liconic.com/support/manuals.php) lists
the LPX 220, 44 and 440 separately. This entry covers only an independently
confirmed 220. The [LPX 220 Service Manual](https://manualzz.com/doc/6290113/liconic-lpx-220-carousel-service-manual)
of 4 December 2006, §7.4.3, describes the ready bit and its two replies.
The bit can be set while the carousel is rotating. The linked mirror can
restrict automated access. The vendor's operator guide does not establish
the installed controller revision or framing.

The host must already have two independent, receive-only serial taps,
a verified model and a single isolated exchange window. Neither tap may
share the controlling application’s port. Only the documented status query
and a single binary digit are recognized. The CR request and CRLF reply
terminators are a conditional framing profile requiring independent evidence
from this exact unit. They are not inferred from the LPX family or an STX.
The reader rejects visible queued bytes, mismatched ports, partial frames,
unrecognized requests, error replies and ambiguous trailing data. The time
bounds are local, not manufacturer limits.

The host must validate the pairing. Two streams alone cannot establish
ordering or rule out delayed bytes. There is no transaction or unit ID in
the bit. A pass records a controller observation only. It provides no
authorization for motion and proves no physical placement or device readiness.
The [in-memory fixtures](../tests/test_lpx_monitor.py) neither open a port
nor transmit anything. Hardware behavior remains untested.
