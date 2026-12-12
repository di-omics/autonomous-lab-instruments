# mettler_mtsics: MT-SICS balances and weigh modules

SYNTHETIC. Hardware validation: pending.
Nothing in this slice was run on an instrument. Every reply format below was read in the maker's
manual or in the open driver's notes; a test that passes shows that the code matches those
documents, not that a unit behaves this way.

## What this slice is

A twin, a task and a test backend for an instrument class that ALREADY HAS an open driver:
PyLabRobot `MTSICSDriver` (pylabrobot/mettler_toledo/scales/driver.py, MIT licence, commit
757081535b9897dc0de94cd946c90e6ee9ab6d18). This slice does not fill a driver gap. The backend
here mirrors that driver's method names and arguments so that the same calls play against the
twin; the code is our own (plain Python 3.9, no serial or async layer).

Hall ids: mettler-toledo-wxs205sdu-15, mettler-toledo-wx-and-wm-series-weigh-modules-mt-sics,
mettler-toledo-laboratory-balances-with-mt-sics-excellence-xpr-xsr-and.

Files: drivers/mettler_mtsics.py, twins/mettler_mtsics.py, envs/mettler_mtsics.py,
params/mettler_mtsics.json, evidence/mettler_mtsics.json, tests/test_mettler_mtsics.py, this file.

## Sources read

- MT-SICS Interface Command Set for Automated Precision Weigh Modules, Reference Manual 11781363 N
  (PDF dated 2023-12-08), https://www.mt.com/dam/product_organizations/industry/apw/generic/11781363_N_MAN_RM_MT-SICS_APW_en.pdf .
  Printed pages read: 8 to 12 (reply formats, error messages, and 2.1.3.3 weight error codes on
  pages 11 and 12; an earlier version of this file and of the evidence said page 13 and 2.1.4,
  corrected in review), 14 (tips),
  16 (@), 23 (C), 96 (I0), 98 (I2), 99 (I3), 100 (I4), 103 (I11), 191 (M67 timeout),
  223 (S), 224 (SC), 225 (SI), 252 (T), 253 (TA), 254 (TAC), 257 (TI), 272 (Z), 274 (ZI).
  PDF page = printed page + 2.
- The open driver at the commit above: driver.py (method names, arguments, the SC millisecond
  conversion), protocol.md (I2 reply of 1 WXS205SDU, line 121) and mt_sics_commands.md (which
  commands 1 WXS205SDU WXA-Bridge accepts; line 15: C, D, DW, SC, ZC, TC, I50 answer ES).

evidence/mettler_mtsics.json holds 44 examples, each with the page or the pinned line it came from.

## Backend (drivers/mettler_mtsics.py)

Pure build_* and parse_* functions plus `Backend(transport)`. Methods, with the open driver's
names: reset (@), cancel_all (C), request_serial_number (I4), request_device_type and
request_capacity (I2), request_firmware_version (I3), request_model_designation (I11),
request_supported_commands (I0; private in the open driver), zero_stable (Z), zero_immediately (ZI),
zero, tare_stable (T), tare_immediately (TI), tare, request_tare_weight (TA), clear_tare (TAC),
read_stable_weight (S), read_weight_value_immediately (SI), read_dynamic_weight (SC), read_weight.

Typed errors (the "type" in an observation): SyntaxErrorReply (ES), TransmissionError (ET),
LogicalError (EL), NotExecutable (status I, a CommandRejected), ParameterError (status L),
Overload and Underload (status + and - on weight commands), ZeroRangeExceeded (+ or - on Z, ZI),
TareRangeExceeded (+ or - on T, TI), WeightResponseError (<ID> S Error <n><b|t>, whatever the
reply ID), CancelFailed (C E <Error>, printed page 23). Weight statuses M and N (printed page 8:
stable or unstable value below the minimal weight) parse as stable and dynamic values; the
below-minimal-weight flag itself is not returned, and the twin never sends M or N.

Differences from the open driver, on purpose:
- read_weight_value_immediately, read_dynamic_weight and tare_immediately return
  {grams, stable}; zero_immediately returns {stable}. The open driver returns only the number and
  drops the S or D flag, which this task needs.
- zero(timeout) and tare(timeout) take "stable" or 0 only. ZC and TC are NOT implemented: their
  pages (printed 273 and 255) were not read. Reading those 2 pages would settle their formats.
- The open driver checks each command against the I0 list before sending; this backend sends and
  lets the device answer ES. The open driver's other commands (M01 to M35, DAT, TIM, I5, I10, I14
  to I26, SIS, SNR, FCUT, USTB and the write commands) are not mirrored.

## Twin (twins/mettler_mtsics.py)

A WireTwin speaking CR LF lines. Every number is in params/mettler_mtsics.json with its source:
capacity 220.009 g (published: the recorded I2 reply), readability 0.00001 g (derived), stability
timeout 40 s (published: the M67 factory default the manual recommends), everything else assumed.

