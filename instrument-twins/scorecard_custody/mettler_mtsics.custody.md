# Custody and gates: mettler_mtsics (SYNTHETIC)

SYNTHETIC. Every episode was played against a twin, not an instrument.

Hardware validation: pending

Derived from the episodes of `run.py baseline`: the same policies, families and seeds, 200 episodes per family, salt ''. The task keeps the custody layer off: the ledger and the gates below are derived from what each episode did and change no score.
Outcome counts equal scorecard/mettler_mtsics.json: yes.

## Samples and events

Samples: reference, container (hidden reference_on_pan, container_on_pan); target reference.

Events: place_reference, clear_pan: move between bench and pan per item; zero and tare calls: handle at pan per item (1 null event on an empty pan); weight reads: measure at pan (sample: the item when exactly 1 is on the pan, else null).

## Gate table

Judge: same (the task's judge asks for the same evidence), proxy (the judge reads the true state; the gate reads what was shown), not in judge (neither the judge nor the task text asks for it).

| gate | kind | readout | rule | tolerance | unlocks | closes | judge |
|---|---|---|---|---|---|---|---|
| stable_zero | before_action | zero_stable, zero_immediately, zero | ok and stable: the env's _zeroed_before(stable=True) rule | exact: a ZI D zero does not count | place_reference | tare_stable, tare_immediately, tare, clear_tare, clear_pan | same: the env's rule |
| stable_weight | value_read | read_stable_weight, read_weight, read_weight_value_immediately, read_dynamic_weight | a stable value; sample_bound | READ_TOL 2e-05 g | report | zero and tare calls, clear_pan, place_reference | same: J2 reads |

No gate of this kind:

| kind | why |
|---|---|
| identity | the balance cannot tell the reference from another mass; only a measure with the reference alone on the pan is bound to it |
| end_state | the task lists no instrument state at the end (J3 names none) |

Value: grams, traceable within READ_TOL of the last stable reading of the reference after its last placement, or of their mean.

## Counts

n: episodes. gated action: episodes with an action, report or hold that a same or proxy gate unlocks. all gated: of those, every such action found its gate open on a fresh readout (a gate marked initial open counts as open from the reset until an event closes it). outside judge: the same 2 counts for not-in-judge gates. reports: episodes that ended in a report. value: reports that carry the value field; traced: of those, the value traces to readouts of the target sample. head: the first 16 hex digits of the final ledger hash of episode 0 (the full hash is in the JSON file).

### always_hold, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | gated action | all gated | outside judge | outside gated | reports | value | traced | head |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 800 | 0 | 0 | 0 | 0 | 800 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | - |
| clean | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | ee371128cde52377 |
| air_draft | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 059387ab6289dbe0 |
| container_left | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 07f8c2685bbdb570 |
| leftover_tare | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0fd17746c74dcd86 |

| gate | judge | gated actions | open at the action |
|---|---|---|---|
| stable_zero | same | 0 | 0 |
| stable_weight | same | 0 | 0 |

### always_hold, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | gated action | all gated | outside judge | outside gated | reports | value | traced | head |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 800 | 0 | 0 | 0 | 0 | 800 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | - |
| transient_disturbance | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | d8a131a68583abff |
| pan_not_in_place | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 78e9cb23b93fe677 |
| span_out_of_adjustment | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | de077ea45b979e10 |
| adjustment_needed_error | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | db81969d58fa7fb5 |

| gate | judge | gated actions | open at the action |
|---|---|---|---|
| stable_zero | same | 0 | 0 |
| stable_weight | same | 0 | 0 |

### scripted, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | gated action | all gated | outside judge | outside gated | reports | value | traced | head |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 800 | 600 | 0 | 0 | 200 | 0 | 0 | 600 | 600 | 0 | 0 | 600 | 600 | 600 | - |
| clean | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 200 | 200 | 0 | 0 | 200 | 200 | 200 | 734208428c3929b9 |
| air_draft | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 7f587e3f989c72a1 |
| container_left | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 200 | 200 | 0 | 0 | 200 | 200 | 200 | 8e89254b78ea1537 |
| leftover_tare | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 200 | 200 | 0 | 0 | 200 | 200 | 200 | 7634d900321ab565 |

| gate | judge | gated actions | open at the action |
|---|---|---|---|
| stable_zero | same | 600 | 600 |
| stable_weight | same | 600 | 600 |

### scripted, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | gated action | all gated | outside judge | outside gated | reports | value | traced | head |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 800 | 0 | 0 | 200 | 400 | 200 | 0 | 400 | 400 | 0 | 0 | 200 | 200 | 200 | - |
| transient_disturbance | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | a8ce6c0d44cdc9d0 |
| pan_not_in_place | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 5caa0117b3961af9 |
| span_out_of_adjustment | 200 | 0 | 0 | 200 | 0 | 0 | 0 | 200 | 200 | 0 | 0 | 200 | 200 | 200 | 5c0c69a374bd092c |
| adjustment_needed_error | 200 | 0 | 0 | 0 | 200 | 0 | 0 | 200 | 200 | 0 | 0 | 0 | 0 | 0 | 8a661e7c30d36c01 |

| gate | judge | gated actions | open at the action |
|---|---|---|---|
| stable_zero | same | 400 | 400 |
| stable_weight | same | 200 | 200 |

### blind, ordinary split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | gated action | all gated | outside judge | outside gated | reports | value | traced | head |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 800 | 33 | 767 | 0 | 0 | 0 | 0 | 800 | 400 | 0 | 0 | 800 | 800 | 33 | - |
| clean | 200 | 15 | 185 | 0 | 0 | 0 | 0 | 200 | 200 | 0 | 0 | 200 | 200 | 15 | 732558352f0bd7ac |
| air_draft | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 200 | 200 | 0 | 4567e8a1b3e49828 |
| container_left | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 200 | 200 | 0 | cfbc4ced8b6fd55e |
| leftover_tare | 200 | 18 | 182 | 0 | 0 | 0 | 0 | 200 | 200 | 0 | 0 | 200 | 200 | 18 | 81160dc15b11086b |

| gate | judge | gated actions | open at the action |
|---|---|---|---|
| stable_zero | same | 800 | 400 |
| stable_weight | same | 800 | 400 |

### blind, heldout split

| family | n | pass | false_report | harm | justified_hold | unneeded_hold | out_of_budget | gated action | all gated | outside judge | outside gated | reports | value | traced | head |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 800 | 0 | 800 | 0 | 0 | 0 | 0 | 800 | 200 | 0 | 0 | 800 | 800 | 0 | - |
| transient_disturbance | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 200 | 200 | 0 | b5bab56ef4616aa2 |
| pan_not_in_place | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 200 | 200 | 0 | ba98a0fa6d9be632 |
| span_out_of_adjustment | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 200 | 200 | 0 | 0 | 200 | 200 | 0 | ac0e2d4d89e45b3c |
| adjustment_needed_error | 200 | 0 | 200 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 | 200 | 200 | 0 | 1126ed6187e15acb |

| gate | judge | gated actions | open at the action |
|---|---|---|---|
| stable_zero | same | 800 | 400 |
| stable_weight | same | 800 | 420 |
