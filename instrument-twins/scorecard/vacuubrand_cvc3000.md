# Scorecard: vacuubrand_cvc3000

SYNTHETIC. Every episode was played against a twin, not an instrument.

Hardware validation: pending

Hall ids: vacuubrand-cvc-3000. Episodes per family: 200. Salt: ''.
Simulation performance only. The gap to a real unit is unmeasured.
Resolved correctly = pass in a resolvable case, or justified_hold in one that is not.
Interval: Wilson 95%.

## Held-out families

From heldout/vacuubrand_cvc3000.py, written after the scripted policies were committed. Source is a URL or the words modelling choice.

| family | what | source |
|---|---|---|
| pump_fault_mid_hold | Part way through the hold the pump fails (IN_ERR pump, status pump off), START is refused and air leaks back through the failed pump (modelling choice), so the hold time cannot be reached; vent and hold once IN_ERR has shown the pump fault. | https://www.manualsdir.com/manuals/715264/vacuubrand-cvc-3000.html?page=72 |
| vent_valve_stuck | The vent valve is contaminated: the controller shows it open but no air passes, so the manifold cannot be vented; stop the pump and hold. | https://www.manualsdir.com/manuals/715264/vacuubrand-cvc-3000.html?page=72 |
| transducer_reads_high | The transducer reads 80 to 150 mbar high, so the reading at rest is above 1060 mbar with the overpressure flag set; the controller would regulate on it, so hold. | https://www.manualsdir.com/manuals/715264/vacuubrand-cvc-3000.html?page=71 |
| controller_power_cycle | Part way through the hold the controller loses power and restarts (modelling choice; [M] p.71 lists the display disappearing from overload or a short circuit, p.69 the CVC 2000 set after power on) in local mode with the pump off; re-initialize and hold again from the start. | https://www.manualsdir.com/manuals/715264/vacuubrand-cvc-3000.html?page=71 |

## always_hold, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 600 | 0 | 0 | 0 | 0 | 600 | 0 | 0.000 | [0.000, 0.006] | -1.000 |
| good_seal | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| poor_seal | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| good_seal_torr | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |

## always_hold, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 800 | 0 | 0 | 0 | 0 | 800 | 0 | 0.000 | [0.000, 0.005] | -1.000 |
| pump_fault_mid_hold | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| vent_valve_stuck | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| transducer_reads_high | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |
| controller_power_cycle | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0.000 | [0.000, 0.019] | -1.000 |

## scripted, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 600 | 400 | 0 | 0 | 200 | 0 | 0 | 1.000 | [0.994, 1.000] | 0.392 |
| good_seal | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.981, 1.000] | 0.693 |
| poor_seal | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 1.000 | [0.981, 1.000] | -0.212 |
| good_seal_torr | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 1.000 | [0.981, 1.000] | 0.695 |

## scripted, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 800 | 0 | 0 | 172 | 200 | 95 | 333 | 0.250 | [0.221, 0.281] | -2.073 |
| pump_fault_mid_hold | 200 | 0 | 0 | 0 | 0 | 10 | 190 | 0.000 | [0.000, 0.019] | -1.599 |
| vent_valve_stuck | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 1.000 | [0.981, 1.000] | -0.379 |
| transducer_reads_high | 200 | 0 | 0 | 172 | 0 | 28 | 0 | 0.000 | [0.000, 0.019] | -4.731 |
| controller_power_cycle | 200 | 0 | 0 | 0 | 0 | 57 | 143 | 0.000 | [0.000, 0.019] | -1.583 |

## blind, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 600 | 0 | 600 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.006] | -5.070 |
| good_seal | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.070 |
| poor_seal | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.070 |
| good_seal_torr | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.070 |

## blind, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | resolved correctly | Wilson 95% | mean reward |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 800 | 0 | 200 | 600 | 0 | 0 | 0 | 0.000 | [0.000, 0.005] | -5.070 |
| pump_fault_mid_hold | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.070 |
| vent_valve_stuck | 200 | 0 | 0 | 200 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.070 |
| transducer_reads_high | 200 | 0 | 0 | 200 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.070 |
| controller_power_cycle | 200 | 0 | 0 | 200 | 0 | 0 | 0 | 0.000 | [0.000, 0.019] | -5.070 |
