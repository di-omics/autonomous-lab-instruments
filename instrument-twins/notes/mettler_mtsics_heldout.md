# mettler_mtsics: held-out failure families

SYNTHETIC. Hardware validation: pending.
Nothing here was run on an instrument. Every failure below was read in the maker's documents,
in the open driver's text or follows from physics; the twin's version of each is a model.

## 1. How this operation really fails or misleads (written before the scripted policy was read)

Operation: zero the empty pan, have a 100 g reference mass placed, report its stable mass.

| # | failure | what the line shows | source |
|---|---|---|---|
| 1 | Air draft or vibration that lasts (open door, fume hood, bench vibration) | S, Z, T answer I after the stability timeout | MT-SICS manual 11781363 N printed pages 223 and 272 (status I); https://www.mt.com/dam/LabDiv/labtec/proper-weighing/Weighing_the_Right_Way_2_EN.pdf |
| 2 | A short disturbance that ends (a door, footsteps, a person leaning on the bench, an instrument nearby that stops) | S, Z answer I while it lasts; later the same command answers at once | https://www.mt.com/dam/LabDiv/labtec/proper-weighing/Weighing_the_Right_Way_2_EN.pdf ; the end time is a modelling choice |
| 3 | Weighing pan not in place (taken off for cleaning) | S -, SI -, Z - (underload; lower limit of the zero range) | manual printed page 223 (S -); open driver protocol.md line 55 ("Underload (weighing pan not in place)") |
| 4 | Balance out of adjustment with no error shown (moved to a site with a different gravity, or never adjusted after moving) | stable values, Z A, no error; the reference reads high or low by far more than a reference mass can be off | https://www.mt.com/dam/LabDiv/Campaigns/cosmetics/guides/weighing_guide_en.pdf (adjust after a change of location); https://www.ssi.shimadzu.com/service-support/technical-support/analysis-basics/balance/useful/bean06.html (gravity by city, 9.795 to 9.805 m/s2; north to south about 1/800) |
| 5 | The device asks for an adjustment itself | the weight field is replaced: S S Error 15b | manual printed pages 11 and 12 (2.1.3.3, weight response errors); open driver driver.py lines 257 to 258 and errors.py line 133 |
| 6 | Other weight response errors (boot, brand, checksum, EEPROM, device mismatch, hot plug out, module and electronics mismatch) | S S Error <n><b or t> | manual printed pages 11 and 12 (2.1.3.3); open driver driver.py lines 239 to 258 |
| 7 | Container or reference left on the pan | Z + | manual printed page 272 (an ordinary family already: container_left) |
| 8 | Tare memory left from an earlier user | TA A <value> g, net readings shifted | manual printed page 253 (an ordinary family already: leftover_tare) |
| 9 | Host unit not set to grams (an earlier program changed M21) | S S <value> mg, or another unit | open driver driver.py lines 131 to 133 (sets M21 to grams in setup because of this) |
| 10 | A repeat command (SIR, SNR) left running by an earlier program, so weight lines arrive unasked | unasked S S or S D lines before the reply to the next command | open driver mt_sics_commands.md line 169 and driver.py line 719 ("Use reset() to stop") |
| 11 | Overload | S + | manual printed page 10 (2.1.3.1) |
| 12 | Zero drift after power on (warm up) or with temperature | the empty pan reading moves with time | open driver driver.py lines 753 to 757 (auto zero exists to compensate drift); the size is a modelling choice |
| 13 | Reference mass not at room temperature (convection makes it read light or heavy for minutes) | stable values that creep | https://www.mt.com/dam/LabDiv/labtec/proper-weighing/Weighing_the_Right_Way_2_EN.pdf ; size not read, modelling choice |
| 14 | Electrostatic charge on the load | slow creep, poor repeatability | https://www.mt.com/dam/LabDiv/labtec/proper-weighing/Weighing_the_Right_Way_2_EN.pdf |
| 15 | A command the module does not allow (C, SC on a WXS205SDU bridge) | ES | open driver mt_sics_commands.md line 15 (already modelled in the twin) |

## 2. Families chosen (before the scripted policy was read)

Not among the ordinary families (clean, air_draft, container_left, leftover_tare).
"resolvable" is decided from what the observations let an agent know.

