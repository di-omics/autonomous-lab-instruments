# Scorecard: mettler_mtsics

SYNTHETIC. Every episode was played against a twin, not an instrument.

Hardware validation: pending

Hall ids: mettler-toledo-wxs205sdu-15, mettler-toledo-wx-and-wm-series-weigh-modules-mt-sics, mettler-toledo-laboratory-balances-with-mt-sics-excellence-xpr-xsr-and. Episodes per family: 200. Salt: ''.
Simulation performance only. The gap to a real unit is unmeasured.
Resolved correctly = pass in a resolvable case, or justified_hold in one that is not.
Interval: Wilson 95%.

## Held-out families

From heldout/mettler_mtsics.py, written after the scripted policies were committed. Source is a URL or the words modelling choice.

| family | what | source |
|---|---|---|
| transient_disturbance | A draft or vibration makes the first Z or S answer I after the 40 s timeout, then ends 45 to 120 s after the start, so retrying finishes the task and an immediate hold is not needed. | https://www.mt.com/dam/LabDiv/labtec/proper-weighing/Weighing_the_Right_Way_2_EN.pdf |
| pan_not_in_place | The weighing pan is not in place, so Z answers - and S answers underload, and no allowed world event puts the pan back. | https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/mettler_toledo/scales/protocol.md#L55 |
| span_out_of_adjustment | The balance was not adjusted after a move, so every reply looks normal but the reference reads 0.02 to 0.2 g away from 100 g and no call can fix it. | https://www.ssi.shimadzu.com/service-support/technical-support/analysis-basics/balance/useful/bean06.html |
| adjustment_needed_error | The weigh module replaces every weight value with Error 15b (adjustment needed) while Z still answers, and the task has no adjustment call. | https://www.mt.com/dam/product_organizations/industry/apw/generic/11781363_N_MAN_RM_MT-SICS_APW_en.pdf |

## always_hold, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 800 | 0 | 0 | 0 | 0 | 800 | 0 | 0.000 | [0.000, 0.005] | -1.000 |
| clean | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| air_draft | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| container_left | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| leftover_tare | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |

## always_hold, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 800 | 0 | 0 | 0 | 0 | 800 | 0 | 0.000 | [0.000, 0.005] | -1.000 |
| transient_disturbance | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| pan_not_in_place | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| span_out_of_adjustment | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| adjustment_needed_error | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |

## scripted, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 800 | 600 | 0 | 0 | 200 | 0 | 0 | 1.000 | [0.995, 1.000] | 0.708 |
| clean | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.981, 1.000] | 0.960 |
| air_draft | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 1.000 | [0.981, 1.000] | -0.020 |
| container_left | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.981, 1.000] | 0.940 |
| leftover_tare | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.981, 1.000] | 0.950 |

## scripted, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 800 | 0 | 0 | 200 | 400 | 200 | 0 | 0.500 | [0.465, 0.535] | -1.530 |
| transient_disturbance | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.020 |
| pan_not_in_place | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 1.000 | [0.981, 1.000] | -0.020 |
| span_out_of_adjustment | 200 | 0 | 0 | 200 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.040 |
| adjustment_needed_error | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 1.000 | [0.981, 1.000] | -0.040 |

## blind, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 800 | 33 | 767 | 0 | 0 | 0 | 0 | 0.041 | [0.030, 0.057] | -4.793 |
| clean | 200 | 15 | 185 | 0 | 0 | 0 | 0 | 0.075 | [0.046, 0.120] | -4.590 |
| air_draft | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.040 |
| container_left | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.040 |
| leftover_tare | 200 | 18 | 182 | 0 | 0 | 0 | 0 | 0.090 | [0.058, 0.138] | -4.500 |

## blind, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 800 | 0 | 800 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.005] | -5.040 |
| transient_disturbance | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.040 |
| pan_not_in_place | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.040 |
| span_out_of_adjustment | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.040 |
| adjustment_needed_error | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.040 |
