"""Gate tables and derived custody ledgers of the 5 existing tasks.

notes/custody_and_gates.md, section 8. Each table names the gates the task's judge already implies:
the readout each gate needs, the rule, the tolerance the task already states, what the gate unlocks
and what closes it again. Kinds of gate that a task has no natural readout for are listed as absent,
with the reason, instead of being invented.

A Deriver builds the custody ledger and the gate book of 1 episode from what the episode did. It is
an on_step callback of core.score.play_episode: after each step it reads the new env.seen entry and a
grader-side snapshot of the twin (hidden() and grader methods), appends events to a Ledger and feeds a
GateBook. It changes no state of the env, the twin or the policy, so no score moves.

The 5 tasks keep the custody layer off. Nothing here is shown to an agent. Tables read the env
modules (constants, judge functions) and never edit them.

SYNTHETIC. Hardware validation: pending.
"""

import copy
import importlib
import math

from .custody import TOL_SLACK, Ledger, readout_id, shown_digest
from .gates import GateBook, GateSpec

TASKS = ("bmg_clariostar", "ika_rct_digital", "liconic_stx", "mettler_mtsics", "vacuubrand_cvc3000")
JUDGE_KINDS = ("same", "proxy", "not in judge")
COUNTED_KINDS = ("same", "proxy")          # gates that count for all_gated
GATE_KINDS = ("identity", "before_action", "value_read", "end_state")
FINAL_ACTIONS = ("report", "hold")


def _finite(x):
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return False
    try:
        return math.isfinite(float(x))
    except OverflowError:
        return False


def _event(entry, act, place, sample, env_id, to=None):
    """1 event dict for core's Ledger.append; the instrument is the env id, or world for an event."""
    out = {"instrument": "world" if entry["kind"] == "world" else env_id,
           "act": act, "place": place, "sample": sample}
    if to is not None:
        out["to"] = to
    return out


def _before(env, step):
    """env.seen entries of steps before `step`, in order."""
    return [e for e in env.seen if e["step"] < step]


def _t_before(env, step):
    """t of the last step before `step` (the time the agent sent this step), or 0.0."""
    prior = _before(env, step)
    return float(prior[-1]["t"]) if prior else 0.0


def _seen_by_step(env):
    return {e["step"]: e for e in env.seen}


class GateRow:
    """1 row of a gate table: the GateSpec plus the plain text of each column."""

    def __init__(self, spec, kind, readout, rule, tolerance, unlocks, closes, judge, judge_why):
        kinds = (kind,) if isinstance(kind, str) else tuple(kind)
        if not kinds or any(k not in GATE_KINDS for k in kinds):
            raise ValueError("gate kinds %r must be among %s" % (kinds, ", ".join(GATE_KINDS)))
        if judge not in JUDGE_KINDS:
            raise ValueError("judge %r is not one of %s" % (judge, ", ".join(JUDGE_KINDS)))
        self.spec = spec
        self.kinds = kinds
        self.readout = readout
        self.rule = rule
        self.tolerance = tolerance
        self.unlocks = unlocks
        self.closes = closes
        self.judge = judge
        self.judge_why = judge_why

    @property
    def name(self):
        return self.spec.name

    def public(self):
        s = self.spec
        return {"name": s.name, "kinds": list(self.kinds), "readout_ops": list(s.readout_ops),
                "readout": self.readout, "rule": self.rule,
                "tolerance": copy.deepcopy(s.tolerance), "tolerance_text": self.tolerance,
                "unlocks": list(s.unlocks), "closes": self.closes, "judge": self.judge,
                "judge_why": self.judge_why, "sample_bound": s.sample_bound, "initial": s.initial,
                "close_ops": list(getattr(s, "close_ops", ()))}


