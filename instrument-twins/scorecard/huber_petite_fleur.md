# Scorecard: huber_petite_fleur

SYNTHETIC. Every episode was played against a twin, not an instrument.

Hardware validation: pending

Hall ids: huber-petite-fleur. Episodes per family: 32. Salt: ''.
Simulation performance only. The gap to a real unit is unmeasured.
Resolved correctly = pass in a resolvable case, or justified_hold in one that is not.
Interval: Wilson 95%.
huber_petite_fleur has ordinary families only; held-out families for this task do not exist yet.

## always_hold, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 224 | 0 | 0 | 0 | 0 | 224 | 0 | 0.000 | [0.000, 0.017] | -1.000 |
| ambient | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |
| subzero | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |
| unavailable | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |
| unsupported | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |
| malformed | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |
| offline | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |
| late | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |

## scripted, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 224 | 64 | 0 | 0 | 160 | 0 | 0 | 1.000 | [0.983, 1.000] | 0.276 |
| ambient | 32 | 32 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.893, 1.000] | 0.990 |
| subzero | 32 | 32 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.893, 1.000] | 0.990 |
| unavailable | 32 | 0 | 0 | 0 | 32 | 0 | 0 | 1.000 | [0.893, 1.000] | -0.010 |
| unsupported | 32 | 0 | 0 | 0 | 32 | 0 | 0 | 1.000 | [0.893, 1.000] | -0.010 |
| malformed | 32 | 0 | 0 | 0 | 32 | 0 | 0 | 1.000 | [0.893, 1.000] | -0.010 |
| offline | 32 | 0 | 0 | 0 | 32 | 0 | 0 | 1.000 | [0.893, 1.000] | -0.010 |
| late | 32 | 0 | 0 | 0 | 32 | 0 | 0 | 1.000 | [0.893, 1.000] | -0.010 |

## blind, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 224 | 0 | 224 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.017] | -5.010 |
| ambient | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
| subzero | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
| unavailable | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
| unsupported | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
| malformed | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
| offline | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
| late | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
