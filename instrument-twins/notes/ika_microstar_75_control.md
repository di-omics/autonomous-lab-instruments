# IKA MICROSTAR 7.5 control

Hall ID: `ika-microstar-7-5-control`

The adapter reads current speed over the documented USB virtual COM connection. The
manual gives the request and terminator bytes. The exact-model reply payload still
needs a physical capture. The parser and synthetic fixtures cover untagged and
channel-4-tagged readings, including the reply style seen in related IKA NAMUR
implementations. The instrument variant and port settings are selected by the host.
[Operating instructions, pp. 32 to 35](https://web.archive.org/web/20250906041233/https://chemglass.com/download/GetManual/1837#page=17) ·
[IKA technical data](https://www.ika.com/en/Products-LabEq/Overhead-Stirrers-pg187/MICROSTAR-75-control-25001984/Technical-Data-cptd.html)

```sh
python3 -I -B run.py test test_ika_microstar_75_control
python3 -I -B run.py demo ika_microstar_75_control --family moving
python3 -I -B run.py demo ika_microstar_75_control --family incomplete_frame --split heldout
python3 -I -B run.py baseline --env ika_microstar_75_control --n 32
```

The scripted policy reported 64 valid simulated readings and held correctly on
192 fault cases across the ordinary and incomplete-frame suites. The 256 episodes
repeat eight fixture families across seeds. [Synthetic scorecard](../scorecard/ika_microstar_75_control.md)

For a host check, record the exact model and firmware. Have the operator open the
documented virtual COM connection with a finite write timeout and with other clients
disconnected. Run `Backend(VirtualComTransport(port)).speed()`, using
`VirtualComTransport` from `expansion.circulators.driver`. Capture the exact reply
and compare it to the display with the motor stopped and at one normal operator-set
speed once it stabilizes. Use a calibrated tachometer if measuring rotation accuracy.
Freeze the accuracy tolerance and reference uncertainty before the check.
The adapter sends only the speed query. After a failed exchange, restore a
synchronized connection before sending another request.
