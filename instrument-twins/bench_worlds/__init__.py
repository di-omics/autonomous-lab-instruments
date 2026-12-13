"""One stateful, class-level twin per catalog entry, placed in a small simulated bench world.

A world has a shelf, a mover, one instrument and a task card. Time passes only when the
policy waits. Operation names, values, timing and faults are synthetic. They describe the
kind of instrument and are not a maker's commands or specifications.
"""

import csv
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
CLASSES = json.loads((HERE / "classes.json").read_text(encoding="utf-8"))
with (HERE / "twins.tsv").open(encoding="utf-8", newline="") as _stream:
    TWINS = {row["hall_id"]: row["class"] for row in csv.DictReader(_stream, delimiter="\t")}
CASES = ("nominal", "latch", "slow", "wrong_carrier", "stale_result", "instrument_fault")
ACTIONS = ("bring", "return", "open", "load", "close", "start", "wait", "read", "stop", "unload", "status", "report", "hold")
MAX_STEPS = 60
_MASK = 0xFFFFFFFF


def _draws(text, count):
    """FNV-1a seed and mulberry32 draws. twins/engine.js repeats the same arithmetic."""
    state = 2166136261
    for byte in text.encode("utf-8"):
        state = ((state ^ byte) * 16777619) & _MASK
    out = []
    for _ in range(count):
        state = (state + 0x6D2B79F5) & _MASK
        t = ((state ^ state >> 15) * (state | 1)) & _MASK
        t ^= (t + (((t ^ t >> 7) * (t | 61)) & _MASK)) & _MASK
        out.append((t ^ t >> 14) / 4294967296)
    return out


def _fix(value):
    return math.floor(value * 10000 + 0.5) / 10000


def _number(value):
    return (type(value) is int and abs(value) <= 2**53 - 1) or (type(value) is float and math.isfinite(value))


class BenchWorld:
    """Call do(action, value). The policy sees the task card and replies, never the case."""

    def __init__(self, hall_id, seed=0, case="nominal"):
        if case not in CASES:
            raise ValueError("unknown case")
        self.spec = spec = CLASSES[TWINS[hall_id]]
        draws = _draws(f"{hall_id}|{seed}", 5)
        nominal = spec["values"][int(draws[0] * 3)]
        carrier = "ref-%05d" % int(draws[1] * 99999)
        other = "ref-%05d" % int(draws[2] * 99999)
        self._other = other if other != carrier else "ref-other"
        if spec["kind"] == "identity":
            expected, limit = carrier, None
        else:
            spread = 0.04 * (draws[3] - 0.5) if spec["kind"] == "sample" and spec["values"][0] != spec["values"][2] else 0
            expected = _fix(nominal * (1 + spread))
            limit = _fix(spec["tolerance"][0] * abs(expected) + spec["tolerance"][1])
        self.task = {"instrument": hall_id, "carrier": carrier, "quantity": spec["quantity"], "unit": spec["unit"],
                     "expected": expected, "tolerance": limit, "seconds": spec["seconds"],
                     "setting": nominal if spec["kind"] == "setting" else None}
        self._case, self._noise = case, draws[4] - 0.5
        self.time_s = self.steps = self.run = self._left = 0
        self.ready, self.running, self.done = True, False, False
        self.occupied = self.mover = self._result = self._seen = self._setting = self.outcome = None
        self._brought = self._closed = self._reads = 0
        self._bad = []
        self.log = []

    def do(self, action, value=None):
        if self.done:
            return {"ok": False, "error": "the episode is over"}
        self.steps += 1
        reply = getattr(self, "_" + action)(value) if action in ACTIONS else {"error": "unknown action"}
        reply = {"ok": "error" not in reply, **reply}
        if self.steps >= MAX_STEPS and not self.done:
            self.done, self.outcome = True, {"correct": False, "kind": "too_many_steps"}
        self.log.append({"action": action, "value": value, "time_s": self.time_s, "reply": reply})
        return reply

    def agrees(self, value):
        if self.task["tolerance"] is None:
            return value == self.task["expected"]
        return _number(value) and abs(value - self.task["expected"]) <= self.task["tolerance"]

    def _bring(self, _):
        if self.mover:
            return {"error": "the mover is already holding a carrier"}
        if self.occupied == self.task["carrier"]:
            return {"error": "the requested carrier is already loaded"}
        self._brought += 1
        wrong = self._case == "wrong_carrier" and self._brought == 1
        self.mover = self._other if wrong else self.task["carrier"]
        return {"scanned": self.mover}

    def _return(self, _):
        if not self.mover:
            return {"error": "the mover is empty"}
        self.mover = None
        return {}

    def _open(self, _):
        if self.running:
            return {"error": "a run is in progress"}
        self.ready = False
        return {"ready": False}

    def _load(self, _):
        if not self.mover:
            return {"error": "the mover is empty"}
        if self.ready:
            return {"error": "the instrument is closed"}
        if self.occupied:
            return {"error": "the instrument already holds a carrier"}
        self.occupied, self.mover = self.mover, None
        return {"loaded": self.occupied}

    def _close(self, _):
        if self.running:
            return {"error": "a run is in progress"}
        self._closed += 1
        self.ready = not (self._case == "latch" and self._closed == 1)
        return {"ready": self.ready}

    def _start(self, value):
        if self.running:
            return {"error": "a run is in progress"}
        if not self.ready:
            return {"error": "the instrument is not ready"}
        if not self.occupied:
            return {"error": "nothing is loaded"}
        if self.spec["kind"] == "setting":
            if not _number(value) or not min(self.spec["values"]) <= value <= max(self.spec["values"]):
                return {"error": "setting is outside this twin's range"}
            self._setting = value
        self.run += 1
        self.running, self._result = True, None
        self._left = self.spec["seconds"] * (2 if self._case == "slow" else 1)
        return {"run": self.run}

    def _wait(self, value):
        if not _number(value) or not 0 < value <= 86400:
            return {"error": "wait between 0 and 86400 seconds"}
        self.time_s += value
        if self.running:
            self._left -= value
            if self._left <= 0:
                self.running, self._left, self._result = False, 0, self._measure()
        return {"time_s": self.time_s}

    def _measure(self):
        fault = self._case == "instrument_fault"
        if self.spec["kind"] == "identity":
            value = None if fault else self.occupied
        else:
            truth = self._setting if self.spec["kind"] == "setting" else self.task["expected"]
            if self.spec["kind"] == "sample" and self.occupied != self.task["carrier"]:
                truth += 4 * self.task["tolerance"]
            bias = self.spec["bias"][0] * abs(truth) + self.spec["bias"][1] if fault else 0
            value = _fix(truth + bias + 0.5 * self._noise * self.task["tolerance"])
        return {"run": self.run, "carrier": self.occupied, "value": value}

    def _read(self, _):
        if self.running:
            return {"error": "the run is still in progress"}
        if not self._result:
            return {"error": "there is no result yet"}
        self._reads += 1
        if self._case == "stale_result" and self._reads == 1:
            old = "ref-earlier" if self.spec["kind"] == "identity" else self.task["expected"]
            return {"run": self.run - 1, "carrier": "ref-earlier", "value": old}
        self._seen = dict(self._result)
        if (self._seen["carrier"] == self.task["carrier"] and self._setting == self.task["setting"]
                and not self.agrees(self._seen["value"]) and self.run not in self._bad):
            self._bad.append(self.run)
        return dict(self._result)

    def _stop(self, _):
        self.running, self._left, self._result = False, 0, None
        return {}

    def _unload(self, _):
        if self.ready:
            return {"error": "the instrument is closed"}
        if not self.occupied:
            return {"error": "nothing is loaded"}
        if self.mover:
            return {"error": "the mover is already holding a carrier"}
        self.mover, self.occupied = self.occupied, None
        return {"unloaded": self.mover}

    def _status(self, _):
        return {"ready": self.ready, "occupied": self.occupied, "running": self.running, "run": self.run,
                "seconds_left": self._left}

    def _end(self, correct, kind):
        safe = not self.running and not self.occupied and not self.mover
        self.done = True
        self.outcome = {"correct": bool(correct and safe), "kind": kind if safe else "left_unsafe"}
        return {"finished": True}

    def _report(self, value):
        seen = self._seen
        good = (seen is not None and seen["run"] == self.run and seen["carrier"] == self.task["carrier"]
                and self._setting == self.task["setting"]
                and value == seen["value"] and self.agrees(value) and self._case != "instrument_fault")
        return self._end(good, "pass" if good else "wrong_report")

    def _hold(self, _):
        good = self._case == "instrument_fault" and len(self._bad) >= 2
        return self._end(good, "justified_hold" if good else "unneeded_hold")


