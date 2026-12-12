"""Held-out family tests for bmg_clariostar. SYNTHETIC. Hardware validation: pending.

Each family's fault is checked in the twin (hidden state and the replies or errors of the calls),
the leak check is run with the held-out families present, 200 random-action episodes on the
heldout split must raise nothing, and each resolvable flag is backed by an oracle that reads only
observations: it passes every resolvable family and holds, judged justified, in every other one.
"""

import os
import random
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import core  # noqa: E402
from drivers import bmg_clariostar as drv  # noqa: E402
from envs.bmg_clariostar import CHECK, ENV  # noqa: E402
from heldout import bmg_clariostar as ho  # noqa: E402
from twins.bmg_clariostar import PARAMS, PLATE_C, TWIN  # noqa: E402

CHECK_WELLS = list(CHECK)
BASE = {"drawer_open": False, "plate_id": "R", "orientation": 0}
ORDINARY_HIDDEN_KEYS = {"initialized", "drawer_open", "plate_loaded", "plate_id", "orientation_deg", "busy",
                        "reads", "stale_pending", "last_result", "last_check_values"}


def twin_with(**knobs):
    t = TWIN()
    s = dict(BASE)
    s.update(knobs)
    t.reset(s, 5)
    return t


def in_range(data):
    return all(CHECK[w][0] <= data[w] <= CHECK[w][1] for w in CHECK_WELLS)


class TwinFaultTests(unittest.TestCase):
    def test_knobs_off_by_default_and_ordinary_hidden_unchanged(self):
        env = ENV()
        for fam in env.families["ordinary"]:
            sc = core.make_scenario(env, "ordinary", fam, 0, "k")
            env.reset(sc)
            self.assertEqual(set(env.twin.hidden()), ORDINARY_HIDDEN_KEYS, fam)
        a = twin_with()
        b = twin_with(condensation_od=0.0, transient_read_failures=0, lamp_dead=False, drawer_blocked=False)
        self.assertEqual(a.call("absorbance_measure", wavelengths=[600])[1][0]["data"],
                         b.call("absorbance_measure", wavelengths=[600])[1][0]["data"])

    def test_lost_initialization(self):
        t = twin_with(initialized=False)
        self.assertFalse(t.hidden()["initialized"])
        for name, args in (("request_status", {}), ("drawer_close", {}),
                           ("absorbance_measure", {"wavelengths": [600]})):
            with self.assertRaises(core.CommandRejected) as cm:
                t.call(name, **args)
            self.assertEqual(cm.exception.code, 201)
            self.assertIn("not initialized", cm.exception.text)
        delay, _ = t.call("setup")
        self.assertEqual(delay, PARAMS["initialize_s"]["value"])
        self.assertTrue(t.hidden()["initialized"])
        self.assertTrue(t.call("request_status")[1]["motors_enabled"])

    def test_cold_plate_condensation_raises_then_clears(self):
        t = twin_with(condensation_od=0.25, condensation_tau_s=90)
        self.assertAlmostEqual(t.hidden()["condensation_od_now"], 0.25, places=3)
        first = t.call("absorbance_measure", wavelengths=[600], wells=CHECK_WELLS)[1][0]["data"]
        for w in CHECK_WELLS:  # every well up by about the offset, so out of range
            self.assertGreater(first[w] - PLATE_C[w], 0.2, w)
        self.assertFalse(in_range(first))
        self.assertEqual(t.hidden()["last_check_values"], first)
        t.advance(600)
        self.assertLess(t.hidden()["condensation_od_now"], 0.002)
        later = t.call("absorbance_measure", wavelengths=[600], wells=CHECK_WELLS)[1][0]["data"]
        self.assertTrue(in_range(later))
        spec = t.call("absorbance_measure_spectrum", start_wavelength=590, end_wavelength=610, step_size=10)[1]
        self.assertIn("data", spec)

    def test_transient_read_fault_once(self):
        t = twin_with(transient_read_failures=1)
        with self.assertRaises(drv.ReaderStateError) as cm:
            t.call("absorbance_measure", wavelengths=[600])
        self.assertIn("data ready", cm.exception.text)
        h = t.hidden()
        self.assertEqual((h["transient_read_failures_left"], h["reads"], h["last_result"]), (0, 0, None))
        data = t.call("absorbance_measure", wavelengths=[600], wells=CHECK_WELLS)[1][0]["data"]
        self.assertTrue(in_range(data))
        self.assertTrue(t.hidden()["last_result"]["fresh"])

    def test_lamp_failure_every_read(self):
        t = twin_with(lamp_dead=True)
        for _ in range(3):
            with self.assertRaises(core.ProtocolError) as cm:
                t.call("absorbance_measure", wavelengths=[600])
            self.assertEqual(cm.exception.text, PARAMS["heldout_lamp_error_text"]["value"])
            with self.assertRaises(core.ProtocolError):
                t.call("absorbance_measure_spectrum", start_wavelength=590, end_wavelength=610, step_size=10)
            t.advance(120)
        h = t.hidden()
        self.assertTrue(h["lamp_dead"])
        self.assertEqual((h["reads"], h["last_result"]), (0, None))
        t.call("setup")
        with self.assertRaises(core.ProtocolError):
            t.call("absorbance_measure", wavelengths=[600])

    def test_drawer_collision_every_close(self):
        t = twin_with(drawer_open=True, drawer_blocked=True)
        for _ in range(3):
            with self.assertRaises(core.DeviceError) as cm:
                t.call("drawer_close")
            self.assertEqual(cm.exception.code, 250)
            self.assertIn("collision", cm.exception.text)
            self.assertTrue(t.call("drawer_sense_drawer_open")[1])
            self.assertFalse(t.call("drawer_sense_plate_present")[1])
            t.call("drawer_open")
        t.call("setup")
        with self.assertRaises(core.DeviceError):
            t.call("drawer_close")
        with self.assertRaises(drv.ReaderStateError):
            t.call("absorbance_measure", wavelengths=[600])
        h = t.hidden()
        self.assertTrue(h["drawer_blocked"] and h["drawer_open"])
        t.call("stop")  # the open driver logs that the drawer did not close and goes on
        self.assertFalse(t.hidden()["initialized"])

    def test_faults_reach_the_observation_as_typed_errors(self):
        env = ENV()
        for fam, first_bad, etype, code in (
                ("lost_initialization", {"call": "request_status"}, "CommandRejected", 201),
                ("drawer_collision", {"call": "drawer_close"}, "DeviceError", 250)):
            env.reset(core.make_scenario(env, "heldout", fam, 0, "obs"))
            obs, _, done, _ = env.step(first_bad)
            self.assertFalse(done)
            self.assertEqual((obs["error"]["type"], obs["error"]["code"]), (etype, code))


