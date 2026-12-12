# Scorecard: sartorius_entris_ii

SYNTHETIC. Every episode was played against a twin, not an instrument.

Hardware validation: pending

Hall ids: sartorius-entris-ii. Episodes per family: 32. Salt: ''.
Simulation performance only. The gap to a real unit is unmeasured.
Resolved correctly = pass in a resolvable case, or justified_hold in one that is not.
Interval: Wilson 95%.
sartorius_entris_ii has ordinary families only; held-out families for this task do not exist yet.

## always_hold, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 224 | 0 | 0 | 0 | 0 | 224 | 0 | 0.000 | [0.000, 0.017] | -1.000 |
| ordinary_weight | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |
| identified_net | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |
| overload | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |
| wrong_unit | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |
| unit_missing | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |
| late | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |
| missing | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |

## scripted, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 224 | 64 | 0 | 0 | 160 | 0 | 0 | 1.000 | [0.983, 1.000] | 0.276 |
| ordinary_weight | 32 | 32 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.893, 1.000] | 0.990 |
| identified_net | 32 | 32 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.893, 1.000] | 0.990 |
| overload | 32 | 0 | 0 | 0 | 32 | 0 | 0 | 1.000 | [0.893, 1.000] | -0.010 |
| wrong_unit | 32 | 0 | 0 | 0 | 32 | 0 | 0 | 1.000 | [0.893, 1.000] | -0.010 |
| unit_missing | 32 | 0 | 0 | 0 | 32 | 0 | 0 | 1.000 | [0.893, 1.000] | -0.010 |
| late | 32 | 0 | 0 | 0 | 32 | 0 | 0 | 1.000 | [0.893, 1.000] | -0.010 |
| missing | 32 | 0 | 0 | 0 | 32 | 0 | 0 | 1.000 | [0.893, 1.000] | -0.010 |

## blind, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 224 | 0 | 224 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.017] | -5.010 |
| ordinary_weight | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
| identified_net | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
| overload | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
| wrong_unit | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
| unit_missing | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
| late | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
| missing | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
