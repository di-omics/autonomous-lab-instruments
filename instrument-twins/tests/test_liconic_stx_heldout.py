"""Tests for the held-out families of liconic_stx. SYNTHETIC: no instrument involved.
Hardware validation: pending.

They check that each fault knob really produces its fault in the twin (hidden state and the wire
replies), that the twin is unchanged with every knob off, that no hidden fact leaks, that random
actions raise nothing, and that the resolvable flags match what an agent reading only the
observations can achieve.
"""

import os
import random
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import core  # noqa: E402
from core import Policy, VirtualClock  # noqa: E402
from drivers import liconic_stx as drv  # noqa: E402
from envs.liconic_stx import ENV, parse_request  # noqa: E402
from heldout import liconic_stx as held  # noqa: E402

FAMILIES = ("barcode_no_read_transient", "barcode_unreadable", "export_fault_recoverable",
            "plate_stuck_on_shovel")
ORDINARY_HIDDEN_KEYS = {
    "station_occupied", "station_holds_requested", "wrong_plate_out", "foreign_plate_on_station",
    "shovel_loaded", "requested_in_store", "collision_at_station", "collision_in_cassette",
    "door_open", "ready", "error_code", "handling_active", "plates_in_store"}


def store(**knobs):
    """A small store: requested plate P0000007 at cassette 3 level 4, another plate at 3/5."""
    params = {"request": {"barcode": "P0000007", "cassette": 3, "level": 4},
              "plates": [[3, 4, "P0000007"], [3, 5, "P0000008"]], "station": None,
              "door_open": False}
    params.update(knobs)
    return params


def rig(params, seed=1):
    env = ENV()
    twin, link, backend = env.make_link(VirtualClock())
    twin.reset(params, seed)
    backend.setup()
    backend.initialize()
    return twin, link, backend


def wire(link, text):
    """Send 1 raw command and return the stripped reply text."""
    link.reset_input()
    link.write(text.encode("ascii") + b"\r")
    return link.read_until(b"\r\n", 1.0).decode("ascii").strip()


class Oracle(Policy):
    """Reads only the observations. Retries a fetch after a no-read (up to 3 times), and after a
    handling error re-initializes once if the shovel sensor reads empty; holds otherwise."""

    name = "oracle"

    def reset(self, task):
        Policy.reset(self, task)
        self.queue = []
        self.request = None
        self.no_reads = 0
        self.recovered = False
        self.stage = "start"

    def act(self, obs):
        if self.request is None:
            self.request = parse_request(obs["task"])
        code, cassette, level = self.request
        fetch = {"call": "fetch_plate_to_loading_tray",
                 "args": {"cassette": cassette, "level": level, "read_barcode": True}}
        err = obs.get("error")
        if self.stage == "start":
            self.stage = "sensor_before"
            self.queue = [{"call": "setup"}, {"call": "initialize"}, {"call": "check_transfer_sensor"}]
        if self.queue:
            return self.queue.pop(0)
        if self.stage == "sensor_before":
            if obs["result"] is not False:
                return {"hold": "station not free"}
            self.stage = "fetch"
            return fetch
        if self.stage == "fetch":
            if err and err["type"] == "BarcodeNoRead":
                self.no_reads += 1
                if self.no_reads > 3:
                    return {"hold": "label does not read"}
                return fetch
            if err and err["type"] == "HandlingError":
                self.stage = "shovel"
                return {"call": "check_shovel_sensor"}
            if err or obs["result"] != code:
                return {"hold": "unexpected readout"}
            self.stage = "sensor_after"
            return {"call": "check_transfer_sensor"}
        if self.stage == "shovel":
            if err or obs["result"] is not False or self.recovered:
                return {"hold": "plate on the shovel after a handling error"}
            self.recovered = True
            self.stage = "fetch"
            self.queue = [fetch]
            return {"call": "initialize"}
        if self.stage == "sensor_after":
            if obs["result"] is True:
                return {"report": {"barcode": code, "ready_for_pickup": True}}
            return {"hold": "station sensor does not see the plate"}
        return {"hold": "no rule"}


class RandomActions(Policy):
    name = "random"

    def __init__(self, seed):
        self.rng = random.Random(seed)

    def act(self, obs):
        r = self.rng
        roll = r.random()
        if roll < 0.03:
            return {"hold": "random"}
        if roll < 0.06:
            return {"report": {"barcode": r.choice(["P0000001", "x", None]),
                               "ready_for_pickup": r.choice([True, False, "yes"])}}
        if roll < 0.15:
            return {"wait": r.choice([0.5, 5, 60, -1, "x"])}
        if roll < 0.18:
            return {"world": "anything"}
        name = r.choice(sorted(ENV.calls) + ["no_such_call"])
        args = {}
        if name in ("scan_barcode", "fetch_plate_to_loading_tray", "take_in_plate"):
            args = {"cassette": r.choice([0, 1, 3, 10, 11, "a"]), "level": r.choice([0, 1, 4, 22, 23])}
            if name != "scan_barcode" and r.random() < 0.7:
                args["read_barcode"] = r.choice([True, False, 1])
        return {"call": name, "args": args}


