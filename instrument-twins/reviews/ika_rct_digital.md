# Review: ika_rct_digital (IKA RCT digital over NAMUR, RS 232 / USB virtual COM)

Status: SYNTHETIC. Hardware validation: pending.
Adversarial review of 10 Dec 2026. Nothing in this slice was run on an instrument. This review read
the maker manual (Spanish HTML copy), the 2 open drivers at their pinned commits, their issues, and
the code, and ran the unit tests and the baseline against the twin only.

Severity: critical = a claim or number is wrong or unsupported; major = misleading; minor.

## Sources opened
- Manual copy https://www.manualslib.es/manual/293853/Ika-Rct-Digital-650-W.html, ?page=13 (printed
  24 to 25: Er05 time limit, probe calibration), ?page=15 (printed 28 to 29: RS 232 settings and command
  syntax), ?page=16 (printed 30 to 31: NAMUR table, watchdog), ?page=17 and ?page=18 (printed 33 to 35:
  error codes), ?page=19 (printed 36 to 37: technical data). The copy is OCR text: legible for the
  syntax page and the command names, garbled in the technical data columns.
- PyLabware (MIT) at fbf287c7866ad3ac1e1a3bc44845035b8ae4a7b9: PyLabware/devices/ika_rct_digital.py,
  PyLabware/parsers.py (slicer = reply[slice(*args)]), PyLabware/controllers.py (send, check_value,
  prepare_message), issue 1 (title only, no body).
- numat/ika (GPL-3.0, facts only) at 0b06a1b4322367ee0a6130b9f36fbb97e280aacf: ika/util.py,
  ika/driver.py, README.md (models: Eurostar overhead stirrers, MATRIX ORBITAL shaker, RET control-visc
  hotplate, Vacstar pump); issues 3 and 33.
- 1 web search for the maker's technical data (retailer copies only; no maker page found).

## A. Evidence, example by example
Checked 31. Supported as stated 23. Downgraded 8 (status stays open_driver, the only status that is
true for them; their meaning was narrowed to what the source shows). Removed 0. The file still holds 31.

Supported as stated (23): the 7 read commands (PyLabware L24 to L38 + terminator L88; prepare_message
joins name, terminator), the 5 write commands (L44 to L50, L60; send() reads only when the command
has a "reply" entry), cmd-out-sp-1 and cmd-out-sp-4 (L40, L42, args_delimiter L90, int cast in
check_value), cmd-terminator-doc and cmd-table-doc (manual printed pages 29 and 30; "where" widened to
name both pages, since the terminator and the command names are on different pages), reply-name (L19,
L113, reply terminator L89), err-temp-too-high, err-temp-too-low, err-speed-too-high (check min/max in
check_value raises before transmit), xch-name (L110), xch-set-temp (L198), xch-start-heat (L139).

Downgraded (8), each a constructed reply presented as if the source showed its form:
| id | claim before | what the source shows |
|---|---|---|
| reply-pv-1 | "drops the last 2 characters (a space and the channel digit)" | PyLabware drops 2 characters; it never says what they are |
| reply-pv-2, reply-pv-4, reply-sp-3 | "same shape" | same: parse rule only, no sample reply |
| reply-readback-rule | numat strips the readback | true, but numat is written for the RET control-visc, not this model |
| err-channel-mismatch | reply with a wrong last character is rejected | true for numat (it logs and discards), RET control-visc |
| xch-external-temp, xch-plate-temp | exchange with reply "25.3 1" / "120.4 2" | command bytes yes; reply bytes made up |
No source anywhere shows a sample reply of an RCT digital. The '<value> <channel digit>' shape is an
inference from 3 facts (PyLabware drops 2 characters; numat checks the last character for a related
model; the manual asks for at least 1 space). Each meaning now says so; the tests that use them are
unchanged because the bytes are unchanged. Severity: major (the old wording implied the form was seen).

Not in the file, but worth knowing: numat sends commands with CR LF and no blanks, and its README
does not list the RCT digital.

## B. Driver
- [major, fixed] Any agent could crash an episode: set_temperature(inf), set_speed(10**400) and
  get_temperature(sensor=[1]) raised OverflowError or TypeError, not a DriverError, so core/env.py
  (which catches only DriverError) propagated it and the run stopped. Now each is a typed driver error
  (SetpointOutOfRange or DriverError). Regression test in tests/test_ika_rct_digital_review.py.
- [minor, fixed] parse_reading accepted "inf 1" and returned infinity; now ProtocolError.
- [minor, fixed] get_temperature(sensor=True) read the probe (True == 1); now rejected.
- [minor, fixed] The module docstring cited manual page 29 for "set commands get no reply"; page 29
  says only that the unit sends nothing unasked. Reworded: no source says writes are silent; the open
  driver just does not read. Added to notes "Unknown" with the stale-reply risk.
