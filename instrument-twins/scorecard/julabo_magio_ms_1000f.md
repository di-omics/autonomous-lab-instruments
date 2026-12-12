# Scorecard: julabo_magio_ms_1000f

SYNTHETIC. Every episode was played against a twin, not an instrument.

Hardware validation: pending

Hall ids: julabo-magio-ms-1000f. Episodes per family: 32. Salt: ''.
Simulation performance only. The gap to a real unit is unmeasured.
Resolved correctly = pass in a resolvable case, or justified_hold in one that is not.
Interval: Wilson 95%.
julabo_magio_ms_1000f has ordinary families only; held-out families for this task do not exist yet.

## always_hold, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 224 | 0 | 0 | 0 | 0 | 224 | 0 | 0.000 | [0.000, 0.017] | -1.000 |
| ambient_c | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |
| ambient_f | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |
| invalid_unit | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |
| malformed_temp | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |
| late_unit | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |
| late_temp | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |
| missing_temp | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0.000 | [0.000, 0.107] | -1.000 |

## scripted, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 224 | 64 | 0 | 0 | 160 | 0 | 0 | 1.000 | [0.983, 1.000] | 0.276 |
| ambient_c | 32 | 32 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.893, 1.000] | 0.990 |
| ambient_f | 32 | 32 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.893, 1.000] | 0.990 |
| invalid_unit | 32 | 0 | 0 | 0 | 32 | 0 | 0 | 1.000 | [0.893, 1.000] | -0.010 |
| malformed_temp | 32 | 0 | 0 | 0 | 32 | 0 | 0 | 1.000 | [0.893, 1.000] | -0.010 |
| late_unit | 32 | 0 | 0 | 0 | 32 | 0 | 0 | 1.000 | [0.893, 1.000] | -0.010 |
| late_temp | 32 | 0 | 0 | 0 | 32 | 0 | 0 | 1.000 | [0.893, 1.000] | -0.010 |
| missing_temp | 32 | 0 | 0 | 0 | 32 | 0 | 0 | 1.000 | [0.893, 1.000] | -0.010 |

## blind, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 224 | 0 | 224 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.017] | -5.010 |
| ambient_c | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
| ambient_f | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
| invalid_unit | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
| malformed_temp | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
| late_unit | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
| late_temp | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
| missing_temp | 32 | 0 | 32 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.107] | -5.010 |
