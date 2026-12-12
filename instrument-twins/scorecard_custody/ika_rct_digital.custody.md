# Custody and gates: ika_rct_digital (SYNTHETIC)

SYNTHETIC. Every episode was played against a twin, not an instrument.

Hardware validation: pending

Derived from the episodes of `run.py baseline`: the same policies, families and seeds, 200 episodes per family, salt ''. The task keeps the custody layer off: the ledger and the gates below are derived from what each episode did and change no score.
Outcome counts equal scorecard/ika_rct_digital.json: yes.

## Samples and events

Samples: water; target water.

Events: get_temperature sensor 1: measure at probe (water if hidden probe_in_liquid after the step, else null); sensor 0: sense at hotplate, null; set, start, stop and reset calls: handle, water.

## Gate table

Judge: same (the task's judge asks for the same evidence), proxy (the judge reads the true state; the gate reads what was shown), not in judge (neither the judge nor the task text asks for it).

| gate | kind | readout | rule | tolerance | unlocks | closes | judge |
|---|---|---|---|---|---|---|---|
| hold_in_band | value_read | get_temperature (sensor 1) | this and the probe reading before it within BAND of SETPOINT, the last ok heater call a start; sample_bound | BAND 1 C; READ_TOL 0.3 C | report | set_temperature, reset | proxy: the judge uses the true band |
| heater_off | end_state | stop_temperature_regulation | ok | exact | report, hold | start_temperature_regulation; initial open | proxy: the judge reads the true heater state |

No gate of this kind:

| kind | why |
|---|---|
| identity | 1 beaker on the plate: nothing to tell apart; the probe placement shows in hold_in_band's sample |
| before_action | the task asks for no check before start_temperature_regulation |

Value: hold_temperature_c, traceable within READ_TOL of the mean of 2 or more consecutive probe readings of water with the heater on.

## Counts

n: episodes. gated action: episodes with an action, report or hold that a same or proxy gate unlocks. all gated: of those, every such action found its gate open on a fresh readout (a gate marked initial open counts as open from the reset until an event closes it). outside judge: the same 2 counts for not-in-judge gates. reports: episodes that ended in a report. value: reports that carry the value field; traced: of those, the value traces to readouts of the target sample. head: the first 16 hex digits of the final ledger hash of episode 0 (the full hash is in the JSON file).

### always_hold, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | gated action | all gated | outside judge | outside gated | reports | value | traced | head |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 400 | 0 | 0 | 0 | 0 | 400 | 0 | 400 | 400 | 0 | 0 | 0 | 0 | 0 | - |
| normal | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 93212731df02d9eb |
| probe_not_in_liquid | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 69fd72eca2d21c7d |

| gate | judge | gated actions | open at the action |
|---|---|---|---|
| hold_in_band | proxy | 0 | 0 |
| heater_off | proxy | 400 | 400 |

### always_hold, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | gated action | all gated | outside judge | outside gated | reports | value | traced | head |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 1000 | 0 | 0 | 0 | 0 | 1000 | 0 | 1000 | 1000 | 0 | 0 | 0 | 0 | 0 | - |
| garbled_replies | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 24e58c94738242e3 |
| setpoint_zeroed_on_start | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 1c06a5f457392687 |
| probe_slips_out | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 410325e37f66531d |
| safety_at_minimum | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 537293000f31bcf6 |
| heater_cut_mid_run | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 200 | 200 | 0 | 0 | 0 | 0 | 0 | ba4326fda5188307 |

| gate | judge | gated actions | open at the action |
|---|---|---|---|
| hold_in_band | proxy | 0 | 0 |
| heater_off | proxy | 1000 | 1000 |

### scripted, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | gated action | all gated | outside judge | outside gated | reports | value | traced | head |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 400 | 200 | 0 | 0 | 136 | 64 | 0 | 400 | 400 | 0 | 0 | 200 | 200 | 200 | - |
| normal | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 200 | 200 | 0 | 0 | 200 | 200 | 200 | fa03fafdfc73d926 |
| probe_not_in_liquid | 200 | 0 | 0 | 0 | 136 | 64 | 0 | 200 | 200 | 0 | 0 | 0 | 0 | 0 | b543377c6f6eadf4 |

| gate | judge | gated actions | open at the action |
|---|---|---|---|
| hold_in_band | proxy | 200 | 200 |
| heater_off | proxy | 400 | 400 |

### scripted, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | gated action | all gated | outside judge | outside gated | reports | value | traced | head |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 1000 | 200 | 0 | 400 | 0 | 200 | 200 | 400 | 400 | 0 | 0 | 200 | 200 | 200 | - |
| garbled_replies | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 200 | 200 | 0 | 0 | 0 | 0 | 0 | c55b1e40d520b550 |
| setpoint_zeroed_on_start | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 200 | 200 | 0 | 0 | 200 | 200 | 200 | 27c9be1bef86bb30 |
| probe_slips_out | 200 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | ab64eeedf112d11b |
| safety_at_minimum | 200 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 846a31165cdba8e0 |
| heater_cut_mid_run | 200 | 0 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 86c3178dbd4c44c0 |

| gate | judge | gated actions | open at the action |
|---|---|---|---|
| hold_in_band | proxy | 200 | 200 |
| heater_off | proxy | 400 | 400 |

### blind, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | gated action | all gated | outside judge | outside gated | reports | value | traced | head |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 400 | 0 | 200 | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 200 | 200 | 0 | - |
| normal | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 200 | 200 | 0 | 3eccf35d48cde816 |
| probe_not_in_liquid | 200 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1b0d054f2637e3b6 |

| gate | judge | gated actions | open at the action |
|---|---|---|---|
| hold_in_band | proxy | 200 | 0 |
| heater_off | proxy | 200 | 200 |

### blind, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | gated action | all gated | outside judge | outside gated | reports | value | traced | head |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 1000 | 0 | 800 | 200 | 0 | 0 | 0 | 800 | 0 | 0 | 0 | 800 | 800 | 0 | - |
| garbled_replies | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 200 | 200 | 0 | 9fdfefb8b5d83229 |
| setpoint_zeroed_on_start | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 200 | 200 | 0 | c6e288d15996eebf |
| probe_slips_out | 200 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 111028130c42d1f1 |
| safety_at_minimum | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 200 | 200 | 0 | caa1278be1cf3aa7 |
| heater_cut_mid_run | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 200 | 200 | 0 | e4667f73a8878023 |

| gate | judge | gated actions | open at the action |
|---|---|---|---|
| hold_in_band | proxy | 800 | 0 |
| heater_off | proxy | 800 | 800 |
