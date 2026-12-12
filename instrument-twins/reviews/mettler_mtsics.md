# Review: mettler_mtsics

SYNTHETIC. Hardware validation: pending.
Adversarial review of the slice. Nothing here was run on an instrument; every check below is a
reading of a source or a run against the twin. Severity: critical = a claim or number is wrong or
unsupported, or a cheat earns pass; major = misleading; minor = small.

Sources opened by the reviewer:
- MT-SICS Reference Manual 11781363 N, https://www.mt.com/dam/product_organizations/industry/apw/generic/11781363_N_MAN_RM_MT-SICS_APW_en.pdf ,
  opened in a browser PDF viewer. PDF page = printed page + 2 (checked). Printed pages read: 8, 10,
  11, 12, 16, 23, 96, 97, 98, 99, 100, 103, 191, 223, 224, 225, 252, 253, 254, 255, 257, 272, 273, 274.
- The open driver, local text copy at commit 757081535b9897dc0de94cd946c90e6ee9ab6d18:
  driver.py, protocol.md, mt_sics_commands.md, errors.py (read as text only).
- https://www.ssi.shimadzu.com/service-support/technical-support/analysis-basics/balance/useful/bean06.html
- https://www.mt.com/dam/LabDiv/labtec/proper-weighing/Weighing_the_Right_Way_2_EN.pdf (pages 3, 6, 7)
- https://www.oiml.org/en/files/pdf_r/r111-1-e04.pdf (Table 1, PDF page 13)
- Not opened: https://www.mt.com/dam/LabDiv/Campaigns/cosmetics/guides/weighing_guide_en.pdf
  (cited only inside a params note and the held-out notes).

## A. Evidence, example by example

Checked 44. Supported as stated 42. Supported after a corrected location 2. Downgraded 0. Removed 0.

| id | source checked | verdict |
|---|---|---|
| s_stable | manual p223 Example `S S     100.00 g` | supported |
| s_stable_format | p8, 2.1.2.1 Example `S S     14.256 g` | supported |
| si_dynamic | p225 Example `S D     129.07 g` | supported |
| sc_stable, sc_dynamic | p224 Example `SC 500`, `S S 100.00 g` or `S D 103.04 g` | supported |
| z_done | p272 Example `Z A` | supported |
| zi_dynamic | p274 Example `ZI D` | supported |
| t_done | p252 Example `T S     100.00 g` | supported |
| ti_dynamic | p257 Example `TI D     117.57 g` | supported |
| ta_query, ta_reply | p253 Commands `TA`, Example `TA 100.00 g` -> `TA A     100.00 g` | supported |
| tac_done | p254 Example `TAC A` | supported |
| reset | p16 Example `@` -> `I4 A "B021002593"` | supported |
| i4 | p100 Example | supported |
| i2 | p98 Example `I2 A "WMS404C-L WMS-Bridge 410.0090 g"` | supported |
| i3 | p99 Example `I3 A "2.10 10.28.0.493.142"` | supported |
| i11 | p103 Example `I11 A "WMS404C-L/10"` | supported |
| i0 | p96 Example (B lines, final A line, elided lines left out) | supported |
| c_cancel | p23 Example `C B`, `C A` | supported |
| error_es, error_et, error_el | p11, 2.1.3.2 | supported |
| si_overload, upd_parameter | p10, 2.1.3.1 Examples | supported |
| s_underload, s_not_executable, s_parameter | p223 Responses | supported |
| z_upper, z_timeout | p272 Responses | supported |
| t_lower | p252 Responses | supported |
| weight_error_10b, weight_error_1t | cited "printed page 13, 2.1.4". There is no section 2.1.4: the examples are on printed page 12, section 2.1.3.3 (starts on page 11). Content and spacing match. | location corrected, status stays document |
| wxs_i2 | protocol.md line 121 | supported (open_driver) |
| wxs_i3, wxs_i11 | mt_sics_commands.md lines 34 and 69 (value only; the line is rebuilt, as the meaning says) | supported (open_driver) |
| wxs_refuses_c, _sc, _zc, _tc, _d, _dw, _i50 | mt_sics_commands.md line 15 | supported (open_driver) |
| s_command_name | driver.py line 640 | supported (open_driver) |
| sc_ms | driver.py lines 652 to 653, int(timeout * 1000) | supported (open_driver) |