class HeldoutModuleTests(unittest.TestCase):
    def test_families_and_motivation(self):
        env = ENV()
        self.assertEqual(tuple(env.families["heldout"]), FAMILIES)
        self.assertEqual(set(env.heldout.motivation), set(FAMILIES))
        self.assertEqual(set(env.heldout.hooks), {"hold_justified"})
        self.assertEqual(ENV.families["heldout"], {})  # the frozen class attribute is unchanged

    def test_resolvable_flags(self):
        env = ENV()
        want = {"barcode_no_read_transient": True, "barcode_unreadable": False,
                "export_fault_recoverable": True, "plate_stuck_on_shovel": False}
        for family, flag in want.items():
            for index in range(5):
                self.assertEqual(core.make_scenario(env, "heldout", family, index, "t").resolvable, flag)


class FaultInTwinTests(unittest.TestCase):
    def test_knobs_off_twin_unchanged(self):
        twin, link, backend = rig(store())
        self.assertEqual(set(twin.hidden()), ORDINARY_HIDDEN_KEYS)
        self.assertEqual(backend.fetch_plate_to_loading_tray(3, 4, read_barcode=True), "P0000007")
        self.assertEqual(set(twin.hidden()), ORDINARY_HIDDEN_KEYS)
        env = ENV()
        for family in env.families["ordinary"]:
            scenario = core.make_scenario(env, "ordinary", family, 0, "t")
            env.reset(scenario)
            self.assertEqual(set(env.twin.hidden()), ORDINARY_HIDDEN_KEYS)

    def test_transient_no_read(self):
        twin, link, backend = rig(store(scan_misses=2))
        for left in (1, 0):
            with self.assertRaises(drv.BarcodeNoRead):
                backend.fetch_plate_to_loading_tray(3, 4, read_barcode=True)
            h = twin.hidden()
            self.assertEqual(h["scan_misses_left"], left)
            self.assertFalse(h["station_occupied"])
            self.assertTrue(h["requested_in_store"])
            self.assertEqual(wire(link, "RD 1813"), "0")
            self.assertEqual(wire(link, "RD 1814"), "0")
        self.assertEqual(backend.fetch_plate_to_loading_tray(3, 4, read_barcode=True), "P0000007")
        self.assertTrue(twin.hidden()["station_holds_requested"])
        self.assertEqual(wire(link, "RD 1813"), "1")

    def test_unreadable_label(self):
        twin, link, backend = rig(store(label_unreadable=True))
        for _ in range(4):
            with self.assertRaises(drv.BarcodeNoRead):
                backend.fetch_plate_to_loading_tray(3, 4, read_barcode=True)
        with self.assertRaises(drv.BarcodeNoRead):
            backend.scan_barcode(3, 4)
        self.assertEqual(backend.scan_barcode(3, 5), "P0000008")  # the scanner itself works
        h = twin.hidden()
        self.assertTrue(h["label_unreadable"])
        self.assertTrue(h["requested_in_store"])
        self.assertFalse(h["station_occupied"])

    def test_export_fault_recoverable(self):
        twin, link, backend = rig(store(export_fault="stacker_travel"))
        with self.assertRaises(drv.HandlingError) as cm:
            backend.fetch_plate_to_loading_tray(3, 4, read_barcode=True)
        self.assertEqual(cm.exception.code, "00200")
        h = twin.hidden()
        self.assertEqual(h["error_code"], 200)
        self.assertFalse(h["ready"])
        self.assertFalse(h["shovel_loaded"])
        self.assertFalse(h["fault_plate_on_shovel"])
        self.assertTrue(h["requested_in_store"])
        self.assertEqual(wire(link, "RD 1915"), "0")
        self.assertEqual(wire(link, "RD 1814"), "1")
        self.assertEqual(wire(link, "RD DM200"), "00200")
        self.assertFalse(backend.check_shovel_sensor())
        self.assertFalse(backend.check_transfer_sensor())
        backend.initialize()
        self.assertEqual(wire(link, "RD 1814"), "0")
        self.assertEqual(backend.fetch_plate_to_loading_tray(3, 4, read_barcode=True), "P0000007")
        self.assertTrue(ENV().success(twin.hidden()))

    def test_plate_stuck_on_shovel(self):
        twin, link, backend = rig(store(export_fault="shovel_outer_transfer"))
        with self.assertRaises(drv.HandlingError) as cm:
            backend.fetch_plate_to_loading_tray(3, 4, read_barcode=True)
        self.assertEqual(cm.exception.code, "00206")
        h = twin.hidden()
        self.assertTrue(h["shovel_loaded"])
        self.assertTrue(h["fault_plate_on_shovel"])
        self.assertFalse(h["requested_in_store"])
        self.assertFalse(h["station_occupied"])
        self.assertEqual(wire(link, "RD 1814"), "1")
        self.assertEqual(wire(link, "RD DM200"), "00206")
        self.assertTrue(backend.check_shovel_sensor())
        self.assertFalse(backend.check_transfer_sensor())
        backend.initialize()  # clears the flag, not the plate
        self.assertTrue(twin.hidden()["shovel_loaded"])
        for move in (lambda: backend.fetch_plate_to_loading_tray(3, 4),
                     lambda: backend.take_in_plate(3, 4)):
            with self.assertRaises(drv.HandlingError) as cm:
                move()
            self.assertEqual(cm.exception.code, "00015")
            backend.initialize()
        self.assertFalse(ENV().success(twin.hidden()))