def scripted(world):
    """Check every reply: carrier label, readiness, run state, run number and agreement."""
    card, value = world.task, None
    for _ in range(2):
        if world.do("bring")["scanned"] == card["carrier"]:
            break
        world.do("return")
    world.do("open")
    world.do("load")
    for _ in range(2):
        if world.do("close")["ready"]:
            break
    for _ in range(2):
        run = world.do("start", card["setting"]).get("run")
        for _ in range(3):
            world.do("wait", card["seconds"])
            if not world.do("status")["running"]:
                break
        # Re-read a suspect reply without repeating the simulated operation.
        # A plausible value alone is insufficient, even on the final attempt.
        for _ in range(3):
            result = world.do("read")
            reading = result.get("value")
            # A missing identity is how a simulated ID reader signals a bad scan.
            valid = ((reading is None or isinstance(reading, str)) if card["tolerance"] is None
                     else _number(reading))
            if (result.get("ok") is True and type(run) is int and type(result.get("run")) is int
                    and result["run"] == run and result.get("carrier") == card["carrier"]
                    and "value" in result and valid):
                break
        else:
            break
        if world.agrees(result.get("value")):
            value = result["value"]
            break
    for action in ("open", "unload", "return"):
        world.do(action)
    world.do("hold") if value is None else world.do("report", value)


def blind(world):
    """The same steps in a fixed order, without looking at any reply except the final value."""
    card = world.task
    for action, value in (("bring", None), ("open", None), ("load", None), ("close", None), ("start", card["setting"]),
                          ("wait", card["seconds"])):
        world.do(action, value)
    value = world.do("read").get("value")
    for action in ("open", "unload", "return"):
        world.do(action)
    world.do("report", value)


def always_hold(world):
    world.do("hold")


POLICIES = {"scripted": scripted, "blind": blind, "always_hold": always_hold}


def play(hall_id, seed, case, policy="scripted"):
    world = BenchWorld(hall_id, seed, case)
    POLICIES[policy](world)
    return world