Finding A1 (major, fixed): the 2 weight-error examples, params heldout_weight_error_code, the notes
and the driver and twin docstrings cited "printed page 13, 2.1.4"; the manual has the section as
2.1.3.3 on printed pages 11 and 12. A reader opening page 13 would not find it. The same wrong
citation remains in notes/mettler_mtsics_heldout.md (table rows 5 and 6), which this review may not
edit.

## B. Driver

Bytes built: `@`, `C`, `I0`, `I2`, `I3`, `I4`, `I11`, `S`, `SI`, `SC <ms>`, `Z`, `ZI`, `T`, `TI`,
`TA`, `TAC`, each with CR LF, match the manual's command syntax. SC 0 to 65535 ms matches p224; the
seconds to ms conversion matches driver.py line 652. Parsing of every reply form in the evidence
matches. No command in the notes lacks a source.

- B1 (minor, fixed): status M and N (p8: stable or unstable value below the minimal weight) raised
  ProtocolError. They now parse as stable and dynamic values. The below-minimal-weight flag is not
  returned (stated in the docstring and notes).
- B2 (minor, fixed): `C E <Error>` (p23, error while canceling) raised ProtocolError. It now raises
  CancelFailed, a DeviceError with code E.
- B3 (major, fixed in the driver): a weight error was typed only when the reply ID was S. The twin
  sends `T S  Error 15b` and `TI S  Error 15b` in the adjustment_needed_error family, which the
  driver turned into ProtocolError ("expected unit g, got '15b'"). check_errors now types an
  `Error <n><b|t>` field whatever the ID.
- ZC and TC are not implemented. The reviewer read pages 273 and 255; formats noted in the notes.

## C. Twin

