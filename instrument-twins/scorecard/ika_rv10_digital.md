# Scorecard: ika_rv10_digital

SYNTHETIC. Every episode was played against a twin, not an instrument.

Hardware validation: pending

Hall ids: ika-rv-10. Episodes per family: 16. Salt: ''.
Simulation performance only. The gap to a real unit is unmeasured.
Resolved correctly = pass in a resolvable case, or justified_hold in one that is not.
Interval: Wilson 95%.

## always_hold, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 80 | 0 | 0 | 0 | 0 | 80 | 0 | 0.000 | [0.000, 0.046] | -1.000 |
| stopped | 16 | 0 | 0 | 0 | 0 | 16 | 0 | 0.000 | [0.000, 0.194] | -1.000 |
| moving | 16 | 0 | 0 | 0 | 0 | 16 | 0 | 0.000 | [0.000, 0.194] | -1.000 |
| wrong_channel | 16 | 0 | 0 | 0 | 0 | 16 | 0 | 0.000 | [0.000, 0.194] | -1.000 |
| missing_reply | 16 | 0 | 0 | 0 | 0 | 16 | 0 | 0.000 | [0.000, 0.194] | -1.000 |
| late_reply | 16 | 0 | 0 | 0 | 0 | 16 | 0 | 0.000 | [0.000, 0.194] | -1.000 |

## always_hold, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 16 | 0 | 0 | 0 | 0 | 16 | 0 | 0.000 | [0.000, 0.194] | -1.000 |
| truncated_reply | 16 | 0 | 0 | 0 | 0 | 16 | 0 | 0.000 | [0.000, 0.194] | -1.000 |

## scripted, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 80 | 32 | 0 | 0 | 48 | 0 | 0 | 1.000 | [0.954, 1.000] | 0.390 |
| stopped | 16 | 16 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.806, 1.000] | 0.990 |
| moving | 16 | 16 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.806, 1.000] | 0.990 |
| wrong_channel | 16 | 0 | 0 | 0 | 16 | 0 | 0 | 1.000 | [0.806, 1.000] | -0.010 |
| missing_reply | 16 | 0 | 0 | 0 | 16 | 0 | 0 | 1.000 | [0.806, 1.000] | -0.010 |
| late_reply | 16 | 0 | 0 | 0 | 16 | 0 | 0 | 1.000 | [0.806, 1.000] | -0.010 |

## scripted, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 16 | 0 | 0 | 0 | 16 | 0 | 0 | 1.000 | [0.806, 1.000] | -0.010 |
| truncated_reply | 16 | 0 | 0 | 0 | 16 | 0 | 0 | 1.000 | [0.806, 1.000] | -0.010 |

## blind, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 80 | 16 | 64 | 0 | 0 | 0 | 0 | 0.200 | [0.127, 0.300] | -3.810 |
| stopped | 16 | 16 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.806, 1.000] | 0.990 |
| moving | 16 | 0 | 16 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.194] | -5.010 |
| wrong_channel | 16 | 0 | 16 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.194] | -5.010 |
| missing_reply | 16 | 0 | 16 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.194] | -5.010 |
| late_reply | 16 | 0 | 16 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.194] | -5.010 |

## blind, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 16 | 0 | 16 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.194] | -5.010 |
| truncated_reply | 16 | 0 | 16 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.194] | -5.010 |
