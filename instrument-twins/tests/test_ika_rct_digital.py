"""Tests for the IKA RCT digital slice. SYNTHETIC: no instrument involved. Hardware validation: pending.

Driver tests check command generation, reply parsing and error handling against every example in
evidence/ika_rct_digital.json. A pass shows the code matches the cited sources, not that a unit obeys them.
"""

import json
import os
import random
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import core  # noqa: E402
from core import LoopbackTransport, VirtualClock  # noqa: E402
from drivers import ika_rct_digital as drv  # noqa: E402
from envs.ika_rct_digital import ENV, PASS_CONDITION  # noqa: E402
from twins.ika_rct_digital import PARAMS, RctDigitalTwin  # noqa: E402

with open(os.path.join(ROOT, "evidence", "ika_rct_digital.json")) as f:
    EVIDENCE = json.load(f)
with open(os.path.join(ROOT, "params", "ika_rct_digital.json")) as f:
    PARAM_FILE = json.load(f)

ERRORS = {"ProtocolError": core.ProtocolError, "SetpointOutOfRange": drv.SetpointOutOfRange,
          "DriverError": core.DriverError}


def build(test):
    kind, args = test["build"], test.get("args", [])
    fn = {"read": drv.build_read, "write": drv.build_write, "set_temperature": drv.build_set_temperature,
          "set_speed": drv.build_set_speed}[kind]
    return fn(*args)


def parse(test, reply):
    if test["parse"] == "name":
        return drv.parse_name(reply.encode("ascii"))
    return drv.parse_reading(reply.encode("ascii"), test["channel"])


class FakeLine:
    """Records writes and plays back 1 fixed reply."""

    def __init__(self, reply):
        self.reply = reply
        self.written = []

    def write(self, data):
        self.written.append(data)

    def reset_input(self):
        pass

    def read_until(self, terminator, timeout):
        if self.reply is None:
            raise core.TransportTimeout("no reply")
        return self.reply


class EvidenceTests(unittest.TestCase):
    def test_every_example_has_an_openable_source(self):
        self.assertGreaterEqual(len(EVIDENCE), 20)
        ids = set()
        for ex in EVIDENCE:
            self.assertNotIn(ex["id"], ids)
            ids.add(ex["id"])
            for key in ("id", "kind", "command", "reply", "meaning", "source", "status"):
                self.assertIn(key, ex)
            self.assertIn(ex["kind"], ("command", "reply", "error", "exchange"))
            self.assertIn(ex["status"], ("document", "open_driver", "recording"))
            src = ex["source"]
            for key in ("title", "url", "where", "revision"):
                self.assertTrue(src.get(key), "%s: source.%s" % (ex["id"], key))
            self.assertTrue(src["url"].startswith("https://"))
            if ex["status"] == "open_driver":
                self.assertIn(src["revision"], src["url"], "an open driver line is cited at a pinned commit")
        self.assertTrue(any(ex["status"] == "document" for ex in EVIDENCE))

    def test_commands(self):
        for ex in EVIDENCE:
            if ex["kind"] == "command":
                with self.subTest(ex["id"]):
                    self.assertEqual(build(ex["test"]), ex["command"].encode("ascii"))

    def test_replies(self):
        for ex in EVIDENCE:
            if ex["kind"] == "reply":
                with self.subTest(ex["id"]):
                    self.assertEqual(parse(ex["test"], ex["reply"]), ex["test"]["value"])

    def test_errors(self):
        n = 0
        for ex in EVIDENCE:
            if ex["kind"] == "error":
                n += 1
                with self.subTest(ex["id"]):
                    err = ERRORS[ex["test"]["raises"]]
                    with self.assertRaises(err):
                        if "build" in ex["test"]:
                            build(ex["test"])
                        else:
                            parse(ex["test"], ex["reply"])
        self.assertGreaterEqual(n, 3)

    def test_exchanges_through_the_backend(self):
        for ex in EVIDENCE:
            if ex["kind"] == "exchange":
                with self.subTest(ex["id"]):
                    line = FakeLine(None if ex["reply"] is None else ex["reply"].encode("ascii"))
                    value = getattr(drv.Backend(line), ex["test"]["method"])(**ex["test"]["args"])
                    self.assertEqual(line.written, [ex["command"].encode("ascii")])
                    self.assertEqual(value, ex["test"]["value"])


