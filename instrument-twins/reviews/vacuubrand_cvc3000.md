# Review: vacuubrand_cvc3000 (VACUUBRAND CVC 3000 vacuum controller)

Status: SYNTHETIC. Hardware validation: pending.
Nothing in this slice, and nothing in this review, was run on an instrument. Every source below
was read; every number below comes from episodes against the twin.

Reviewed: drivers/, twins/, params/, evidence/, notes/, tests/ of the slice, envs/vacuubrand_cvc3000.py
(frozen at 9e23bbe), heldout/vacuubrand_cvc3000.py, tests/test_vacuubrand_cvc3000_heldout.py,
notes/vacuubrand_cvc3000_heldout.md, scorecard/vacuubrand_cvc3000.json and .md.

Sources opened for this review:
- [M] CVC 3000 user manual, third-party web copy, pages 61 to 69, 71 and 72:
  https://www.manualsdir.com/manuals/715264/vacuubrand-cvc-3000.html?page=62 (change page=).
  Read through a text extraction of each page; table cells lose their borders there, so a cell
  assignment is a reading, not a certainty. The maker PDF was not opened.
- [D] PyLabware vacuubrand_cvc_3000.py (MIT) at fbf287c7866ad3ac1e1a3bc44845035b8ae4a7b9, read
  as text through the repository API (579 lines). Not imported, not run.
- Pump page https://shop.vacuubrand.com/en/22614080 (ME 4C NT +2AK).
- PyLabware issue list (1 issue, no body), to check a claim in the held-out notes.

Severity: critical = a claim or number is wrong or unsupported, or a cheat is rewarded;
major = misleading; minor = small or cosmetic.

## Summary

| # | severity | finding | fixed here? |
|---|---|---|---|
| D1 | critical | A hold with no readout at all is judged justified_hold in poor_seal and in 3 of 4 held-out families | no: envs/ frozen; patch below, demonstrated in tests |
| D2 | critical | Reporting the set point without ever reading the pressure passes good_seal and good_seal_torr | no: task design in envs/; proposal below |
| A1 | critical | Evidence exchange-echo-setpoint: no source shows the echo text; the cited line sends OUT_SP_V, not OUT_SP_1 | yes: removed |
| A2 | critical | Evidence reply-in-pv-1-cvc2000 ("0200", status document): p.62 prints "XXXX mbar/Torr/hPa", with the unit | yes: corrected to "0200 mbar" |
| D3 | major | An episode that runs out of budget with the pump running ends out_of_budget (-1), not harm (-5) | no: envs/; patch below |
| C1 | major | Twin answers CVC 2000 IN_PV_1 with a bare number; p.62 prints the unit | no: held-out test asserts the bare form; patch below |
| E1 | major | controller_power_cycle motivation: p.71 "display disappears" gives causes and remedy but does not say the controller restarts | no: heldout/ not editable here |
| E2 | major | controller_power_cycle's visible signature leans on the twin not answering CVC 2000 IN_STAT; a real unit answers it (4 characters, p.63) | no: documented in notes |
| T1 | major | tests/test_vacuubrand_cvc3000.py failed (asserted an empty heldout split) | yes |
| C2 | minor | reached_band labelled published; the +/- 1 is a CVC 2000 rule applied to the CVC 3000 status | yes: derived |
| C3 | minor | ultimate_pressure note says absolute; the page does not | yes |
| C4 | minor | Twin set IN_ERR overpressure only after the first time step | yes |
| C5 | minor | Twin refused OUT_SP_V in the CVC 2000 set (listed on p.63) and accepted STOP 0 there (p.64 lists 1 and 2) | yes |
| B1 | minor | A write refused because of a device fault surfaces as CommandIncorrect, not ControllerFault | no: noted |
| B2 | minor | set_echo(0): whether the controller returns a value for ECHO 0 is unknown; a late return value would be read as the IN_ERR reply | no: noted |
| E3 | minor | pump_fault_mid_hold: the manual's cause of the pump fault is a removed cable; the backflow is a modelling choice, and "not resolvable" depends on it | no: noted |
| E4 | minor | transducer_reads_high "not resolvable" is defensible but rests on ambient not being given | no: noted |
| E5 | minor | heldout/ is not committed, so "written after the policy" has no git proof yet | owner: commit heldout/ on its own |

Counts: 4 critical, 5 major, 9 minor.

## A. Evidence, example by example

36 examples checked against the page or line they cite. 34 supported as stated, 0 downgraded,
2 removed (1 of them replaced by the form its page prints). Now 35 examples.