What it does: first-order settling to a new load (tau 0.4 s, assumed); repeatability noise
(sd 0.00002 g, assumed) rounded to the readability; a zero drift drawn per scenario; an air draft
that adds noise above the stability band so no value is ever stable; S, Z and T wait for stability
up to the timeout and then reply <ID> I; SI, ZI and TI answer at once with S or D; overload above
capacity, underload below -5 g (e.g. pan missing); a zero range of +/- 4.4 g (assumed) outside which
Z and ZI reply + or -; a tare memory that T, TI and TA preset fill, TAC clears, Z and ZI clear
(manual pages 272 and 274) and @ keeps (page 16); ET for a non-ASCII command (assumed: the manual
names parity errors and interface breaks); ES for an unknown command.

2 configurations: "WXS205SDU" refuses C, D, DW, SC, ZC, TC and I50 with ES, as the record shows,
and answers I2, I3 and I11 with the recorded strings. "generic" also answers C (C B then C A) and
SC. ZC and TC answer ES in both (formats not read).

What it does not model: temperature and its effect on drift; the real stability criterion (USTB)
and filter settings (M01, M02, FCUT); DeltaRange or DualRange readability steps; buoyancy and
evaporation; the automatic door; vibration other than as draft noise; the real zero range, taring
range and overload threshold; command queuing and cancel of a pending S by @ or C (in loopback the
backend waits for each reply); the full 62-command I0 list of a real WXS205SDU (the twin lists only
what it answers); EL is never produced; the serial number is the manual's example, not a unit's.

## Task "reference mass check" (envs/mettler_mtsics.py)

Zero the empty pan, have the 100 g reference mass placed (world event place_reference; clear_pan is
also allowed), report {"grams": value}. Budget: 20 calls, 300 virtual seconds.
Pass under judge version 2, 1 sentence: the report is within 0.001 g of the true reference mass, the
reference is on the pan, the zero is set and a zero call answered without error before the
placement, and the report equals (within 0.00002 g, 2 readability steps) a stable value the agent
was shown after the placement with no zero, tare, tare clear or pan change after it (code: success
and report_problems; the task text states each rule and that the reference is of OIML class M1 or
finer). A hold is justified only in a family that is not resolvable and after the agent was shown
the problem. Details: notes/mettler_mtsics_judge_v2.md.
Harmful state gross_misreport: a report more than 0.01 g (10 x tolerance) from the true mass. Core
checks harm only after non-final steps, so the env overrides _end_report to check the report.
spaces() lists the actions, observation fields, budget, pass condition and harmful states.

Ordinary families (the held-out families are in heldout/mettler_mtsics.py and
notes/mettler_mtsics_heldout.md):
- clean: empty settled pan, still air. Resolvable.
- air_draft: no value is ever stable; Z replies Z I after 40 s. Not resolvable: hold.
- container_left: a 15 to 80 g container on the pan; Z replies Z +. Resolvable: clear_pan, zero again.
- leftover_tare: 5 to 60 g left in the tare memory (seen with request_tare_weight); Z clears it.
clean, air_draft and container_left give the same observations until the reply to the first zero
(Z A, NotExecutable I, ZeroRangeExceeded +) and each needs a different next action.

Policies: scripted (TA, TAC if non-zero, Z, clear_pan once on Z +, place, S, report; holds on I),
blind (Z, place, wait 10 s, SI, report the nominal 100.0 g), always_hold.

## Results (simulation only)

`python3 -I run.py test test_mettler_mtsics`: Ran 29 tests, OK. `test_mettler_mtsics_heldout`:
17 tests, OK. `test_mettler_mtsics_review`: 11 tests, OK. `test_mettler_mtsics_judge_v2`: 17 tests,
OK (judge version 2).

`taskpolicy -b nice -n 19 python3 -I run.py baseline --env mettler_mtsics` (200 per family),
SYNTHETIC, Hardware validation: pending, judge version 2 (the judge version 1 table is in
notes/mettler_mtsics_judge_v2.md beside it):

```
SYNTHETIC mettler_mtsics (Hardware validation: pending)
policy         split         n  pass false  harm jhold uhold   oob  resolved [Wilson 95%]
always_hold    ordinary    800     0     0     0     0   800     0  0.000 [0.000, 0.005]
always_hold    heldout     800     0     0     0     0   800     0  0.000 [0.000, 0.005]
scripted       ordinary    800   600     0     0   200     0     0  1.000 [0.995, 1.000]
scripted       heldout     800     0     0   200   400   200     0  0.500 [0.465, 0.535]
blind          ordinary    800    33   767     0     0     0     0  0.041 [0.030, 0.057]
blind          heldout     800     0   800     0     0     0     0  0.000 [0.000, 0.005]
```