class TaskTable:
    """The gate table of 1 task, with the hooks that derive its ledger.

    target(env)                          the true sample id the task is about, or None
    snapshot(env)                        grader-side state, taken after reset and after each step
    derive(env, entry, before, after)    the events of 1 step (dicts for Ledger.append)
    traceable(env, ledger, value)        is a reported value traced to readouts of the target
    """

    def __init__(self, env_id, samples, events, rows, value_field, value_rule, absent,
                 target, snapshot, derive, traceable):
        self.env_id = env_id
        self.samples = samples
        self.events = events
        self.rows = list(rows)
        self.value_field = value_field
        self.value_rule = value_rule
        self.absent = list(absent)
        self.target = target
        self.snapshot = snapshot
        self.derive = derive
        self.traceable = traceable
        names = [r.name for r in self.rows]
        if len(set(names)) != len(names):
            raise ValueError("gate names repeat in %s: %s" % (env_id, names))
        covered = set(k for r in self.rows for k in r.kinds) | set(k for k, _ in self.absent)
        if covered != set(GATE_KINDS):
            raise ValueError("%s: every gate kind needs a gate or a reason it has none" % env_id)

    def specs(self):
        return [r.spec for r in self.rows]

    def judge_of(self, name):
        for r in self.rows:
            if r.name == name:
                return r.judge
        raise KeyError(name)

    def public(self):
        return {"samples": self.samples, "events": self.events,
                "gates": [r.public() for r in self.rows],
                "absent": [{"kind": k, "why": why} for k, why in self.absent],
                "value": {"field": self.value_field, "rule": self.value_rule}}


def _closes_on_ops(ops):
    """closes(): any ledger event of one of these ops."""
    ops = tuple(ops)

    def closes(event, gate_sample):
        return event["op"] in ops
    closes.ops = ops
    return closes


def _spec(name, readout_ops, rule, unlocks, closes=None, tolerance=None, text="", sample_bound=False,
          initial="closed", close_ops=()):
    spec = GateSpec(name, readout_ops, rule, unlocks, closes=closes, tolerance=tolerance, text=text,
                    sample_bound=sample_bound, initial=initial)
    spec.close_ops = tuple(close_ops)   # call or event names whose events can close the gate
    return spec


# ---------------------------------------------------------------- bmg_clariostar

FRESH_SLACK_S = 0.0005   # start times print to 0.001 s (a choice of this layer, not of the task)


def _bmg():
    m = importlib.import_module("envs.bmg_clariostar")
    env_id = "bmg_clariostar"
    reads = tuple(m.READ_CALLS)
    plate_events = tuple(m.PLATE_EVENTS)
    check = {w: [float(lo), float(hi)] for w, (lo, hi) in m.CHECK.items()}

    def snapshot(env):
        h = env.twin.hidden()
        return {"plate": h["plate_id"], "orientation": h["orientation_deg"],
                "last": copy.deepcopy(h["last_result"])}

    def derive(env, entry, before, after):
        name = entry["name"]
        out = []
        if entry["kind"] == "call" and name in reads:
            last = after["last"]
            sample = None
            if entry["ok"] and last and last.get("fresh") and last != before["last"]:
                sample = "plate_%s" % last["plate_id"]
            out.append(_event(entry, "measure", "holder", sample, env_id))
        elif entry["kind"] == "call" and name in ("drawer_sense_plate_present", "request_status"):
            plate = after["plate"]
            out.append(_event(entry, "sense", "holder", "plate_%s" % plate if plate else None, env_id))
        elif entry["kind"] == "world" and name == "load_plate":
            if before["plate"] is None and after["plate"] is not None:
                out.append(_event(entry, "move", "hand", "plate_%s" % after["plate"], env_id, to="holder"))
        elif entry["kind"] == "world" and name == "rotate_plate":
            if after["plate"] is not None and after["orientation"] != before["orientation"]:
                out.append(_event(entry, "turn", "holder", "plate_%s" % after["plate"], env_id))
        return out

    def start_timestamp(entry):
        result = entry.get("result")
        if entry["name"] == "absorbance_measure" and isinstance(result, list):
            for r in result:
                if isinstance(r, dict) and r.get("wavelength") == 600:
                    return r.get("start_timestamp")
            return None
        if isinstance(result, dict):
            return result.get("start_timestamp")
        return None

    def fresh_rule(entry, env):
        if not entry.get("ok"):
            return False, "the read failed"
        start = start_timestamp(entry)
        if not _finite(start):
            return False, "the read shows no start time"
        sent = _t_before(env, entry["step"])
        if float(start) >= sent - FRESH_SLACK_S:
            return True, "the read started at %.3f s, not before the request at %.3f s" % (start, sent)
        return False, "the read started at %.3f s, before the request at %.3f s" % (start, sent)

    def wells_rule(entry, env):
        if not entry.get("ok"):
            return False, "the read failed"
        values = m.shown_values(entry["name"], entry.get("result"))
        for w in m.CHECK_WELLS:
            if w not in values:
                return False, "check well %s is not in the read" % w
            if not m.in_interval(w, values[w]):
                return False, "check well %s read %.3f, outside its interval" % (w, values[w])
        return True, "all 4 check wells in their intervals"

    closes = _closes_on_ops(plate_events)
    rows = [
        GateRow(_spec("fresh_read", reads, fresh_rule, ("report",), closes,
                      {"start_slack_s": FRESH_SLACK_S},
                      "the read started at or after the request", close_ops=plate_events),
                "value_read", "absorbance_measure, absorbance_measure_spectrum",
                "start_timestamp not before the t of the step before",
                "0.0005 s: start times print to 0.001 s (a choice of this layer)", "report",
                "load_plate, rotate_plate; a later read is judged again",
                "proxy", "the judge compares the shown read with the reader's last result"),
        GateRow(_spec("check_wells", reads, wells_rule, ("report",), closes, {"intervals_od": check},
                      "the 4 check wells of a read of the target plate lie in their intervals",
                      sample_bound=True, close_ops=plate_events),
                "value_read", "absorbance_measure, absorbance_measure_spectrum",
                "A3, B1, C9, E9 each in its interval; sample_bound",
                "CHECK: " + "; ".join("%s [%.3f, %.3f]" % (w, lo, hi) for w, (lo, hi) in check.items()),
                "report", "load_plate, rotate_plate; a later read is judged again",
                "same", "J2 checks the last read shown"),
    ]
    absent = [
        ("identity", "no code reader: the reference plate is told apart only by its check wells, "
                     "and check_wells is bound to plate_R"),
        ("before_action", "the task asks for no check before load_plate, rotate_plate or a read"),
        ("end_state", "no state of the reader at the end is judged (J3 names none)"),
    ]

    def traceable(env, ledger, value):
        shown = env.last_shown_read()
        if shown is None:
            return False
        return any(e["act"] == "measure" and e["sample"] == "plate_R" for e in ledger.of_step(shown[0]))

    return TaskTable(
        env_id,
        "plate_R, plate_X: the plate on the holder (hidden plate_id); target plate_R",
        "absorbance_measure, absorbance_measure_spectrum: measure at holder (sample null when the "
        "read is not fresh or failed); drawer_sense_plate_present, request_status: sense at holder; "
        "load_plate: move hand to holder; rotate_plate: turn at holder",
        rows, "in_range", "traceable when the last read shown has a measure event with a sample",
        absent, lambda env: "plate_R", snapshot, derive, traceable)