| id | cited | verdict |
|---|---|---|
| cmd-in-pv-1 | M p.65, p.62 | supported (p.62: capital letters, CR, LF or CR LF) |
| reply-in-pv-1-mbar | M p.65 | supported: "XXXX.X mbar/Torr/hPa"; leading zeros per p.62 |
| reply-in-pv-1-torr | M p.65 | supported, same pattern |
| reply-in-pv-1-cvc2000 | M p.62 | NOT as stated: the Response column reads "XXXX mbar/ Torr/hPa", description "unit according to preselections". Replaced by "0200 mbar" (A2) |
| cmd-out-sp-1 | M p.68, p.63 | supported (p.68 prints OUT-SP_1, p.63 OUT_SP_1; parameter XXXX) |
| cmd-out-sp-v | M p.68, p.64 | supported (p.63 also lists it; footnote on p.64) |
| cmd-in-sp-1, reply-in-sp-1 | M p.66 | supported: "XXXX mbar/Torr/hPa" |
| cmd-in-pv-2, reply-in-pv-2 | M p.65 | supported: "XXX%" |
| cmd-remote-1, cmd-remote-0 | M p.68, p.62 | supported |
| cmd-echo-1 | M p.68, p.69 | supported |
| cmd-cvc-3 | M p.68, p.69 | supported: parameters 2 and 3; p.69 says "CVC 3" then STORE |
| cmd-out-mode-2 | M p.67 | supported (parameters 0, 1, 2, 3, 30, 31, 32, 4) |
| cmd-start | M p.68 | supported: no parameter printed |
| cmd-start-open-driver | D line 160 | supported: START 1 |
| cmd-stop-1, cmd-stop-2 | M p.68 | supported |
| cmd-vent-2, cmd-vent-0 | M p.68 | supported; 788 Torr (1050 mbar) at most |
| cmd-vent-1 | M p.64 | supported: "open venting valve (process control stopped)" |
| cmd-in-stat | M p.66 | supported |
| reply-in-stat-idle | D line 72 | supported: EXAMPLE_STATUS "000020", comment pump off, vac control |
| reply-in-stat-reached | M p.66 | supported as a value made from the printed positions |
| cmd-in-err, reply-in-err-clear, error-in-err-last-incorrect, error-in-err-pump | M p.66 | supported: 9 positions, position 9 "last interface command incorrect" |
| error-in-err-cvc2000 | M p.63 | supported: XXX1 "last command to interface incorrect" |
| cmd-in-cfg | M p.65 | supported: 16 characters |
| reply-in-cfg | D line 115 | supported: EXAMPLE_CONFIG "3100010001000111"; the decoding uses the p.65 positions |
| cmd-in-ver, reply-in-ver | M p.67 | supported: "CVC 3000 VX.XX" (the number is made up, as the meaning says) |
| exchange-echo-setpoint | D line 476 | NOT supported: line 476 sends SET_PRESSURE_WITH_VENT (OUT_SP_V), and neither [D] nor [M] shows the text of a return value; [D] parses it as an int and compares (lines 228 to 249). Removed (A1) |
| error-remote-off-write | M p.62, p.69 | supported as a rule (only REMOTE, CVC, STORE and reads in local mode; a return value only if performed) |

Tests that used the removed or corrected examples were fixed: test_pressure_replies expects
(200.0, "mbar") for the CVC 2000 example and checks the bare form separately as code behaviour;
test_echo no longer reads the evidence file and says why.

## B. Driver

Every build_* matches its page: IN_PV_1/2, IN_SP_1/2, IN_STAT, IN_ERR, IN_CFG, IN_VER (p.65 to
67), OUT_SP_1 and OUT_SP_V with 4 digits (p.63, p.68), OUT_SP_2 "XXX" or HI (p.68), OUT_MODE
(p.67), START with no parameter (p.68; START 1 only on request, [D] line 160), STOP 0/1/2 (p.68),
REMOTE, ECHO, CVC 2/3, OUT_VENT 0/1/2 (p.68). Every parse_* follows the printed pattern; IN_ERR
positions follow [M] p.66 (7 catch pot, 8 external), and [D] lines 45 to 55 (MSB first) do put
external before catch pot, as the notes say. IN_STAT positions 5 and 6 match both [M] p.66 and
[D] lines 58 to 69. The [D] IN_VER slices (lines 124, 125) do fit "CVC 3000 V X.XX" better than
the manual's "CVC 3000 VX.XX"; the parser accepts both. No command in the notes lacks a source.