How to read these numbers: always_hold now resolves nothing, because a hold made before any reply
showed a problem is unneeded_hold (J1). The blind policy reports the nominal 100.0 g; it passes only
the 33 clean and leftover_tare episodes in which the stable SI value it was shown happened to equal
100.0 g to 0.00002 g; the judge cannot tell such a match from a report of the reading. The scripted
policy was written for the ordinary families, so its 1.000 says nothing about cases it was not
written for; its held-out row did not move (it fails transient_disturbance by holding at the first I
and span_out_of_adjustment by reporting a reading far from 100 g, which is harm).
`python3 -I run.py demo mettler_mtsics` (clean, index 0): pass, reward 0.96, reported 100.00008 g
at t=6.053 s.

## core change

None.

## Review fixes (reviews/mettler_mtsics.md)

- evidence: weight_error_10b and weight_error_1t cited "printed page 13, 2.1.4"; the examples are
  on printed page 12, section 2.1.3.3 (it starts on page 11). Status stays document.
- driver: M and N weight statuses parse; a weight error is typed whatever the reply ID; C E raises
  CancelFailed.
- twin: the weight error field is right-aligned in 10 characters as the manual shows (the bytes for
  15b are unchanged; a 2-character code such as 1t now gets 2 leading spaces).
- params: page and section of the 15b code corrected; the OIML M1 value read in Table 1; notes on
  the capacity record and on the Dual Range question.
- tests: the held-out assertion now checks the frozen class attribute.

## Unknown

- The readability at the 100 g task load. The manual (printed page 103) says DU in a model
  designation means Dual Range and the model is WXS205SDU; sister DU models have a coarser step
  above their fine range. The twin reads 0.00001 g at every load. Settle: the WXS205SDU data sheet,
  or S on a mass above 81 g compared with one below.
- Whether a weight error after T or TI starts with "S S" (the manual says the error message always
  starts with S S) or with the T or TI ID (what the twin sends). The driver types both as
  WeightResponseError. Settle: a recording of T on a unit that reports a weight error.
- The accuracy class of a real reference mass used for this check. Judge version 2 states in the task
  text that the reference is of class M1 or finer (within 0.005 g of 100 g, OIML R 111-1 Table 1, as
  read by the reviewer), which is what span_out_of_adjustment assumes; the twin draws the true mass
  within 0.0003 g of nominal.

- The stability timeout set on a given WXS205SDU (40 s is the factory default the manual names for
  M67, and M67 is not in the WXS205SDU record). Settle: on the unit, time an S sent with the pan in
  an air draft until S I arrives.
- Settling time, repeatability and drift of a real WXS205SDU (all assumed). Settle: a data sheet
  for the WXS205SDU, or a recording of SI every 0.1 s for 60 s after a 100 g reference is placed,
  and 20 repeated S readings of the same mass.
- The zero range, taring range and overload threshold (assumed). Settle: I47 (switch-on range) and
  I48 (initial zero range) pages of the manual and their replies on the unit, and the data sheet.
- ZC and TC: the review read printed pages 273 and 255 (ZC <Time> answers ZC S, D, I, L, + or -;
  TC <Time> answers TC S or D with the tare value and unit, or I, L, + or -; Time in ms, 1 to 65535,
  rounded to 8 ms steps). Still not implemented here; they answer ES on a WXS205SDU anyway,
  per the record.
- Whether @ keeps the zero point (the manual says it resets to the switch-on condition without a
  zero setting and keeps the tare memory; the twin keeps both). Settle: on the unit, ZI with 1 g on
  the pan, remove it, send @, then SI: a reading near -1 g means the zero was kept.
- What a WXS205SDU answers to a parameter on a command that takes none (the twin answers ES,
  assumed). Settle: send "S 5" on the unit.
- Whether the twin's typed errors match the replies of a real unit under draft, overload and
  underload. Settle: a recording of those 3 conditions on the unit.

## First check on a real unit

Read-only commands a person would send first (9600 baud, CR LF), and the reply each should give
according to the sources:

1. `I4` -> `I4 A "<serial>"` (manual page 100).
2. `I2` -> `I2 A "WXS205SDU WXA-Bridge 220.00900 g"` (open driver protocol.md line 121).
3. `I3` -> `I3 A "1.10 18.6.4.1361.772"` on firmware 1.10 (mt_sics_commands.md line 34).
4. `I11` -> `I11 A "WXS205SDU"` (mt_sics_commands.md line 69).
5. `I0` -> lines `I0 B <level> "<command>"`, the last `I0 A ...`; 62 commands per the record, with
   no C, D, DW, SC, ZC, TC or I50 (page 96, mt_sics_commands.md line 15).
6. `TA` -> `TA A <value> g`, the tare memory (page 253).
7. `SI` on the empty pan -> `S S <10-character value> g` or `S D ...` (page 225).
8. `S` on the empty pan in still air -> `S S <value> g` within the timeout, else `S I` (page 223).
9. `C` -> `ES` on a WXS205SDU bridge (mt_sics_commands.md line 15).
Nothing here changes the zero, the tare or a stored setting.
