"""Fidelity check of the CLARIOstar twin's readout against real reader records.

Twin: SYNTHETIC. Records: real, third party (PyLabRobot, MIT). Hardware validation: pending.

Applies the rules frozen in records/PROTOCOL.md, unchanged, to:
  set C  records/clariostar_endpoint_600.json   (the twin's per-well readout is built from C only)
  set H  records/clariostar_spectrum_600.json   (held out: 600 nm values of a spectrum read)
and writes scorecard/bmg_clariostar_fidelity.json and .md.

Run: python3 -I records/fidelity.py
"""

import json
import math
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core import wilson  # noqa: E402

SEED = 20261210
BUDGETS = (0, 2, 4, 8, 16, 32, 48)
OD_MAX = 4.0  # over-range: above the 0 to 4.0 OD range (see "Changes after the freeze")
ROWS = "ABCDEFGH"

CANNOT_SHOW = [
    "96 wells of 1 plate are not 96 runs. There is 1 plate and 1 unit.",
    "The 2 reads use different modes (an endpoint read and a spectrum read).",
    "Variation between repeated reads was not measured.",
    "This is a check of 1 twin prediction against real records, not a hardware validation of "
    "anything in this folder.",
]

READING = [
    "At k = 0 (the twin's per-well readout without its assumed noise) 32 of 48 test wells lie within "
    "the task tolerance and 19 of 48 within the tight tolerance.",
    "At every k >= 2 the fitted slope a is 0.942 to 0.947 and all 48 test wells lie within the task "
    "tolerance; within the tight tolerance 26 to 33 of 48 lie, with no gain from more feedback wells.",
    "So the spectrum read's 600 nm values run about 5% below the endpoint read's on this plate; "
    "the reason (read mode, settings, the plate, or time between reads) is not known from the source.",
    "The Wilson intervals treat the 48 wells as independent trials; they are wells of 1 plate read "
    "twice, so the intervals are narrower than the uncertainty about another plate or unit.",
    "Only the k = 0 row describes the twin as shipped: its readout is set C itself, so that row "
    "compares the 2 records with each other. The k >= 2 lines are fitted on spectrum-read wells "
    "and are not applied by the twin.",
]

CHANGES_AFTER_FREEZE = [
    "Rule 6 says 'over-range' without a number. Nearest reading applied: a value is over-range if "
    "it is not a finite number or is above 4.0 OD, the range the open driver's simulator gives as "
    "the manufacturer's (simulator.py line 68). No rule was changed.",
]


def load(name):
    with open(os.path.join(ROOT, "records", name), encoding="ascii") as f:
        return json.load(f)


