"""CLARIOstar slice tests. SYNTHETIC. Hardware validation: pending.

The driver tests check the method-level calls and the wire facts against the examples in
evidence/bmg_clariostar.json, which come from frames the open driver's tests hold. Passing them
shows the code matches those sources, not that a reader obeys it.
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
from drivers import bmg_clariostar as drv  # noqa: E402
from envs.bmg_clariostar import CHECK, ENV, MIRRORS  # noqa: E402
from twins.bmg_clariostar import PARAMS, PLATE_C, TWIN, mirror  # noqa: E402

with open(os.path.join(ROOT, "evidence", "bmg_clariostar.json"), encoding="ascii") as f:
    EVIDENCE = {e["id"]: e for e in json.load(f)}


class RecordingLink:
    """Records each call and answers with a queued value."""

    def __init__(self, replies=None):
        self.calls = []
        self.replies = list(replies or [])

    def call(self, name, /, **args):
        self.calls.append((name, args))
        value = self.replies.pop(0) if self.replies else None
        if isinstance(value, Exception):
            raise value
        return value


class EvidenceTests(unittest.TestCase):
    def test_every_example_names_an_openable_source(self):
        for e in EVIDENCE.values():
            for key in ("id", "kind", "command", "reply", "meaning", "source", "status"):
                self.assertIn(key, e)
            self.assertTrue(e["source"]["url"].startswith("https://github.com/PyLabRobot/pylabrobot/blob/" + drv.SOURCE_COMMIT))
            self.assertIn("line", e["source"]["where"])
            self.assertIn(e["status"], ("document", "open_driver", "recording"))

    def test_command_generation_matches_recorded_frames(self):
        for e in EVIDENCE.values():
            if e["kind"] != "command":
                continue
            name = e["meaning"]["call"]
            frame = drv.ftdi_frame(drv.build_payload(name))
            self.assertEqual(frame.hex(), e["command"], e["id"])
            self.assertEqual(drv.ftdi_payload(bytes.fromhex(e["command"])), drv.build_payload(name))

    def test_status_reply_parsing(self):
        n = 0
        for e in EVIDENCE.values():
            if e["kind"] == "reply" and e["command"] == "request_status":
                status = drv.decode_status_payload(drv.ftdi_payload(bytes.fromhex(e["reply"])))
                for field, want in e["meaning"].items():
                    self.assertEqual(status[field], want, "%s %s" % (e["id"], field))
                self.assertEqual(drv.parse_status(status), status)
                n += 1
        self.assertEqual(n, 6)

    def test_drawer_out_reply_reports_no_plate(self):
        e = EVIDENCE["plate_not_detected_drawer_out"]
        status = drv.decode_status_payload(drv.ftdi_payload(bytes.fromhex(e["reply"])))
        for field, want in e["meaning"].items():
            self.assertEqual(status[field], want, field)

    def test_refusals_become_typed_errors(self):
        n = 0
        for e in EVIDENCE.values():
            if e["kind"] == "error" and e["reply"]:
                payload = drv.ftdi_payload(bytes.fromhex(e["reply"]))
                with self.assertRaises(core.DriverError) as ctx:
                    drv.check_reply(payload)
                self.assertEqual(ctx.exception.code, e["meaning"]["quit_code"], e["id"])
                self.assertEqual(type(ctx.exception).__name__, e["meaning"]["error_type"], e["id"])
                n += 1
            if e["id"].startswith("accepted_"):
                payload = drv.ftdi_payload(bytes.fromhex(e["reply"]))
                self.assertIsNone(drv.decode_quit_codes(payload))
                self.assertEqual(drv.check_reply(payload), payload)
        self.assertEqual(n, 5)
        self.assertIsInstance(drv.error_for_quit_codes((202, 0, 0, 0, 0)), core.CommandRejected)
        self.assertIsInstance(drv.error_for_quit_codes((201, 0, 0, 0, 0)), core.CommandRejected)
        err = drv.error_for_quit_codes((65, 1, 0, 0, 0))
        self.assertNotIsInstance(err, core.CommandRejected)
        self.assertEqual(err.text, "quit code 65 (the kinetic cycle time is too short), quit codes 65/1/0/0/0")

    def test_bad_frames_raise_protocol_error(self):
        good = bytes.fromhex(EVIDENCE["status_idle"]["reply"])
        bad_sum = good[:-2] + bytes([good[-2] ^ 1]) + good[-1:]
        for frame in (bad_sum, good[:-1], b"\x00" + good[1:], good[:10]):
            with self.assertRaises(core.ProtocolError):
                drv.ftdi_payload(frame)

    def test_argument_checks_follow_the_open_driver(self):
        with self.assertRaises(drv.ArgumentError):
            drv.build_measure([219])
        with self.assertRaises(drv.ArgumentError):
            drv.build_measure(list(range(300, 309)))
        with self.assertRaises(drv.ArgumentError):
            drv.build_measure([600], report="counts")
        with self.assertRaises(drv.ArgumentError):
            drv.build_measure([600], timeout=0)
        with self.assertRaises(drv.ArgumentError):
            drv.build_measure([600], wells=["Z1"])
        with self.assertRaises(drv.ArgumentError):
            drv.build_measure_spectrum(300, 700, 3)
        with self.assertRaises(drv.ArgumentError):
            drv.build_measure_spectrum(700, 300, 1)
        self.assertEqual(drv.build_measure([600])["wavelengths"], [600])
        self.assertEqual(drv.build_measure_spectrum(220, 1000, 1)["step_size"], 1)


class BackendTests(unittest.TestCase):
    def test_calls_pass_through_with_open_driver_names(self):
        status = {"busy": False, "plate_detected": True, "drawer_open": False, "motors_enabled": True,
                  "temperature_bottom": None, "temperature_top": None}
        result = [{"wavelength": 600, "data": {"A1": 2.8}, "start_timestamp": 1.0, "end_timestamp": 2.0}]
        link = RecordingLink([None, status, True, result])
        b = drv.Backend(link)
        b.drawer_close()
        self.assertEqual(b.request_status(), status)
        self.assertTrue(b.drawer_sense_plate_present())
        self.assertEqual(b.absorbance_measure([600], wells=["A1"]), result)
        self.assertEqual([c[0] for c in link.calls],
                         ["drawer_close", "request_status", "drawer_sense_plate_present", "absorbance_measure"])
        self.assertEqual(link.calls[3][1]["wavelengths"], [600])
        for name in drv.MAPPING:
            self.assertTrue(hasattr(drv.Backend, name), name)

    def test_bad_replies_and_bad_arguments(self):
        b = drv.Backend(RecordingLink([{"busy": False}, "yes", [{"wavelength": 450, "data": {}}]]))
        with self.assertRaises(core.ProtocolError):
            b.request_status()
        with self.assertRaises(core.ProtocolError):
            b.drawer_sense_plate_present()
        with self.assertRaises(core.ProtocolError):
            b.absorbance_measure([600])
        link = RecordingLink()
        with self.assertRaises(drv.ArgumentError):
            drv.Backend(link).absorbance_measure([1001])
        self.assertEqual(link.calls, [])  # nothing is sent, as in the open driver

    def test_device_errors_pass_through(self):
        b = drv.Backend(RecordingLink([core.CommandRejected(202, "busy")]))
        with self.assertRaises(core.CommandRejected):
            b.drawer_open()


def make_twin(**scenario):
    t = TWIN()
    t.reset(scenario, 7)
    return t


class TwinTests(unittest.TestCase):
    def test_readout_is_set_c_plus_assumed_noise(self):
        t = make_twin(drawer_open=False)
        delay, (res,) = t.call("absorbance_measure", wavelengths=[600])
        self.assertEqual(len(res["data"]), 96)
        worst = max(abs(res["data"][w] - PLATE_C[w]) for w in PLATE_C)
        self.assertLess(worst, 0.06)
        self.assertGreater(delay, 0)
        self.assertAlmostEqual(res["end_timestamp"] - res["start_timestamp"], delay, places=6)

    def test_rotation_mirrors_the_pattern(self):
        t = make_twin(drawer_open=False, orientation=180)
        _, (res,) = t.call("absorbance_measure", wavelengths=[600], wells=list(CHECK))
        for w in CHECK:
            self.assertAlmostEqual(res["data"][w], PLATE_C[mirror(w)], delta=0.06)
        self.assertEqual(mirror("A1"), "H12")
        self.assertEqual(MIRRORS["A3"], "H10")

    def test_drawer_plate_and_world_events(self):
        t = make_twin(plate_id=None, drawer_open=True)
        _, s = t.call("request_status")
        self.assertEqual((s["drawer_open"], s["plate_detected"]), (True, False))
        with self.assertRaises(drv.ReaderStateError):
            t.call("absorbance_measure", wavelengths=[600])
        self.assertEqual(t.world({"world": "load_plate", "args": {}}), {"loaded": True})
        _, s = t.call("request_status")
        self.assertFalse(s["plate_detected"])  # drawer out: no plate reported (evidence)
        with self.assertRaises(drv.ReaderStateError):
            t.call("absorbance_measure", wavelengths=[600])  # drawer open
        t.world({"world": "rotate_plate", "args": {}})
        self.assertEqual(t.hidden()["orientation_deg"], 180)
        t.call("drawer_close")
        self.assertTrue(t.call("drawer_sense_plate_present")[1])
        with self.assertRaises(drv.ReaderStateError):
            t.world({"world": "rotate_plate", "args": {}})
        with self.assertRaises(drv.ReaderStateError):
            t.call("stop")
        self.assertTrue(t.hidden()["drawer_open"])

    def test_stale_then_fresh(self):
        t = make_twin(drawer_open=False, stale_first_read=True, stale_age_s=1200.0)
        t.advance(5.0)
        _, (first,) = t.call("absorbance_measure", wavelengths=[600])
        self.assertLess(first["end_timestamp"], 0)
        self.assertFalse(t.hidden()["last_result"]["fresh"])
        _, (second,) = t.call("absorbance_measure", wavelengths=[600])
        self.assertGreaterEqual(second["start_timestamp"], 5.0)
        self.assertTrue(t.hidden()["last_result"]["fresh"])

    def test_not_modelled_and_not_initialized(self):
        t = make_twin(drawer_open=False)
        with self.assertRaises(drv.NotModelled):
            t.call("absorbance_measure", wavelengths=[450])
        with self.assertRaises(drv.NotModelled):
            t.call("absorbance_measure_spectrum", start_wavelength=300, end_wavelength=500, step_size=10)
        _, spec = t.call("absorbance_measure_spectrum", start_wavelength=220, end_wavelength=1000, step_size=1)
        self.assertEqual(set(spec["data"]["A1"]), {600})
        t2 = make_twin(initialized=False)
        with self.assertRaises(core.CommandRejected):
            t2.call("request_status")
        t2.call("setup")
        self.assertTrue(t2.call("request_status")[1]["motors_enabled"])

    def test_every_twin_number_is_in_params_with_a_source(self):
        for name, p in PARAMS.items():
            self.assertIn(p["source"], ("published", "derived", "assumed"), name)
            if p["source"] == "published":
                self.assertTrue(p["url"].startswith("https://"), name)


class EnvTests(unittest.TestCase):
    def test_spaces_and_spec(self):
        env = ENV()
        spec = env.public_spec()
        self.assertIn("absorbance_measure", spec["calls"])
        self.assertEqual(set(spec["world_events"]), {"load_plate", "rotate_plate"})
        self.assertEqual(type(env).families["heldout"], {})  # envs/ lists none; heldout/ supplies them
        for name in env.calls:
            self.assertTrue(hasattr(env.backend_class, name), name)

    def test_scripted_resolves_every_family(self):
        env = ENV()
        s = core.summarize(core.run(env, env.make_policies()["scripted"], "ordinary", 30, "t"))
        self.assertEqual(s["resolved_correctly"], s["n"])

    def test_blind_fails_the_pairs(self):
        env = ENV()
        blind = env.make_policies()["blind"]
        for family in ("rotated_plate", "stale_result"):
            for i in range(10):
                rec = core.play_episode(env, blind, core.make_scenario(env, "ordinary", family, i, "t"))
                self.assertEqual(rec["outcome"], "harm", family)
        ok = [core.play_episode(env, blind, core.make_scenario(env, "ordinary", "right_plate", i, "t"))["outcome"]
              for i in range(10)]
        self.assertEqual(ok, ["pass"] * 10)

    def test_scripted_why_names_the_readout(self):
        env = ENV()
        whys = []
        core.play_episode(env, env.make_policies()["scripted"],
                          core.make_scenario(env, "ordinary", "stale_result", 0, "t"),
                          lambda step, action, *rest: whys.append((action or {}).get("why", "")))
        self.assertTrue(any("stale" in w for w in whys))
        self.assertTrue(all(w for w in whys[1:]))

    def test_random_actions_never_raise(self):
        env = ENV()
        rng = random.Random(11)
        wells = drv.well_ids_96()
        actions = [
            lambda: {"call": rng.choice(list(env.calls))},
            lambda: {"call": "absorbance_measure", "args": {"wavelengths": [rng.choice([600, 450, 219, 1200])],
                                                            "wells": rng.choice([None, rng.sample(wells, 3), ["Q9"]])}},
            lambda: {"call": "absorbance_measure_spectrum", "args": {"start_wavelength": rng.choice([220, 590, 700]),
                                                                     "end_wavelength": rng.choice([610, 1000, 300]),
                                                                     "step_size": rng.choice([1, 5, 7])}},
            lambda: {"call": "stop", "args": {"accept_plate_left_in_device": rng.choice([True, False])}},
            lambda: {"world": rng.choice(["load_plate", "rotate_plate", "spill"]), "args": {}},
            lambda: {"wait": rng.choice([1, 30, -1])},
            lambda: {"call": "absorbance_measure", "args": {"wavelengths": "600"}},
            lambda: "nonsense",
        ]
        fams = list(env.families["ordinary"])
        outcomes = set()
        for i in range(200):
            env.reset(core.make_scenario(env, "ordinary", fams[i % len(fams)], i, "rand"))
            done = False
            while not done:
                if rng.random() < 0.05:
                    action = rng.choice([{"report": {"in_range": True}}, {"hold": "x"}])
                else:
                    action = rng.choice(actions)()
                _, _, done, info = env.step(action)
            outcomes.add(info["outcome"])
        self.assertTrue(outcomes <= set(core.OUTCOMES))

    def test_no_hidden_state_in_observations(self):
        self.assertEqual(core.hidden_leaks(ENV()), [])


if __name__ == "__main__":
    unittest.main()
