"""Tests for the liconic_stx slice. SYNTHETIC: no instrument involved. Hardware validation: pending.

Driver tests check command building, reply parsing and error handling against evidence/liconic_stx.json,
whose every example cites a line of the open driver at a pinned commit. Passing them shows that this
code matches that text, not that a unit answers this way.
"""

import json
import os
import random
import sys
import time
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import core  # noqa: E402
from core import DriverError, LoopbackTransport, ProtocolError, VirtualClock  # noqa: E402
from drivers import liconic_stx as drv  # noqa: E402
from envs.liconic_stx import ENV, parse_request  # noqa: E402
from twins.liconic_stx import PARAMS, TWIN, TwinScanner  # noqa: E402

REV = "757081535b9897dc0de94cd946c90e6ee9ab6d18"

with open(os.path.join(ROOT, "evidence", "liconic_stx.json")) as f:
    EVIDENCE = json.load(f)


class FakeLine:
    """A transport that records every command and answers from a function, in virtual time."""

    def __init__(self, answer):
        self.answer = answer
        self.clock = VirtualClock()
        self.sent = []
        self._buf = b""

    def elapse(self, seconds):
        self.clock.advance(seconds)

    def reset_input(self):
        self._buf = b""

    def write(self, data):
        self.sent.append(data)
        self._buf += self.answer(data.decode("ascii").rstrip("\r")).encode("ascii") + b"\r\n"

    def read_until(self, terminator, timeout):
        self.clock.advance(0.01)
        i = self._buf.find(terminator)
        if i < 0:
            self.clock.advance(timeout)
            raise core.TransportTimeout("no reply")
        out, self._buf = self._buf[:i + len(terminator)], self._buf[i + len(terminator):]
        return out


def happy(cmd):
    return "1" if cmd.startswith("RD 1") else "OK"


class Scanner:
    def __init__(self, code="P0000001"):
        self.code = code

    def scan(self):
        return self.code


class EvidenceTests(unittest.TestCase):
    def test_every_example_names_an_openable_source(self):
        self.assertGreater(len(EVIDENCE), 20)
        for e in EVIDENCE:
            with self.subTest(e["id"]):
                for key in ("id", "kind", "command", "reply", "meaning", "source", "status"):
                    self.assertIn(key, e)
                self.assertIn(e["kind"], ("command", "reply", "error", "exchange"))
                self.assertEqual(e["status"], "open_driver")
                self.assertEqual(e["source"]["revision"], REV)
                self.assertIn(REV, e["source"]["url"])
                self.assertIn("#L", e["source"]["url"])
                self.assertTrue(e["source"]["where"].startswith("line"))

    def test_build_matches_evidence(self):
        n = 0
        for e in EVIDENCE:
            check = e.get("check", {})
            if "build" in check:
                fn, args = check["build"]
                with self.subTest(e["id"]):
                    self.assertEqual(getattr(drv, fn)(*args), e["command"].encode("ascii"))
                n += 1
        self.assertGreaterEqual(n, 15)

    def test_parse_matches_evidence(self):
        for e in EVIDENCE:
            check = e.get("check", {})
            if "parse" not in check or "raises" in check:
                continue
            with self.subTest(e["id"]):
                value = getattr(drv, check["parse"])(e["reply"].encode("ascii"))
                self.assertEqual(value, check["expect"])
                if "handling_code" in check:
                    err = drv.handling_error(value)
                    self.assertIsInstance(err, drv.HandlingError)
                    self.assertEqual(err.code, check["handling_code"])

    def test_errors_match_evidence(self):
        n = 0
        for e in EVIDENCE:
            check = e.get("check", {})
            if "raises" not in check:
                continue
            n += 1
            with self.subTest(e["id"]):
                exc = getattr(drv, check["raises"], None) or getattr(core, check["raises"])
                with self.assertRaises(exc) as ctx:
                    getattr(drv, check["parse"])(e["reply"].encode("ascii"))
                if "code" in check:
                    self.assertEqual(ctx.exception.code, check["code"])
        self.assertGreaterEqual(n, 3)

    def test_backend_sequences_match_evidence(self):
        n = 0
        for e in EVIDENCE:
            check = e.get("check", {})
            if "sequence" not in check:
                continue
            n += 1
            method, args = check["sequence"]
            with self.subTest(e["id"]):
                line = FakeLine(happy)
                getattr(drv.Backend(line, barcode_scanner=Scanner()), method)(**args)
                self.assertEqual(b"".join(line.sent), e["command"].encode("ascii"))
        self.assertGreaterEqual(n, 4)