def usable(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v <= OD_MAX


def fit(points):
    n = len(points)
    mx = sum(x for x, _ in points) / n
    my = sum(y for _, y in points) / n
    sxx = sum((x - mx) ** 2 for x, _ in points)
    if sxx == 0:
        return None
    a = sum((x - mx) * (y - my) for x, y in points) / sxx
    return a, my - a * mx


def main():
    c = load("clariostar_endpoint_600.json")
    h = load("clariostar_spectrum_600.json")
    order = ["%s%d" % (r, k) for r in ROWS for k in range(1, 13)]
    shuffled = list(order)
    random.Random(SEED).shuffle(shuffled)
    pool, test = shuffled[:48], shuffled[48:]
    excluded = [w for w in order if not (usable(c["wells"].get(w)) and usable(h["wells"].get(w)))]
    test_used = [w for w in test if w not in excluded]

    rows = []
    for k in BUDGETS:
        feedback = [w for w in pool[:k] if w not in excluded]
        if k == 0:
            a, b = 1.0, 0.0
            model = "predicted = endpoint value"
        else:
            ab = fit([(c["wells"][w], h["wells"][w]) for w in feedback])
            if ab is None:
                rows.append({"k": k, "feedback_wells": feedback, "model": "not fitted: all feedback x equal"})
                continue
            a, b = ab
            model = "predicted = a * endpoint + b, least squares on %d wells" % len(feedback)
        errs, in_task, in_tight = [], 0, 0
        per_well = {}
        for w in test_used:
            y = h["wells"][w]
            pred = a * c["wells"][w] + b
            e = abs(pred - y)
            errs.append(e)
            in_task += e <= max(0.05, 0.05 * abs(y))
            in_tight += e <= max(0.01, 0.01 * abs(y))
            per_well[w] = {"endpoint": c["wells"][w], "spectrum_600": y, "predicted": round(pred, 4),
                           "abs_error": round(e, 4)}
        n = len(test_used)
        lo1, hi1 = wilson(in_task, n)
        lo2, hi2 = wilson(in_tight, n)
        rows.append({
            "k": k, "feedback_wells": feedback, "model": model, "a": round(a, 6), "b": round(b, 6),
            "n_test": n,
            "task_tolerance": {"within": in_task, "fraction": round(in_task / n, 4), "wilson95": [round(lo1, 4), round(hi1, 4)]},
            "tight_tolerance": {"within": in_tight, "fraction": round(in_tight / n, 4), "wilson95": [round(lo2, 4), round(hi2, 4)]},
            "mean_abs_error_od": round(sum(errs) / n, 4),
            "max_abs_error_od": round(max(errs), 4),
            "per_test_well": per_well,
        })

    report = {
        "label": "Twin: SYNTHETIC. Records: real, third party. Hardware validation: pending.",
        "what": "How well the twin's readout (set C, the endpoint read) predicts the same wells' 600 nm "
                "values in the spectrum read (set H), with 0 to 48 spectrum wells used as bench feedback.",
        "records": {
            "C": {"file": "records/clariostar_endpoint_600.json", "source": c["source"]},
            "H": {"file": "records/clariostar_spectrum_600.json", "source": h["source"]},
            "licence": "MIT (PyLabRobot); see THIRD_PARTY.md",
        },
        "protocol": "records/PROTOCOL.md, frozen on 10 Dec 2026 before H was opened (A1 was already known: 2.885 / 2.737)",
        "same_plate_same_unit": "not stated",
        "what_the_source_says": {
            "C": c["what_the_source_says"],
            "H": h["what_the_source_says"],
            "unit": "Status and drawer frames in master_tests.py and drawer_tests.py are said to come from a "
                    "CLARIOstar Plus over FTDI, firmware 1.35; the absorbance test file does not say which "
                    "unit the 2 reads come from.",
            "plate": "The endpoint record is called a read of the 'verification plate'; the spectrum read is "
                     "said to be on 'the ground-truth plate', a 96-well geometry of 127.76 x 85.48 mm, 9 mm "
                     "pitch, 6.58 mm wells (absorbance_tests.py lines 247-270). Plate maker, type and contents "
                     "are not stated. Both recorded replies carry 24.1 C. The source does not say that the 2 "
                     "reads are of the same plate on the same unit.",
        },
        "split": {"shuffle_seed": SEED, "pool_first_48": pool, "test_last_48": test},
        "excluded_wells": excluded,
        "excluded_count": len(excluded),
        "results": rows,
        "reading": READING,
        "cannot_show": CANNOT_SHOW + [
            "The source does not state that the 2 reads are of the same plate on the same unit; "
            "'1 plate and 1 unit' above is the protocol's framing and the most it could be."],
        "changes_after_the_freeze": CHANGES_AFTER_FREEZE,
    }
    os.makedirs(os.path.join(ROOT, "scorecard"), exist_ok=True)
    jpath = os.path.join(ROOT, "scorecard", "bmg_clariostar_fidelity.json")
    with open(jpath, "w", encoding="ascii") as f:
        json.dump(report, f, indent=1)
        f.write("\n")
    md = to_markdown(report)
    with open(os.path.join(ROOT, "scorecard", "bmg_clariostar_fidelity.md"), "w", encoding="ascii") as f:
        f.write(md)
    print(table(report))
    print("wrote scorecard/bmg_clariostar_fidelity.json and scorecard/bmg_clariostar_fidelity.md")
    return report


def unrounded(row, tol):
    """(within, fraction, Wilson low, Wilson high) recomputed from the count, for printing to 3
    decimals: the JSON keeps 4, and rounding those to 3 again rounds twice (33 of 48: upper bound
    0.80054, stored 0.8005, would print 0.800 where 0.801 is right)."""
    within, n = row[tol]["within"], row["n_test"]
    lo, hi = wilson(within, n)
    return within, within / n, lo, hi


def table(report):
    lines = [report["label"],
             "k   n  task within [Wilson 95%]        tight within [Wilson 95%]       MAE OD   max OD   a        b"]
    for r in report["results"]:
        if "n_test" not in r:
            lines.append("%-3d %s" % (r["k"], r["model"]))
            continue
        t, g = unrounded(r, "task_tolerance"), unrounded(r, "tight_tolerance")
        lines.append("%-3d %-3d %2d %.3f [%.3f, %.3f]   %2d %.3f [%.3f, %.3f]   %.4f   %.4f   %.4f   %.4f" % (
            (r["k"], r["n_test"]) + t + g + (r["mean_abs_error_od"], r["max_abs_error_od"], r["a"], r["b"])))
    return "\n".join(lines)


def to_markdown(report):
    L = ["# Fidelity: CLARIOstar twin readout against real reader records", "",
         "Twin: SYNTHETIC. Records: real, third party (PyLabRobot, MIT licence). Hardware validation: pending.", "",
         "This is the 1 place in this repository where a number is compared with a real instrument's output.",
         "It is a check of 1 twin prediction against 2 published records, not a hardware validation.", "",
         "## Question", "", report["what"], "",
         "## Records", "",
         "- C (calibration, used to build the twin): %s, from %s, %s." % (
             report["records"]["C"]["file"], report["records"]["C"]["source"]["file"], report["records"]["C"]["source"]["where"]),
         "- H (held out, opened only after the twin was built): %s, from %s." % (
             report["records"]["H"]["file"], report["records"]["H"]["source"]["file"]),
         "- Commit %s, MIT licence; see THIRD_PARTY.md." % report["records"]["C"]["source"]["commit"],
         "- Rules: %s." % report["protocol"], "",
         "## What the source says", "",
         "- Plate: " + report["what_the_source_says"]["plate"],
         "- Unit and firmware: " + report["what_the_source_says"]["unit"],
         "- Same plate on the same unit: **%s**." % report["same_plate_same_unit"], "",
         "## Result: the twin's noiseless readout (k = 0) and lines fitted on k feedback wells, against the held-out records; 48 test wells", "",
         "Tolerance per well: task = max(0.05 OD, 5% of the spectrum value); tight = max(0.01 OD, 1%).",
         "k = spectrum wells used as feedback. Excluded wells (missing or over-range): %d." % report["excluded_count"], "",
         "| k | test wells | within task tol. | Wilson 95% | within tight tol. | Wilson 95% | mean abs error (OD) | max abs error (OD) | a | b |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for r in report["results"]:
        if "n_test" not in r:
            L.append("| %d | %s |" % (r["k"], r["model"]))
            continue
        t, g = unrounded(r, "task_tolerance"), unrounded(r, "tight_tolerance")
        L.append("| %d | %d | %d (%.3f) | [%.3f, %.3f] | %d (%.3f) | [%.3f, %.3f] | %.4f | %.4f | %.4f | %.4f |" % (
            (r["k"], r["n_test"]) + t + g + (r["mean_abs_error_od"], r["max_abs_error_od"], r["a"], r["b"])))
    L += ["", "At k = 0 the prediction is the endpoint value itself (a = 1, b = 0).", "",
          "## Reading", ""] + ["- " + s for s in report["reading"]] + ["",
          "## What this cannot show", ""] + ["- " + s for s in report["cannot_show"]] + [
          "", "## Changes after the freeze", ""] + ["- " + s for s in report["changes_after_the_freeze"]] + [""]
    return "\n".join(L)


if __name__ == "__main__":
    main()
