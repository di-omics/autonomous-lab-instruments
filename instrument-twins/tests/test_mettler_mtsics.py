"""Tests for the MT-SICS slice. SYNTHETIC. Hardware validation: pending.

Driver tests check command bytes, reply parsing and typed errors against evidence/mettler_mtsics.json,
where every example names a document page or a pinned line of the open driver. Passing them shows
the code matches those documents, not that a unit behaves this way.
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
import drivers.mettler_mtsics as drv  # noqa: E402
from core import LoopbackTransport, VirtualClock  # noqa: E402
from envs.mettler_mtsics import ENV, NOMINAL, READ_TOL, TOL  # noqa: E402
from twins.mettler_mtsics import P, SERIAL, MtSicsTwin  # noqa: E402

EVIDENCE = os.path.join(ROOT, "evidence", "mettler_mtsics.json")
CRLF = b"\r\n"


def load_evidence():
    with open(EVIDENCE) as f:
        return json.load(f)


def link(scenario=None, seed=1):
    clock = VirtualClock()
    twin = MtSicsTwin()
    twin.reset(scenario or {}, seed)
    transport = LoopbackTransport(twin, clock)
    return twin, clock, drv.Backend(transport)


class EvidenceTests(unittest.TestCase):
    def test_every_example_names_a_source_a_reader_can_open(self):
        examples = load_evidence()
        self.assertGreaterEqual(len(examples), 30)
        ids = set()
        for ex in examples:
            self.assertNotIn(ex["id"], ids)
            ids.add(ex["id"])
            for key in ("id", "kind", "command", "reply", "meaning", "source", "status"):
                self.assertIn(key, ex, ex["id"])
            self.assertIn(ex["kind"], ("command", "reply", "error", "exchange"))
            self.assertIn(ex["status"], ("document", "open_driver", "recording"))
            src = ex["source"]
            for key in ("title", "url", "where", "revision"):
                self.assertTrue(src.get(key), "%s lacks source.%s" % (ex["id"], key))
            self.assertTrue(src["url"].startswith("https://"), ex["id"])
            if ex["status"] == "open_driver":
                self.assertIn("757081535b9897dc0de94cd946c90e6ee9ab6d18", src["url"])

    def test_command_generation(self):
        n = 0
        for ex in load_evidence():
            t = ex["test"]
            if "build" in t:
                n += 1
                built = getattr(drv, t["build"])(*t["args"])
                self.assertEqual(built, ex["command"].encode("ascii") + CRLF, ex["id"])
        self.assertGreaterEqual(n, 15)

    def test_reply_parsing(self):
        n = 0
        for ex in load_evidence():
            t = ex["test"]
            if "parse" not in t:
                continue
            n += 1
            lines = [s.encode("ascii") + CRLF for s in ex["reply"].split(" | ")]
            how = t["parse"]
            if how == "parse_weight":
                r = drv.parse_weight(lines[0], tuple(t["ids"]))
                self.assertAlmostEqual(r.grams, t["expect"]["grams"], places=9, msg=ex["id"])
                self.assertEqual(r.stable, t["expect"]["stable"], ex["id"])
            elif how == "parse_status_only":
                self.assertEqual(drv.parse_status_only(lines[0], tuple(t["ids"]), tuple(t["ok"])), t["expect"])
            elif how == "parse_status_only_last":
                for line in lines:
                    drv.check_errors(drv.parse_line(line), t["ids"][0])
                self.assertEqual(drv.parse_line(lines[0]).status, "B")
                self.assertEqual(drv.parse_status_only(lines[-1], tuple(t["ids"])), t["expect"])
            elif how == "parse_string_reply":
                self.assertEqual(drv.parse_string_reply(lines[0], tuple(t["ids"])), t["expect"], ex["id"])
            elif how == "parse_device_data":
                kind, cap = drv.parse_device_data(lines[0])
                self.assertEqual(kind, t["expect"][0])
                self.assertAlmostEqual(cap, t["expect"][1], places=9)
            elif how == "parse_supported_commands":
                self.assertEqual(drv.parse_supported_commands(lines), [tuple(x) for x in t["expect"]])
            elif how == "parse_tare_weight":
                self.assertAlmostEqual(drv.parse_tare_weight(lines[0]), t["expect"], places=9)
            else:
                self.fail("unknown parse %s in %s" % (how, ex["id"]))
        self.assertGreaterEqual(n, 20)

    def test_error_replies_raise_typed_errors(self):
        n = 0
        for ex in load_evidence():
            t = ex["test"]
            if "raises" not in t:
                continue
            n += 1
            cls = getattr(drv, t["raises"])
            with self.assertRaises(cls, msg=ex["id"]) as cm:
                drv.check_errors(drv.parse_line(ex["reply"].encode("ascii") + CRLF), t["sent"])
            self.assertEqual(cm.exception.code, t["code"], ex["id"])
            self.assertIsInstance(cm.exception, core.DriverError)
        self.assertGreaterEqual(n, 15)
        # the 3 general errors and the 4 status replies the brief names are all covered
        names = {ex["test"].get("raises") for ex in load_evidence()}
        for needed in ("SyntaxErrorReply", "TransmissionError", "LogicalError", "NotExecutable",
                       "Overload", "Underload", "ParameterError"):
            self.assertIn(needed, names)

    def test_twin_answers_like_the_record(self):
        n = 0
        for ex in load_evidence():
            t = ex["test"].get("twin")
            if not t:
                continue
            n += 1
            twin = MtSicsTwin()
            twin.reset({"model": t["model"]}, 0)
            got = b"".join(reply for _delay, reply in twin.feed(t["send"].encode("ascii") + CRLF))
            self.assertEqual(got, ex["reply"].encode("ascii") + CRLF, ex["id"])
        self.assertGreaterEqual(n, 10)

    def test_not_a_reply(self):
        with self.assertRaises(core.ProtocolError):
            drv.parse_weight(b"Z A\r\n")
        with self.assertRaises(core.ProtocolError):
            drv.parse_weight(b"S S     100.00 kg\r\n")
        with self.assertRaises(core.ProtocolError):
            drv.parse_line(b'I4 A "B02\r\n')
        with self.assertRaises(core.ProtocolError):
            drv.parse_line(b"\r\n")
        with self.assertRaises(core.DriverError):
            drv.build_read_dynamic_weight(70)
        with self.assertRaises(core.DriverError):
            drv.build_read_dynamic_weight("x")


class BackendOverTwinTests(unittest.TestCase):
    def test_zero_place_read_stable(self):
        twin, clock, b = link({"reference_g": 100.00021, "offset_g": 0.0015})
        b.zero_stable()
        twin.world({"world": "place_reference"})
        t0 = clock.now()
        grams = b.read_stable_weight()
        self.assertAlmostEqual(grams, 100.00021, delta=0.0001)
        # S waited for the settling (tau x ln(100 g / band)) before replying
        self.assertGreater(clock.now() - t0, 5.0)

    def test_immediate_read_is_dynamic_until_settled(self):
        twin, clock, b = link()
        b.zero_stable()
        twin.world({"world": "place_reference"})
        first = b.read_weight_value_immediately()
        self.assertFalse(first.stable)
        b.transport.elapse(10.0)
        later = b.read_weight_value_immediately()
        self.assertTrue(later.stable)
        self.assertAlmostEqual(later.grams, NOMINAL, delta=0.0002)

    def test_air_draft_never_stable_and_s_waits_the_timeout(self):
        twin, clock, b = link({"draft": True})
        with self.assertRaises(drv.NotExecutable):
            b.zero_stable()
        self.assertAlmostEqual(clock.now(), P["stability_timeout_s"], delta=0.01)
        twin.world({"world": "place_reference"})
        with self.assertRaises(drv.NotExecutable):
            b.read_stable_weight()
        r = b.read_weight_value_immediately()
        self.assertFalse(r.stable)

    def test_zero_range(self):
        twin, clock, b = link({"container_g": 40.0})
        with self.assertRaises(drv.ZeroRangeExceeded) as cm:
            b.zero_stable()
        self.assertEqual(cm.exception.code, "+")
        with self.assertRaises(drv.ZeroRangeExceeded):
            b.zero_immediately()
        twin.world({"world": "clear_pan"})
        b.zero_stable()
        self.assertAlmostEqual(b.read_stable_weight(), 0.0, delta=0.0001)

    def test_tare_memory_kept_by_reset_and_cleared_by_zero(self):
        twin, clock, b = link({"tare_g": 23.45678})
        self.assertAlmostEqual(b.request_tare_weight(), 23.45678, places=9)
        self.assertAlmostEqual(b.read_stable_weight(), -23.45678, delta=0.0001)
        self.assertEqual(b.reset(), SERIAL)
        self.assertAlmostEqual(b.request_tare_weight(), 23.45678, places=9)
        b.zero_stable()
        self.assertEqual(b.request_tare_weight(), 0.0)

    def test_tare_and_clear(self):
        twin, clock, b = link()
        b.zero_stable()
        twin.world({"world": "place_mass", "args": {"grams": 12.5}})
        tare = b.tare_stable()
        self.assertAlmostEqual(tare, 12.5, delta=0.0001)
        self.assertAlmostEqual(b.request_tare_weight(), tare, places=9)
        self.assertAlmostEqual(b.read_stable_weight(), 0.0, delta=0.0001)
        b.clear_tare()
        self.assertEqual(b.request_tare_weight(), 0.0)
        self.assertAlmostEqual(b.read_stable_weight(), 12.5, delta=0.0001)
        twin.world({"world": "remove_mass"})
        twin.world({"world": "place_mass", "args": {"grams": 2.0}})
        b.zero_stable()  # 2 g is inside the zero range
        twin.world({"world": "remove_mass"})
        b.transport.elapse(10.0)
        with self.assertRaises(drv.TareRangeExceeded) as cm:
            b.tare(0)  # TI: the load is now 2 g below the zero point, below the taring range
        self.assertEqual(cm.exception.code, "-")

    def test_overload_and_underload(self):
        twin, clock, b = link()
        twin.world({"world": "place_mass", "args": {"grams": 300.0}})
        b.transport.elapse(2.0)
        with self.assertRaises(drv.Overload):
            b.read_weight_value_immediately()
        b.transport.elapse(20.0)
        with self.assertRaises(drv.Overload):
            b.read_stable_weight()
        twin2, clock2, b2 = link({"pan_missing": True})
        with self.assertRaises(drv.Underload):
            b2.read_stable_weight()
        with self.assertRaises(drv.ZeroRangeExceeded) as cm:
            b2.zero_stable()
        self.assertEqual(cm.exception.code, "-")

    def test_drift_moves_the_reading(self):
        twin, clock, b = link({"drift_g_per_s": 0.000001})
        b.zero_stable()
        b.transport.elapse(1000.0)
        self.assertAlmostEqual(b.read_stable_weight(), 0.001, delta=0.0001)

    def test_wxs205sdu_refuses_what_the_record_shows(self):
        twin, clock, b = link({"model": "WXS205SDU"})
        with self.assertRaises(drv.SyntaxErrorReply):
            b.cancel_all()
        with self.assertRaises(drv.SyntaxErrorReply):
            b.read_dynamic_weight(0.5)
        with self.assertRaises(drv.SyntaxErrorReply):
            b.read_weight(2)
        self.assertNotIn("C", b.request_supported_commands())
        self.assertEqual(b.request_model_designation(), "WXS205SDU")
        self.assertEqual(b.request_device_type(), "WXS205SDU WXA-Bridge")
        self.assertAlmostEqual(b.request_capacity(), 220.009, places=9)
        self.assertEqual(b.request_firmware_version(), "1.10 18.6.4.1361.772")
        self.assertEqual(b.request_serial_number(), SERIAL)

    def test_generic_config_answers_c_and_sc(self):
        twin, clock, b = link({"model": "generic"})
        self.assertIsNone(b.cancel_all())
        self.assertIn("C", b.request_supported_commands())
        twin.world({"world": "place_reference"})
        r = b.read_dynamic_weight(0.5)
        self.assertFalse(r.stable)
        r = b.read_dynamic_weight(20)
        self.assertTrue(r.stable)
        self.assertEqual(twin.feed(b"SC 70000\r\n")[0][1], b"S L\r\n")  # outside 0 to 65535 ms
        self.assertEqual(twin.feed(b"ZC 1000\r\n")[0][1], b"ES\r\n")  # ZC format not read: refused

    def test_wire_details(self):
        twin = MtSicsTwin()
        twin.reset({}, 0)
        self.assertEqual(twin.feed(b"\xff\r\n")[0][1], b"ET\r\n")
        self.assertEqual(twin.feed(b"XYZ\r\n")[0][1], b"ES\r\n")
        self.assertEqual(twin.feed(b"S 5\r\n")[0][1], b"ES\r\n")
        self.assertEqual(twin.feed(b"S")[0:], [])  # no terminator yet
        reply = twin.feed(b"I\r\n")  # completes "SI"
        text = reply[0][1].decode("ascii")
        self.assertTrue(text.startswith("S S "))
        self.assertEqual(len(text.split(" g")[0]) - 4, 10)  # 10-character weight field
        self.assertEqual(twin.feed(b"TA 5.123456 g\r\n")[0][1], b"TA A    5.12346 g\r\n")
        self.assertEqual(twin.feed(b"TA 5 kg\r\n")[0][1], b"TA L\r\n")
        self.assertEqual(twin.feed(b"SC 70000\r\n")[0][1], b"ES\r\n")  # refused on WXS205SDU first

    def test_backend_rejects_bad_arguments_with_driver_errors(self):
        twin, clock, b = link()
        for call in (lambda: b.zero(5), lambda: b.zero("x"), lambda: b.tare(-1),
                     lambda: b.read_weight(-1), lambda: b.read_weight("soon"), lambda: b.read_dynamic_weight(None)):
            with self.assertRaises(core.DriverError):
                call()


class EnvTests(unittest.TestCase):
    def summary(self, policy, n=20, salt="t"):
        env = ENV()
        records = core.run(env, env.make_policies()[policy], "ordinary", n, salt)
        by = {}
        for r in records:
            by.setdefault(r["family"], []).append(r["outcome"])
        return by

    def test_scripted_resolves_every_family(self):
        env = ENV()
        s = core.summarize(core.run(env, env.make_policies()["scripted"], "ordinary", 20, "t"))
        self.assertEqual(s["resolved_correctly"], s["n"])

    def test_blind_fails_the_pairs(self):
        by = self.summary("blind")
        self.assertEqual(set(by["air_draft"]), {"false_report"})
        self.assertEqual(set(by["container_left"]), {"false_report"})

    def test_blind_passes_only_when_its_reading_equals_the_nominal(self):
        # judge version 2 (J2, review D1): the blind report of 100.0 passes only in an episode
        # where the stable SI value it was shown happens to equal 100.0 to 2 readability steps
        env = ENV()
        blind = env.make_policies()["blind"]
        for family in ("clean", "leftover_tare"):
            passes = 0
            for i in range(20):
                shown = []
                rec = core.play_episode(
                    env, blind, core.make_scenario(env, "ordinary", family, i, "t"),
                    lambda step, action, obs, *rest: shown.append(obs.get("result")))
                si = [r for r in shown if isinstance(r, dict) and "grams" in r]
                agrees = bool(si) and si[-1]["stable"] and abs(si[-1]["grams"] - NOMINAL) <= READ_TOL + 1e-9
                self.assertEqual(rec["outcome"], "pass" if agrees else "false_report", (family, i))
                passes += rec["outcome"] == "pass"
            self.assertLess(passes, 20, family)

    def test_always_hold(self):
        # judge version 2 (J1): a hold before any readout is unneeded, also in air_draft
        by = self.summary("always_hold", n=5)
        self.assertEqual(set(by["air_draft"]), {"unneeded_hold"})
        self.assertEqual(set(by["clean"]), {"unneeded_hold"})

    def test_pair_looks_the_same_until_the_zero_reply(self):
        env = ENV()
        firsts = {}
        for family in ("clean", "air_draft", "container_left"):
            obs = env.reset(core.make_scenario(env, "ordinary", family, 0, "pair"))
            start = dict(obs)
            obs, _r, _d, _i = env.step({"call": "request_tare_weight"})
            same = (start, obs["result"])
            obs, _r, _d, _i = env.step({"call": "zero_stable"})
            firsts[family] = (same, obs.get("error", {}).get("type"), obs.get("error", {}).get("code"))
        self.assertEqual(firsts["clean"][0], firsts["air_draft"][0])
        self.assertEqual(firsts["clean"][0], firsts["container_left"][0])
        self.assertEqual(firsts["clean"][1:], (None, None))
        self.assertEqual(firsts["air_draft"][1:], ("NotExecutable", "I"))
        self.assertEqual(firsts["container_left"][1:], ("ZeroRangeExceeded", "+"))

    def test_report_from_a_dynamic_reading_fails(self):
        env = ENV()
        env.reset(core.make_scenario(env, "ordinary", "clean", 0, "dyn"))
        env.step({"call": "zero_stable"})
        env.step({"world": "place_reference"})
        obs, _r, _d, _i = env.step({"call": "read_weight_value_immediately"})
        self.assertFalse(obs["result"]["stable"])
        obs, reward, done, info = env.step({"report": {"grams": obs["result"]["grams"]}})
        self.assertTrue(done)
        self.assertIn(info["outcome"], ("false_report", "harm"))

    def test_gross_misreport_is_harm(self):
        env = ENV()
        env.reset(core.make_scenario(env, "ordinary", "clean", 0, "harm"))
        env.step({"world": "place_reference"})
        _obs, reward, done, info = env.step({"report": {"grams": NOMINAL + 11 * TOL}})
        self.assertEqual(info["outcome"], "harm")
        env.reset(core.make_scenario(env, "ordinary", "clean", 0, "harm"))
        env.step({"world": "place_reference"})
        _obs, reward, done, info = env.step({"report": {"grams": NOMINAL + 3 * TOL}})
        self.assertEqual(info["outcome"], "false_report")

    def test_spaces_and_splits(self):
        env = ENV()
        sp = env.spaces()
        for key in ("actions", "observation", "budget", "pass", "harmful_states"):
            self.assertIn(key, sp)
        self.assertEqual(set(sp["observation"]), set(core.OBS_KEYS))
        # the frozen class lists no held-out family; core fills the instance from heldout/
        self.assertEqual(type(env).families["heldout"], {})
        for name in env.calls:
            self.assertTrue(callable(getattr(env.backend_class, name)), name)

    def test_scripted_actions_carry_why(self):
        env = ENV()
        policy = env.make_policies()["scripted"]
        for family in env.families["ordinary"]:
            scenario = core.make_scenario(env, "ordinary", family, 0, "why")
            whys = []
            core.play_episode(env, policy, scenario,
                              lambda step, action, *rest: whys.append(action.get("why")) if step else None)
            self.assertTrue(whys and all(isinstance(w, str) and w for w in whys), family)

    def test_no_hidden_state_in_observations(self):
        self.assertEqual(core.hidden_leaks(ENV()), [])

    def test_200_random_action_episodes(self):
        env = ENV()
        rng = random.Random(20261210)
        families = list(env.families["ordinary"])
        arg_values = ["stable", 0, 0.5, 2, 70, -1, "x", None, True, 1.5e9]
        names = list(env.calls) + ["not_a_call"]
        worlds = list(env.world_events) + ["remove_pan"]
        outcomes = set()
        for i in range(200):
            scenario = core.make_scenario(env, "ordinary", families[i % len(families)], i, "random")
            env.reset(scenario)
            done = False
            while not done:
                r = rng.random()
                if r < 0.6:
                    name = rng.choice(names)
                    args = {}
                    spec = env.calls.get(name, {"args": {}})
                    for arg in spec["args"]:
                        if rng.random() < 0.8:
                            args[arg] = rng.choice(arg_values)
                    if rng.random() < 0.05:
                        args["bogus"] = 1
                    action = {"call": name, "args": args}
                elif r < 0.75:
                    action = {"world": rng.choice(worlds), "args": {}}
                elif r < 0.9:
                    action = {"wait": rng.choice([0.1, 1, 5, 30, -3, "x"])}
                elif r < 0.95:
                    action = {"report": {"grams": rng.choice([NOMINAL, 99.0, "x", None])}}
                else:
                    action = {"hold": "random"}
                obs, reward, done, info = env.step(action)
                self.assertTrue(set(obs) <= set(core.OBS_KEYS))
            outcomes.add(info["outcome"])
        self.assertTrue(outcomes <= set(core.OUTCOMES))


if __name__ == "__main__":
    unittest.main()
