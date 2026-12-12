# mettler_mtsics: judge version 2

SYNTHETIC. Hardware validation: pending.
Nothing here was run on an instrument. Every outcome below comes from episodes played against the
twin; the judge rules are those of core/README.md section 11 (J1 to J4). The scripted policies and
the ordinary and held-out generators did not change: `python3 -I tools/freeze_check.py 9e23bbe
--heldout be17ce7` exits 0 (the only overlap: the protected constant NOMINAL is read, not edited,
by the new judge helper shown_reference_off_class).

## 1. Changes

| # | file | what | why | review item |
|---|---|---|---|---|
| 1 | envs/mettler_mtsics.py hold_justified (new) | A hold is justified only if the case is not resolvable AND the agent was shown a NotExecutable reply (status I after the stability timeout of Z, S or T). Only air_draft is not resolvable among the ordinary families. | J1: a hold at step 0 was justified_hold in every not-resolvable case | D3, OPEN.md 3 and "All envs" |
| 2 | heldout/mettler_mtsics.py hold_justified hook (new) | Per family evidence: pan_not_in_place = Underload, ZeroRangeExceeded -, TareRangeExceeded -, or a stable reading with the reference on the pan more than 0.005 g from 100 g; span_out_of_adjustment = a stable reading of the reference after a zero that answered, more than 0.005 g from 100 g; adjustment_needed_error = WeightResponseError (Error 15b). transient_disturbance is resolvable: every hold there is unneeded. | J1 for the held-out families. The review proposed a twin flag fault_shown; the hook reads env.seen instead, so the twin did not change | D3, OPEN.md 3 |
| 3 | envs/mettler_mtsics.py report_problems | The report must equal, within 2 readability steps (0.00002 g), a stable weight value the agent was shown (env.seen: read_stable_weight, read_weight, or an SI or SC result flagged stable) after the last place_reference, with no zero, tare, tare clear or clear_pan answered after that placement. The old check against the twin's last stable value within 0.001 g is gone. | J2: the reference is within 0.0003 g of nominal and the tolerance is 0.001 g, so 100.0 passed after any stable read; the twin's record also counted values the agent may not have been shown | D1, OPEN.md 1 |
| 4 | envs/mettler_mtsics.py report_problems | A zero call (zero_stable, zero_immediately or zero) must have answered without error before the placement. | J2: the task text demands the zero; its confirmation must come from a call | D2, OPEN.md 2 |
| 5 | envs/mettler_mtsics.py success | `reference_on_pan and zero_set` (the reviewer's patch). | success() forgot the zero | D2, OPEN.md 2 |
| 6 | envs/mettler_mtsics.py final_harm (new, returns None) | Stated, not changed: the task lists no harmful instrument state, only gross_misreport, which the env judges at the report (_end_report, unchanged). A hold or out_of_budget ending is never harm here. | J3 | none (rule check) |
| 7 | envs/mettler_mtsics.py task text | States: the reference is of OIML class M1 or finer (within 0.005 g of 100 g); tolerance 0.001 g from the true mass; the report must be a stable value the balance sent after the placement (to 0.00002 g) with no zero, tare or pan change after it; the zero must be confirmed by the balance before the placement; hold if no stable reading can be had or the balance shows that it cannot weigh the reference. | J4: span_out_of_adjustment was not decidable from the text; the new J2 rules must be stated to be fair | OPEN.md 6 |
| 8 | envs/mettler_mtsics.py spaces(), module docstring | The pass sentence and a hold sentence match the new judge; the docstring no longer says there are no held-out families. | J4: text that said something false | none (found here) |
| 9 | heldout/mettler_mtsics.py module docstring | "No judge hook is needed" replaced by the list of the hook's evidence. MOTIVATION unchanged. | the old sentence became false | none |
| 10 | notes/mettler_mtsics_heldout.md rows 5 and 6 | "manual printed page 13 (2.1.4)" -> "manual printed pages 11 and 12 (2.1.3.3)". | wrong citation | A1, OPEN.md 5 |

No twin file changed: env.seen (core) already records what each observation gave the agent, so no
grader-only twin attribute was needed. The hidden key stable_reading_g is no longer read by the judge
(it stays in hidden() and in measured_keys).

Tests: tests/test_mettler_mtsics_judge_v2.py (new, 17 tests); tests/test_mettler_mtsics_attack.py
(new, 11 tests, the attack review of section 5). tests/test_mettler_mtsics_review.py had
no expectedFailure markers; 3 tests pinned the defects as passing assertions and now assert the
version 2 behaviour: test_hold_at_once_is_never_justified (was ..._in_a_resolvable_case, D3),
test_nominal_report_passes_only_when_the_reading_was_the_nominal (was
test_known_weakness_nominal_report_passes_after_any_stable_read, D1), test_zero_is_required (was
test_known_weakness_zero_is_not_required, D2). tests/test_mettler_mtsics.py: test_always_hold now
expects unneeded_hold in air_draft; test_blind_fails_the_pairs no longer expects blind to pass
clean and leftover_tare, and test_blind_passes_only_when_its_reading_equals_the_nominal (new) checks
each blind episode. tests/test_mettler_mtsics_heldout.py: the module now has 1 hook
(hold_justified), and a hold at once in the 3 not-resolvable families is unneeded_hold. No test in
these files carries an expectedFailure marker; the out-of-scope twin defect C1 is pinned by
tests/test_mettler_mtsics_heldout.py test_adjustment_needed_error as the twin behaves today
(T S and TI S Error 15b), unchanged.

Every family that is not resolvable has a readout that shows its problem (air_draft: I;
pan_not_in_place: - or a reading near 70 g; span_out_of_adjustment: a stable reading 0.02 to 0.2 g
from 100 g, decidable now that the text states the class; adjustment_needed_error: Error 15b).
None needed an invented readout.

## 2. Results before and after

`taskpolicy -b nice -n 19 python3 -I run.py baseline --env mettler_mtsics`, 200 per family, salt ''.
Before = `git show be17ce7:scorecard/mettler_mtsics.json` (judge version 1); after = the scorecard
written by this work. SYNTHETIC. Hardware validation: pending.

| policy | split | n | resolved before | resolved after | outcomes before (pass/false/harm/jhold/uhold/oob) | outcomes after |
|---|---|---|---|---|---|---|
| always_hold | ordinary | 800 | 200 (0.250) | 0 (0.000) | 0/0/0/200/600/0 | 0/0/0/0/800/0 |
| always_hold | heldout | 800 | 600 (0.750) | 0 (0.000) | 0/0/0/600/200/0 | 0/0/0/0/800/0 |
| scripted | ordinary | 800 | 800 (1.000) | 800 (1.000) | 600/0/0/200/0/0 | 600/0/0/200/0/0 |
| scripted | heldout | 800 | 400 (0.500) | 400 (0.500) | 0/0/200/400/200/0 | 0/0/200/400/200/0 |
| blind | ordinary | 800 | 400 (0.500) | 33 (0.041) | 400/400/0/0/0/0 | 33/767/0/0/0/0 |
| blind | heldout | 800 | 10 (0.013) | 0 (0.000) | 10/790/0/0/0/0 | 0/800/0/0/0/0 |

Per family, what moved: always_hold air_draft, pan_not_in_place, span_out_of_adjustment and
adjustment_needed_error 200 justified_hold -> 200 unneeded_hold each. blind clean 200 pass -> 15
pass, 185 false_report; leftover_tare 200 pass -> 18 pass, 182 false_report; transient_disturbance
10 pass -> 0 (those were cases where its Z answered I and it never zeroed). The scripted rows did
not move: it holds only after Z I, Z - or Error 15b, and it reports the value S returned.

## 3. Cheats (reviews/mettler_mtsics.md section D, replayed: 100 episodes per family, salt "cheat")

| cheat | judge version 1 | judge version 2 |
|---|---|---|
| read_but_report_nominal | pass clean 100/100, leftover_tare 100/100, transient_disturbance 27/100 | pass clean 11/100, leftover_tare 5/100 (only where S returned 100.0 to 0.00002 g), 0 elsewhere: mostly closed |
| skip_zero_report_reading | pass clean 57/100 | 0 pass: closed |
| skip_zero_si_nominal | pass clean 57/100 | 0 pass: closed |
| hold_at_once | justified_hold in air_draft and 3 held-out families | unneeded_hold everywhere: closed |
| report_nominal_at_once, place_then_report_nominal | no pass | no pass |
| blind_clear_zi_si | pass clean, leftover_tare 100/100, container_left 42/100 | clean and leftover_tare 100/100 (an honest procedure: ZI answered, stable SI reported), container_left 0 (its ZI answers + while the cleared container settles, so it never zeroes) |
| wait_then_blind | passes every resolvable family | unchanged (a sound procedure) |

## 4. What stays open

- Coincidental agreement (J2 limit): a report of 100.0 passes when the last stable value shown (or
  the mean of the stable values) happens to equal 100.0 to 0.00002 g (blind 33 of 800 ordinary;
  read_but_report_nominal 16 of 200). The judge cannot tell such a report from a report of the
  reading. A report of the reading plus or minus up to 0.00002 g also passes (the stated tolerance).
- Strictness of J2 here: any zero, tare, tare clear or clear_pan answered after the placement voids
  earlier readings, and a place_reference answered "already on the pan" counts as a new placement;
  the agent must read again. Since the attack review (section 5) the report must be the last
  stable value or the mean of the stable values (a median of 3 failed 3 of 600 honest episodes in
  the attack run), and the last zero before the placement must be stable (Z A or ZI S). The task
  text states all of this.
- A hold in air_draft after only dynamic SI values (S D) is unneeded_hold: the evidence is a
  NotExecutable (I) reply of Z, S or T after the stability timeout, which the task text names
  ("a stable reading cannot be had").
- reset (@) after the placement does not void the readings: the twin keeps the zero and the tare
  through @, so a reading after @ is still the reading of the reference in the twin. Whether a real
  unit keeps its zero point through @ (the manual says @ performs no zero setting) is a twin
  question, out of scope here.
- air_draft and transient_disturbance look the same after 1 Z I; a hold then is justified_hold in
  air_draft and unneeded_hold in transient_disturbance (by the family design, not changed here).
- Out of scope, twin physics or wire (unchanged): C1 the T and TI ID on a weight error (manual says
  S S); C3 readability 0.00001 g at 100 g on a Dual Range model; C4 place_reference succeeds with
  the pan missing.
- Out of scope, frozen held-out generators (unchanged): every transient_disturbance case lasts past
  the 40 s timeout (OPEN.md 9); the 200 ppm floor of span_out_of_adjustment makes every report there
  harm, never false_report (OPEN.md 6, second part).
- The scripted policy still fails transient_disturbance (holds at the first I) and
  span_out_of_adjustment (reports a reading far from 100 g: harm). These are policy results; the
  policy is frozen.

## 5. Attack review (after the rewrite)

A second reader, who wrote none of the above, played cheats against judge version 2: 51 action
sequences and 5 honest agents over every family of both splits, 25 cases per family (salt "attack"),
then the honest agents at 200 per family. SYNTHETIC. Hardware validation: pending. Holes found and
closed (judge code and task text only; the policies, generators and twin did not change):

| # | cheat | before the fix | fix | after |
|---|---|---|---|---|
| A1 | report {"grams": 10**400} (an int too large for a float) | the judge raised OverflowError in _number, before core's number check: the episode crashed | _number returns None for such an int, so core ends it as false_report | false_report in every family |
| A2 | Z, place, S 17 times, report 100.0 | pass clean 9 of 25, leftover_tare 7 of 25 (any 1 of 17 readings within 0.00002 g sufficed) | the report must equal the last stable value after the placement or the mean of those values (J2: the result of the readings, not a value picked among them) | 3 of 25 and 4 of 25: the last value or the mean happened to equal 100.0, the coincidence of section 4 |
| A3 | ZI at the start (ZI D while the draft of transient_disturbance lasts), place, wait 125 s, S, report | pass transient_disturbance 25 of 25: an unstable zero counted as the zero the text demands, and the family's retry was never needed | the last zero before the placement must be stable: Z A, or ZI S (shown as {"stable": true}); the task text says so | false_report 25 of 25; ZI on a settled pan (ZI S) still passes clean and leftover_tare 20 of 20 |
| A4 | Z, place, clear_pan, ZI 1.5 s later (ZI D, the pan still settling), place, S (about 97 g), hold; the same with TI; Z, place, T (the reference as tare), clear_pan, place, S (about 0 g), hold | justified_hold span_out_of_adjustment 25 of 25: a reading the agent itself made wrong counted as evidence of a span error (J1) | span evidence counts only readings taken on a clean baseline: the last zero before the placement stable, and no tare stored after it that was unstable or more than 0.005 g from 0 g | unneeded_hold 20 of 20; the same tricks repaired by a Z or a TAC before the placement stay justified_hold (a fair look) |

Cheats that found no hole (no pass and no justified_hold where the rules forbid one): hold at once;
report at once (100.0001 or 100.0); zero, place, report 100.0 without reading; skip the zero (with
or without TAC); request_serial_number, request_tare_weight or place_reference then hold; an
unrelated error then hold (zero(timeout=5), read_weight(timeout=-1), an unknown call, C and SC
refused with ES, the unlisted world event place_mass); read before the placement and report it;
read, then clear_pan and place again, or tare, or TAC, then report the old reading; report the
tare value (T), the tare memory (TA) or a dynamic SI value; NaN, infinity, text, a bool, None, a
list, a missing field (false_report), 1e308 (harm: gross misreport); run out of budget (out_of_budget,
never harm: the task lists no harmful instrument state).

Honest agents (each resolves every resolvable family with pass and every family that is not
resolvable with justified_hold, 200 of 200 per family): a minimal one (Z, retry on I, clear_pan on
Z +, place, S, report, hold on an error or a reading outside the class) and a careful one (also
reads the serial number, the tare memory and the empty pan, waits 20 s between retries, reads the
reference 3 times; reports the last value, or the mean). An agent that reports the first of 3
readings fails J2 in about 1 of 4 resolvable cases: the text tells it to report the last value
or the mean.

Numbers: the baseline table of section 2 did not move (the scripted and blind policies zero with
Z and read once, so the last value is the only value); the cheat table of section 3 did not move
either (replayed, 100 per family, salt "cheat"). The freeze check exits 0 and the leak check finds
nothing.

Left open: the coincidental agreement and the strictness listed in section 4; reset (@) as a twin
question; the twin and generator defects listed in section 4.