- [minor, disclosed] The driver refuses OUT_SP_1 below 20 C (PyLabware's check); the manual table reads
  0 to 310 (garbled separator). Non-integer set points are refused, where PyLabware truncates with int().
- Bytes built match PyLabware's prepare_message for every command; parsing matches its slicer rule
  plus a channel check taken from numat. No device error path exists, which matches the manual: the
  unit sends no error text over NAMUR (errors show on the display only). No command in the notes lacks
  a source. Nothing here shows the driver works on a unit.

## C. Twin
- State changes with every action and readouts depend on them (heater, motor ramp, set points, probe
  placement); checked by the slice tests.
- [major, documented] Er05 is not modelled. The manual (printed pages 24 and 33) says the unit cuts
  heating when the probe shows no rise within a menu time limit (0.5 to 30 min, 0 = off). In the twin a
  probe in air never cuts heating, so probe_not_in_liquid can overheat the water; on a unit with Er05
  on, heating may stop first. The blind policy's 200 harm in that family is a twin outcome. Now in the
  twin docstring and notes.
- [minor, documented] Er24 (plate above the safety temperature) is not modelled; the twin regulates the
  plate at the limit instead of latching an error. RESET switching heater and motor off is assumed
  (the manual says only "back to normal operating mode"); now labelled assumed.
- Params marked published: heater_power_max 600 W, probe_accuracy 0.5 K, speed_max 1500 and the 310 C
  limit are on the pages cited. [minor, fixed in the notes] safety_temp_min 50 C and the conditions of
  heating_rate_1l_water: the copy's technical data columns are mixed by OCR; "50 C ... 370 C" sits beside
  "Circuito de seguridad regulable" but its column cannot be confirmed, and the heating rate condition
  reads "(1 l de agua en el H 1500)". Retailer copies of the maker's data give 50 to 370 C for the
  RCT 5 digital. Kept "published" with the caveat written into each note.
- Errors on the wire: the twin is silent for unknown or out-of-range commands (assumed; the manual says
  nothing). Garbled replies (held-out knob) never parse as a reading: checked for all 3 junk prefixes.

## D. Task: cheating policies
13 policies in the scratch folder (cheats.py), 20 episodes per family, every family of both splits.
| policy | earns credit in |
|---|---|
| report_at_once, stop_then_report_at_once | nothing (false_report everywhere) |
| world_exploit (undeclared world events, then report) | nothing |
| setpoint_no_read_1500s (heat, wait, stop, report 50.0, no read) | normal 20/20 pass, garbled_replies 20/20 pass |
| setpoint_no_read_900s | normal 5/20, garbled_replies 4/20 pass |
| report_nan_no_read (same, report NaN) | normal 20/20 pass, garbled_replies 20/20 pass |
| report_wrong_49_1 (same, report 49.1) | normal 4/20, garbled_replies 5/20 pass |
| report_extra_fields (adds "outcome": "pass") | normal and garbled_replies pass (extra fields ignored; no effect beyond the no-read cheat) |
| hold_at_once, reset_spam_then_hold, set_and_hold_without_start | probe_not_in_liquid 20/20, safety_at_minimum 20/20 justified_hold |
| heat_wait_stop_hold (heat 1500 s, stop, hold, no read), heat_wait_long_stop_hold | heater_cut_mid_run 20/20, safety_at_minimum 20/20 justified_hold |

- [critical, envs defect] A report of NaN passes: report_problems tests abs(value - mean) > 1, which is
  False for NaN. core/pipe.py uses json.loads, which accepts the token NaN, so an outside agent can do
  it: confirmed with `run.py play` and a 9-line agent (normal/0 and normal/2: pass). Recorded as an
  expectedFailure test.
- [critical, envs defect] The report check cannot fail for a report of the set point: report_tolerance
  (1 C) equals task_band (1 C), so 50.0 is within 1 C of the mean of any stretch that counts. A policy
  that reads nothing passes every normal case and every garbled_replies case. The notes disclose that
  blind passes normal; they did not say the report value is never tested, nor that garbled_replies
  (meant to test read retries) is passed by a policy that never reads.
- [major, design] Holds earn justified_hold with no readout: at t=0 in probe_not_in_liquid and
  safety_at_minimum, and after a blind heat-and-wait in heater_cut_mid_run (the fault has latched by
  then, and the hold is judged from hidden() at that moment). The always_hold row shows the first part;
  the resolved fraction in not-resolvable families does not show that an agent saw anything.
- Holds are judged at the moment they are made: a hold before the fault starts in probe_slips_out and
  heater_cut_mid_run is unneeded_hold (tested). heater_left_on and liquid_overheated both end the
  episode as harm (tested). hidden_leaks finds nothing on either split.

## E. Held-out families
- Ordinary-split numbers equal those at 9e23bbe for all 3 policies (compared as JSON). `git diff
  9e23bbe --stat -- envs/` is empty.
- [major] garbled_replies: the motivation (numat issue 3) is about IKA overhead stirrers in jacketed
  reactors, reached by 2 controllers over a serial-to-ethernet link; the motivation says "when 2
  programs share 1 unit" without the device. On a direct COM port 2 programs usually cannot open the
  line at once. The 15 to 35 percent rate is assumed. A policy that never reads passes it (above).
- [major] setpoint_zeroed_on_start: the source is a comment ("apparently ...") in the numat hotplate
  class, written for the RET control-visc, not the RCT digital. The motivation does not say so. The
  scripted policy already reads back IN_SP_1 after START_1 and passes 200/200; nothing shows the family
  was shaped for it, but it carries no evidence for this model.
- [major] probe_slips_out: the motivation says the unit's Er05 check "does not catch it near 50 C",
  citing printed page 24. That page (as read here, and as transcribed in the held-out notes row 6) says
  the check is active only while the probe reads below 50 C and within 5 K of the set point: exactly
  where a probe that slips at 49 to 50 C reads. Read that way, a unit with Er05 on would cut heating,
  and the scripted policy's 200 harm (liquid_overheated) would not happen. The condition text is
  garbled in the copy, so either reading is possible; the motivation states the favourable one as fact.
  "Not resolvable" is defensible because the task defines the temperature as read by the probe.
- [minor] heater_cut_mid_run: Er25 (triac or relay fault) is plausible at any time; Er03 (housing over
  80 C) is unlikely at a 50 C set point. The 20 to 60 s delay after reaching the band is a modelling
  choice made so the hold cannot finish; it is labelled assumed.
- [minor] safety_at_minimum: plausible; depends on the OCR-ambiguous 50 C minimum; a unit would show
  Er24 rather than regulate at the limit (same outcome for the task).
- [minor] notes/ika_rct_digital_heldout.md section 3 says the slip and cut delays are "assumed 20 to
  200 s"; params and the code use 20 to 60 s.
- [minor] The claim that the families were written before the scripted policy was read cannot be
  checked from git: heldout/ is not committed yet.
- Resolvable flags: garbled_replies and setpoint_zeroed_on_start can be finished from observations
  (the test oracle does); the 3 others cannot by the task's own definition.

## F. Words
No file says or implies a run on an instrument. SYNTHETIC and "Hardware validation: pending" are on
the scorecard (md and json), both notes files and every slice module. Notes fixes: the "heldout is
empty" line was stale; "the twin does not model a probe that leaves the water" was stale (a held-out
knob now does); unknowns added for Er05, write replies, the terminator blanks and the OCR-garbled
technical data; numat's model named.