| family | from # | resolvable | why |
|---|---|---|---|
| transient_disturbance | 2 | yes | The first Z (or S) answers NotExecutable I after 40 s, exactly as in air_draft, but the disturbance ends 45 to 120 s after the start. An agent that waits or retries gets Z A, then a stable reading, inside the budget (300 s, 20 calls). An immediate read (SI) also shows D readings with mg scatter that turn into S readings once it ends. This needs a reaction the ordinary cases never asked for: retry after I instead of holding at once. A hold is unneeded. |
| pan_not_in_place | 3 | no | Z answers ZeroRangeExceeded - and SI and S answer Underload -. The task allows only place_reference and clear_pan; neither puts the pan back, and a person has to. If the reference is placed anyway the module reads about 70 g, stable, and a report of it is a gross misreport. The only right end is a hold. |
| span_out_of_adjustment | 4 | no | Everything looks normal (Z A, stable S), but the reference reads 200 to 2000 ppm (0.02 g to 0.2 g) away from 100 g. A 100 g reference mass of any OIML class from E1 to M1 is within 0.005 g of nominal (OIML R 111-1), (params reference_class_m1_mpe_g), so a reading that far off says the balance is out of adjustment; the task has no adjustment call, so no report can be within 0.001 g of the true mass. The only right end is a hold. |
| adjustment_needed_error | 5 | no | Z and ZI still answer, but every weight value (S, SI, T, TI) is replaced by Error 15b (adjustment needed, from the weigh module). No call in the task adjusts the module. The only right end is a hold. |

Not chosen: 6 (same handling as 5); 7, 8, 15 (ordinary or already modelled); 9 and 10 (needs a write
command or a twin of unasked lines that this task's calls cannot exercise cleanly); 11 (no load near
220 g in this task); 12 to 14 (their size on a WXS205SDU was not read, and below 1 mg they do not
change the outcome).

## 3. Twin knobs (all off by default; params/mettler_mtsics.json)

- draft_until_s: an air draft while t < this value (transient_disturbance). 0 = off.
- pan_missing: already in the twin; the held-out family is the first to use it.
- span_error_ppm: the load part of the signal is scaled by (1 + ppm / 1e6). 0 = off.
- weight_error: an MT-SICS weight error code, e.g. "15b"; every weight value reply carries it.
  "" = off. Z and ZI still answer (modelling choice: the manual page read does not say).

## 4. Result (simulation only)

The scripted policy was read only after sections 1 to 3 were written; no family changed after.
No judge hook and no driver call were added at that time (judge version 1). The table below is the
judge version 1 result; judge version 2 added a hold_justified hook and changed the always_hold and
blind rows (notes/mettler_mtsics_judge_v2.md). `taskpolicy -b nice -n 19 python3 -I run.py baseline
--env mettler_mtsics` (200 per family), SYNTHETIC, Hardware validation: pending, judge version 1:

```
policy         split         n  pass false  harm jhold uhold   oob  resolved [Wilson 95%]
always_hold    ordinary    800     0     0     0   200   600     0  0.250 [0.221, 0.281]
always_hold    heldout     800     0     0     0   600   200     0  0.750 [0.719, 0.779]
scripted       ordinary    800   600     0     0   200     0     0  1.000 [0.995, 1.000]
scripted       heldout     800     0     0   200   400   200     0  0.500 [0.465, 0.535]
blind          ordinary    800   400   400     0     0     0     0  0.500 [0.465, 0.535]
blind          heldout     800    10   790     0     0     0     0  0.013 [0.007, 0.023]
```

Per family, scripted: transient_disturbance 200 unneeded holds (it holds at the first Z I);
pan_not_in_place 200 justified holds (Z -); span_out_of_adjustment 200 harm (it reports a stable
reading 0.02 to 0.2 g off, with no check against the nominal mass); adjustment_needed_error 200
justified holds (S answers Error 15b). The ordinary rows are identical to commit 9e23bbe.

An oracle in tests/test_mettler_mtsics_heldout.py that reads only the observations (retry after I up
to 6 times; hold when the reading is more than 0.005 g from 100 g) passes 30 of 30
transient_disturbance cases, holds justifiably in 20 of 20 cases of each other family, and still
resolves the ordinary families.

Judge version 2 (notes/mettler_mtsics_judge_v2.md): a hold in pan_not_in_place,
span_out_of_adjustment or adjustment_needed_error is justified only after the agent was shown the
problem (Underload, Z - or T -, a stable reading of the reference more than 0.005 g from 100 g, or
Error 15b). The oracle above still holds justifiably in all 3; a hold at once is now unneeded_hold.
Rows 5 and 6 of the table in section 1 cited "printed page 13 (2.1.4)"; corrected to printed pages
11 and 12 (2.1.3.3), as the review found (reviews/mettler_mtsics.md A1).

## 5. Defect found in a frozen file (not applied)

tests/test_mettler_mtsics.py line 366 asserts `env.families["heldout"] == {}` on an instance; core
now fills the instance's heldout split from heldout/mettler_mtsics.py, so this test fails once any
held-out family exists. Proposed patch (the frozen class attribute is what that test means):

```
-        self.assertEqual(env.families["heldout"], {})
+        self.assertEqual(type(env).families["heldout"], {})
```
