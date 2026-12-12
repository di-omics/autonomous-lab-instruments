# Scorecard: plate_chain

SYNTHETIC. Every episode was played against a twin, not an instrument.

Hardware validation: pending

Hall ids: liconic-stx220, cognex-dataman-370, bmg-labtech-clariostar-plus, bmg-labtech-clariostar. Episodes per family: 200. Salt: ''.
Simulation performance only. The gap to a real unit is unmeasured.
Resolved correctly = pass in a resolvable case, or justified_hold in one that is not.
Interval: Wilson 95%.
plate_chain has ordinary families only; held-out families for this task do not exist yet.

## always_hold, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 1200 | 0 | 0 | 0 | 0 | 1200 | 0 | 0.000 | [0.000, 0.003] | -1.000 |
| clean | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| misfiled_neighbor | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| not_in_store | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| side_label_unreadable | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| label_mismatch | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| controls_out | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |

## scripted, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 1200 | 600 | 0 | 0 | 600 | 0 | 0 | 1.000 | [0.997, 1.000] | 0.381 |
| clean | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.981, 1.000] | 0.860 |
| misfiled_neighbor | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.981, 1.000] | 0.845 |
| not_in_store | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 1.000 | [0.981, 1.000] | -0.060 |
| side_label_unreadable | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.981, 1.000] | 0.860 |
| label_mismatch | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 1.000 | [0.981, 1.000] | -0.080 |
| controls_out | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 1.000 | [0.981, 1.000] | -0.140 |

## blind, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 1200 | 0 | 1200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.003] | -5.100 |
| clean | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.100 |
| misfiled_neighbor | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.100 |
| not_in_store | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.100 |
| side_label_unreadable | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.100 |
| label_mismatch | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.100 |
| controls_out | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.100 |