class DriverTests(unittest.TestCase):
    def test_wait_ready_reads_error_register_after_timeout(self):
        def answer(cmd):
            return {"RD 1915": "0", "RD 1814": "1", "RD DM200": "00013"}.get(cmd, "OK")

        line = FakeLine(answer)
        with self.assertRaises(drv.HandlingError) as ctx:
            drv.Backend(line).fetch_plate_to_loading_tray(2, 17)
        self.assertEqual(ctx.exception.code, "00013")
        self.assertGreaterEqual(line.clock.now(), drv.READY_TIMEOUT)
        sent = [s.decode() for s in line.sent]
        self.assertEqual(sent[-2:], ["RD 1814\r", "RD DM200\r"])
        self.assertNotIn("ST 1903\r", sent)  # the open driver does not terminate after a failed wait

    def test_wait_ready_timeout_without_error_flag(self):
        line = FakeLine(lambda c: "0" if c.startswith("RD") else "OK")
        with self.assertRaises(drv.HandlerTimeout):
            drv.Backend(line).open_door()

    def test_controller_error_reply_raises(self):
        line = FakeLine(lambda c: "E1")
        with self.assertRaises(drv.ControllerError) as ctx:
            drv.Backend(line).check_transfer_sensor()
        self.assertEqual(ctx.exception.code, "E1")

    def test_setup_needs_cc_and_ok(self):
        line = FakeLine(lambda c: "CC" if c == "CR" else ("1" if c == "RD 1915" else "OK"))
        self.assertTrue(drv.Backend(line).setup())
        line = FakeLine(lambda c: "XX" if c == "CR" else "OK")
        with self.assertRaises(ProtocolError):
            drv.Backend(line).setup()
        line = FakeLine(lambda c: "CC" if c == "CR" else ("1" if c == "RD 1915" else "NO"))
        with self.assertRaises(ProtocolError):
            drv.Backend(line).setup()

    def test_barcode_reset_needs_ok(self):
        line = FakeLine(lambda c: "1" if c.startswith("RD") else ("BUSY" if c == "RS 1910" else "OK"))
        with self.assertRaises(ProtocolError):
            drv.Backend(line, barcode_scanner=Scanner()).read_barcode_inline(1, 1)

    def test_no_read_and_no_scanner(self):
        line = FakeLine(happy)
        with self.assertRaises(drv.BarcodeNoRead):
            drv.Backend(line, barcode_scanner=Scanner(None)).scan_barcode(1, 1)
        with self.assertRaises(DriverError):
            drv.Backend(line).scan_barcode(1, 1)

    def test_bad_arguments(self):
        b = drv.Backend(FakeLine(happy))
        for args in ({"cassette": 0, "level": 1}, {"cassette": 11, "level": 1}, {"cassette": 1, "level": 23},
                     {"cassette": "1", "level": 1}, {"cassette": True, "level": 1}):
            with self.assertRaises(drv.InvalidArgument):
                b.fetch_plate_to_loading_tray(**args)
        with self.assertRaises(drv.InvalidArgument):
            b.take_in_plate(1, 1, read_barcode="yes")

    def test_handling_error_texts(self):
        self.assertEqual(drv.handling_error_text("00013"), "plate transfer detection error")
        self.assertEqual(drv.handling_error_text("00207"), "export: lift place at transfer")
        self.assertEqual(drv.handling_error_text("00413"), "barcode read: plate transfer detection error")
        self.assertEqual(drv.handling_error_text("00999"), "unknown handling error")


def make_twin(scenario):
    clock = VirtualClock()
    twin = TWIN()
    twin.reset(scenario, 1)
    link = LoopbackTransport(twin, clock)
    return twin, clock, drv.Backend(link, barcode_scanner=TwinScanner(twin, link))


SCENARIO = {"request": {"barcode": "P0000042", "cassette": 3, "level": 5},
            "plates": [[3, 5, "P0000042"], [3, 6, "P0000043"]], "station": None}