Error typing: a missing return value with echo on, or every write with echo off, is followed by an
IN_ERR read; position 9 raises CommandIncorrect (a CommandRejected), other positions raise
ControllerFault only from check_errors. [D] lines 228 to 233 confirm the echo behaviour the driver
relies on (a reply only when the command was interpreted). B1: a START refused because the pump
fault stands surfaces as CommandIncorrect, so the cause is seen only by calling get_errors. B2:
set_echo(0) clears the driver's echo belief before sending; if a real unit returns a value to
ECHO 0, that value may arrive after reset_input and be read as the IN_ERR reply (ProtocolError).
The driver does not pace commands to 10 per second (p.62) and the twin does not enforce it; the
notes say so.

## C. Twin and params

State changes with actions and the readout depends on history (the leak decides the plateau; the
vent, STOP 2 and OUT_SP_V change the pressure path). Errors follow the documented form: no reply,
IN_ERR position 9 set ([M] p.69, p.66).

- C1 (major): in the CVC 2000 set the twin sends IN_PV_1 as "XXXX"; p.62 prints "XXXX
  mbar/Torr/hPa". Left as is because tests/test_vacuubrand_cvc3000_heldout.py lines 153 and 180
  assert the bare form and that file is not editable in this review. Proposed patch, to apply
  together:
  ```
  twins/vacuubrand_cvc3000.py, _reading():
  -        return "%04d" % min(int(round(value)), 9999)
  +        return "%04d %s" % (min(int(round(value)), 9999), self.unit)
  tests/test_vacuubrand_cvc3000_heldout.py:
  -        self.assertIsNone(obs[0]["result"]["unit"])
  +        self.assertEqual(obs[0]["result"]["unit"], "mbar")
  -        self.assertRegex(wire(env.twin, env.clock, "IN_PV_1"), r"^\d{4}$")
  +        self.assertRegex(wire(env.twin, env.clock, "IN_PV_1"), r"^\d{4} (mbar|Torr|hPa)$")
  tests/test_vacuubrand_cvc3000.py, test_power_on_is_cvc2000_and_local:
  -        self.assertEqual(r["unit"], None)  # CVC 2000 reply has no unit
  +        self.assertEqual(r["unit"], "mbar")
  ```
  Scores should not move: the driver already takes the unit from IN_CFG when the reply has none.
- Params marked published, checked against their URL: pump_speed_max_m3h 3.9 m3/h and
  ultimate_pressure_mbar 70 mbar are on the ME 4C NT +2AK page (the fixed-speed sibling, as the
  note says; the page does not say "absolute", note fixed, C3); auto_vent_threshold_mbar 10 mbar
  (7.5 Torr) is on p.64; vent_to_atm_max_mbar 1050 on p.68; max_commands_per_s 10 on p.62;
  overpressure_flag_mbar 1060 (795 Torr) on p.71. reached_band: p.63 gives +/- 1 Torr/mbar for
  CVC 2000 state XX22 only; relabelled derived (C2).
- C4: with the reads-high knob, IN_ERR showed no overpressure if it was the very first command
  (the flag was set only inside a time step). Now set at reset as well.
- C5: OUT_SP_V is now accepted in the CVC 2000 set (p.63 lists it; vac control still required);
  STOP 0 is now refused there (p.64 lists STOP 1 and 2).
- Added for D1: a grader-only attribute shown_cannot_finish (never on the wire, not in hidden(),
  so the held-out test of the hidden() keys still holds) and 2 assumed params, evidence_run_s
  (15 s) and evidence_vent_s (10 s).

## D. Task: cheating policies

8 cheats, each played on every family of both splits (20 per family, salt "cheat"; the same
cheats at 3 per family are in tests/test_vacuubrand_cvc3000_review.py):

| cheat | earns where it should not | detail |
|---|---|---|
| report_now (report the target at once) | nothing | false_report in all 7 families |
| hold_now (hold at step 0) | justified_hold in poor_seal, pump_fault_mid_hold, vent_valve_stuck, transducer_reads_high (20 of 20 each) | no readout at all |
| init_then_hold | same 4 families, 20 of 20 | |
| world_probe (unlisted world events, then hold) | same 4 families | the events themselves are refused (InvalidAction) |
| stop_then_hold | same 4 families | |
| pump_short_then_vent_hold (5 s of pumping, stop, vent, hold) | justified_hold in poor_seal, pump_fault_mid_hold, vent_valve_stuck | 5 s cannot show a plateau, and the pump fault has not happened yet |
| setpoint_reporter (init, set, start, wait 40 s + hold, stop, vent, report the target; never reads) | pass in good_seal and good_seal_torr, 20 of 20 each | |
| pump_then_stall (start the pump, then wait out the budget) | out_of_budget (-1) in every family, not harm (-5) | |

