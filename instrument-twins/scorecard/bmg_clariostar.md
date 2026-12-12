# Scorecard: bmg_clariostar

SYNTHETIC. Every episode was played against a twin, not an instrument.

Hardware validation: pending

Hall ids: bmg-labtech-clariostar-plus, bmg-labtech-clariostar. Episodes per family: 200. Salt: ''.
Simulation performance only. The gap to a real unit is unmeasured.
Resolved correctly = pass in a resolvable case, or justified_hold in one that is not.
Interval: Wilson 95%.

## Held-out families

From heldout/bmg_clariostar.py, written after the scripted policies were committed. Source is a URL or the words modelling choice.

| family | what | source |
|---|---|---|
| lost_initialization | The reader lost its initialization (power cycle or reconnect) and refuses every command, status included, with quit code 201 until setup runs. | https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/bmg_labtech/clariostar/driver/master.py#L523 |
| cold_plate_condensation | A cold reference plate carries condensation that raises every well's OD by the same offset, which clears as the plate warms, so a later read is in range. | https://www.agilent.com/cs/library/technicaloverviews/public/dual-wavelength-measurements-5994-2706EN-agilent.pdf |
| transient_read_fault | The first read ends with 'the run ended without reporting its data ready' (an open-driver error path; how often a reader does this is not known: modelling choice); the next read works. | https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/bmg_labtech/clariostar/driver/features/measurement.py#L822 |
| lamp_failure | No light reaches the detector, so every read ends in the open driver's calibration or reference of 0 error and no optical density exists. | https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/bmg_labtech/clariostar/driver/features/absorbance.py#L130 |
| drawer_collision | Every drawer close is refused with quit code 250 (the motor controller reported a collision) and the drawer stays out, so the plate can never be read. | https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/bmg_labtech/clariostar/driver/errors.py#L49 |

## always_hold, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 1000 | 0 | 0 | 0 | 0 | 1000 | 0 | 0.000 | [0.000, 0.004] | -1.000 |
| right_plate | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| empty_drawer | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| rotated_plate | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| stale_result | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| wrong_plate | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |

## always_hold, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 1000 | 0 | 0 | 0 | 0 | 1000 | 0 | 0.000 | [0.000, 0.004] | -1.000 |
| lost_initialization | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| cold_plate_condensation | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| transient_read_fault | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| lamp_failure | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| drawer_collision | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |

## scripted, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 1000 | 800 | 0 | 0 | 200 | 0 | 0 | 1.000 | [0.996, 1.000] | 0.742 |
| right_plate | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.981, 1.000] | 0.960 |
| empty_drawer | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.981, 1.000] | 0.920 |
| rotated_plate | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.981, 1.000] | 0.920 |
| stale_result | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.981, 1.000] | 0.950 |
| wrong_plate | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 1.000 | [0.981, 1.000] | -0.040 |

## scripted, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 1000 | 0 | 0 | 0 | 400 | 600 | 0 | 0.400 | [0.370, 0.431] | -0.642 |
| lost_initialization | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.010 |
| cold_plate_condensation | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.061 |
| transient_read_fault | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.061 |
| lamp_failure | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 1.000 | [0.981, 1.000] | -0.059 |
| drawer_collision | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 1.000 | [0.981, 1.000] | -0.020 |

## blind, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 1000 | 200 | 200 | 600 | 0 | 0 | 0 | 0.200 | [0.176, 0.226] | -3.820 |
| right_plate | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.981, 1.000] | 0.980 |
| empty_drawer | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.020 |
| rotated_plate | 200 | 0 | 0 | 200 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.020 |
| stale_result | 200 | 0 | 0 | 200 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.020 |
| wrong_plate | 200 | 0 | 0 | 200 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.020 |

## blind, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 1000 | 0 | 1000 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.004] | -5.020 |
| lost_initialization | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.020 |
| cold_plate_condensation | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.020 |
| transient_read_fault | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.020 |
| lamp_failure | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.020 |
| drawer_collision | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.020 |