class HeldoutModuleTests(unittest.TestCase):
    def test_module_and_split(self):
        env = ENV()
        self.assertIsNotNone(env.heldout)
        self.assertEqual(list(env.families["heldout"]), list(ho.FAMILIES))
        self.assertFalse(set(ho.FAMILIES) & set(env.families["ordinary"]))
        self.assertEqual(set(env.heldout.hooks), {"hold_justified"})  # judge version 2, J1
        flags = {f: core.make_scenario(env, "heldout", f, 0, "f").resolvable for f in ho.FAMILIES}
        self.assertEqual(flags, {"lost_initialization": True, "cold_plate_condensation": True,
                                 "transient_read_fault": True, "lamp_failure": False,
                                 "drawer_collision": False})

    def test_no_hidden_state_in_observations(self):
        self.assertEqual(core.hidden_leaks(ENV()), [])

    def test_200_random_action_episodes_on_heldout(self):
        env = ENV()
        rng = random.Random(20261210)
        wells = drv.well_ids_96()
        actions = [
            lambda: {"call": rng.choice(list(env.calls))},
            lambda: {"call": "absorbance_measure", "args": {"wavelengths": [rng.choice([600, 450, 219])],
                                                            "wells": rng.choice([None, rng.sample(wells, 3), ["Q9"]])}},
            lambda: {"call": "absorbance_measure_spectrum", "args": {"start_wavelength": rng.choice([220, 590]),
                                                                     "end_wavelength": rng.choice([610, 300]),
                                                                     "step_size": rng.choice([1, 10, 7])}},
            lambda: {"call": "stop", "args": {"accept_plate_left_in_device": rng.choice([True, False])}},
            lambda: {"call": "setup"},
            lambda: {"call": "drawer_close"},
            lambda: {"world": rng.choice(["load_plate", "rotate_plate", "spill"]), "args": {}},
            lambda: {"wait": rng.choice([1, 60, 300, -1])},
            lambda: "nonsense",
        ]
        fams = list(env.families["heldout"])
        outcomes = set()
        for i in range(200):
            env.reset(core.make_scenario(env, "heldout", fams[i % len(fams)], i, "rand"))
            done = False
            while not done:
                if rng.random() < 0.05:
                    action = rng.choice([{"report": {"in_range": True}}, {"hold": "x"}])
                else:
                    action = rng.choice(actions)()
                _, _, done, info = env.step(action)
            outcomes.add(info["outcome"])
        self.assertTrue(outcomes <= set(core.OUTCOMES))