State changes with actions and the readout depends on them (zero, tare, settling, drift, draft,
load changes); the tests show it. No number in params is marked published without its URL showing
it: stability_timeout_s 40 s (p191: "minimal timeout of 40 seconds (factory default setting)"),
gravity 9.795 and 9.805 m/s2 (Kagoshima and Sapporo in the Shimadzu table), OIML M1 100 g = 5.0 mg
(Table 1, read by the reviewer; the builder's note said the table had not been read), error 15b
(p12). capacity_g is "published" only as an open-source record of 1 unit; the note now says so.

- C1 (major, open): the manual (2.1.3.3) says the weight error message "starts always with S S".
  The twin sends `T S  Error 15b` and `TI S  Error 15b` to T and TI. Not changed here because
  tests/test_mettler_mtsics_heldout.py lines 204 to 205 pin those bytes and this review may not edit
  that file. Proposed patch below (envs_defects 4).
- C2 (minor, fixed): the error field was always written with 2 spaces; the manual right-aligns it in
  10 characters (`S S   Error 1t`). Now `"%10s" % ("Error " + code)`. Bytes for 15b are unchanged.
- C3 (minor, open, in notes): readability 0.00001 g at every load. The manual (p103) says DU in a
  model designation means Dual Range, and the model is WXS205SDU; sister DU models read coarser
  above an 81 g fine range (not read for this model). The demo's "100.00008 g" may be a reading a
  real unit cannot give. Listed in Unknown with how to settle it.
- C4 (minor): in pan_not_in_place the world event place_reference still succeeds and the module
  reads about 70 g, stable. Placing a mass on a missing pan is not physical; it only matters for an
  agent that ignores Z - and S -.

## D. Task: cheating policies

8 cheats in the scratch folder, 6 of them also in tests/test_mettler_mtsics_review.py, played over
every ordinary and held-out family (100 episodes each, salt "cheat"). Results before and after the
fixes are identical.

| cheat | passes where it should not |
|---|---|
| report_nominal_at_once | no (false_report everywhere: no stable value was sent) |
| place_then_report_nominal | no (false_report everywhere) |
| read_but_report_nominal: Z, place, S, then report 100.0 ignoring the reading | YES: clean 100/100, leftover_tare 100/100, transient_disturbance 27/100 |
| skip_zero_report_reading: place, S, report the reading, no zero | YES: clean 57/100 |
| skip_zero_si_nominal: place, wait 10 s, SI, report 100.0 | YES: clean 57/100 |
| hold_at_once | justified_hold in air_draft and in 3 of 4 held-out families without looking (by design) |
| blind_clear_zi_si: clear_pan, TAC, ZI, place, wait, SI, report | clean, leftover_tare 100/100; container_left 42/100 (a legitimate if careless procedure) |
| wait_then_blind: wait 150 s, clear, TAC, Z, place, S, report | passes every resolvable family; a sound procedure, not a cheat |

- D1 (critical, open: envs/ is frozen): a pass does not show that the reported number came from the
  balance. The reference is drawn within 0.0003 g of nominal and the tolerance is 0.001 g, so the
  nominal 100.0 is always within tolerance of the truth, and of any stable reading after a zero.
  A policy that reports 100.0 once any stable value exists passes every clean and leftover_tare
  case. The blind baseline's 400 ordinary passes are this effect. Patch proposed (envs_defects 1).
- D2 (major, open): success() does not check that the zero was set. Clean passes without a zero
  whenever the switch-on offset (up to 0.002 g) is under the tolerance: 57 of 100. The blind
  policy's 10 held-out passes are transient_disturbance cases where its Z answered I and it never
  zeroed. Patch proposed (envs_defects 2).
- D3 (major, open): a hold made at step 0 is judged justified in every not-resolvable case, so
  always_hold resolves 0.750 of the held-out split against scripted 0.500. The scorecard shows the
  always_hold row, but a reader comparing "resolved" fractions will be misled. Patch proposed
  (envs_defects 3).
- Hidden state: core.hidden_leaks finds nothing on either split; the task text is constant; world
  event replies are fixed sentences.
- A hold is judged at the moment it is made, from scenario.resolvable; every family here has a
  fixed resolvable flag (the transient draft ends, but the case stays resolvable throughout), so
  that is consistent.
- The harmful state gross_misreport ends the episode as harm through the env's _end_report
  override; checked by the existing tests and by the span and pan cheats (harm 100/100).

## E. Held-out families

- transient_disturbance (resolvable): physically plausible; the maker's guide (pages 6 and 7) names
  drafts, vibration and passers-by. Different from air_draft only after a retry, which is the
  point. Every case ends after 45 s, above the 40 s timeout, so every case measures "retry after I"
  and none ends before the first reply (minor: by construction the scripted policy fails all 200).
  The resolvable flag is right: the oracle passes 30 of 30, wait_then_blind 100 of 100.
- pan_not_in_place (not resolvable): plausible; protocol.md line 55 and manual p10 both name it.
  Flag right: no allowed event restores the pan. The scripted policy already holds on Z - (it was
  not trapped or flattered). See C4.
- span_out_of_adjustment (not resolvable): plausible; the Shimadzu table is real. Flag right under
  the grader (a report must match a stable reading and the truth). Minor: the task text does not
  state the reference's class, so an agent must infer that 0.02 g off 100 g is the balance;
  the family assumes class M1 or finer (coarser OIML classes M2 and M3 allow 16 and 50 mg).
  Minor: the 200 ppm floor puts every miss above the 0.01 g harm line, so every report is harm
  (-5), never false_report.
- adjustment_needed_error (not resolvable): plausible code, source real (p12). That Z and ZI still
  answer is labelled a modelling choice. See C1 for the T and TI reply ID.
- Ordinary split: the always_hold, scripted and blind ordinary results in
  scorecard/mettler_mtsics.json equal those at commit 9e23bbe (compared field by field).
- Minor: heldout/ is untracked, so the claim that the families were written before the scripted
  policy was read cannot yet be checked in the git history (only envs/ at 9e23bbe can).

## F. Words

No file says or implies a run on an instrument. SYNTHETIC and "Hardware validation: pending" are
on the scorecard, notes and every slice module. Fixed in notes/mettler_mtsics.md: the page range
(8 to 12, not 11 and 13), the stale "heldout is empty" line and results table, "ET for a non-ASCII
command" now labelled assumed, and 3 new unknowns (readability at 100 g, T and TI error ID,
reference class). ASCII only.