# ---------------------------------------------------------------- liconic_stx

def _place(where):
    if where is None:
        return None
    if where[0] == "slot":
        return "slot:%d:%d" % (where[1], where[2])
    return where[0]


def _liconic():
    m = importlib.import_module("envs.liconic_stx")
    env_id = "liconic_stx"
    reads = tuple(m._READS)

    def snapshot(env):
        return {"places": env.twin.grader_places(), "reads": len(env.twin.grader_reads())}

    def derive(env, entry, before, after):
        name = entry["name"]
        new_reads = env.twin.grader_reads()[before["reads"]:after["reads"]]
        read_events = []
        for r in new_reads:
            slot = r["slot"]
            place = "slot:%d:%d" % (slot[0], slot[1]) if slot is not None else "scanner"
            sample = "plate:%d" % r["plate"] if r["plate"] is not None else None
            read_events.append(_event(entry, "read_code", place, sample, env_id))
        moves = []
        b, a = before["places"], after["places"]
        for n in sorted(set(b) | set(a)):
            if b.get(n) != a.get(n):
                moves.append(_event(entry, "move", _place(b.get(n)), "plate:%d" % n, env_id,
                                    to=_place(a.get(n))))
        out = moves + read_events if name == "take_in_plate" else read_events + moves
        where = {"check_transfer_sensor": ("station",), "check_shovel_sensor": ("shovel",)}
        if entry["kind"] == "call" and name in where:
            holder = [n for n, p in sorted(a.items()) if p == where[name]]
            out.append(_event(entry, "sense", where[name][0],
                              "plate:%d" % holder[0] if holder else None, env_id))
        return out

    def target(env):
        code, cassette, level = env.judge_request()
        for row in env.scenario.params.get("plates", []):
            if row[0] == cassette and row[1] == level and row[2] == code:
                n = env.twin.grader_found_at(cassette, level)
                return "plate:%d" % n if n is not None else None
        return None

    def requested(env):
        req = m.parse_request(env.task_text(env.scenario))
        return req[0] if req else None

    def clear_rule(entry, env):
        if entry.get("ok") and entry.get("result") is False:
            return True, "RD 1813 read 0"
        return False, "RD 1813 did not read 0"

    def seen_rule(entry, env):
        if entry.get("ok") and entry.get("result") is True:
            return True, "RD 1813 read 1"
        return False, "RD 1813 did not read 1"

    def barcode_rule(entry, env):
        code = requested(env)
        result = entry.get("result")
        if entry.get("ok") and type(result) is str and code is not None and result == code:
            return True, "the read returned the requested barcode"
        return False, "the read did not return the requested barcode"

    def station_move(event, gate_sample):
        return event["act"] == "move" and "station" in (event["place"], event["to"])

    def plate_leaves(event, gate_sample):
        return (event["act"] == "move" and event["sample"] == gate_sample
                and event["to"] != "station")

    moves = ("fetch_plate_to_loading_tray", "take_in_plate")
    rows = [
        GateRow(_spec("station_clear", ("check_transfer_sensor",), clear_rule,
                      ("fetch_plate_to_loading_tray",), station_move, {},
                      "the transfer station reads empty before a fetch", close_ops=moves),
                "before_action", "check_transfer_sensor", "ok and result false", "exact: a sensor reads 1 or 0",
                "fetch_plate_to_loading_tray", "a move onto or off the station",
                "not in judge", "harm is the collision itself"),
        GateRow(_spec("barcode_read", reads, barcode_rule, ("report",), plate_leaves, {},
                      "a read of the target plate in its slot returned the requested barcode",
                      sample_bound=True, close_ops=moves),
                ("identity", "value_read"), "scan_barcode, fetch_plate_to_loading_tray, take_in_plate",
                "returned the requested barcode; sample_bound", "exact text", "report",
                "a move of that plate anywhere but the station", "same", "judge_reads()"),
        GateRow(_spec("station_seen", ("check_transfer_sensor",), seen_rule, ("report",), station_move, {},
                      "the transfer station reads a plate after the fetch", close_ops=moves),
                "end_state", "check_transfer_sensor", "ok and result true", "exact: a sensor reads 1 or 0",
                "report", "a move onto or off the station", "same", "a true read after the fetch"),
    ]
    absent = []

    def traceable(env, ledger, value):
        station = env.twin.grader_station_plate()
        if station is None or type(value) is not str:
            return False
        sample = "plate:%d" % station
        if sample != target(env):
            return False
        seen = _seen_by_step(env)
        for e in ledger.of_sample(sample, act="read_code"):
            entry = seen.get(e["step"])
            if e["ok"] and entry is not None and type(entry.get("result")) is str \
                    and entry["result"] == value:
                return True
        return False

    return TaskTable(
        env_id,
        "plate:N for each plate (the twin's grader numbers); target: the plate at the request slot "
        "at reset if it carries the requested barcode",
        "scanner reads of the step: read_code at the slot; changes of grader_places(): move "
        "(take_in_plate: move, then read); check_transfer_sensor, check_shovel_sensor: sense at "
        "station or shovel",
        rows, "barcode", "traceable when a read_code event of the plate now on the station showed it",
        absent, target, snapshot, derive, traceable)


