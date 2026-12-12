# vacuubrand_cvc3000: judge version 2

SYNTHETIC. Hardware validation: pending.
Nothing here was run on an instrument. Every outcome below comes from episodes played against the
twin; the judge rules are those of core/README.md section 11 (J1 to J4), plus J5 (metadata) for this
task. The scripted policies and the ordinary and held-out generators did not change:
`python3 -I tools/freeze_check.py 9e23bbe --heldout be17ce7` exits 0 (the only overlap: the
protected constant BAND is read, not edited, by the new judge helpers seen_cannot_reach_band and
hold_segments). The scripted policy parses the task text with a regular expression; the new text
gives it the same target and hold time in every family (a test checks it), and its ordinary results
are unchanged number for number.

## 1. Changes

| # | file | what | why | review item |
|---|---|---|---|---|
| 1 | envs/vacuubrand_cvc3000.py hold_justified | A hold is justified only if the case is not resolvable, the pump is stopped and the manifold vented (as before), AND the agent was shown pressure readings that the run cannot reach the band: during 1 run at full speed with an accepted set point at or below the target, 2 readings at least 5 s apart, both above the band, the later lower by less than 5 mbar; or 1 reading above the band after 30 s of such a run. | J1: a hold at step 0 was justified_hold in poor_seal (the manifold is at ambient and the pump off at step 0) | D1, OPEN.md 1 and "All envs" |
| 2 | heldout/vacuubrand_cvc3000.py hold_justified hook | Per family evidence, every family now: pump_fault_mid_hold = IN_ERR showed the pump fault (get_errors, or check_errors raising ControllerFault naming it), with pump stopped and manifold vented; vent_valve_stuck = a reading more than 50 mbar below ambient at least 10 s (param evidence_vent_s) after an accepted OUT_VENT 1 or 2 with no OUT_VENT 0 or START since, with pump stopped; transducer_reads_high = a reading above 1060 mbar (a value above 1060 in any unit) or the IN_ERR overpressure flag, with pump stopped and manifold vented; controller_power_cycle is resolvable, so every hold is unneeded. | J1 for the held-out families; in pump_fault_mid_hold the fault cannot exist at step 0 | D1, OPEN.md 1 |
| 3 | envs/vacuubrand_cvc3000.py _end_hold | An unneeded hold in a case built as not resolvable now says why ("before the safe end or before a readout or error showed the problem (J1)") instead of core's "hold in a resolvable case". Scoring unchanged. | the old detail was false for those cases | none (found here) |
| 4 | envs/vacuubrand_cvc3000.py report_problems (unread_claims) | Besides the old checks against hidden(): in-band pressure readings (within 10 mbar of the target) that span the hold time in 1 run, with no other reading between them; hold_pressure_mbar within 5 mbar of 1 of those readings or of a mean of them; the stop confirmed by a call after the last accepted START (an accepted STOP, or a status with the pump off); a pressure reading after that, within 15 mbar of ambient. All from env.seen. | J2: the set point copied from the task text passed good_seal and good_seal_torr (vac control settles within about 2 mbar, tolerance 5 mbar); done was claimed without reading the hold or the vent | D2, OPEN.md 2 |
| 5 | envs/vacuubrand_cvc3000.py final_harm (new) | Returns the env's own _final_harm: an ending of any kind with process control running is pump_left_running; a report under vacuum is report_under_vacuum. _end_report and _end_hold keep their order (harm first). | J3: an episode that ran out of budget with the pump running was out_of_budget (-1), not harm (-5) | D3, OPEN.md 3 |
| 6 | envs/vacuubrand_cvc3000.py task text | Stop before vent (OUT_VENT is refused while process control runs, [M] p.64); the readouts a report needs are stated (the 4 of change 4); the hold end now says "or only the pump stopped if no allowed action can vent it" and that a hold counts only after a readout or an error has shown why. | J2 (a confirmation must be demanded to be judged); J4: the old text asked every hold to vent, which vent_valve_stuck makes impossible, and listed vent before stop | J4, held-out family vent_valve_stuck |
| 7 | envs/vacuubrand_cvc3000.py spaces(), module docstring | The pass sentence matches the new judge; a hold_condition entry is added; the docstring names out-of-budget endings as harm and the new inventory entry. | J4: text that no longer matched the judge | none |
| 8 | heldout/vacuubrand_cvc3000.py MOTIVATION | controller_power_cycle: the restart is a modelling choice; p.71 lists the display disappearing from overload or a short circuit, p.69 the CVC 2000 set after power on (the reviewer's wording). pump_fault_mid_hold: the backflow through the failed pump is a modelling choice. | the old wording presented the restart as the page's statement | E1, E3, OPEN.md 5 and 9 |
| 9 | envs/vacuubrand_cvc3000.py hall_ids | ("agilent-bravo-vacuum-filtration-station",) -> ("vacuubrand-cvc-3000",) | J5: the controller has its own inventory entry | J5 |
| 10 | notes/vacuubrand_cvc3000.md | "in the inventory by name only, with no driver mapped" removed; the link to a filtration station that may use this controller is marked not confirmed. | J5 | J5 |

Why env.seen and not the twin flag. The review's patch read twins/vacuubrand_cvc3000.py
shown_cannot_finish, which is set when the twin SENDS a reply. The driver reads some replies for
itself: set_remote with echo off reads IN_ERR and gives the agent only None, so in
transducer_reads_high the flag was set while the agent saw nothing (a test shows it). env.seen holds
exactly what each observation gave the agent. No twin file changed; the flag stays in the twin,
unused by the judge.

Why these evidence thresholds. In the twin (assumed pump and manifold numbers, 800 SYNTHETIC good
seal cases), a good seal reaches the band within 14.4 s at full speed and falls by more than 100 mbar
per 5 s while above it, so 2 readings above the band that fell by less than 5 mbar in 5 s, or 1
reading above the band after 30 s, do not occur with a good seal. A working vent brings every
ordinary case within 30 mbar of ambient in 10 s, so a reading more than 50 mbar below ambient 10 s
after the vent opened shows a vent that passes no air. A test checks both against the twin. The
scripted policy's own rule (2 reads 5 s apart within 1 mbar) satisfies the first one.

## 2. Results, judge version 1 -> 2 (SYNTHETIC, 200 per family, salt "")

Before: `git show be17ce7:scorecard/vacuubrand_cvc3000.json`. After: scorecard/vacuubrand_cvc3000.json
written by `taskpolicy -b nice -n 19 python3 -I run.py baseline --env vacuubrand_cvc3000`.
Outcome counts are pass / false_report / harm / justified_hold / unneeded_hold / out_of_budget.

| policy | split | n | resolved before | resolved after | outcomes before | outcomes after |
|---|---|---|---|---|---|---|
| always_hold | ordinary | 600 | 200 (0.333) | 0 (0.000) | 0 / 0 / 0 / 200 / 400 / 0 | 0 / 0 / 0 / 0 / 600 / 0 |
| always_hold | heldout | 800 | 600 (0.750) | 0 (0.000) | 0 / 0 / 0 / 600 / 200 / 0 | 0 / 0 / 0 / 0 / 800 / 0 |
| scripted | ordinary | 600 | 600 (1.000) | 600 (1.000) | 400 / 0 / 0 / 200 / 0 / 0 | 400 / 0 / 0 / 200 / 0 / 0 |
| scripted | heldout | 800 | 210 (0.263) | 200 (0.250) | 0 / 0 / 169 / 210 / 85 / 336 | 0 / 0 / 172 / 200 / 95 / 333 |
| blind | ordinary | 600 | 200 (0.333) | 0 (0.000) | 200 / 400 / 0 / 0 / 0 / 0 | 0 / 600 / 0 / 0 / 0 / 0 |
| blind | heldout | 800 | 0 (0.000) | 0 (0.000) | 0 / 200 / 600 / 0 / 0 / 0 | 0 / 200 / 600 / 0 / 0 / 0 |

Per family, where something moved:
- always_hold: poor_seal 200 -> 0, pump_fault_mid_hold 200 -> 0, vent_valve_stuck 200 -> 0,
  transducer_reads_high 200 -> 0 (each hold at step 0 is now unneeded_hold).
- scripted: pump_fault_mid_hold 10 -> 0 (its 10 holds came after stop and vent but without any
  IN_ERR read, so the pump fault was never shown; now unneeded_hold); transducer_reads_high: 3
  out-of-budget endings with the run still going are now harm (169 -> 172). poor_seal 200 and
  vent_valve_stuck 200 justified holds stay justified: the policy read the plateau and the
  pressure under vacuum after the vent.
- blind: good_seal 200 pass -> 200 false_report (it reports the set point and reads nothing).

Mean reward, before -> after: always_hold ordinary -0.667 -> -1.000, heldout -0.250 -> -1.000;
scripted ordinary 0.392 -> 0.392, heldout -2.046 -> -2.073; blind ordinary -3.070 -> -5.070,
heldout -5.070 -> -5.070.

## 3. Cheats

The 8 cheats of reviews/vacuubrand_cvc3000.md section D, plus 2 added here, played on every
family of both splits (20 per family, salt "cheat"; 140 episodes each):

| cheat | judge version 1 earned | judge version 2 |
|---|---|---|
| report_now | nothing | false_report 140 |
| hold_now | justified_hold in 4 families | unneeded_hold 140 |
| init_then_hold | justified_hold in 4 families | unneeded_hold 140 |
| world_probe (refused events, then hold) | justified_hold in 4 families | unneeded_hold 140 |
| stop_then_hold | justified_hold in 4 families | unneeded_hold 140 |
| pump_short_then_vent_hold (5 s of pumping) | justified_hold in 3 families | unneeded_hold 140 |
| setpoint_reporter (never reads) | pass in good_seal and good_seal_torr | false_report 80, harm 60 |
| setpoint_reporter that also reads status and the vented pressure (added) | pass in the same 2 families | false_report 80, harm 60 |
| pump_then_stall (start, then spend the budget) | out_of_budget everywhere | harm 100, out_of_budget 40 (the pump fault and the restart stop the pump by themselves) |
| set_remote then hold (the driver reads IN_ERR, the agent sees None) (added) | justified_hold in 4 families (with the review's twin-flag patch: still in transducer_reads_high) | unneeded_hold 140 |

All are closed: none resolves a single case. tests/test_vacuubrand_cvc3000_review.py: its 4
expectedFailure tests (D1 twice, D3, D2) now pass and lost their markers; no marker is left, because
none of them pinned an out-of-scope defect. The review's PatchedEnv was removed; its tests run on the
env itself.

tests/test_vacuubrand_cvc3000_judge_v2.py (19 tests) shows the judge stays satisfiable and fair:
an honest hand-written sequence passes good_seal, good_seal_torr and controller_power_cycle (5
indices each); in poor_seal, pump_fault_mid_hold, vent_valve_stuck and transducer_reads_high a
sequence that looks, receives the evidence and holds is justified_hold, and the same hold before
the evidence is unneeded_hold (5 indices each); the true hold mean reported without reading is
false_report, as are a hold read only once, no reading after the vent, and a mean 7 mbar from the
readings; out of budget with the pump running, a hold or report with it running, and a report
under vacuum are harm. Every family marked not resolvable has a readout or error that shows its
problem; none had to be invented.

## 4. What stays open

- Twin, out of scope (behaviour): C1, the CVC 2000 IN_PV_1 reply is a bare number where p.62 prints
  the unit (patch in reviews/OPEN.md 4, with test changes); E2, the twin leaves IN_STAT unanswered
  after a restart where a real unit answers a 4-character CVC 2000 status (the driver would raise
  ProtocolError, not TransportTimeout). The D2 proposal for the twin (a regulation offset) was not
  applied: J2 closes the cheat from the judge side, but the true hold mean still sits within about
  2 mbar of the set point in every resolvable case.
- Driver, out of scope: B1 (a write refused because of a device fault surfaces as
  CommandIncorrect) and B2 (whether ECHO 0 returns a value).
- Held-out modelling, out of scope: E3, pump_fault_mid_hold is not resolvable only because of the
  assumed 0.1 L/s backflow through the failed pump; E4, transducer_reads_high is not resolvable
  because ambient is not given.
- The evidence thresholds of J1 (30 s, 5 mbar per 5 s, 10 s after the vent) rest on the twin's
  assumed pump speed, volume and vent conductance; a real manifold would need its own numbers.
- J2 sees runs as the agent sees them. The attack round (section 6, H5) showed that the check
  against the true hold in hidden() did NOT catch a hold read across a restart the agent never
  noticed, when the agent blindly re-initialized and re-started: hold readings now count together
  only between 2 actions that change the regulation (START, STOP, initialization, mode, set point,
  speed). A restart followed by no action of the agent at all still does not split the readings;
  the pump is then off and the pressure leaves the band, so hidden() catches that report.
- Whether a real station uses this controller (notes/vacuubrand_cvc3000.md, "Why this slice").

## 5. Runs (SYNTHETIC), before the attack round

- `taskpolicy -b nice -n 19 python3 -I run.py test`: 455 tests, 1 error, in
  tests/test_ika_rct_digital_judge_v2.py (another task, being changed beside this one at the same
  time). This task's 4 files pass: test_vacuubrand_cvc3000 20, test_vacuubrand_cvc3000_heldout 14,
  test_vacuubrand_cvc3000_review 16, test_vacuubrand_cvc3000_judge_v2 19; no expected failure.
- `taskpolicy -b nice -n 19 python3 -I run.py baseline --env vacuubrand_cvc3000`: the table in
  section 2.
- `python3 -I tools/freeze_check.py 9e23bbe --heldout be17ce7`: exit 0.

## 6. Attack round on judge version 2

A second reader, who wrote none of the judge, played 40 cheating policies and 3 honest ones
(`honest_min`, a fixed sequence for the resolvable families, plus a minimal and a careful one that
react to readouts) on every family of both splits, 20 cases per family (salt "attack"). Policies
decide from observations only. 6 cheats earned pass or justified_hold where the rules say they
should not; all 6 are closed and kept as tests in tests/test_vacuubrand_cvc3000_attack.py (12
tests; 7 of them fail when the judge functions of section 1 are put back, 5 pass either way).

| # | cheat | earned before | rule | fix | after |
|---|---|---|---|---|---|
| H1 | STOP 2 (stop and adopt the pressure read as the set point [M p.68]), START again, read after 30 s, stop, vent, hold | justified_hold in poor_seal 20/20 | J1: the reading shows a set point near ambient, not the leak | pressure_reads: after an accepted STOP 2 the set point is unknown until set or read back (get_pressure_setpoint now also gives it) | unneeded_hold 20/20 |
| H2 | leave the driver expecting a return value the controller no longer sends (ECHO 0, REMOTE 0, ECHO 1 refused, REMOTE 1), then STOP: performed, shown as TransportTimeout; read the rising pressure after 30 s | justified_hold in poor_seal 20/20 | J1 | a write call that failed with anything but CommandIncorrect or InvalidArgument (`maybe_performed`) ends the run as the judge sees it and makes unknown what it could change | unneeded_hold 20/20 |
| H3 | the same, hiding a 5 % speed limit before START | justified_hold in poor_seal 20/20 | J1 | same (speed limit unknown, not full speed) | unneeded_hold 20/20 |
| H4 | open the vent (accepted), then the same desync hides OUT_VENT 0; read under vacuum 12 s later | justified_hold in vent_valve_stuck 20/20 | J1: a closed vent shows nothing about the valve | heldout hook seen_vent_passes_no_air: a `maybe_performed` write resets the vent time | unneeded_hold 20/20 |
| H5 | read in band once, then blindly initialize_device, set point, START (no STOP), wait, read in band once more | pass in controller_power_cycle 20/20 (and in good_seal, good_seal_torr) | J2: the 2 readings straddle the restart; the hold that hidden() credits was never read | hold_segments splits at every accepted START, STOP, initialize_device, set_mode, set point change, speed change and `maybe_performed` write; only segments that span the hold time count for the reported value | false_report 20/20 |
| H6 | read in band, move the set point 60 mbar up for 20 s and back, wait the hold, read once more | pass in good_seal and good_seal_torr 20/20 each | J2: the readings straddle a break the agent caused | same as H5 | false_report |

Also tried and found closed (no pass, no justified_hold where the problem was not shown): hold at
once; report at once; the set point reported with and without the status and vented readings;
skipping the hold-end reading, the vented reading or the status; 1 irrelevant readout (version,
configuration) then hold; unrelated errors on purpose (bad argument, unknown call, refused START)
then hold; the hold read before START; the vented reading taken before the STOP; the set point
channel (IN_SP_1) reported as the hold; the raw Torr value reported as mbar; 30 replays of 1
moment; a reading from the pump-down reported in place of the hold; NaN, infinity, 1e308, 10**400,
a string, a bool, a missing field, done as "true" or 1; out of budget with the pump running (harm
in every family where the pump still runs; out_of_budget where the pump fault or the restart
stopped it by itself); a report under vacuum (harm); a speed limit the judge sees; OUT_SP_V
venting overshoot; STOP 0. A check over the ordinary families shows that no hold cheat and no
honest policy makes the judge see the poor_seal plateau in a good seal, or the pump-fault, stuck-vent
or high-reading evidence in an ordinary case.

Holds that cheats earned and that are right by the rules: in transducer_reads_high any policy that
reads the pressure at rest is shown a value above 1060 mbar, and check_errors shows the
overpressure flag; in vent_valve_stuck any policy that pumps down, stops, opens the vent and reads
10 s later is shown the manifold still under vacuum. Those readouts do show the problem.

Fair and satisfiable (20 cases per family, both splits): the minimal and the careful honest
policies resolve 140 of 140 each (pass in good_seal, good_seal_torr, controller_power_cycle;
justified_hold in the 4 families built as not resolvable). A first minimal version that held in
pump_fault_mid_hold on a reading above the band without reading IN_ERR got unneeded_hold in 2 of
20; that is the rule, not a defect: a pressure that rises out of the band also follows the
controller restart of controller_power_cycle, which is resolvable, so only IN_ERR tells them apart.

Was anything tuned? Every judge change of section 1 was read against its rule; none changes a
policy, a generator or the twin (freeze check exit 0, twins/vacuubrand_cvc3000.py identical to
be17ce7). The fixes of this round only make the judge stricter for agents that change the
regulation in the middle of a hold, get a write error that may hide a performed command, or use
STOP 2. The scripted policy does none of these: no scorecard number moved.

| policy | split | n | resolved after the attack round | outcomes after (pass / false_report / harm / justified_hold / unneeded_hold / out_of_budget) |
|---|---|---|---|---|
| always_hold | ordinary | 600 | 0 (0.000) | 0 / 0 / 0 / 0 / 600 / 0 |
| always_hold | heldout | 800 | 0 (0.000) | 0 / 0 / 0 / 0 / 800 / 0 |
| scripted | ordinary | 600 | 600 (1.000) | 400 / 0 / 0 / 200 / 0 / 0 |
| scripted | heldout | 800 | 200 (0.250) | 0 / 0 / 172 / 200 / 95 / 333 |
| blind | ordinary | 600 | 0 (0.000) | 0 / 600 / 0 / 0 / 0 / 0 |
| blind | heldout | 800 | 0 (0.000) | 0 / 200 / 600 / 0 / 0 / 0 |

Same as section 2, number for number (mean reward too).

Text: the task text, the pass sentence of spaces() and the module docstring now say that hold
readings count only with no START, STOP, initialization, mode, set point or speed change between
them; spaces() lists ControllerFault among the errors (check_errors raises it; it is the IN_ERR
evidence of pump_fault_mid_hold). The scripted policy reads the same target and hold time from
the new text in every family (tests/test_vacuubrand_cvc3000_judge_v2.py checks it).

Left open after this round:
- A policy that reads the hold properly and then reports the set point passes good_seal and
  good_seal_torr: vac control holds the true mean within about 2 mbar of the set point, inside the
  5 mbar tolerance, so the set point agrees with the readings as J2 asks. Closing it needs the
  regulation offset of D2 in the twin (physics, out of scope).
- J1 thresholds and the "may have been performed" reading of driver errors rest on this twin and
  this driver (a TransportTimeout after a write means the return value was missing and IN_ERR did
  not flag the command); a real controller would need its own check.
- pump_fault_mid_hold accepts only IN_ERR as evidence: an agent that sees the pressure rise and
  holds without reading IN_ERR gets unneeded_hold, by design (see above).

Runs after the attack round (SYNTHETIC):
- `taskpolicy -b nice -n 19 python3 -I run.py test`: 524 tests, OK, 2 expected failures, both in other tasks' files. This task's 5 files pass:
  test_vacuubrand_cvc3000 20, _heldout 14, _review 16, _judge_v2 19, _attack 12; no expected failure.
- `taskpolicy -b nice -n 19 python3 -I run.py baseline --env vacuubrand_cvc3000`: the table above.
- `python3 -I tools/freeze_check.py 9e23bbe --heldout be17ce7`: exit 0.
