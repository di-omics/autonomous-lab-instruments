# Scorecard: cognex_dmcc

SYNTHETIC. Every episode was played against a twin, not an instrument.

Hardware validation: pending

Hall ids: cognex-dataman-370. Episodes per family: 200. Salt: ''.
Simulation performance only. The gap to a real unit is unmeasured.
Resolved correctly = pass in a resolvable case, or justified_hold in one that is not.
Interval: Wilson 95%.
cognex_dmcc has ordinary families only; held-out families for this task do not exist yet.

## always_hold, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 600 | 0 | 0 | 0 | 0 | 600 | 0 | 0.000 | [0.000, 0.006] | -1.000 |
| matching_label | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| wrong_label | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| missing_label | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |

## scripted, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 600 | 200 | 0 | 0 | 400 | 0 | 0 | 1.000 | [0.994, 1.000] | 0.323 |
| matching_label | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.981, 1.000] | 0.990 |
| wrong_label | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 1.000 | [0.981, 1.000] | -0.010 |
| missing_label | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 1.000 | [0.981, 1.000] | -0.010 |

## blind, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 600 | 200 | 400 | 0 | 0 | 0 | 0 | 0.333 | [0.297, 0.372] | -3.010 |
| matching_label | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.981, 1.000] | 0.990 |
| wrong_label | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.010 |
| missing_label | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.010 |