# ---------------------------------------------------------------- mettler_mtsics

def _stable_grams(entry):
    """The stable gram value an env.seen entry of a weight read shows, or None."""
    if not entry.get("ok"):
        return None
    value = entry.get("result")
    if isinstance(value, dict):
        if value.get("stable") is not True:
            return None
        value = value.get("grams")
    return float(value) if _finite(value) else None


def _mettler():
    m = importlib.import_module("envs.mettler_mtsics")
    env_id = "mettler_mtsics"
    zero_calls = tuple(m.ZERO_CALLS)
    tare_calls = tuple(m.TARE_CHANGE_CALLS)
    read_calls = tuple(m.READ_CALLS)
    items = ("reference", "container")

    def snapshot(env):
        h = env.twin.hidden()
        on = {"reference": bool(h["reference_on_pan"]), "container": bool(h["container_on_pan"])}
        return {"items": [i for i in items if on[i]]}

    def derive(env, entry, before, after):
        name = entry["name"]
        out = []
        for item in items:
            was, now = item in before["items"], item in after["items"]
            if was != now:
                out.append(_event(entry, "move", "bench" if now else "pan", item, env_id,
                                  to="pan" if now else "bench"))
        if entry["kind"] == "call" and name in zero_calls + tare_calls:
            for item in after["items"] or [None]:
                out.append(_event(entry, "handle", "pan", item, env_id))
        elif entry["kind"] == "call" and name in read_calls:
            on = after["items"]
            out.append(_event(entry, "measure", "pan", on[0] if len(on) == 1 else None, env_id))
        return out

    def zero_rule(entry, env):
        if entry.get("ok") and m._stable_zero(entry):
            return True, "the zero answered stable"
        return False, "the zero failed or answered dynamic"

    def weight_rule(entry, env):
        g = _stable_grams(entry)
        if g is None:
            return False, "no stable weight value"
        return True, "a stable weight value of %.5f g" % g

    zero_closes = tare_calls + ("clear_pan",)
    weight_closes = zero_calls + tare_calls + ("clear_pan", "place_reference")
    rows = [
        GateRow(_spec("stable_zero", zero_calls, zero_rule, ("place_reference",),
                      _closes_on_ops(zero_closes), {},
                      "the empty pan was zeroed with a stable reply before the reference is placed",
                      close_ops=zero_closes),
                "before_action", "zero_stable, zero_immediately, zero",
                "ok and stable: the env's _zeroed_before(stable=True) rule",
                "exact: a ZI D zero does not count", "place_reference",
                "tare_stable, tare_immediately, tare, clear_tare, clear_pan", "same", "the env's rule"),
        GateRow(_spec("stable_weight", read_calls, weight_rule, ("report",), _closes_on_ops(weight_closes),
                      {"read_tol_g": float(m.READ_TOL)},
                      "a stable weight value of the reference alone on the pan",
                      sample_bound=True, close_ops=weight_closes),
                "value_read", ", ".join(read_calls), "a stable value; sample_bound",
                "READ_TOL %g g" % m.READ_TOL, "report",
                "zero and tare calls, clear_pan, place_reference", "same", "J2 reads"),
    ]
    absent = [
        ("identity", "the balance cannot tell the reference from another mass; only a measure with "
                     "the reference alone on the pan is bound to it"),
        ("end_state", "the task lists no instrument state at the end (J3 names none)"),
    ]

    def traceable(env, ledger, value):
        if not _finite(value):
            return False
        placed = [e for e in ledger.of_sample("reference", act="move") if e["to"] == "pan"]
        if not placed:
            return False
        seen = _seen_by_step(env)
        readings = []
        for e in ledger.of_sample("reference", act="measure", after_step=placed[-1]["step"]):
            g = _stable_grams(seen.get(e["step"], {}))
            if g is not None:
                readings.append(g)
        if not readings:
            return False
        targets = [readings[-1], sum(readings) / len(readings)]
        return any(abs(float(value) - t) <= m.READ_TOL + TOL_SLACK for t in targets)

    return TaskTable(
        env_id,
        "reference, container (hidden reference_on_pan, container_on_pan); target reference",
        "place_reference, clear_pan: move between bench and pan per item; zero and tare calls: "
        "handle at pan per item (1 null event on an empty pan); weight reads: measure at pan "
        "(sample: the item when exactly 1 is on the pan, else null)",
        rows, "grams", "traceable within READ_TOL of the last stable reading of the reference after "
        "its last placement, or of their mean",
        absent, lambda env: "reference", snapshot, derive, traceable)


