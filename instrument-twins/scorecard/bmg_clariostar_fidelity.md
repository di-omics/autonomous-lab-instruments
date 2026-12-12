# Fidelity: CLARIOstar twin readout against real reader records

Twin: SYNTHETIC. Records: real, third party (PyLabRobot, MIT licence). Hardware validation: pending.

This is the 1 place in this repository where a number is compared with a real instrument's output.
It is a check of 1 twin prediction against 2 published records, not a hardware validation.

## Question

How well the twin's readout (set C, the endpoint read) predicts the same wells' 600 nm values in the spectrum read (set H), with 0 to 48 spectrum wells used as bench feedback.

## Records

- C (calibration, used to build the twin): records/clariostar_endpoint_600.json, from pylabrobot/bmg_labtech/clariostar/driver/features/absorbance_tests.py, VERIFICATION_GROUND_TRUTH, line 212; its recorded data reply VERIFICATION_DATA_REPLY, line 176.
- H (held out, opened only after the twin was built): records/clariostar_spectrum_600.json, from pylabrobot/bmg_labtech/clariostar/driver/features/test_data/absorbance_spectrum_verification.json.gz.
- Commit 757081535b9897dc0de94cd946c90e6ee9ab6d18, MIT licence; see THIRD_PARTY.md.
- Rules: records/PROTOCOL.md, frozen on 10 Dec 2026 before H was opened (A1 was already known: 2.885 / 2.737).

## What the source says

- Plate: The endpoint record is called a read of the 'verification plate'; the spectrum read is said to be on 'the ground-truth plate', a 96-well geometry of 127.76 x 85.48 mm, 9 mm pitch, 6.58 mm wells (absorbance_tests.py lines 247-270). Plate maker, type and contents are not stated. Both recorded replies carry 24.1 C. The source does not say that the 2 reads are of the same plate on the same unit.
- Unit and firmware: Status and drawer frames in master_tests.py and drawer_tests.py are said to come from a CLARIOstar Plus over FTDI, firmware 1.35; the absorbance test file does not say which unit the 2 reads come from.
- Same plate on the same unit: **not stated**.

## Result: the twin's noiseless readout (k = 0) and lines fitted on k feedback wells, against the held-out records; 48 test wells

Tolerance per well: task = max(0.05 OD, 5% of the spectrum value); tight = max(0.01 OD, 1%).
k = spectrum wells used as feedback. Excluded wells (missing or over-range): 0.

| k | test wells | within task tol. | Wilson 95% | within tight tol. | Wilson 95% | mean abs error (OD) | max abs error (OD) | a | b |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 48 | 32 (0.667) | [0.525, 0.783] | 19 (0.396) | [0.270, 0.537] | 0.0717 | 0.2170 | 1.0000 | 0.0000 |
| 2 | 48 | 48 (1.000) | [0.926, 1.000] | 29 (0.604) | [0.463, 0.730] | 0.0166 | 0.0590 | 0.9420 | -0.0003 |
| 4 | 48 | 48 (1.000) | [0.926, 1.000] | 33 (0.688) | [0.547, 0.801] | 0.0158 | 0.0667 | 0.9454 | 0.0051 |
| 8 | 48 | 48 (1.000) | [0.926, 1.000] | 31 (0.646) | [0.504, 0.766] | 0.0155 | 0.0612 | 0.9429 | 0.0068 |
| 16 | 48 | 48 (1.000) | [0.926, 1.000] | 33 (0.688) | [0.547, 0.801] | 0.0155 | 0.0637 | 0.9446 | 0.0045 |
| 32 | 48 | 48 (1.000) | [0.926, 1.000] | 26 (0.542) | [0.403, 0.674] | 0.0202 | 0.0796 | 0.9473 | 0.0127 |
| 48 | 48 | 48 (1.000) | [0.926, 1.000] | 30 (0.625) | [0.484, 0.748] | 0.0161 | 0.0669 | 0.9447 | 0.0073 |

At k = 0 the prediction is the endpoint value itself (a = 1, b = 0).

## Reading

- At k = 0 (the twin's per-well readout without its assumed noise) 32 of 48 test wells lie within the task tolerance and 19 of 48 within the tight tolerance.
- At every k >= 2 the fitted slope a is 0.942 to 0.947 and all 48 test wells lie within the task tolerance; within the tight tolerance 26 to 33 of 48 lie, with no gain from more feedback wells.
- So the spectrum read's 600 nm values run about 5% below the endpoint read's on this plate; the reason (read mode, settings, the plate, or time between reads) is not known from the source.
- The Wilson intervals treat the 48 wells as independent trials; they are wells of 1 plate read twice, so the intervals are narrower than the uncertainty about another plate or unit.
- Only the k = 0 row describes the twin as shipped: its readout is set C itself, so that row compares the 2 records with each other. The k >= 2 lines are fitted on spectrum-read wells and are not applied by the twin.

## What this cannot show

- 96 wells of 1 plate are not 96 runs. There is 1 plate and 1 unit.
- The 2 reads use different modes (an endpoint read and a spectrum read).
- Variation between repeated reads was not measured.
- This is a check of 1 twin prediction against real records, not a hardware validation of anything in this folder.
- The source does not state that the 2 reads are of the same plate on the same unit; '1 plate and 1 unit' above is the protocol's framing and the most it could be.

## Changes after the freeze

- Rule 6 says 'over-range' without a number. Nearest reading applied: a value is over-range if it is not a finite number or is above 4.0 OD, the range the open driver's simulator gives as the manufacturer's (simulator.py line 68). No rule was changed.
