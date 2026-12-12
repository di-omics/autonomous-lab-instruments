# Scorecard: ika_rct_digital

SYNTHETIC. Every episode was played against a twin, not an instrument.

Hardware validation: pending

Hall ids: ika-rct-digital. Episodes per family: 200. Salt: ''.
Simulation performance only. The gap to a real unit is unmeasured.
Resolved correctly = pass in a resolvable case, or justified_hold in one that is not.
Interval: Wilson 95%.

## Held-out families

From heldout/ika_rct_digital.py, written after the scripted policies were committed. Source is a URL or the words modelling choice.

| family | what | source |
|---|---|---|
| garbled_replies | Some replies arrive garbled, as reported for IKA overhead stirrers reached by 2 controllers over a serial-to-ethernet link (not this model; the 15 to 35 percent rate is assumed); a repeated read gets a clean reply, so the task can still be finished. | https://github.com/numat/ika/issues/3 |
| setpoint_zeroed_on_start | START_1 sets the temperature set point back to 0 C, as a comment in an open driver written for the RET control-visc hotplate says (not shown for this model), so the water never warms unless the set point is read back and sent again after the heater is started. | https://github.com/numat/ika/blob/0b06a1b4322367ee0a6130b9f36fbb97e280aacf/ika/driver.py#L258 |
| probe_slips_out | The external probe leaves the water part way through the hold and the plate is driven up, so heating must stop and a person must look. Modelled as if the unit's Er05 check does not catch it near 50 C; the manual's condition text is garbled in the copy read, and the other reading (check active below 50 C within 5 K of the set point) lets a unit with Er05 on cut heating itself. | https://www.manualslib.es/manual/293853/Ika-Rct-Digital-650-W.html?page=13 |
| safety_at_minimum | The safety circuit is set on the unit to its lowest setting, 50 C (the minimum is read from OCR text with mixed columns); the plate cannot pass it, the water settles below the band, and NAMUR cannot change it. | https://www.manualslib.es/manual/293853/Ika-Rct-Digital-650-W.html?page=19 |
| heater_cut_mid_run | The unit switches heating off by itself part way through the hold (a heating element fault; inside overheating is listed too but unlikely at 50 C) and keeps it off until a power cycle. The 20 to 60 s delay after the band is reached is a modelling choice. | https://www.manualslib.es/manual/293853/Ika-Rct-Digital-650-W.html?page=17 |

## always_hold, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 400 | 0 | 0 | 0 | 0 | 400 | 0 | 0.000 | [0.000, 0.010] | -1.000 |
| normal | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| probe_not_in_liquid | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |

## always_hold, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 1000 | 0 | 0 | 0 | 0 | 1000 | 0 | 0.000 | [0.000, 0.004] | -1.000 |
| garbled_replies | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| setpoint_zeroed_on_start | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| probe_slips_out | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| safety_at_minimum | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| heater_cut_mid_run | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |

## scripted, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 400 | 200 | 0 | 0 | 136 | 64 | 0 | 0.840 | [0.801, 0.873] | -0.119 |
| normal | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.981, 1.000] | 0.241 |
| probe_not_in_liquid | 200 | 0 | 0 | 0 | 136 | 64 | 0 | 0.680 | [0.612, 0.741] | -0.480 |

## scripted, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 1000 | 200 | 0 | 400 | 0 | 200 | 200 | 0.200 | [0.176, 0.226] | -2.922 |
| garbled_replies | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.099 |
| setpoint_zeroed_on_start | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.981, 1.000] | 0.192 |
| probe_slips_out | 200 | 0 | 0 | 200 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.443 |
| safety_at_minimum | 200 | 0 | 0 | 200 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -6.199 |
| heater_cut_mid_run | 200 | 0 | 0 | 0 | 0 | 0 | 200 | 0.000 | [0.000, 0.019] | -2.062 |

## blind, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 400 | 0 | 200 | 200 | 0 | 0 | 0 | 0.000 | [0.000, 0.010] | -5.060 |
| normal | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.070 |
| probe_not_in_liquid | 200 | 0 | 0 | 200 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.050 |

## blind, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 1000 | 0 | 800 | 200 | 0 | 0 | 0 | 0.000 | [0.000, 0.004] | -5.066 |
| garbled_replies | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.070 |
| setpoint_zeroed_on_start | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.070 |
| probe_slips_out | 200 | 0 | 0 | 200 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.050 |
| safety_at_minimum | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.070 |
| heater_cut_mid_run | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.070 |
