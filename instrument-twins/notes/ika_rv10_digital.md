# IKA RV 10 digital V-C speed readback

Hall id: ika-rv-10

The hall model groups RV 10 variants. This adapter covers the RV 10 digital V-C
drive and requires the caller to confirm that model. `Backend.speed()` reads
actual rotation speed with `IN_PV_4` over RS 232 at 9600 bit/s, 7 data bits, even
parity, 1 stop bit and no flow control. It sends one query with the manual's
blank/CR/blank/LF terminator. [IKA operating instructions, printed p. 15](https://www.artisantg.com/info/ika_rv_10_digital_v_c_manual.pdf#page=16) ·
[Exact-model technical data](https://www.ika.com/en/Products-LabEq/Rotary-Evaporators-pg35/RV-10-digital-V-C-10004802/Technical-Data-cptd.html)

The manual specifies the query and framing. The pinned PyLabware driver reads
to CR/LF and parses an integer after removing two suffix characters. The twin
exercises a numeric payload with the manual framing and a CR/LF payload with a
synthetic channel-4 suffix. A unit capture is needed to establish the actual
reply bytes and firmware compatibility. RPM payloads outside 0 to 280 are
rejected. The twin models readback and communication faults only.
[Pinned PyLabware implementation](https://github.com/croningp/pylabware/blob/fbf287c7866ad3ac1e1a3bc44845035b8ae4a7b9/PyLabware/devices/ika_rv10.py#L19-L120)

```sh
python3 -I -B run.py test test_ika_rv10_digital
python3 -I -B run.py demo ika_rv10_digital --family moving
python3 -I -B run.py demo ika_rv10_digital --family wrong_channel
python3 -I -B run.py baseline --env ika_rv10_digital --n 16
```

The scripted control resolved 96 synthetic episodes with 32 verified readings
and 64 justified holds. The [scorecard](../scorecard/ika_rv10_digital.md) includes
the blind and always-hold controls.

For an operator-supervised bench check, record the nameplate, firmware, port
settings and raw reply. Disconnect other clients. Pass the already opened port
with a finite write timeout to `Backend(VirtualComTransport(port), model="RV 10
digital V-C").speed()`, using `VirtualComTransport` from
`expansion.circulators.driver`. Check the stopped reading and compare the reading
from an operator-set stable speed with a calibrated external tachometer. Record
the reference uncertainty and acceptance tolerance before taking measurements.
Restore a synchronized connection after a failed read. Hardware validation is
pending.