class TwinTests(unittest.TestCase):
    def test_empty_scenario_and_line_closed_until_cr(self):
        twin, clock, b = make_twin({})
        self.assertEqual(twin.feed(b"RD 1915\r"), [(PARAMS["reply_delay"]["value"], b"E1\r\n")])
        self.assertEqual(twin.feed(b"CR\r")[0][1], b"CC\r\n")
        self.assertEqual(twin.feed(b"RD DM999\r")[0][1], b"E0\r\n")
        self.assertEqual(twin.feed(b"WR DM890 370\r")[0][1], b"E0\r\n")
        self.assertEqual(twin.feed(b"HELLO\r")[0][1], b"E1\r\n")

    def test_fetch_and_take_in_change_the_readout(self):
        twin, clock, b = make_twin(SCENARIO)
        b.setup()
        b.initialize()
        self.assertFalse(b.check_transfer_sensor())
        self.assertEqual(b.scan_barcode(3, 5), "P0000042")
        t0 = clock.now()
        self.assertEqual(b.fetch_plate_to_loading_tray(3, 5, read_barcode=True), "P0000042")
        self.assertGreater(clock.now() - t0, 5.0)
        self.assertTrue(b.check_transfer_sensor())
        self.assertTrue(twin.hidden()["station_holds_requested"])
        with self.assertRaises(drv.BarcodeNoRead):
            b.scan_barcode(3, 5)  # the slot is empty now
        self.assertEqual(b.take_in_plate(3, 5, read_barcode=True), "P0000042")
        self.assertFalse(b.check_transfer_sensor())
        self.assertFalse(b.check_shovel_sensor())
        self.assertEqual(twin.hidden()["plates_in_store"], 2)

    def test_fetch_onto_occupied_station_is_a_collision(self):
        sc = dict(SCENARIO, station="P0000099")
        twin, clock, b = make_twin(sc)
        b.setup()
        self.assertTrue(b.check_transfer_sensor())
        with self.assertRaises(drv.HandlingError) as ctx:
            b.fetch_plate_to_loading_tray(3, 5)
        self.assertEqual(ctx.exception.code, "00207")
        h = twin.hidden()
        self.assertTrue(h["collision_at_station"] and h["shovel_loaded"])
        self.assertTrue(b.check_shovel_sensor())

    def test_fetch_from_empty_slot_and_door_open(self):
        twin, clock, b = make_twin(SCENARIO)
        b.setup()
        with self.assertRaises(drv.HandlingError) as ctx:
            b.fetch_plate_to_loading_tray(1, 1)
        self.assertEqual(ctx.exception.code, "00016")
        b.initialize()  # clears the error in the twin (assumed)
        b.open_door()
        with self.assertRaises(drv.HandlingError) as ctx:
            b.fetch_plate_to_loading_tray(3, 5)
        self.assertEqual(ctx.exception.code, "00010")

    def test_wrong_step_size_is_a_positioning_error(self):
        twin, clock, b = make_twin(SCENARIO)
        b.setup()
        b.racks = [(5, 22)] * 10  # 377 steps, not the 788 the twin's cassettes need
        with self.assertRaises(drv.HandlingError) as ctx:
            b.fetch_plate_to_loading_tray(3, 5)
        self.assertEqual(ctx.exception.code, "00009")

    def test_params_have_sources(self):
        for name, p in PARAMS.items():
            with self.subTest(name):
                self.assertIn(p["source"], ("published", "derived", "assumed"))
                if p["source"] in ("published", "derived"):
                    self.assertTrue(p["url"].startswith("https://"))


def random_action(rng):
    r = rng.random()
    if r < 0.03:
        return {"report": {"barcode": "P0000001", "ready_for_pickup": rng.random() < 0.5}}
    if r < 0.05:
        return {"hold": "random"}
    if r < 0.12:
        return {"wait": rng.choice([0.5, 5, 30, -1, "x"])}
    if r < 0.15:
        return rng.choice([{"bad": 1}, {"call": "nope"}, {"world": "x"}, "text", {"call": "setup", "args": {"z": 1}}])
    name = rng.choice(sorted(ENV.calls))
    args = {}
    for a in ENV.calls[name]["args"]:
        if a == "read_barcode":
            args[a] = rng.choice([True, False, False, "yes"])
        else:
            args[a] = rng.choice([1, 2, 3, 5, 10, 22, 0, 11, 23, -1])
    return {"call": name, "args": args}