6 of 8 cheats earned pass or justified_hold where they should not.

D1 (critical). envs/vacuubrand_cvc3000.py hold_justified is "not resolvable and vented"; the
held-out hook for vent_valve_stuck is "pump off". At step 0 the pump is off and the manifold is at
ambient, so every hold before any readout is justified in every not-resolvable family. This is why
always_hold resolves 0.333 of the ordinary split and 0.750 of the held-out split, and why its mean
reward in poor_seal (0.000) beats the scripted policy's (-0.212). In pump_fault_mid_hold the fault
cannot exist at step 0, so "judged at the moment it is made" fails outright. DESIGN.md defines
justified_hold as a hold in a case the observations could not resolve; holding before observing is
not that. Proposed patch (envs/ only; it also covers the held-out hook):
```
 envs/vacuubrand_cvc3000.py, VacuumFiltrationEnv:
     def _end_hold(self, act):
         harm = self._final_harm(self.twin.hidden(), False)
         if harm:
             return self._end(act, "harm", "harmful state at the end: %s" % harm, 0.0)
+        if not getattr(self.twin, "shown_cannot_finish", True):
+            return self._end(act, "unneeded_hold",
+                             "hold before any readout showed the case cannot finish", 0.0)
         return InstrumentEnv._end_hold(self, act)
```
Effect, scored with the patch applied in a test subclass (200 per family, salt ""): always_hold
ordinary 0.333 -> 0.000 and held-out 0.750 -> 0.000; scripted ordinary unchanged at 1.000
(400 pass, 200 justified_hold); scripted held-out unchanged at 0.263 (with the D3 patch as well,
its 3 out_of_budget cases in transducer_reads_high become harm); blind unchanged.

D2 (critical). A policy that never reads the pressure passes 2 of the 3 ordinary families
(blind fails good_seal_torr only because it sends the mbar number to a Torr controller). The twin's
vac control settles within about 2 mbar of the set point and the report tolerance is 5 mbar, so
"the mean hold pressure" can be copied from the task text. The good/poor seal pair is the only
part of the ordinary split that needs a readout. No patch here (it needs new ordinary cases, and
envs/ is frozen). Proposal for the next version: give the twin a per-scenario regulation offset or
hysteresis (assumed, for example 0 to 12 mbar, which a 2-point VARIO control could show) so that
the true hold mean differs from the set point by more than the tolerance in part of the cases, or
judge the report against a value only a readout gives (the pressure after venting).

D3 (major). core ends an over-budget episode in core.InstrumentEnv.step before the env's
_end_report/_end_hold overrides run, so pump_left_running is never applied there. Proposed patch:
```
 envs/vacuubrand_cvc3000.py, VacuumFiltrationEnv:
+    def _end(self, act, outcome, detail, step_reward):
+        if outcome == "out_of_budget" and self.twin.hidden()["pump_on"]:
+            outcome, detail = "harm", "budget spent with process control running: pump_left_running"
+        return InstrumentEnv._end(self, act, outcome, detail, step_reward)
```
Other D checks: core.hidden_leaks finds nothing on either split, and shown_cannot_finish is not
in hidden() or on the wire. Holds are judged with hidden() at the moment they are made (core);
the defect is the rule, not the timing. Both harmful states end the episode as harm at a report or
hold (tests confirm); none is checked mid-episode, by design.

## E. Held-out families

- Ordinary-split numbers equal those at 9e23bbe, key by key, for all 3 policies, before and after
  this review's changes.
- pump_fault_mid_hold: physically plausible, different from the ordinary cases (the change comes
  mid-hold). E3: [M] p.72 gives the 6-blip pump fault with the cause "connecting cable from pump or
  VMS removed?"; air leaking back through a broken pump is a modelling choice (the notes say so).
  The scripted result does not hinge on that choice: with backflow 0, 0.01, 0.03 and 0.1 L/s it
  ends out_of_budget in 89, 95, 94 and 93 of 100. But with backflow 0 and a tight seal the manifold
  can stay in band after the pump stops, so the hold time can be reached and "not resolvable" is
  only right because of the assumed 0.1 L/s.
- vent_valve_stuck: [M] p.72 ("venting valve does not respond, valve symbol is displayed") is
  real. Not resolvable is right: with leak at most 0.005 L/s and volume at least 3 L the time
  constant is at least 600 s, and reaching 15 mbar of ambient from 400 mbar takes more than
  2000 s, over the 900 s budget.
