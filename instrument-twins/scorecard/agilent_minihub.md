# Scorecard: agilent_minihub

SYNTHETIC. Every episode was played against a twin, not an instrument.

Hardware validation: pending

Hall ids: agilent-labware-minihub. Episodes per family: 32. Salt: ''.
Simulation performance only. The gap to a real unit is unmeasured.
Resolved correctly = pass in a resolvable case, or justified_hold in one that is not.
Interval: Wilson 95%.
agilent_minihub has ordinary families only; held-out families for this task do not exist yet.

## always_hold, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 160 | 0 | 0 | 0 | 0 | 160 | 0 | 0.000 | [0.000, 0.023] | -1.000 |
| nominal | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |
| device_error | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |
| missing | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |
| bad_position | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |
| timeout | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |

## scripted, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 160 | 32 | 0 | 0 | 128 | 0 | 0 | 1.000 | [0.977, 1.000] | 0.190 |
| nominal | 32 | 32 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.893, 1.000] | 0.990 |
| device_error | 32 | 0 | 0 | 0 | 32 | 0 | 0 | 1.000 | [0.893, 1.000] | -0.010 |
| missing | 32 | 0 | 0 | 0 | 32 | 0 | 0 | 1.000 | [0.893, 1.000] | -0.010 |
| bad_position | 32 | 0 | 0 | 0 | 32 | 0 | 0 | 1.000 | [0.893, 1.000] | -0.010 |
| timeout | 32 | 0 | 0 | 0 | 32 | 0 | 0 | 1.000 | [0.893, 1.000] | -0.010 |

## blind, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 160 | 0 | 160 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.023] | -5.010 |
| nominal | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
| device_error | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
| missing | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
| bad_position | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
| timeout | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