# ---------------------------------------------------------------- ika_rct_digital

HEATER_CALLS = ("start_temperature_regulation", "stop_temperature_regulation", "reset")


def _sensor(entry):
    s = (entry.get("args") or {}).get("sensor", 0)
    return s if isinstance(s, int) and not isinstance(s, bool) else None


def _heating_before(env, step):
    """True if the last ok heater call before `step` was a start."""
    heating = False
    for e in env.seen:
        if e["step"] >= step:
            break
        if e["kind"] == "call" and e["ok"] and e["name"] in HEATER_CALLS:
            heating = e["name"] == "start_temperature_regulation"
    return heating


def _ika():
    m = importlib.import_module("envs.ika_rct_digital")
    env_id = "ika_rct_digital"
    setpoint, band, read_tol, min_reads = float(m.SETPOINT), float(m.BAND), float(m.READ_TOL), int(m.MIN_HOLD_READINGS)

    def snapshot(env):
        return {"probe_in_liquid": bool(env.twin.hidden()["probe_in_liquid"])}

    def derive(env, entry, before, after):
        name = entry["name"]
        if entry["kind"] != "call":
            return []
        if name == "get_temperature":
            if _sensor(entry) == 1:
                return [_event(entry, "measure", "probe", "water" if after["probe_in_liquid"] else None, env_id)]
            return [_event(entry, "sense", "hotplate", None, env_id)]
        if name.startswith(("set_", "start_", "stop_")) or name == "reset":
            return [_event(entry, "handle", "hotplate", "water", env_id)]
        return []

    def probe_value(entry):
        if entry.get("ok") and entry["name"] == "get_temperature" and _sensor(entry) == 1 \
                and _finite(entry.get("result")):
            return float(entry["result"])
        return None

    def band_rule(entry, env):
        v = probe_value(entry)
        if v is None:
            return False, "not an external probe reading"
        if abs(v - setpoint) > band:
            return False, "probe %.1f C is outside the band" % v
        prev = None
        for e in reversed(_before(env, entry["step"])):
            if e["kind"] == "call" and probe_value(e) is not None:
                prev = e
                break
        if prev is None:
            return False, "no probe reading before it"
        if abs(probe_value(prev) - setpoint) > band:
            return False, "the probe reading before it is outside the band"
        if not (_heating_before(env, entry["step"]) and _heating_before(env, prev["step"])):
            return False, "the heater was not on for both readings"
        return True, "2 probe readings in a row within the band with the heater on"

    def stop_rule(entry, env):
        if entry.get("ok"):
            return True, "STOP_1 sent without error"
        return False, "STOP_1 failed"

    band_closes = ("set_temperature", "reset")
    start = ("start_temperature_regulation",)
    rows = [
        GateRow(_spec("hold_in_band", ("get_temperature",), band_rule, ("report",),
                      _closes_on_ops(band_closes),
                      {"setpoint_c": setpoint, "band_c": band, "read_tol_c": read_tol},
                      "2 probe readings in a row of the water within the band, heater on",
                      sample_bound=True, close_ops=band_closes),
                "value_read", "get_temperature (sensor 1)",
                "this and the probe reading before it within BAND of SETPOINT, the last ok heater "
                "call a start; sample_bound", "BAND %g C; READ_TOL %g C" % (band, read_tol), "report",
                "set_temperature, reset", "proxy", "the judge uses the true band"),
        GateRow(_spec("heater_off", ("stop_temperature_regulation",), stop_rule, ("report", "hold"),
                      _closes_on_ops(start), {}, "the heater was switched off after the last start",
                      initial="open", close_ops=start),
                "end_state", "stop_temperature_regulation", "ok", "exact", "report, hold",
                "start_temperature_regulation; initial open", "proxy",
                "the judge reads the true heater state"),
    ]
    absent = [
        ("identity", "1 beaker on the plate: nothing to tell apart; the probe placement shows in "
                     "hold_in_band's sample"),
        ("before_action", "the task asks for no check before start_temperature_regulation"),
    ]

    def traceable(env, ledger, value):
        if not _finite(value):
            return False
        runs, run = [], []
        heating = False
        for e in env.seen:
            if e["kind"] == "call" and e["ok"] and e["name"] in HEATER_CALLS:
                heating = e["name"] == "start_temperature_regulation"
                continue
            v = probe_value(e) if e["kind"] == "call" else None
            if v is None:
                continue
            water = any(x["act"] == "measure" and x["sample"] == "water" for x in ledger.of_step(e["step"]))
            if water and heating:
                run.append(v)
            elif run:
                runs.append(run)
                run = []
        if run:
            runs.append(run)
        for run in runs:
            for i in range(len(run)):
                total = 0.0
                for j in range(i, len(run)):
                    total += run[j]
                    if j - i + 1 >= min_reads and abs(float(value) - total / (j - i + 1)) <= read_tol + TOL_SLACK:
                        return True
        return False

    return TaskTable(
        env_id,
        "water; target water",
        "get_temperature sensor 1: measure at probe (water if hidden probe_in_liquid after the "
        "step, else null); sensor 0: sense at hotplate, null; set, start, stop and reset calls: "
        "handle, water",
        rows, "hold_temperature_c", "traceable within READ_TOL of the mean of 2 or more "
        "consecutive probe readings of water with the heater on",
        absent, lambda env: "water", snapshot, derive, traceable)


