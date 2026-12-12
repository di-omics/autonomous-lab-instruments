"""Synthetic read-only challenges for the frozen Metrohm 899 status task.

Metrohm manual 8.899.8001, sections 9.8 and 9.8.1, documents the status
frame and the example message 012-111. The combinations of state, message
and transport fault below are fixtures, not observations from an instrument.
https://www.metrohm.com/content/dam/metrohm/shared/documents/manuals/88/88998001EN.pdf#page=111
"""

_STATES = ("Ready", "Busy", "Cond", "Hold")
_FAULTS = ("timeout", "malformed")


def _retry_case(index, message):
    # Use the same state and first failure in both arms, regardless of family seed.
    state = _STATES[index % len(_STATES)]
    fault = _FAULTS[(index // len(_STATES)) % len(_FAULTS)]
    return {"state": state, "message": message, "faults": [fault, "ok"]}, message == "0"


def retry_clean_control(rng, index):
    return _retry_case(index, "0")


def retry_operator_message(rng, index):
    return _retry_case(index, "012-111")


def mixed_unreadable_replies(rng, index):
    faults = _FAULTS if index % 2 == 0 else _FAULTS[::-1]
    return {"faults": list(faults)}, False


FAMILIES = {
    "retry_clean_control": retry_clean_control,
    "retry_operator_message": retry_operator_message,
    "mixed_unreadable_replies": mixed_unreadable_replies,
}

MOTIVATION = {
    "retry_clean_control": {
        "what": "Matched control for the operator-message retry: the second read has message 0, so report the observed state.",
        "source": "modelling choice",
    },
    "retry_operator_message": {
        "what": "After one failed read the reply carries an operator message, so hold even when the state reads Ready.",
        "source": "modelling choice",
    },
    "mixed_unreadable_replies": {
        "what": "A timeout and a malformed reply, in either order, exhaust both reads without establishing a status.",
        "source": "modelling choice",
    },
}
