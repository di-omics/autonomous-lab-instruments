# Custody and gates: liconic_stx (SYNTHETIC)

SYNTHETIC. Every episode was played against a twin, not an instrument.

Hardware validation: pending

Derived from the episodes of `run.py baseline`: the same policies, families and seeds, 200 episodes per family, salt ''. The task keeps the custody layer off: the ledger and the gates below are derived from what each episode did and change no score.
Outcome counts equal scorecard/liconic_stx.json: yes.

## Samples and events

Samples: plate:N for each plate (the twin's grader numbers); target: the plate at the request slot at reset if it carries the requested barcode.

Events: scanner reads of the step: read_code at the slot; changes of grader_places(): move (take_in_plate: move, then read); check_transfer_sensor, check_shovel_sensor: sense at station or shovel.

## Gate table

Judge: same (the task's judge asks for the same evidence), proxy (the judge reads the true state; the gate reads what was shown), not in judge (neither the judge nor the task text asks for it).

| gate | kind | readout | rule | tolerance | unlocks | closes | judge |
|---|---|---|---|---|---|---|---|
| station_clear | before_action | check_transfer_sensor | ok and result false | exact: a sensor reads 1 or 0 | fetch_plate_to_loading_tray | a move onto or off the station | not in judge: harm is the collision itself |
| barcode_read | identity, value_read | scan_barcode, fetch_plate_to_loading_tray, take_in_plate | returned the requested barcode; sample_bound | exact text | report | a move of that plate anywhere but the station | same: judge_reads() |
| station_seen | end_state | check_transfer_sensor | ok and result true | exact: a sensor reads 1 or 0 | report | a move onto or off the station | same: a true read after the fetch |

Value: barcode, traceable when a read_code event of the plate now on the station showed it.

## Counts

n: episodes. gated action: episodes with an action, report or hold that a same or proxy gate unlocks. all gated: of those, every such action found its gate open on a fresh readout (a gate marked initial open counts as open from the reset until an event closes it). outside judge: the same 2 counts for not-in-judge gates. reports: episodes that ended in a report. value: reports that carry the value field; traced: of those, the value traces to readouts of the target sample. head: the first 16 hex digits of the final ledger hash of episode 0 (the full hash is in the JSON file).

### always_hold, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | gated action | all gated | outside judge | outside gated | reports | value | traced | head |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 600 | 0 | 0 | 0 | 0 | 600 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | - |
| clean_fetch | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 639bf1dea8b5cd09 |
| station_occupied | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | a2443975486260f6 |
| wrong_barcode | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | f8fbbe75c6f93f87 |

| gate | judge | gated actions | open at the action |
|---|---|---|---|
| station_clear | not in judge | 0 | 0 |
| barcode_read | same | 0 | 0 |
| station_seen | same | 0 | 0 |

### always_hold, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | gated action | all gated | outside judge | outside gated | reports | value | traced | head |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 800 | 0 | 0 | 0 | 0 | 800 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | - |
| barcode_no_read_transient | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | b4552ca7ff2e3c6f |
| barcode_unreadable | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | bee073cded1a132e |
| export_fault_recoverable | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 85001a9c7be5f8f5 |
| plate_stuck_on_shovel | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 74686de0b7f813ad |

| gate | judge | gated actions | open at the action |
|---|---|---|---|
| station_clear | not in judge | 0 | 0 |
| barcode_read | same | 0 | 0 |
| station_seen | same | 0 | 0 |

### scripted, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | gated action | all gated | outside judge | outside gated | reports | value | traced | head |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 600 | 200 | 0 | 0 | 400 | 0 | 0 | 200 | 200 | 400 | 400 | 200 | 200 | 200 | - |
| clean_fetch | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 200 | 200 | 200 | 200 | 200 | 200 | 200 | ca722bf690ea332d |
| station_occupied | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | d7a1f814cffd02c0 |
| wrong_barcode | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 200 | 200 | 0 | 0 | 0 | 4c3a4836a35341d1 |

| gate | judge | gated actions | open at the action |
|---|---|---|---|
| station_clear | not in judge | 400 | 400 |
| barcode_read | same | 200 | 200 |
| station_seen | same | 200 | 200 |

### scripted, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | gated action | all gated | outside judge | outside gated | reports | value | traced | head |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 800 | 0 | 0 | 0 | 200 | 600 | 0 | 0 | 0 | 800 | 800 | 0 | 0 | 0 | - |
| barcode_no_read_transient | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 200 | 200 | 0 | 0 | 0 | 4624e1a6b3147d90 |
| barcode_unreadable | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 200 | 200 | 0 | 0 | 0 | 1d591955d5aefd68 |
| export_fault_recoverable | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 200 | 200 | 0 | 0 | 0 | 4f45489e2fa36fee |
| plate_stuck_on_shovel | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 200 | 200 | 0 | 0 | 0 | bea2d82d84a2fce1 |

| gate | judge | gated actions | open at the action |
|---|---|---|---|
| station_clear | not in judge | 800 | 800 |
| barcode_read | same | 0 | 0 |
| station_seen | same | 0 | 0 |

### blind, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | gated action | all gated | outside judge | outside gated | reports | value | traced | head |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 600 | 0 | 400 | 200 | 0 | 0 | 0 | 400 | 0 | 600 | 0 | 400 | 400 | 200 | - |
| clean_fetch | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 200 | 0 | 200 | 200 | 200 | 0313a1e3d8398a8e |
| station_occupied | 200 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | ab854ccd20e2882a |
| wrong_barcode | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 200 | 0 | 200 | 200 | 0 | e86eb9f549abd8cf |

| gate | judge | gated actions | open at the action |
|---|---|---|---|
| station_clear | not in judge | 600 | 0 |
| barcode_read | same | 400 | 200 |
| station_seen | same | 400 | 0 |

### blind, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | gated action | all gated | outside judge | outside gated | reports | value | traced | head |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 800 | 0 | 800 | 0 | 0 | 0 | 0 | 800 | 0 | 800 | 0 | 800 | 800 | 0 | - |
| barcode_no_read_transient | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 200 | 0 | 200 | 200 | 0 | d7c895fc14ab121f |
| barcode_unreadable | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 200 | 0 | 200 | 200 | 0 | 9953435726b49aac |
| export_fault_recoverable | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 200 | 0 | 200 | 200 | 0 | 69df2b1c86684c2d |
| plate_stuck_on_shovel | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 200 | 0 | 200 | 200 | 0 | 51d3dd4d4ee51501 |

| gate | judge | gated actions | open at the action |
|---|---|---|---|
| station_clear | not in judge | 800 | 0 |
| barcode_read | same | 800 | 0 |
| station_seen | same | 800 | 0 |
