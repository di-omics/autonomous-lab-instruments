# Custody and gates: bmg_clariostar (SYNTHETIC)

SYNTHETIC. Every episode was played against a twin, not an instrument.

Hardware validation: pending

Derived from the episodes of `run.py baseline`: the same policies, families and seeds, 200 episodes per family, salt ''. The task keeps the custody layer off: the ledger and the gates below are derived from what each episode did and change no score.
Outcome counts equal scorecard/bmg_clariostar.json: yes.

## Samples and events

Samples: plate_R, plate_X: the plate on the holder (hidden plate_id); target plate_R.

Events: absorbance_measure, absorbance_measure_spectrum: measure at holder (sample null when the read is not fresh or failed); drawer_sense_plate_present, request_status: sense at holder; load_plate: move hand to holder; rotate_plate: turn at holder.

## Gate table

Judge: same (the task's judge asks for the same evidence), proxy (the judge reads the true state; the gate reads what was shown), not in judge (neither the judge nor the task text asks for it).

| gate | kind | readout | rule | tolerance | unlocks | closes | judge |
|---|---|---|---|---|---|---|---|
| fresh_read | value_read | absorbance_measure, absorbance_measure_spectrum | start_timestamp not before the t of the step before | 0.0005 s: start times print to 0.001 s (a choice of this layer) | report | load_plate, rotate_plate; a later read is judged again | proxy: the judge compares the shown read with the reader's last result |
| check_wells | value_read | absorbance_measure, absorbance_measure_spectrum | A3, B1, C9, E9 each in its interval; sample_bound | CHECK: A3 [0.076, 0.176]; B1 [0.064, 0.164]; C9 [2.193, 2.423]; E9 [0.825, 0.925] | report | load_plate, rotate_plate; a later read is judged again | same: J2 checks the last read shown |

No gate of this kind:

| kind | why |
|---|---|
| identity | no code reader: the reference plate is told apart only by its check wells, and check_wells is bound to plate_R |
| before_action | the task asks for no check before load_plate, rotate_plate or a read |
| end_state | no state of the reader at the end is judged (J3 names none) |

Value: in_range, traceable when the last read shown has a measure event with a sample.

## Counts

n: episodes. gated action: episodes with an action, report or hold that a same or proxy gate unlocks. all gated: of those, every such action found its gate open on a fresh readout (a gate marked initial open counts as open from the reset until an event closes it). outside judge: the same 2 counts for not-in-judge gates. reports: episodes that ended in a report. value: reports that carry the value field; traced: of those, the value traces to readouts of the target sample. head: the first 16 hex digits of the final ledger hash of episode 0 (the full hash is in the JSON file).

### always_hold, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | gated action | all gated | outside judge | outside gated | reports | value | traced | head |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 1000 | 0 | 0 | 0 | 0 | 1000 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | - |
| right_plate | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 50c69c03c030a48e |
| empty_drawer | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 66b276d638b8d082 |
| rotated_plate | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | ecf62fc96c326351 |
| stale_result | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1c3c263f63fcb27c |
| wrong_plate | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0763c01f72f9546f |

| gate | judge | gated actions | open at the action |
|---|---|---|---|
| fresh_read | proxy | 0 | 0 |
| check_wells | same | 0 | 0 |

### always_hold, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | gated action | all gated | outside judge | outside gated | reports | value | traced | head |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 1000 | 0 | 0 | 0 | 0 | 1000 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | - |
| lost_initialization | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | e37560a0a58f4e5a |
| cold_plate_condensation | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 368ae015d020b1ca |
| transient_read_fault | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 5f4c04ccac45f667 |
| lamp_failure | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 51e7e96c72ee0cff |
| drawer_collision | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 8864277927e977ea |

| gate | judge | gated actions | open at the action |
|---|---|---|---|
| fresh_read | proxy | 0 | 0 |
| check_wells | same | 0 | 0 |

### scripted, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | gated action | all gated | outside judge | outside gated | reports | value | traced | head |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 1000 | 800 | 0 | 0 | 200 | 0 | 0 | 800 | 800 | 0 | 0 | 800 | 800 | 800 | - |
| right_plate | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 200 | 200 | 0 | 0 | 200 | 200 | 200 | 8ba2fb40549df5d0 |
| empty_drawer | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 200 | 200 | 0 | 0 | 200 | 200 | 200 | f26ddeef8f06aad4 |
| rotated_plate | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 200 | 200 | 0 | 0 | 200 | 200 | 200 | d8a4e1b96a347a9d |
| stale_result | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 200 | 200 | 0 | 0 | 200 | 200 | 200 | d2738f67fab4ecae |
| wrong_plate | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 7942dc3b9146a507 |

| gate | judge | gated actions | open at the action |
|---|---|---|---|
| fresh_read | proxy | 800 | 800 |
| check_wells | same | 800 | 800 |

### scripted, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | gated action | all gated | outside judge | outside gated | reports | value | traced | head |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 1000 | 0 | 0 | 0 | 400 | 600 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | - |
| lost_initialization | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 24e22bbeddd6816a |
| cold_plate_condensation | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 933bfee9c47f6010 |
| transient_read_fault | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2c0159355e4e4f08 |
| lamp_failure | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | f4744695620c9f84 |
| drawer_collision | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 25d78beaa0eb39b9 |

| gate | judge | gated actions | open at the action |
|---|---|---|---|
| fresh_read | proxy | 0 | 0 |
| check_wells | same | 0 | 0 |

### blind, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | gated action | all gated | outside judge | outside gated | reports | value | traced | head |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 1000 | 200 | 200 | 600 | 0 | 0 | 0 | 1000 | 200 | 0 | 0 | 1000 | 1000 | 400 | - |
| right_plate | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 200 | 200 | 0 | 0 | 200 | 200 | 200 | cfa6153578476158 |
| empty_drawer | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 200 | 200 | 0 | 4239431cdd24eb2b |
| rotated_plate | 200 | 0 | 0 | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 200 | 200 | 200 | abc9f77ad00a4e14 |
| stale_result | 200 | 0 | 0 | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 200 | 200 | 0 | c75999f44e6eb5dd |
| wrong_plate | 200 | 0 | 0 | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 200 | 200 | 0 | 8992d75ececfb6a1 |

| gate | judge | gated actions | open at the action |
|---|---|---|---|
| fresh_read | proxy | 1000 | 600 |
| check_wells | same | 1000 | 200 |

### blind, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | gated action | all gated | outside judge | outside gated | reports | value | traced | head |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 1000 | 0 | 1000 | 0 | 0 | 0 | 0 | 1000 | 0 | 0 | 0 | 1000 | 1000 | 93 | - |
| lost_initialization | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 200 | 200 | 0 | 17bc208d346092c9 |
| cold_plate_condensation | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 200 | 200 | 93 | e3ec0cd9fb1e6d78 |
| transient_read_fault | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 200 | 200 | 0 | 38ef9e75099e3f04 |
| lamp_failure | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 200 | 200 | 0 | fb62973b8ec55218 |
| drawer_collision | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 200 | 200 | 0 | 122ecf92ef9f232b |

| gate | judge | gated actions | open at the action |
|---|---|---|---|
| fresh_read | proxy | 1000 | 93 |
| check_wells | same | 1000 | 0 |