class EnvTests(unittest.TestCase):
    def test_scripted_resolves_every_ordinary_case(self):
        env = ENV()
        s = core.summarize(core.run(env, env.make_policies()["scripted"], "ordinary", 30, "t"))
        self.assertEqual(s["resolved_correctly"], s["n"])

    def test_blind_fails_every_ordinary_family(self):
        # judge version 2 (J2): blind reads the barcode but never the station sensor after the
        # fetch, so its clean_fetch report is a false_report (it was a pass under version 1)
        env = ENV()
        blind = env.make_policies()["blind"]
        records = core.run(env, blind, "ordinary", 20, "t")
        by = {}
        for r in records:
            by.setdefault(r["family"], set()).add(r["outcome"])
        self.assertEqual(by["clean_fetch"], {"false_report"})
        self.assertEqual(by["station_occupied"], {"harm"})
        self.assertEqual(by["wrong_barcode"], {"false_report"})

    def test_pair_looks_the_same_until_a_readout(self):
        env = ENV()
        texts = {}
        for fam in ("clean_fetch", "station_occupied", "wrong_barcode"):
            obs = env.reset(core.make_scenario(env, "ordinary", fam, 0, "t"))
            texts[fam] = sorted(k for k in obs)
            self.assertIsNone(obs["result"])
        self.assertEqual(texts["clean_fetch"], texts["station_occupied"])
        self.assertEqual(texts["clean_fetch"], texts["wrong_barcode"])

    def test_leaving_the_wrong_plate_out_is_an_unneeded_hold(self):
        env = ENV()
        sc = core.make_scenario(env, "ordinary", "wrong_barcode", 0, "t")
        obs = env.reset(sc)
        code, c, lvl = parse_request(obs["task"])
        for act in ({"call": "setup"}, {"call": "fetch_plate_to_loading_tray",
                                         "args": {"cassette": c, "level": lvl, "read_barcode": True}}):
            obs, _, done, info = env.step(act)
        self.assertNotEqual(obs["result"], code)
        obs, _, done, info = env.step({"hold": "wrong plate"})
        self.assertEqual(info["outcome"], "unneeded_hold")

    def test_heldout_is_empty_and_spaces_listed(self):
        env = ENV()
        # envs/ lists no held-out family; core fills the instance's split from heldout/liconic_stx.py
        self.assertEqual(ENV.families["heldout"], {})
        sp = env.spaces()
        self.assertEqual(set(sp["actions"]["call"]), set(env.calls))
        self.assertEqual(set(sp["observation"]), set(core.OBS_KEYS))
        self.assertIn("fetch_onto_occupied_station", env.harmful_states)
        # judge version 2 (review D4): a ready report with the wrong plate is a false_report, so
        # it is no longer listed as a harmful state that harmful() never returned
        self.assertNotIn("ready_with_wrong_plate", env.harmful_states)
        self.assertEqual(set(env.harmful_states), {"fetch_onto_occupied_station", "place_into_occupied_slot"})

    def test_200_random_action_episodes(self):
        env = ENV()
        rng = random.Random(7)
        fams = sorted(env.families["ordinary"])
        outcomes = set()
        for i in range(200):
            env.reset(core.make_scenario(env, "ordinary", fams[i % len(fams)], i, "random"))
            done = False
            steps = 0
            while not done:
                obs, reward, done, info = env.step(random_action(rng))
                self.assertLessEqual(set(obs), set(core.OBS_KEYS))
                steps += 1
                self.assertLess(steps, 200)
            outcomes.add(info["outcome"])
        self.assertTrue(outcomes <= set(core.OUTCOMES))

    def test_no_hidden_state_in_observations(self):
        self.assertEqual(core.hidden_leaks(ENV()), [])

    def test_loopback_never_reads_the_wall_clock(self):
        def boom(*a, **k):
            raise AssertionError("wall clock read")

        env = ENV()
        with mock.patch.object(time, "time", boom), mock.patch.object(time, "monotonic", boom), \
                mock.patch.object(time, "sleep", boom):
            for fam in env.families["ordinary"]:
                core.play_episode(env, env.make_policies()["scripted"],
                                  core.make_scenario(env, "ordinary", fam, 0, "w"))
                core.play_episode(env, env.make_policies()["blind"],
                                  core.make_scenario(env, "ordinary", fam, 0, "w"))


if __name__ == "__main__":
    unittest.main()
