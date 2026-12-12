# Opentrons Temperature Module GEN2

Hall ID: `opentrons-temperature-module`

The adapter queries the module's reported current temperature and target in
Celsius. It uses the documented TempDeck USB virtual serial interface. This
scope covers hardware identified as GEN2 by its operator. The backend never
sends heating, cooling or motion commands.

The wire twin is a source-backed response fixture. It has idle and
target-present readings and injected malformed, missing and late replies. The
three decimal places are wire precision. Physical thermal accuracy, ramping,
and the relationship between the sensor and a loaded plate remain unmeasured.
[GEN2 operating manual](https://docs.opentrons.com/temperature-module/) ·
[Pinned host driver](https://github.com/Opentrons/opentrons/blob/cb3227a0901b52ef7c737ffb530ec492110332c5/api/src/opentrons/drivers/temp_deck/driver.py#L33-L66) ·
[Pinned firmware](https://github.com/Opentrons/opentrons-modules/blob/a7ce71d74b6d6c19e79ecd82bf3fad7231b736ee/arduino-modules/temp-deck/temp-deck-arduino/gcode.cpp#L97-L109)

```sh
python3 -I -B run.py test test_opentrons_temp_gen2
python3 -I -B run.py demo opentrons_temp_gen2 --family idle
python3 -I -B run.py demo opentrons_temp_gen2 --split heldout --family incomplete_ack
python3 -I -B run.py baseline --env opentrons_temp_gen2 --n 32
```

The scripted reference completed 64 nominal readings and correctly held in 160
fault cases. These 224 synthetic episodes vary seeds across seven fixture
families. [Synthetic scorecard](../scorecard/opentrons_temp_gen2.md)

For hardware qualification, have the host confirm the exact module label,
firmware and a supported, dedicated port. Use USB serial at 115200 baud on an
operator-managed standalone connection with one USB client. Use the vendor
readout route when the robot controller owns the interface. The existing
`expansion.circulators.driver.VirtualComTransport` can wrap an open pySerial port
with a finite write timeout. Capture one complete reply with the module idle and
record the matching surface temperature indication and timestamp. If evaluating
temperature accuracy, use a comparable calibrated surface reference under an
agreed tolerance and record its placement and uncertainty. Keep the raw frame
with the model and firmware record. Reestablish synchronization after a missing
or invalid reply before trying again.