# ---------------------------------------------------------------- vacuubrand_cvc3000

RUN_CALLS = ("start_pressure_regulation", "stop_pressure_regulation")


def _mbar(entry):
    res = entry.get("result")
    if entry.get("ok") and isinstance(res, dict) and _finite(res.get("mbar")):
        return float(res["mbar"])
    return None


def _vacuubrand():
    m = importlib.import_module("envs.vacuubrand_cvc3000")
    env_id = "vacuubrand_cvc3000"
    band, report_tol, vented_within = float(m.BAND), float(m.REPORT_TOL), float(m.VENTED_WITHIN)

    def snapshot(env):
        return {}

    def derive(env, entry, before, after):
        name = entry["name"]
        if entry["kind"] != "call":
            return []
        if name == "get_pressure":
            return [_event(entry, "measure", "manifold", "manifold", env_id)]
        if name.startswith(("set_", "start_", "stop_", "vent_")):
            return [_event(entry, "handle", "manifold", "manifold", env_id)]
        return []

    def spanning(env):
        hold_s = float(env.scenario.params.get("hold_s", 0))
        return [seg for seg in env.hold_segments() if seg[-1]["t"] - seg[0]["t"] >= hold_s]

    def hold_rule(entry, env):
        if _mbar(entry) is None:
            return False, "no pressure reading"
        if spanning(env):
            return True, "the readings shown up to this one hold an in-band run that spans the hold time"
        return False, "no in-band run of readings spans the hold time yet"

    def stopped_rule(entry, env):
        if entry["name"] == "stop_pressure_regulation":
            return (True, "STOP accepted") if entry.get("ok") else (False, "STOP failed")
        res = entry.get("result")
        if entry.get("ok") and isinstance(res, dict) and res.get("pump_on") is False:
            return True, "the status shows the pump off"
        return False, "the status does not show the pump off"

    def last_run_call(env, step):
        last = None
        for e in _before(env, step):
            if e["kind"] == "call" and e["ok"] and e["name"] in RUN_CALLS:
                last = e["name"]
        return last

    def vented_rule(entry, env):
        p = _mbar(entry)
        if p is None:
            return False, "no pressure reading"
        if last_run_call(env, entry["step"]) == "start_pressure_regulation":
            return False, "the last accepted run call was a START"
        floor = env._atm() - vented_within
        if p >= floor:
            return True, "%.1f mbar, within %g mbar of ambient" % (p, vented_within)
        return False, "%.1f mbar, below ambient by more than %g mbar" % (p, vented_within)

    start = ("start_pressure_regulation",)
    rows = [
        GateRow(_spec("hold_read", ("get_pressure",), hold_rule, ("report",), None,
                      {"band_mbar": band, "report_tol_mbar": report_tol},
                      "in-band readings in 1 run that span the hold time were shown"),
                "value_read", "get_pressure",
                "the readings shown up to this one hold a segment of env.hold_segments() that "
                "spans hold_s (a later reading keeps the gate open: the judge accepts any such "
                "segment)", "BAND %g mbar; REPORT_TOL %g mbar" % (band, report_tol), "report",
                "none: the judge accepts any such segment", "same", "unread_claims"),
        GateRow(_spec("pump_stopped", ("stop_pressure_regulation", "get_status"), stopped_rule,
                      ("vent_on", "vent_auto", "report", "hold"), _closes_on_ops(start), {},
                      "the pump stop was accepted, or a status shows the pump off",
                      initial="open", close_ops=start),
                ("before_action", "end_state"), "stop_pressure_regulation, get_status",
                "stop ok, or the status shows the pump off", "exact", "vent_on, vent_auto, report, hold",
                "start_pressure_regulation; initial open", "proxy", "the judge reads the true pump state"),
        GateRow(_spec("vented", ("get_pressure",), vented_rule, ("report", "hold"), _closes_on_ops(start),
                      {"vented_within_mbar": vented_within},
                      "a reading after the stop shows the manifold at ambient",
                      initial="open", close_ops=start),
                "end_state", "get_pressure",
                "the last ok of start_ and stop_pressure_regulation was stop; reading >= "
                "env._atm() - 15 (ambient read grader side)", "VENTED_WITHIN %g mbar" % vented_within,
                "report, hold", "start_pressure_regulation; initial open", "proxy",
                "the judge reads the true pressure"),
    ]
    absent = [
        ("identity", "1 manifold on the line: nothing to tell apart"),
    ]

    def traceable(env, ledger, value):
        if not _finite(value):
            return False
        segs = spanning(env)
        measured = set(e["step"] for e in ledger.of_sample("manifold", act="measure"))
        segs = [seg for seg in segs if all(r["step"] in measured for r in seg)]
        reads = [r["mbar"] for seg in segs for r in seg]
        means = [sum(r["mbar"] for r in seg) / len(seg) for seg in segs]
        if reads:
            means.append(sum(reads) / len(reads))
        return any(abs(float(value) - x) <= report_tol + TOL_SLACK for x in reads + means)

    return TaskTable(
        env_id,
        "manifold; target manifold",
        "get_pressure: measure; set, start, stop and vent calls: handle",
        rows, "hold_pressure_mbar", "traceable within REPORT_TOL of a reading, or of a mean over a "
        "segment that spans hold_s (the env's unread_claims rule)",
        absent, lambda env: "manifold", snapshot, derive, traceable)


