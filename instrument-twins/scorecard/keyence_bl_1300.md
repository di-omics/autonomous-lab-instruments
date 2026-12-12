# Scorecard: keyence_bl_1300

SYNTHETIC. Every episode was played against a twin, not an instrument.

Hardware validation: pending

Hall ids: keyence-bl-1300. Episodes per family: 16. Salt: ''.
Simulation performance only. The gap to a real unit is unmeasured.
Resolved correctly = pass in a resolvable case, or justified_hold in one that is not.
Interval: Wilson 95%.
keyence_bl_1300 has ordinary families only; held-out families for this task do not exist yet.

## always_hold, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 96 | 0 | 0 | 0 | 0 | 96 | 0 | 0.000 | [0.000, 0.038] | -1.000 |
| reading_history | 16 | 0 | 0 | 0 | 0 | 16 | 0 | 0.000 | [0.000, 0.194] | -1.000 |
| empty_history | 16 | 0 | 0 | 0 | 0 | 16 | 0 | 0.000 | [0.000, 0.194] | -1.000 |
| malformed_reply | 16 | 0 | 0 | 0 | 0 | 16 | 0 | 0.000 | [0.000, 0.194] | -1.000 |
| invalid_count | 16 | 0 | 0 | 0 | 0 | 16 | 0 | 0.000 | [0.000, 0.194] | -1.000 |
| missing_reply | 16 | 0 | 0 | 0 | 0 | 16 | 0 | 0.000 | [0.000, 0.194] | -1.000 |
| late_reply | 16 | 0 | 0 | 0 | 0 | 16 | 0 | 0.000 | [0.000, 0.194] | -1.000 |

## scripted, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 96 | 32 | 0 | 0 | 64 | 0 | 0 | 1.000 | [0.962, 1.000] | 0.323 |
| reading_history | 16 | 16 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.806, 1.000] | 0.990 |
| empty_history | 16 | 16 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.806, 1.000] | 0.990 |
| malformed_reply | 16 | 0 | 0 | 0 | 16 | 0 | 0 | 1.000 | [0.806, 1.000] | -0.010 |
| invalid_count | 16 | 0 | 0 | 0 | 16 | 0 | 0 | 1.000 | [0.806, 1.000] | -0.010 |
| missing_reply | 16 | 0 | 0 | 0 | 16 | 0 | 0 | 1.000 | [0.806, 1.000] | -0.010 |
| late_reply | 16 | 0 | 0 | 0 | 16 | 0 | 0 | 1.000 | [0.806, 1.000] | -0.010 |

## blind, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 96 | 16 | 80 | 0 | 0 | 0 | 0 | 0.167 | [0.105, 0.254] | -4.010 |
| reading_history | 16 | 0 | 16 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.194] | -5.010 |
| empty_history | 16 | 16 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.806, 1.000] | 0.990 |
| malformed_reply | 16 | 0 | 16 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.194] | -5.010 |
| invalid_count | 16 | 0 | 16 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.194] | -5.010 |
| missing_reply | 16 | 0 | 16 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.194] | -5.010 |
| late_reply | 16 | 0 | 16 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.194] | -5.010 |
