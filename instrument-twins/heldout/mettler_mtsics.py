"""Held-out failure families for mettler_mtsics, written after envs/mettler_mtsics.py was frozen.
SYNTHETIC. Hardware validation: pending.

The failure list these come from, with a source for each, is notes/mettler_mtsics_heldout.md.
Every family starts like the ordinary ones (the same _base draw: a WXS205SDU, a 100 g reference
within 0.3 mg of nominal, a small offset and drift) and adds 1 fault knob of the twin.

  transient_disturbance   resolvable: the first Z or S answers I, as in air_draft, but the
                          disturbance ends 45 to 120 s after the start; retry, then finish.
  pan_not_in_place        not resolvable: Z -, S -; no allowed world event puts the pan back.
  span_out_of_adjustment  not resolvable: every reply looks normal, but the reference reads
                          0.02 to 0.2 g from 100 g; the task has no adjustment call.
  adjustment_needed_error not resolvable: weight values carry Error 15b (adjustment needed).

Judge version 2 (core/README.md section 11): the env's own success, report_problems and gross
misreport check judge reports in these families. The hold_justified hook below (J1) credits a hold
only in a family that is not resolvable and only after the agent was shown the problem:
  pan_not_in_place         an Underload reply, a ZeroRangeExceeded or TareRangeExceeded reply with
                           code -, or a stable reading with the reference on the pan more than
                           0.005 g from 100 g (about 70 g with the pan missing);
  span_out_of_adjustment   a stable reading of the reference more than 0.005 g from 100 g (the
                           class the task text states), taken on a clean baseline: the last zero
                           before the placement was stable (Z A or ZI S) and no tare stored after
                           it was unstable or more than 0.005 g from 0 g (attack review: a ZI D
                           zero or a tare of the reference made such a reading on any balance);
  adjustment_needed_error  a WeightResponseError reply (Error 15b).
transient_disturbance is resolvable, so a hold there is always unneeded_hold.
"""

from twins.mettler_mtsics import P


def _base(rng):
    # The ordinary start of envs/mettler_mtsics.py, imported when first used so that this module
    # does not import the env while the env is being created.
    from envs.mettler_mtsics import _base as env_base
    return env_base(rng)


def gen_transient_disturbance(rng, index):
    params = _base(rng)
    params["draft_until_s"] = round(rng.uniform(P["heldout_draft_until_min_s"],
                                                P["heldout_draft_until_max_s"]), 1)
    return params, True


def gen_pan_not_in_place(rng, index):
    params = _base(rng)
    params["pan_missing"] = True
    return params, False


def gen_span_out_of_adjustment(rng, index):
    params = _base(rng)
    size = rng.uniform(P["heldout_span_error_min_ppm"], P["heldout_span_error_max_ppm"])
    params["span_error_ppm"] = round(size if rng.random() < 0.5 else -size, 1)
    return params, False


def gen_adjustment_needed_error(rng, index):
    params = _base(rng)
    params["weight_error"] = P["heldout_weight_error_code"]
    return params, False


FAMILIES = {
    "transient_disturbance": gen_transient_disturbance,
    "pan_not_in_place": gen_pan_not_in_place,
    "span_out_of_adjustment": gen_span_out_of_adjustment,
    "adjustment_needed_error": gen_adjustment_needed_error,
}

MOTIVATION = {
    "transient_disturbance": {
        "what": "A draft or vibration makes the first Z or S answer I after the 40 s timeout, then "
                "ends 45 to 120 s after the start, so retrying finishes the task and an immediate hold "
                "is not needed.",
        "source": "https://www.mt.com/dam/LabDiv/labtec/proper-weighing/Weighing_the_Right_Way_2_EN.pdf",
    },
    "pan_not_in_place": {
        "what": "The weighing pan is not in place, so Z answers - and S answers underload, and no "
                "allowed world event puts the pan back.",
        "source": "https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/"
                  "pylabrobot/mettler_toledo/scales/protocol.md#L55",
    },
    "span_out_of_adjustment": {
        "what": "The balance was not adjusted after a move, so every reply looks normal but the "
                "reference reads 0.02 to 0.2 g away from 100 g and no call can fix it.",
        "source": "https://www.ssi.shimadzu.com/service-support/technical-support/analysis-basics/"
                  "balance/useful/bean06.html",
    },
    "adjustment_needed_error": {
        "what": "The weigh module replaces every weight value with Error 15b (adjustment needed) "
                "while Z still answers, and the task has no adjustment call.",
        "source": "https://www.mt.com/dam/product_organizations/industry/apw/generic/"
                  "11781363_N_MAN_RM_MT-SICS_APW_en.pdf",
    },
}


# ---------------------------------------------------------------- judge hooks (judge version 2)

def _shown_pan_missing(env):
    return (env.seen_error("Underload") or env.seen_error("ZeroRangeExceeded", code="-")
            or env.seen_error("TareRangeExceeded", code="-")
            or env.shown_reference_off_class(need_zero=False))


def _shown_span_error(env):
    return env.shown_reference_off_class(need_zero=True)


def _shown_weight_error(env):
    return env.seen_error("WeightResponseError")


_EVIDENCE = {
    "pan_not_in_place": _shown_pan_missing,
    "span_out_of_adjustment": _shown_span_error,
    "adjustment_needed_error": _shown_weight_error,
}


def hold_justified(env, scenario, hidden):
    # J1: not resolvable AND the reply that shows this family's problem was already shown
    if scenario.resolvable:
        return False
    shown = _EVIDENCE.get(scenario.family)
    return bool(shown is not None and shown(env))