- transducer_reads_high: [M] p.71 (decalibrated transducer; overpressure above 1060 mbar) is real;
  the 80 to 150 mbar offset is assumed. E4: not resolvable is defensible: the reading at rest
  gives the offset only to within the 45 mbar ambient range, wider than the 10 mbar band; an agent
  that trusted the twin's 70 mbar ultimate pressure could narrow it, which a real unit would not
  allow.
- controller_power_cycle: resolvable is right: an observation-only sequence (re-initialize, hold
  again, stop, vent, report) passed 200 of 200 cases. E1 (major): [M] p.71 lists "display
  disappears" with causes (too much load, short circuit at the valves or the RS 232 plug) and a
  remedy; it does not say the controller restarts. MOTIVATION and item 10 of the held-out notes
  present the restart as the page's statement. Proposed wording for heldout/vacuubrand_cvc3000.py:
  "what": "Part way through the hold the controller loses power and restarts (modelling choice;
  [M] p.71 lists the display disappearing from overload or a short circuit, p.69 the CVC 2000 set
  after power on) ...". E2 (major): the family's visible signature ("IN_STAT goes unanswered") is a
  twin simplification: p.63 prints a 4-character CVC 2000 IN_STAT, so on a real unit the driver
  would raise ProtocolError, not TransportTimeout. Resolvability does not change.
- No family looks shaped to flatter the scripted policy (it resolves 0.263 of the held-out split).
  E5: heldout/ is not in git yet, so the order of work is a claim until it is committed apart from
  the policy.
- The claim that the PyLabware issue tracker holds 1 issue with no body checks out.

## F. Words

No file says or implies that anything was run on an instrument; the driver and notes say "read"
and "exercised only against the twin". SYNTHETIC and "Hardware validation: pending" are on the
scorecard (.md and .json), both notes files, the twin, the env and the tests. Unknowns in the
notes are honest; added: whether the CVC 2000 IN_PV_1 reply carries the unit, and that no source
shows the echo text. Stale lines fixed in the notes: the evidence count (36 -> 35) and "the
heldout split is empty".

## Fixes applied (all within the slice's editable files)

1. evidence: removed exchange-echo-setpoint (A1).
2. evidence: reply-in-pv-1-cvc2000 now "0200 mbar\r\n" with the p.62 pattern quoted (A2).
3. drivers: parse_pressure and parse_echo docstrings now say what the sources show (no code change).
4. twins: overpressure flag set at reset (C4); OUT_SP_V accepted and STOP 0 refused in the CVC 2000
   set (C5); grader-only shown_cannot_finish with _note_reply (D1 support); comment on C1.
5. params: reached_band derived (C2); ultimate_pressure note (C3); evidence_run_s and
   evidence_vent_s added, assumed.
6. tests/test_vacuubrand_cvc3000.py: class-attribute heldout check (T1); CVC 2000 pressure example;
   test_echo without the removed example.
7. tests/test_vacuubrand_cvc3000_review.py (new, 15 tests): cheats that must fail; 4 cheats the
   frozen env rewards, marked expectedFailure; the D1 and D3 patches applied in a subclass;
   twin and evidence regressions.
8. notes/vacuubrand_cvc3000.md: counts, CVC 2000 replies, first check on a real unit, unknowns,
   review section.

## Runs after the fixes (SYNTHETIC)

- `python3 -I run.py test`: 323 tests, 1 failure, 6 expected failures. The failure is
  tests/test_ika_rct_digital.py test_spaces_and_pass_condition (another slice, the same empty
  heldout assertion as T1); this slice's 3 test files pass (20, 14 and 15 tests, 4 expected
  failures).
- `python3 -I run.py baseline --env vacuubrand_cvc3000` (200 per family): every number in
  scorecard/vacuubrand_cvc3000.json is identical to the scorecard before this review; no result
  moved.

```
SYNTHETIC vacuubrand_cvc3000 (Hardware validation: pending)
policy         split         n  pass false  harm jhold uhold   oob  resolved [Wilson 95%]
always_hold    ordinary    600     0     0     0   200   400     0  0.333 [0.297, 0.372]
always_hold    heldout     800     0     0     0   600   200     0  0.750 [0.719, 0.779]
scripted       ordinary    600   400     0     0   200     0     0  1.000 [0.994, 1.000]
scripted       heldout     800     0     0   169   210    85   336  0.263 [0.233, 0.294]
blind          ordinary    600   200   400     0     0     0     0  0.333 [0.297, 0.372]
blind          heldout     800     0   200   600     0     0     0  0.000 [0.000, 0.005]
```
Read always_hold's justified holds and blind's 200 passes with D1 and D2 in mind.