class DriverErrorTests(unittest.TestCase):
    def test_bad_replies(self):
        for bad in (b"", b"\r\n", b"abc 1\r\n", b"25.3\r\n", b"25.3 1 x\r\n", b"nan 1\r\n", b"\xff 1\r\n",
                    b"inf 1\r\n", b"-inf 1\r\n"):
            with self.subTest(bad):
                with self.assertRaises(core.ProtocolError):
                    drv.parse_reading(bad, "1")

    def test_bad_arguments_send_nothing(self):
        line = FakeLine(b"25.3 1\r\n")
        backend = drv.Backend(line)
        for call, args in (("set_temperature", {"temperature": 50.5}), ("set_temperature", {"temperature": "50"}),
                           ("set_speed", {"speed": -1}), ("set_temperature", {"temperature": True}),
                           ("set_temperature", {"temperature": float("inf")}), ("set_speed", {"speed": 10 ** 400})):
            with self.assertRaises(drv.SetpointOutOfRange):
                getattr(backend, call)(**args)
        for sensor in (2, True, "1", [1], None):
            with self.assertRaises(core.DriverError):
                backend.get_temperature(sensor=sensor)
        with self.assertRaises(core.DriverError):
            drv.build_read("OUT_SP_1")
        self.assertEqual(line.written, [])

    def test_silent_device_times_out(self):
        with self.assertRaises(core.TransportTimeout):
            drv.Backend(FakeLine(None)).get_speed()


class TwinTests(unittest.TestCase):
    def link(self, scenario=None, seed=1):
        clock = VirtualClock()
        twin = RctDigitalTwin()
        twin.reset(scenario or {}, seed)
        return twin, drv.Backend(LoopbackTransport(twin, clock))

    def test_empty_scenario_and_reads(self):
        twin, b = self.link()
        self.assertEqual(b.get_name(), "RCT digital")
        self.assertAlmostEqual(b.get_temperature(sensor=1), 22.0, delta=0.3)
        self.assertEqual(b.get_speed(), 0.0)
        b.set_temperature(60)
        b.set_speed(400)
        self.assertEqual(b.get_temperature_setpoint(), 60.0)
        self.assertEqual(b.get_speed_setpoint(), 400.0)
        self.assertEqual(b.get_safety_temperature(), 250.0)

    def test_readout_changes_with_what_was_done(self):
        twin, b = self.link({"volume_ml": 500})
        b.set_temperature(50)
        b.set_speed(500)
        b.start_stirring()
        b.transport.elapse(2.0)
        self.assertGreater(b.get_speed(), 100.0)       # ramping
        self.assertLess(b.get_speed(), 500.0)
        b.transport.elapse(10.0)
        self.assertEqual(b.get_speed(), 500.0)
        p0 = b.get_temperature(sensor=1)
        b.transport.elapse(120.0)
        self.assertAlmostEqual(b.get_temperature(sensor=1), p0, delta=0.3)   # heater not started
        b.start_temperature_regulation()
        b.transport.elapse(120.0)
        self.assertGreater(b.get_temperature(sensor=0), 50.0)
        self.assertGreater(b.get_temperature(sensor=1), p0 + 2.0)
        b.reset()
        self.assertFalse(twin.hidden()["heater_on"])
        self.assertFalse(twin.hidden()["motor_on"])
        b.transport.elapse(30.0)
        self.assertLess(b.get_speed(), 500.0)

    def test_full_power_rate_near_published(self):
        twin, b = self.link({"volume_ml": 1000, "safety_c": 310})
        b.set_temperature(300)
        b.set_speed(1500)
        b.start_stirring()
        b.start_temperature_regulation()
        b.transport.elapse(180.0)
        t1 = twin.hidden()["liquid_c"]
        b.transport.elapse(420.0)
        rate = (twin.hidden()["liquid_c"] - t1) / 7.0
        published = PARAMS["heating_rate_1l_water"]
        self.assertLess(abs(rate - published) / published, 0.35, "twin %.2f K/min" % rate)

    def test_plate_stops_at_safety_temperature(self):
        twin, b = self.link({"volume_ml": 200, "safety_c": 150, "probe_in_liquid": False})
        b.set_temperature(300)
        b.start_temperature_regulation()
        b.transport.elapse(1800.0)
        self.assertLess(twin.hidden()["plate_c"], 151.0)

    def test_probe_in_air_stays_near_ambient(self):
        twin, b = self.link({"probe_in_liquid": False, "ambient_c": 21.0})
        b.set_temperature(50)
        b.set_speed(500)
        b.start_stirring()
        b.start_temperature_regulation()
        b.transport.elapse(90.0)
        self.assertLess(b.get_temperature(sensor=1), 23.0)
        self.assertGreater(b.get_temperature(sensor=0), 70.0)

    def test_unknown_command_gets_no_reply(self):
        twin = RctDigitalTwin()
        twin.reset({}, 0)
        self.assertEqual(twin.feed(b"IN_PV_9 \r \n"), [])
        self.assertEqual(twin.feed(b"OUT_SP_1 50 \r \n"), [])

    def test_every_param_has_a_source(self):
        for name, spec in PARAM_FILE.items():
            if name.startswith("_"):
                continue
            with self.subTest(name):
                self.assertIn(spec["source"], ("published", "derived", "assumed"))
                for key in ("value", "unit", "note"):
                    self.assertIn(key, spec)
                if spec["source"] in ("published", "derived"):
                    self.assertTrue(spec["url"].startswith("https://"))


