"""Tests for core/gates.py: the life cycle of a QC gate. SYNTHETIC: no instrument involved.

The gates here judge hand-made env.seen entries and ledger events of a toy plate store:
  check_station  a sensor; the gate station_clear opens when it reads false
  read_code      a code read at the station; the gate identity opens when it shows the task code
  measure        a reading; the gate controls opens when its control value is in range
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core import GATE_STATES, GateBook, GateSpec, Ledger, readout_id, shown_digest  # noqa: E402

CODE = "P0000002"
TARGET = "S002"


def station_rule(entry, env):
    return entry["ok"] and entry.get("result") is False, "station sensor read %r" % entry.get("result")


def identity_rule(entry, env):
    return entry["ok"] and entry.get("result") == CODE, "code read %r" % entry.get("result")


def controls_rule(entry, env):
    ctrl = (entry.get("result") or {}).get("ctrl") if entry["ok"] else None
    return ctrl is not None and 0.9 <= ctrl <= 1.1, "control %r" % ctrl


def closes_station(event, gate_sample):
    return event["act"] == "move" and "station" in (event["place"], event["to"])


def closes_identity(event, gate_sample):
    if event["act"] != "move":
        return False
    return event["to"] == "station" or (event["sample"] == gate_sample and event["to"] != "reader")


def specs():
    return [
        GateSpec("station_clear", ("check_station",), station_rule, ("fetch",), closes_station,
                 {}, "The station sensor reads false before a fetch."),
        GateSpec("identity", ("read_code",), identity_rule, ("measure",), closes_identity,
                 {}, "The code read at the station is the task code.", sample_bound=True),
        GateSpec("controls", ("measure",), controls_rule, ("report",), None,
                 {"ctrl": [0.9, 1.1]}, "The control value lies in its interval.", sample_bound=True),
    ]


class Steps:
    """Builds env.seen entries and ledger events step by step and feeds a GateBook."""

    def __init__(self, target=TARGET, gate_specs=None):
        self.ledger = Ledger("toy", 7)
        self.book = GateBook(gate_specs if gate_specs is not None else specs(), target)
        self.step = 0

    def do(self, name, result=None, events=(), ok=True):
        """events: [(act, place, sample, to)]."""
        self.step += 1
        entry = {"step": self.step, "t": float(self.step), "kind": "call", "name": name,
                 "args": {}, "ok": ok, "readout": readout_id(self.step)}
        if ok:
            entry["result"] = result
        else:
            entry["error"] = {"type": "DeviceError", "code": "1", "text": "fault"}
        made = [self.ledger.append(self.step, entry["t"], "toy", name, act, place, entry["readout"],
                                   ok, sample, shown_digest(entry), to=to)
                for act, place, sample, to in events]
        self.book.observe(entry, made, None)
        return entry["readout"]


class GateLifeCycleTest(unittest.TestCase):

    def test_gate_starts_as_initial(self):
        self.assertEqual(GATE_STATES, ("closed", "open", "stale"))
        book = GateBook([GateSpec("a", (), station_rule, ()),
                         GateSpec("b", (), station_rule, (), initial="open")], TARGET)
        self.assertEqual(book.state, {"a": "closed", "b": "open"})
        self.assertEqual(book.opened_by, {"a": None, "b": "reset"})
        self.assertTrue(book.open_on("b", "reset"))
        self.assertFalse(book.open_on("a", None))
        self.assertEqual(book.history["a"][0]["why"], "initial")
        with self.assertRaises(ValueError):
            GateSpec("c", (), station_rule, (), initial="stale")

    def test_passing_readout_opens(self):
        s = Steps()
        rid = s.do("check_station", False, [("sense", "station", None, None)])
        self.assertEqual(s.book.state["station_clear"], "open")
        self.assertEqual(s.book.opened_by["station_clear"], rid)
        self.assertTrue(s.book.opened("station_clear", rid))

    def test_close_event_makes_open_stale(self):
        s = Steps()
        rid = s.do("check_station", False, [("sense", "station", None, None)])
        s.do("fetch", True, [("move", "rack:2", TARGET, "station")])
        self.assertEqual(s.book.state["station_clear"], "stale")
        self.assertIsNone(s.book.opened_by["station_clear"])
        self.assertTrue(s.book.opened("station_clear", rid))
        self.assertFalse(s.book.open_on("station_clear", rid))

    def test_failing_readout_closes(self):
        s = Steps()
        s.do("check_station", False, [("sense", "station", None, None)])
        s.do("check_station", True, [("sense", "station", None, None)])
        self.assertEqual(s.book.state["station_clear"], "closed")
        s.do("check_station", None, [("sense", "station", None, None)], ok=False)
        self.assertEqual(s.book.state["station_clear"], "closed")

    def test_stale_reopens_on_a_new_passing_readout(self):
        s = Steps()
        s.do("check_station", False, [("sense", "station", None, None)])
        s.do("fetch", True, [("move", "rack:2", TARGET, "station")])
        s.do("put_back", True, [("move", "station", TARGET, "rack:2")])
        self.assertEqual(s.book.state["station_clear"], "stale")
        rid = s.do("check_station", False, [("sense", "station", None, None)])
        self.assertEqual(s.book.state["station_clear"], "open")
        self.assertEqual(s.book.opened_by["station_clear"], rid)
        states = [h["state"] for h in s.book.history["station_clear"]]
        self.assertEqual(states, ["closed", "open", "stale", "open"])

    def test_unlock_is_checked_before_the_step_effects(self):
        # measure is both unlocked by identity and the readout of controls; a fetch both needs
        # station_clear and makes it stale
        s = Steps()
        s.do("check_station", False, [("sense", "station", None, None)])
        s.do("fetch", True, [("move", "rack:2", TARGET, "station")])
        s.do("read_code", CODE, [("read_code", "station", TARGET, None)])
        s.do("measure", {"ctrl": 1.0}, [("measure", "station", TARGET, None)])
        log = s.book.gated_actions()
        self.assertEqual([(u["step"], u["action"], u["gate"], u["ok"]) for u in log],
                         [(2, "fetch", "station_clear", True), (4, "measure", "identity", True)])
        self.assertEqual(log[0]["opened_by"], "r0001")
        self.assertEqual(s.book.state["station_clear"], "stale")
        # a gate that unlocks its own readout op: the first such step finds it closed
        g = GateSpec("self", ("measure",), controls_rule, ("measure",), sample_bound=False)
        t = Steps(gate_specs=[g])
        t.do("measure", {"ctrl": 1.0}, [("measure", "station", TARGET, None)])
        t.do("measure", {"ctrl": 1.0}, [("measure", "station", TARGET, None)])
        self.assertEqual([u["ok"] for u in t.book.gated_actions("self")], [False, True])
        self.assertFalse(t.book.all_gated())
        self.assertTrue(t.book.all_gated(names=("other",)))

    def test_unlock_of_a_sample_bound_gate_needs_the_same_sample(self):
        # identity is open for the target, but the first measure reads another plate
        s = Steps()
        s.do("read_code", CODE, [("read_code", "station", TARGET, None)])
        s.do("measure", {"ctrl": 1.0}, [("measure", "reader", "S009", None)])
        s.do("measure", {"ctrl": 1.0}, [("measure", "station", TARGET, None)])
        self.assertEqual([u["ok"] for u in s.book.gated_actions("identity")], [False, True])

    def test_failed_read_neither_opens_nor_closes_a_gate(self):
        s = Steps()
        s.do("read_code", CODE, [("read_code", "station", TARGET, None)])
        good = s.do("measure", {"ctrl": 1.0}, [("measure", "station", TARGET, None)])
        self.assertEqual(s.book.state["controls"], "open")
        s.do("measure", None, [("measure", "station", TARGET, None)], ok=False)
        self.assertEqual(s.book.state["controls"], "open")
        self.assertTrue(s.book.opened("controls", good, TARGET))
        t = Steps()
        t.do("check_station", None, [("sense", "station", None, None)], ok=False)
        self.assertNotEqual(t.book.state["station_clear"], "open")
        self.assertEqual([h["why"] for h in t.book.history["station_clear"]], ["initial"])

    def test_sample_bound_gate_needs_the_target(self):
        s = Steps()
        rid = s.do("read_code", CODE, [("read_code", "station", "S009", None)])
        self.assertEqual(s.book.state["identity"], "closed")
        self.assertFalse(s.book.opened("identity", rid))
        rid = s.do("read_code", CODE, [("read_code", "station", TARGET, None)])
        self.assertEqual(s.book.state["identity"], "open")
        self.assertTrue(s.book.opened("identity", rid, TARGET))
        self.assertFalse(s.book.opened("identity", rid, "S009"))
        self.assertEqual(s.book.gate_sample["identity"], TARGET)

    def test_sample_bound_gate_never_opens_without_a_target(self):
        s = Steps(target=None)
        s.do("read_code", CODE, [("read_code", "station", TARGET, None)])
        self.assertEqual(s.book.state["identity"], "closed")
        t = Steps()
        t.do("read_code", CODE, [("read_code", "station", None, None)])
        t.do("read_code", CODE, [])
        self.assertEqual(t.book.state["identity"], "closed")
        self.assertEqual(len(t.book.history["identity"]), 1)

    def test_no_read_of_an_empty_place_leaves_an_open_gate_open(self):
        s = Steps()
        rid = s.do("read_code", CODE, [("read_code", "station", TARGET, None)])
        s.do("move_to_reader", True, [("move", "station", TARGET, "reader")])
        self.assertEqual(s.book.state["identity"], "open")
        s.do("read_code", "NOREAD", [("read_code", "station", None, None)])
        self.assertEqual(s.book.state["identity"], "open")
        self.assertEqual(s.book.opened_by["identity"], rid)
        # a failing read of the gate's own sample closes it
        s.do("move_back", True, [("move", "reader", TARGET, "station")])
        self.assertEqual(s.book.state["identity"], "stale")
        s.do("read_code", "NOREAD", [("read_code", "station", TARGET, None)])
        self.assertEqual(s.book.state["identity"], "closed")

    def test_open_on(self):
        s = Steps()
        r1 = s.do("check_station", False, [("sense", "station", None, None)])     # step 1
        s.do("fetch", True, [("move", "rack:2", TARGET, "station")])              # step 2
        s.do("put_back", True, [("move", "station", TARGET, "rack:2")])           # step 3
        r4 = s.do("check_station", False, [("sense", "station", None, None)])     # step 4
        self.assertFalse(s.book.open_on("station_clear", r1, 1))
        self.assertTrue(s.book.open_on("station_clear", r1, 2))
        self.assertFalse(s.book.open_on("station_clear", r1, 3))
        self.assertFalse(s.book.open_on("station_clear", r4, 4))
        self.assertTrue(s.book.open_on("station_clear", r4, 5))
        self.assertTrue(s.book.open_on("station_clear", r4))
        self.assertFalse(s.book.open_on("station_clear", r1))
        self.assertFalse(s.book.open_on("station_clear", None, 1))

    def test_check_final_logs_once(self):
        s = Steps()
        s.do("measure", {"ctrl": 1.0}, [("measure", "station", TARGET, None)])
        first = s.book.check_final("report")
        self.assertEqual([(u["gate"], u["ok"], u["final"]) for u in first], [("controls", True, "report")])
        self.assertEqual(s.book.check_final("report"), first)
        self.assertEqual(len(s.book.gated_actions("controls")), 1)
        self.assertEqual(s.book.check_final("hold"), [])
        with self.assertRaises(ValueError):
            s.book.check_final("wait")

    def test_public_spec_of_a_gate_is_json_safe(self):
        import json
        for g in specs():
            text = json.dumps(g.public(), sort_keys=True)
            self.assertIn(g.name, text)
            self.assertNotIn("function", text)


if __name__ == "__main__":
    unittest.main()
