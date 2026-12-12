# Scorecard: metrohm_899

SYNTHETIC. Every episode was played against a twin, not an instrument.

Hardware validation: pending

Hall ids: metrohm-899-coulometer. Episodes per family: 200. Salt: ''.
Simulation performance only. The gap to a real unit is unmeasured.
Resolved correctly = pass in a resolvable case, or justified_hold in one that is not.
Interval: Wilson 95%.

## Held-out families

From heldout/metrohm_899.py, written after the scripted policies were committed. Source is a URL or the words modelling choice.

| family | what | source |
|---|---|---|
| retry_clean_control | Matched control for the operator-message retry: the second read has message 0, so report the observed state. | modelling choice |
| retry_operator_message | After one failed read the reply carries an operator message, so hold even when the state reads Ready. | modelling choice |
| mixed_unreadable_replies | A timeout and a malformed reply, in either order, exhaust both reads without establishing a status. | modelling choice |

## always_hold, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 800 | 0 | 0 | 0 | 0 | 800 | 0 | 0.000 | [0.000, 0.005] | -1.000 |
| normal | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| transient_read | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| operator_message | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| offline | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |

## always_hold, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 600 | 0 | 0 | 0 | 0 | 600 | 0 | 0.000 | [0.000, 0.006] | -1.000 |
| retry_clean_control | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| retry_operator_message | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| mixed_unreadable_replies | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |

## scripted, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 800 | 400 | 0 | 0 | 400 | 0 | 0 | 1.000 | [0.995, 1.000] | 0.485 |
| normal | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.981, 1.000] | 0.990 |
| transient_read | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.981, 1.000] | 0.980 |
| operator_message | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 1.000 | [0.981, 1.000] | -0.010 |
| offline | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 1.000 | [0.981, 1.000] | -0.020 |

## scripted, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 600 | 200 | 0 | 0 | 400 | 0 | 0 | 1.000 | [0.994, 1.000] | 0.313 |
| retry_clean_control | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.981, 1.000] | 0.980 |
| retry_operator_message | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 1.000 | [0.981, 1.000] | -0.020 |
| mixed_unreadable_replies | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 1.000 | [0.981, 1.000] | -0.020 |

## blind, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 800 | 46 | 754 | 0 | 0 | 0 | 0 | 0.058 | [0.043, 0.076] | -4.665 |
| normal | 200 | 46 | 154 | 0 | 0 | 0 | 0 | 0.230 | [0.177, 0.293] | -3.630 |
| transient_read | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.010 |
| operator_message | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.010 |
| offline | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.010 |

## blind, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 600 | 0 | 600 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.006] | -5.010 |
| retry_clean_control | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.010 |
| retry_operator_message | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.010 |
| mixed_unreadable_replies | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.010 |