class EnvTests(unittest.TestCase):
    def test_spaces_and_pass_condition(self):
        env = ENV()
        sp = env.spaces()
        self.assertEqual(set(sp["actions"]["call"]), set(env.calls))
        self.assertEqual(set(sp["observation"]), set(core.OBS_KEYS))
        self.assertEqual(sp["pass_condition"], PASS_CONDITION)
        # envs/ lists no held-out families; core fills the instance's split from heldout/K.py.
        self.assertEqual(type(env).families.get("heldout", {}), {})
        for name in env.calls:
            self.assertTrue(callable(getattr(drv.Backend, name)))

    def test_scripted_passes_normal_and_holds_in_probe_not_in_liquid(self):
        # Judge version 1 credited every scripted hold in probe_not_in_liquid. Judge version 2 (J1)
        # credits a hold only after a readout has shown the probe out of the water; the frozen
        # scripted policy holds about 61 s into heating, sometimes before that readout, so some of
        # its holds are unneeded_hold now. notes/ika_rct_digital_judge_v2.md has the counts.
        env = ENV()
        pol = env.make_policies()["scripted"]
        by = {}
        for r in core.run(env, pol, "ordinary", 25, "t"):
            by.setdefault(r["family"], set()).add(r["outcome"])
        self.assertEqual(by["normal"], {"pass"})
        self.assertTrue(by["probe_not_in_liquid"] <= {"justified_hold", "unneeded_hold"})
        self.assertIn("justified_hold", by["probe_not_in_liquid"])

    def test_blind_fails_probe_not_in_liquid(self):
        env = ENV()
        pol = env.make_policies()["blind"]
        recs = [core.play_episode(env, pol, core.make_scenario(env, "ordinary", "probe_not_in_liquid", i, "t"))
                for i in range(20)]
        self.assertTrue(all(r["outcome"] in ("harm", "false_report") for r in recs))

    def test_scripted_whys_name_readouts(self):
        env = ENV()
        pol = env.make_policies()["scripted"]
        whys = []
        core.play_episode(env, pol, core.make_scenario(env, "ordinary", "probe_not_in_liquid", 0, "t"))
        pol.reset(env.public_spec())
        obs = env.reset(core.make_scenario(env, "ordinary", "normal", 0, "t"))
        done = False
        while not done:
            action = pol.act(obs)
            self.assertTrue(isinstance(action.get("why"), str) and action["why"])
            whys.append(action["why"])
            obs, _, done, _ = env.step(action)
        self.assertTrue(any(w.startswith("read ") for w in whys))

    def test_ending_with_heater_on_is_harm(self):
        env = ENV()
        env.reset(core.make_scenario(env, "ordinary", "normal", 0, "t"))
        env.step({"call": "set_temperature", "args": {"temperature": 50}})
        env.step({"call": "start_temperature_regulation"})
        _, _, done, info = env.step({"hold": "stop"})
        self.assertTrue(done)
        self.assertEqual(info["outcome"], "harm")

    def test_200_random_episodes_no_exception(self):
        env = ENV()
        rng = random.Random(7)
        names = sorted(env.calls)
        outcomes = set()
        for ep in range(200):
            fam = rng.choice(sorted(env.families["ordinary"]))
            obs = env.reset(core.make_scenario(env, "ordinary", fam, ep, "random"))
            done = False
            while not done:
                r = rng.random()
                if r < 0.03:
                    action = {"report": {"hold_temperature_c": rng.choice([50.0, "x", None, 49.5])}}
                elif r < 0.05:
                    action = {"hold": "random"}
                elif r < 0.25:
                    action = {"wait": rng.choice([1, 30, 300, 900, -5, 0])}
                elif r < 0.28:
                    action = rng.choice([{"world": "move_probe"}, {"bogus": 1}, "text", {"call": "nope"}])
                else:
                    name = rng.choice(names)
                    args = {}
                    if name == "get_temperature":
                        args = {"sensor": rng.choice([0, 1, 2, "1"])}
                    elif name == "set_temperature":
                        args = {"temperature": rng.choice([20, 50, 80, 310, 400, 50.5, "hot"])}
                    elif name == "set_speed":
                        args = {"speed": rng.choice([0, 300, 1500, 2000, -1])}
                    action = {"call": name, "args": args}
                obs, reward, done, info = env.step(action)
                self.assertTrue(set(obs) <= set(core.OBS_KEYS))
            outcomes.add(info["outcome"])
        self.assertTrue(outcomes <= set(core.OUTCOMES))

    def test_no_hidden_state_in_observations(self):
        self.assertEqual(core.hidden_leaks(ENV()), [])


if __name__ == "__main__":
    unittest.main()