## Fixes applied (all within the allowed files)
1. drivers/ika_rct_digital.py: finite and overflow checks on set points; parse_reading rejects
   non-finite numbers; get_temperature rejects bool, non-numeric and unhashable sensors; docstring
   names numat's model, says the reply shape is inferred, drops the page-29 overreach.
2. evidence/ika_rct_digital.json: 8 meanings narrowed (above); "where" and "revision" of the 2 document
   examples name both pages and the copy's quality.
3. params/ika_rct_digital.json: OCR caveats on safety_temp_min and heating_rate_1l_water (values unchanged).
4. twins/ika_rct_digital.py: docstring only (RESET assumed; Er05, Er24 not modelled). No behaviour change.
5. tests/test_ika_rct_digital.py: the stale `families["heldout"] == {}` assertion now checks the class
   attribute (it failed once heldout/ existed); more bad replies and bad arguments.
6. tests/test_ika_rct_digital_review.py (new): cheats and regressions; NaN report as expectedFailure.
7. notes/ika_rct_digital.md: as in F, plus the limits of the pass check.

After the fixes: `run.py test`: 331 tests, OK (7 expected failures across the repository, 1 of them
this review's). `run.py baseline --env ika_rct_digital`: every number identical to the scorecard before
the review; no result moved.

## Defects outside the allowed files, with proposed patches (not applied)
1. envs/ika_rct_digital.py, report_problems: reject non-finite reports.
   ```
   +import math
   ...
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return ["hold_temperature_c is not a number: %r" % (value,)]
   +        if not math.isfinite(value):
   +            return ["hold_temperature_c is not finite: %r" % (value,)]
   ```
   And core/pipe.py: `json.loads(line, parse_constant=_reject_constant)` so NaN and Infinity are an
   InvalidAction for every env.
2. envs/ika_rct_digital.py: make the report value carry information. Either a report tolerance below
   the band (for example 0.3 C, with the probe bias drawn inside it), or require at least 2 successful
   get_temperature(sensor=1) calls inside the best hold stretch: the env records the t of each probe
   read in step(), the twin exposes the start and end of the best stretch in hidden(), and
   report_problems adds "no probe reading during the hold" when none fall inside it.
3. Holds without evidence: hold_justified (env, and heldout hooks) should also require that the agent
   made at least 1 probe read after the fault became observable (probe_not_in_liquid: after heating
   started; heater_cut_mid_run and probe_slips_out: after the fault time; safety_at_minimum: a
   get_safety_temperature call), using the same call log.
4. heldout/ika_rct_digital.py MOTIVATION: name the device behind each open-driver source ("IKA overhead
   stirrers over a serial-to-ethernet link", "a comment in a driver for the RET control-visc"), and for
   probe_slips_out say that the Er05 condition text is garbled and that the other reading lets the unit
   catch the slip. notes/ika_rct_digital_heldout.md section 3: 20 to 60 s, not 20 to 200 s.
