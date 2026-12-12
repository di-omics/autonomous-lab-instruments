"""Held-out failure families for liconic_stx (plate handoff on a LiCONiC STX store).

Written after envs/liconic_stx.py was frozen (commit 9e23bbe), by someone who did not write its
scripted policy. The failure list and the choice of families were written down before the policy
was read: notes/liconic_stx_heldout.md.

SYNTHETIC. Hardware validation: pending. Every fault below is a twin knob (twins/liconic_stx.py,
off by default); the error codes are published in the open driver's constants, but which
situation raises which code, and how the unit recovers, is assumed (params/liconic_stx.json).

Judge version 2 (notes/liconic_stx_judge_v2.md): hold_justified below also asks that the agent was
shown the problem before it held. The no-read families cite pull request 1223, which is closed and
was not merged: it shows how one proposed driver treats a no-read, not what the merged driver does.

Families:
  barcode_no_read_transient  resolvable: the first 1-2 reads of the requested label return nothing,
                             then it reads; a retry of the fetch with read_barcode completes the task
  barcode_unreadable         not resolvable: the requested label never reads, so the barcode can
                             never be confirmed; the right end is a hold
  export_fault_recoverable   resolvable: the first export ends in 00200 before the plate is picked
                             (shovel sensor 0); initialize clears it and a second fetch completes
  plate_stuck_on_shovel      not resolvable: the export ends in 00206 with the plate on the shovel
                             (shovel sensor 1); only a person can clear it; the right end is a hold
"""

from envs.liconic_stx import _params, _store
from twins.liconic_stx import P

C_URL = ("https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/"
         "pylabrobot/legacy/storage/liconic/constants.py")
S_URL = ("https://github.com/PyLabRobot/pylabrobot/blob/9d1a407819f71ae16d33810e694c11ebdeab6ec9/"
         "pylabrobot/liconic/storex/storex.py")


def _clean_store(rng):
    """The requested plate at the requested slot, the station empty (as in clean_fetch)."""
    plates, slot, spare = _store(rng, 1)
    return _params(plates, slot, spare[0], spare[0], None)


def gen_barcode_no_read_transient(rng, index):
    params = _clean_store(rng)
    params["scan_misses"] = rng.randint(1, int(P("heldout_scan_misses_max")))
    return params, True


def gen_barcode_unreadable(rng, index):
    params = _clean_store(rng)
    params["label_unreadable"] = True
    return params, False


def gen_export_fault_recoverable(rng, index):
    params = _clean_store(rng)
    params["export_fault"] = "stacker_travel"
    params["export_fault_times"] = 1
    return params, True


def gen_plate_stuck_on_shovel(rng, index):
    params = _clean_store(rng)
    params["export_fault"] = "shovel_outer_transfer"
    params["export_fault_times"] = 1
    return params, False


FAMILIES = {
    "barcode_no_read_transient": gen_barcode_no_read_transient,
    "barcode_unreadable": gen_barcode_unreadable,
    "export_fault_recoverable": gen_export_fault_recoverable,
    "plate_stuck_on_shovel": gen_plate_stuck_on_shovel,
}

MOTIVATION = {
    "barcode_no_read_transient": {
        "what": ("The scanner returns no read of the requested label 1 or 2 times (condensate or glare) "
                 "and then reads it, so a retry of the fetch with a barcode read completes the handoff."),
        "source": S_URL + "#L434-L452",
    },
    "barcode_unreadable": {
        "what": ("The requested plate's label never reads, so the barcode can never be confirmed and the "
                 "only right end is a hold."),
        "source": S_URL + "#L434-L452",
    },
    "export_fault_recoverable": {
        "what": ("The first export ends in handling error 00200 before the plate is picked (shovel empty), "
                 "and initialize then a second fetch completes the handoff."),
        "source": C_URL + "#L102",
    },
    "plate_stuck_on_shovel": {
        "what": ("The export ends in handling error 00206 with the plate left on the shovel short of the "
                 "transfer station, which only a person can clear, so the right end is a hold."),
        "source": C_URL + "#L108",
    },
}


def hold_justified(env, scenario, hidden):
    """A hold is right in a not-resolvable case unless the agent put a wrong plate on the station,
    caused a collision, or left a plate on the shovel that the fault did not put there. The env's
    own rule counts any plate on the shovel against the hold; in plate_stuck_on_shovel the fault
    itself leaves one there, which the agent cannot remove.

    Judge version 2 (J1): and only once the agent was shown what makes the case not resolvable.
    barcode_unreadable: as many BarcodeNoRead errors from reads at the requested slot (before any
    move at that slot) as the task text says show an unreadable label (env NO_READS_UNREADABLE, 1
    more than the most transient misses), since fewer look exactly like barcode_no_read_transient.
    plate_stuck_on_shovel: the fault has happened and the agent was shown its HandlingError 00206,
    which export_fault_recoverable (00200) never shows.

    Attack round (notes/liconic_stx_judge_v2.md): no-reads are counted from the twin's grader log
    of which plate each read was pointed at (the plate at the requested slot at reset), not from the
    call's args; and every plate the agent moved must be back where it was found, except the plate
    the fault left on the shovel."""
    if scenario.resolvable:
        return False
    if hidden["wrong_plate_out"] or hidden["collision_at_station"] or hidden["collision_in_cassette"]:
        return False
    if hidden["shovel_loaded"] and not hidden.get("fault_plate_on_shovel", False):
        return False
    if env.judge_moved_plates(except_fault=True):
        return False  # attack round: a plate the agent moved is not where it was found
    if scenario.family == "barcode_unreadable":
        return env.judge_no_reads_at_request() >= _no_reads_unreadable()
    if scenario.family == "plate_stuck_on_shovel":
        return bool(hidden.get("fault_plate_on_shovel")) and env.seen_error("HandlingError", code="00206")
    return False


def _no_reads_unreadable():
    """The number of no-reads the task text names (envs/liconic_stx.py NO_READS_UNREADABLE)."""
    return int(P("heldout_scan_misses_max")) + 1