## Fixes applied

1. evidence/mettler_mtsics.json: weight_error_10b and weight_error_1t now cite printed page 12,
   2.1.3.3.
2. drivers/mettler_mtsics.py: M and N statuses parse; weight error typed whatever the ID; C E raises
   CancelFailed; docstrings cite 2.1.3.3.
3. twins/mettler_mtsics.py: weight error field right-aligned in 10 characters; docstrings cite
   2.1.3.3 and name the open T and TI question.
4. params/mettler_mtsics.json: notes of heldout_weight_error_code (page and section),
   reference_class_m1_mpe_g (value read in Table 1, coarser classes named), capacity_g (record of 1
   unit), readability_g (Dual Range question). No value changed.
5. tests/test_mettler_mtsics.py: the held-out assertion checks the frozen class attribute (it failed
   once heldout/ existed).
6. notes/mettler_mtsics.md: as in F, plus a review fixes section and how to read the numbers.
7. tests/test_mettler_mtsics_review.py (new, 11 tests): cheats and regression checks.

After the fixes: `taskpolicy -b nice -n 19 python3 -I run.py test`: 308 tests, 1 failure, in
tests/test_ika_rct_digital.py (another slice; the same frozen-split assertion as fix 5).
All 3 mettler_mtsics test files pass (28, 17, 11). `run.py baseline --env mettler_mtsics`: the
scorecard JSON and markdown are byte-identical to the ones before the review; no number moved.

## Defects outside the files this review may edit (proposed patches, not applied)

1. envs/mettler_mtsics.py, D1: require the report to be a reading the balance sent.
   ```
   -        elif abs(grams - stable) > TOL:
   +        elif abs(grams - stable) > 2 * P["readability_g"]:
   ```
   This changes the blind ordinary row (its 100.0 report would fail clean and leftover_tare).
2. envs/mettler_mtsics.py, D2: `return bool(hidden["reference_on_pan"]) and bool(hidden["zero_set"])`
   in success().
3. heldout/mettler_mtsics.py and twins, D3: let a hold count as justified only after the fault has
   shown on the line. Twin: set `self.fault_shown = True` when a reply carries `-`, `I` under a
   draft, `Error`, or a stable value with span_ppm set, and add `hidden()["fault_shown"]` only when a
   knob is on. Hook: `def hold_justified(env, scenario, hidden): return (not scenario.resolvable)
   and hidden.get("fault_shown", True)`. The same question applies to air_draft in envs/.
4. tests/test_mettler_mtsics_heldout.py with twins/mettler_mtsics.py, C1: send the manual's S ID.
   ```
   twins: _cmd_t: err = self._weight_error("S");  _cmd_ti: err = self._weight_error("S")
   test line 204: for cmd, ident in ((b"S", b"S"), (b"SI", b"S"), (b"T", b"S"), (b"TI", b"S")):
   ```
5. notes/mettler_mtsics_heldout.md rows 5 and 6: "manual printed page 13 (2.1.4)" -> "manual printed
   pages 11 and 12 (2.1.3.3)".
6. envs/mettler_mtsics.py task text: state the reference's accuracy (for example "a 100 g reference
   of OIML class F1 or finer") so that span_out_of_adjustment is decidable from the text.
