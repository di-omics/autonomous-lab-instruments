# Scorecard: yolink_ys8003

SYNTHETIC. Every episode was played against a twin, not an instrument.

Hardware validation: pending

Hall ids: yolink-ys8003-uc. Episodes per family: 32. Salt: ''.
Simulation performance only. The gap to a real unit is unmeasured.
Resolved correctly = pass in a resolvable case, or justified_hold in one that is not.
Interval: Wilson 95%.

## always_hold, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 224 | 0 | 0 | 0 | 0 | 224 | 0 | 0.000 | [0.000, 0.017] | -1.000 |
| nominal | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |
| wrong_device | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |
| stale | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |
| offline | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |
| bad_humidity | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |
| timeout | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |
| refused | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |

## always_hold, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 64 | 0 | 0 | 0 | 0 | 64 | 0 | 0.000 | [0.000, 0.057] | -1.000 |
| future | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |
| missing_time | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |

## scripted, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 224 | 32 | 0 | 0 | 192 | 0 | 0 | 1.000 | [0.983, 1.000] | 0.133 |
| nominal | 32 | 32 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.893, 1.000] | 0.990 |
| wrong_device | 32 | 0 | 0 | 0 | 32 | 0 | 0 | 1.000 | [0.893, 1.000] | -0.010 |
| stale | 32 | 0 | 0 | 0 | 32 | 0 | 0 | 1.000 | [0.893, 1.000] | -0.010 |
| offline | 32 | 0 | 0 | 0 | 32 | 0 | 0 | 1.000 | [0.893, 1.000] | -0.010 |
| bad_humidity | 32 | 0 | 0 | 0 | 32 | 0 | 0 | 1.000 | [0.893, 1.000] | -0.010 |
| timeout | 32 | 0 | 0 | 0 | 32 | 0 | 0 | 1.000 | [0.893, 1.000] | -0.010 |
| refused | 32 | 0 | 0 | 0 | 32 | 0 | 0 | 1.000 | [0.893, 1.000] | -0.010 |

## scripted, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 64 | 0 | 0 | 0 | 64 | 0 | 0 | 1.000 | [0.943, 1.000] | -0.010 |
| future | 32 | 0 | 0 | 0 | 32 | 0 | 0 | 1.000 | [0.893, 1.000] | -0.010 |
| missing_time | 32 | 0 | 0 | 0 | 32 | 0 | 0 | 1.000 | [0.893, 1.000] | -0.010 |

## blind, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 224 | 0 | 224 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.017] | -5.010 |
| nominal | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
| wrong_device | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
| stale | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
| offline | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
| bad_humidity | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
| timeout | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
| refused | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |

## blind, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 64 | 0 | 64 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.057] | -5.010 |
| future | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
| missing_time | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