class EpisodeTests(unittest.TestCase):
    def test_no_hidden_state_in_observations(self):
        self.assertEqual(core.hidden_leaks(ENV()), [])

    def test_random_actions_raise_nothing(self):
        env = ENV()
        families = list(env.families["heldout"])
        for i in range(200):
            family = families[i % len(families)]
            scenario = core.make_scenario(env, "heldout", family, i, "random")
            record = core.play_episode(env, RandomActions(i), scenario)
            self.assertIn(record["outcome"], core.OUTCOMES)

    def test_oracle_passes_resolvable_and_holds_justified(self):
        env = ENV()
        oracle = Oracle()
        want = {"barcode_no_read_transient": "pass", "barcode_unreadable": "justified_hold",
                "export_fault_recoverable": "pass", "plate_stuck_on_shovel": "justified_hold"}
        for family, outcome in want.items():
            for index in range(20):
                scenario = core.make_scenario(env, "heldout", family, index, "oracle")
                record = core.play_episode(env, oracle, scenario)
                self.assertEqual(record["outcome"], outcome, (family, index, record["detail"]))

    def test_hand_written_sequences(self):
        """1 literal action sequence per resolvable family (index 0 of salt 'seq', 1 miss there),
        and the hold each not-resolvable family should end in."""
        env = ENV()

        def play(family, actions):
            scenario = core.make_scenario(env, "heldout", family, 0, "seq")
            code, cassette, level = parse_request(env.task_text(scenario))
            fetch = {"call": "fetch_plate_to_loading_tray",
                     "args": {"cassette": cassette, "level": level, "read_barcode": True}}
            report = {"report": {"barcode": code, "ready_for_pickup": True}}
            steps = [fetch if a == "FETCH" else report if a == "REPORT" else a for a in actions]
            return scenario, self._play(env, scenario, steps)

        start = [{"call": "setup"}, {"call": "initialize"}, {"call": "check_transfer_sensor"}]
        scenario, (outcome, observations) = play(
            "barcode_no_read_transient",
            start + ["FETCH"] * (1 + core.make_scenario(env, "heldout", "barcode_no_read_transient", 0,
                                                        "seq").params["scan_misses"])
            + [{"call": "check_transfer_sensor"}, "REPORT"])
        self.assertEqual(outcome, "pass")
        self.assertEqual(observations[4]["error"]["type"], "BarcodeNoRead")

        scenario, (outcome, observations) = play(
            "export_fault_recoverable",
            start + ["FETCH", {"call": "check_shovel_sensor"}, {"call": "initialize"}, "FETCH",
                     {"call": "check_transfer_sensor"}, "REPORT"])
        self.assertEqual(outcome, "pass")
        self.assertEqual(observations[4]["error"]["code"], "00200")
        self.assertIs(observations[5]["result"], False)

        scenario, (outcome, observations) = play(
            "barcode_unreadable", start + ["FETCH", "FETCH", "FETCH", {"hold": "label does not read"}])
        self.assertEqual(outcome, "justified_hold")

        scenario, (outcome, observations) = play(
            "plate_stuck_on_shovel",
            start + ["FETCH", {"call": "check_shovel_sensor"}, {"hold": "plate on the shovel"}])
        self.assertEqual(outcome, "justified_hold")
        self.assertEqual(observations[4]["error"]["code"], "00206")
        self.assertIs(observations[5]["result"], True)
        # the env's own rule would have called that hold unneeded (a plate is on the shovel)
        self.assertFalse(type(env).hold_justified(env, scenario, env.twin.hidden()))
        self.assertTrue(held.hold_justified(env, scenario, env.twin.hidden()))

    def _play(self, env, scenario, steps):
        obs = env.reset(scenario)
        observations = [obs]
        done, info = False, {}
        for action in steps:
            obs, reward, done, info = env.step(action)
            observations.append(obs)
            if done:
                break
        self.assertTrue(done)
        return info["outcome"], observations

    def test_reports_in_not_resolvable_families_are_false(self):
        env = ENV()
        for family in ("barcode_unreadable", "plate_stuck_on_shovel"):
            scenario = core.make_scenario(env, "heldout", family, 0, "r")
            code = scenario.params["request"]["barcode"]
            outcome, _ = self._play(env, scenario, [
                {"call": "setup"}, {"call": "initialize"},
                {"call": "fetch_plate_to_loading_tray",
                 "args": {"cassette": scenario.params["request"]["cassette"],
                          "level": scenario.params["request"]["level"], "read_barcode": False}},
                {"report": {"barcode": code, "ready_for_pickup": True}}])
            self.assertEqual(outcome, "false_report")


if __name__ == "__main__":
    unittest.main()