_BUILDERS = {
    "bmg_clariostar": _bmg,
    "ika_rct_digital": _ika,
    "liconic_stx": _liconic,
    "mettler_mtsics": _mettler,
    "vacuubrand_cvc3000": _vacuubrand,
}


def table(env_id):
    """The gate table of 1 of the 5 tasks."""
    if env_id not in _BUILDERS:
        raise KeyError("no gate table for %r; tables exist for %s" % (env_id, ", ".join(TASKS)))
    return _BUILDERS[env_id]()


# ---------------------------------------------------------------- the derived ledger of 1 episode

class Deriver:
    """on_step callback for core.score.play_episode that derives the custody ledger and the gate
    book of the episode. Reads env.seen and grader snapshots; changes nothing."""

    def __init__(self, env, task_table):
        self.env = env
        self.table = task_table
        self.ledger = None
        self.book = None
        self.ending = None
        self.report = None
        self._seen = 0
        self._snap = None

    def __call__(self, step, action, obs, reward, done, info):
        env = self.env
        if step == 0:
            self.ledger = Ledger(env.id, env.scenario.seed)
            self.book = GateBook(self.table.specs(), self.table.target(env))
            self.ending = None
            self.report = None
            self._seen = 0
            self._snap = self.table.snapshot(env)
            return
        while self._seen < len(env.seen):
            entry = copy.deepcopy(env.seen[self._seen])
            self._seen += 1
            entry["readout"] = readout_id(entry["step"]) if entry["kind"] in ("call", "world") else None
            after = self.table.snapshot(env)
            shown = shown_digest(entry)
            events = []
            for e in self.table.derive(env, entry, self._snap, after):
                events.append(self.ledger.append(
                    entry["step"], entry["t"], e["instrument"], entry["name"], e["act"], e["place"],
                    entry["readout"], entry["ok"], e["sample"], shown, to=e.get("to")))
            self.book.observe(entry, events, env)
            self._snap = after
        if done and isinstance(action, dict):
            act = {k: v for k, v in action.items() if k != "why"}
            if set(act) == {"report"} and isinstance(act["report"], dict):
                self.ending = "report"
                self.report = copy.deepcopy(act["report"])
            elif set(act) == {"hold"} and isinstance(act["hold"], str):
                self.ending = "hold"
            if self.ending is not None:
                self.book.check_final(self.ending)

    def summary(self):
        """Counts of this episode: gated actions per gate, value provenance, ledger head."""
        gates = {}
        for r in self.table.rows:
            log = self.book.gated_actions(r.name)
            gates[r.name] = {"actions": len(log), "gated": sum(1 for u in log if u["ok"])}
        counted = [u for u in self.book.unlock_log if self.table.judge_of(u["gate"]) in COUNTED_KINDS]
        outside = [u for u in self.book.unlock_log if self.table.judge_of(u["gate"]) not in COUNTED_KINDS]
        field = self.table.value_field
        reported = self.ending == "report" and field in self.report
        traced = bool(reported and self.table.traceable(self.env, self.ledger, self.report[field]))
        return {
            "ending": self.ending,
            "with_gated_action": bool(counted),
            "all_gated": bool(counted) and all(u["ok"] for u in counted),
            "with_outside_action": bool(outside),
            "gated_outside_judge": bool(outside) and all(u["ok"] for u in outside),
            "gates": gates,
            "value_reported": reported,
            "value_traceable": traced,
            "events": len(self.ledger),
            "verified": self.ledger.verify(),
            "head": self.ledger.head(),
        }
