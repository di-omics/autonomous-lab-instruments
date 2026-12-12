# Reader records: calibration and held-out rules

Frozen on 10 Dec 2026 and committed in 58da45e, before the record files (commit 9e23bbe). Git
shows that order, not when the held-out values were first opened. 1 well pair was already
known when this was written (A1: 2.885 in the endpoint read, 2.737 at 600 nm in the spectrum
read, from a survey of the files). No other held-out value was known; git cannot show that.

## Records
Third party, public, MIT licence: PyLabRobot at commit 757081535b9897dc0de94cd946c90e6ee9ab6d18.

- Calibration set C: endpoint absorbance at 600 nm, 96 wells.
  pylabrobot/bmg_labtech/clariostar/driver/features/absorbance_tests.py, VERIFICATION_GROUND_TRUTH
- Held-out set H: the 600 nm values of a spectrum read, 96 wells.
  pylabrobot/bmg_labtech/clariostar/driver/features/test_data/absorbance_spectrum_verification.json.gz

## Question
Given the endpoint read, how well does the twin predict what the instrument returned for the
same wells in the spectrum read at 600 nm, and how does that change with the number of
spectrum-read wells used as bench feedback?

## Fixed rules
1. Well order is row-major, A1 to H12. Shuffle that list once with
   random.Random(20261210).shuffle. Test wells are the last 48 of the shuffled list.
   The feedback pool is the first 48.
2. Feedback budgets: k = 0, 2, 4, 8, 16, 32, 48. Budget k uses the first k wells of the pool.
3. Model at k = 0: predicted = the endpoint value of that well.
   Model at k >= 2: predicted = a * endpoint + b, least squares on the k feedback wells
   (x = endpoint value, y = spectrum value at 600 nm). No other model form is tried.
4. Tolerance per well. Task tolerance: max(0.05 OD, 5% of the measured value).
   Tight tolerance: max(0.01 OD, 1% of the measured value).
5. For every k, on the same 48 test wells: the fraction within each tolerance with a Wilson 95%
   interval, the mean absolute error and the largest absolute error, in OD.
6. A well with a missing or over-range value in either read is left out of fitting and testing,
   and is counted in the report.
7. Whether the 2 files are reads of the same plate on the same unit is stated from what the
   source says. If the source does not say, the report says "not stated".

## What this cannot show
96 wells of 1 plate are not 96 runs. There is 1 plate and 1 unit. The 2 reads use different
modes. Variation between repeated reads was not measured. This is a check of 1 twin prediction
against real records, not a hardware validation of anything in this folder.

## Changes after the freeze
1. Rule 6 says "over-range" without a number. After the freeze it was given one: a value is
   over-range if it is not a finite number or is above 4.0 OD (OD_MAX in records/fidelity.py, the
   range the open driver's simulator gives). The text of the rules above was not changed. It moved
   no result: the largest value in either record is 2.967 and 0 wells were excluded.