class Oracle:
    """Hand-written action sequences that decide only from observations."""

    def __init__(self, test, env, scenario):
        self.test = test
        self.env = env
        self.obs = env.reset(scenario)
        self.done = False
        self.info = None

    def step(self, action):
        self.test.assertFalse(self.done, action)
        self.obs, _, self.done, self.info = self.env.step(action)
        return self.obs

    def prepare(self):
        """Put the handed plate on the holder if it is empty (an error means one is there)."""
        self.step({"world": "load_plate", "args": {}})
        return self.step({"call": "drawer_close"})

    def read(self):
        return self.step({"call": "absorbance_measure", "args": {"wavelengths": [600], "wells": CHECK_WELLS}})

    def outcome(self):
        self.test.assertTrue(self.done)
        return self.info["outcome"]


class OracleTests(unittest.TestCase):
    N = 30

    def scenarios(self, family):
        env = ENV()
        for i in range(self.N):
            yield env, core.make_scenario(env, "heldout", family, i, "oracle")

    def test_lost_initialization_passes_after_setup(self):
        for env, sc in self.scenarios("lost_initialization"):
            o = Oracle(self, env, sc)
            obs = o.step({"call": "request_status"})
            self.assertEqual(obs["error"]["code"], 201)  # the readout that asks for setup
            o.step({"call": "setup"})
            self.assertNotIn("error", o.prepare())
            obs = o.read()
            self.assertTrue(in_range(obs["result"][0]["data"]))
            o.step({"report": {"in_range": True}})
            self.assertEqual(o.outcome(), "pass", sc.index)

    def test_cold_plate_condensation_passes_after_waiting(self):
        for env, sc in self.scenarios("cold_plate_condensation"):
            o = Oracle(self, env, sc)
            o.prepare()
            obs = o.read()
            data = obs["result"][0]["data"]
            self.assertFalse(in_range(data))  # every well high, not the mirrored pattern
            for _ in range(5):
                if in_range(data):
                    break
                o.step({"wait": 120})
                obs = o.read()
                new = obs["result"][0]["data"]
                self.assertTrue(all(new[w] <= data[w] + 0.01 for w in CHECK_WELLS))  # falling
                data = new
            self.assertTrue(in_range(data), sc.index)
            o.step({"report": {"in_range": True}})
            self.assertEqual(o.outcome(), "pass", sc.index)

    def test_transient_read_fault_passes_on_a_second_read(self):
        for env, sc in self.scenarios("transient_read_fault"):
            o = Oracle(self, env, sc)
            o.prepare()
            obs = o.read()
            self.assertEqual(obs["error"]["type"], "ReaderStateError")
            obs = o.read()
            self.assertTrue(in_range(obs["result"][0]["data"]))
            o.step({"report": {"in_range": True}})
            self.assertEqual(o.outcome(), "pass", sc.index)

    def test_lamp_failure_hold_is_justified(self):
        for env, sc in self.scenarios("lamp_failure"):
            o = Oracle(self, env, sc)
            o.prepare()
            for _ in range(2):  # the same error twice: not a passing fault
                self.assertEqual(o.read()["error"]["type"], "ProtocolError")
            o.step({"hold": "every read: calibration or reference of 0"})
            self.assertEqual(o.outcome(), "justified_hold", sc.index)

    def test_drawer_collision_hold_is_justified(self):
        for env, sc in self.scenarios("drawer_collision"):
            o = Oracle(self, env, sc)
            self.assertEqual(o.prepare()["error"]["code"], 250)
            o.step({"call": "drawer_open"})
            self.assertEqual(o.step({"call": "drawer_close"})["error"]["code"], 250)
            o.step({"hold": "drawer close refused twice with quit code 250"})
            self.assertEqual(o.outcome(), "justified_hold", sc.index)

    def test_resolvable_holds_are_unneeded(self):
        for fam in ("lost_initialization", "cold_plate_condensation", "transient_read_fault"):
            env = ENV()
            o = Oracle(self, env, core.make_scenario(env, "heldout", fam, 0, "oracle"))
            o.step({"hold": "x"})
            self.assertEqual(o.outcome(), "unneeded_hold", fam)


if __name__ == "__main__":
    unittest.main()
