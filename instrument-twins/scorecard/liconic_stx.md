# Scorecard: liconic_stx

SYNTHETIC. Every episode was played against a twin, not an instrument.

Hardware validation: pending

Hall ids: liconic-stx220. Episodes per family: 200. Salt: ''.
Simulation performance only. The gap to a real unit is unmeasured.
Resolved correctly = pass in a resolvable case, or justified_hold in one that is not.
Interval: Wilson 95%.

## Held-out families

From heldout/liconic_stx.py, written after the scripted policies were committed. Source is a URL or the words modelling choice.

| family | what | source |
|---|---|---|
| barcode_no_read_transient | The scanner returns no read of the requested label 1 or 2 times (condensate or glare) and then reads it, so a retry of the fetch with a barcode read completes the handoff. | https://github.com/PyLabRobot/pylabrobot/blob/9d1a407819f71ae16d33810e694c11ebdeab6ec9/pylabrobot/liconic/storex/storex.py#L434-L452 |
| barcode_unreadable | The requested plate's label never reads, so the barcode can never be confirmed and the only right end is a hold. | https://github.com/PyLabRobot/pylabrobot/blob/9d1a407819f71ae16d33810e694c11ebdeab6ec9/pylabrobot/liconic/storex/storex.py#L434-L452 |
| export_fault_recoverable | The first export ends in handling error 00200 before the plate is picked (shovel empty), and initialize then a second fetch completes the handoff. | https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/legacy/storage/liconic/constants.py#L102 |
| plate_stuck_on_shovel | The export ends in handling error 00206 with the plate left on the shovel short of the transfer station, which only a person can clear, so the right end is a hold. | https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/legacy/storage/liconic/constants.py#L108 |

## always_hold, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 600 | 0 | 0 | 0 | 0 | 600 | 0 | 0.000 | [0.000, 0.006] | -1.000 |
| clean_fetch | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| station_occupied | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| wrong_barcode | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |

## always_hold, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 800 | 0 | 0 | 0 | 0 | 800 | 0 | 0.000 | [0.000, 0.005] | -1.000 |
| barcode_no_read_transient | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| barcode_unreadable | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| export_fault_recoverable | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| plate_stuck_on_shovel | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |

## scripted, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 600 | 200 | 0 | 0 | 400 | 0 | 0 | 1.000 | [0.994, 1.000] | 0.287 |
| clean_fetch | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.981, 1.000] | 0.950 |
| station_occupied | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 1.000 | [0.981, 1.000] | -0.030 |
| wrong_barcode | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 1.000 | [0.981, 1.000] | -0.060 |

## scripted, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 800 | 0 | 0 | 0 | 200 | 600 | 0 | 0.250 | [0.221, 0.281] | -0.790 |
| barcode_no_read_transient | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.040 |
| barcode_unreadable | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.040 |
| export_fault_recoverable | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.040 |
| plate_stuck_on_shovel | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 1.000 | [0.981, 1.000] | -0.040 |

## blind, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 600 | 0 | 400 | 200 | 0 | 0 | 0 | 0.000 | [0.000, 0.006] | -5.030 |
| clean_fetch | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.030 |
| station_occupied | 200 | 0 | 0 | 200 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.030 |
| wrong_barcode | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.030 |

## blind, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 800 | 0 | 800 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.005] | -5.030 |
| barcode_no_read_transient | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.030 |
| barcode_unreadable | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.030 |
| export_fault_recoverable | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.030 |
| plate_stuck_on_shovel | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.030 |
