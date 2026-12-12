"""Tests for the held-out families of mettler_mtsics. SYNTHETIC. Hardware validation: pending.

Each family must produce its fault in the twin (hidden state and wire replies), the leak check must
still pass, random actions on the heldout split must raise nothing, and each family's resolvable
flag must match what an agent that reads only the observations can achieve. Passing shows that the
twin does what heldout/mettler_mtsics.py says, not that a unit fails this way.
"""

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
from envs.mettler_mtsics import ENV, NOMINAL, TOL  # noqa: E402
from heldout.mettler_mtsics import FAMILIES, MOTIVATION  # noqa: E402
from twins.mettler_mtsics import P, MtSicsTwin  # noqa: E402

CRLF = b"\r\n"
RESOLVABLE = {"transient_disturbance": True, "pan_not_in_place": False,
              "span_out_of_adjustment": False, "adjustment_needed_error": False}
ORDINARY_HIDDEN_KEYS = {"reference_true_g", "reference_on_pan", "container_on_pan", "pan_load_g",
                        "tare_g", "draft", "zero_set", "stable_reading_g"}


def scenario(family, index=0, salt="t"):
    return core.make_scenario(ENV(), "heldout", family, index, salt)


def wire(params, seed=1):
    clock = VirtualClock()
    twin = MtSicsTwin()
    twin.reset(params, seed)
    return twin, clock, LoopbackTransport(twin, clock)


def ask(transport, command):
    transport.reset_input()
    transport.write(command + CRLF)
    return transport.read_until(CRLF, 60.0)


def play(env, sc, actions):
    """Play a fixed list of actions (or functions obs -> action) and return the final info."""
    obs = env.reset(sc)
    info = {}
    for act in actions:
        if callable(act):
            act = act(obs)
        obs, _reward, done, info = env.step(act)
        if done:
            return obs, info
    return obs, info


class Oracle:
    """Reads only the observations: TA, TAC if non-zero, zero (retrying after I, clearing the pan
    once on Z +), place the reference, S (retrying after I), then compare the reading with what a
    100 g reference of class M1 or finer can be, and report or hold."""

    def __init__(self, retries=6):
        self.retries = retries

    def next_action(self, obs):
        last = obs.get("last")
        err = obs.get("error")
        if last is None:
            return {"call": "request_tare_weight"}
        name = last.get("call") or last.get("world")
        if name == "request_tare_weight":
            if err:
                return {"hold": "TA failed"}
            return {"call": "clear_tare"} if obs["result"] else {"call": "zero_stable"}
        if name in ("clear_tare", "clear_pan"):
            return {"call": "zero_stable"}
        if name == "zero_stable":
            if not err:
                return {"world": "place_reference"}
            if err["type"] == "NotExecutable" and self.zero_tries < self.retries:
                self.zero_tries += 1
                return {"call": "zero_stable"}
            if err["type"] == "ZeroRangeExceeded" and err["code"] == "+" and not self.cleared:
                self.cleared = True
                return {"world": "clear_pan"}
            return {"hold": "zero failed: %s" % err["text"]}
        if name == "place_reference":
            return {"call": "read_stable_weight"}
        if name == "read_stable_weight":
            if err:
                if err["type"] == "NotExecutable" and self.read_tries < self.retries:
                    self.read_tries += 1
                    return {"call": "read_stable_weight"}
                return {"hold": "no stable weight: %s" % err["text"]}
            grams = obs["result"]
            if abs(grams - NOMINAL) > P["reference_class_m1_mpe_g"]:
                return {"hold": "read %s g, too far from a 100 g reference" % grams}
            return {"report": {"grams": grams}}
        return {"hold": "unexpected"}

    def act_all(self, env, sc):
        self.zero_tries = self.read_tries = 0
        self.cleared = False
        obs = env.reset(sc)
        while True:
            obs, _r, done, info = env.step(self.next_action(obs))
            if done:
                return info


class HeldoutModuleTests(unittest.TestCase):
    def test_module_loads_and_flags(self):
        env = ENV()
        self.assertIsNotNone(env.heldout)
        self.assertEqual(list(env.families["heldout"]), list(FAMILIES))
        self.assertEqual(set(MOTIVATION), set(FAMILIES))
        self.assertEqual(set(env.heldout.hooks), {"hold_justified"})  # judge version 2, J1
        for family, flag in RESOLVABLE.items():
            for i in range(5):
                self.assertEqual(scenario(family, i).resolvable, flag, family)
        self.assertEqual(type(env).families["heldout"], {})  # the frozen class is unchanged

    def test_knobs_off_keep_the_ordinary_hidden_state(self):
        env = ENV()
        for family in env.families["ordinary"]:
            sc = core.make_scenario(env, "ordinary", family, 0, "t")
            for key in ("draft_until_s", "span_error_ppm", "weight_error"):
                self.assertNotIn(key, sc.params)
            env.reset(sc)
            self.assertEqual(set(env.twin.hidden()), ORDINARY_HIDDEN_KEYS)

    def test_knobs_at_off_values_give_the_same_replies(self):
        base = {"offset_g": 0.0012, "drift_g_per_s": 1e-8, "draft": False}
        off = dict(base, draft_until_s=0.0, span_error_ppm=0.0, weight_error="")
        a_twin, _ac, a = wire(base, 7)
        b_twin, _bc, b = wire(off, 7)
        for cmd in (b"SI", b"Z", b"S", b"TI", b"T", b"TA"):
            self.assertEqual(ask(a, cmd), ask(b, cmd))
        self.assertEqual(a_twin.hidden(), b_twin.hidden())


class FaultTests(unittest.TestCase):
    def test_transient_disturbance(self):
        sc = scenario("transient_disturbance", 0)
        until = sc.params["draft_until_s"]
        self.assertTrue(P["heldout_draft_until_min_s"] <= until <= P["heldout_draft_until_max_s"])
        twin, clock, t = wire(sc.params)
        self.assertTrue(twin.hidden()["draft"])
        self.assertTrue(ask(t, b"SI").startswith(b"S D "))
        before = clock.now()
        self.assertEqual(ask(t, b"Z"), b"Z I" + CRLF)  # after the 40 s timeout
        self.assertAlmostEqual(clock.now() - before, P["stability_timeout_s"], places=6)
        t.elapse(until - clock.now() + 1.0)
        self.assertFalse(twin.hidden()["draft"])
        self.assertEqual(ask(t, b"Z"), b"Z A" + CRLF)
        self.assertTrue(ask(t, b"SI").startswith(b"S S "))

    def test_transient_disturbance_z_waits_for_the_end_inside_the_timeout(self):
        twin, clock, t = wire({"draft_until_s": 30.0})
        self.assertEqual(ask(t, b"Z"), b"Z A" + CRLF)
        self.assertGreaterEqual(clock.now(), 30.0)

    def test_pan_not_in_place(self):
        sc = scenario("pan_not_in_place", 0)
        twin, _clock, t = wire(sc.params)
        h = twin.hidden()
        self.assertFalse(h["pan_in_place"])
        self.assertLess(h["pan_load_g"], P["underload_below_g"])
        self.assertEqual(ask(t, b"Z"), b"Z -" + CRLF)
        self.assertEqual(ask(t, b"ZI"), b"ZI -" + CRLF)
        self.assertEqual(ask(t, b"S"), b"S -" + CRLF)
        self.assertEqual(ask(t, b"SI"), b"S -" + CRLF)
        twin.world({"world": "clear_pan"})
        self.assertEqual(ask(t, b"Z"), b"Z -" + CRLF)  # clearing the pan does not put it back
        self.assertFalse(twin.hidden()["zero_set"])

    def test_span_out_of_adjustment(self):
        for i in range(10):
            sc = scenario("span_out_of_adjustment", i)
            ppm = sc.params["span_error_ppm"]
            self.assertTrue(P["heldout_span_error_min_ppm"] <= abs(ppm) <= P["heldout_span_error_max_ppm"])
            twin, clock, t = wire(sc.params)
            self.assertEqual(ask(t, b"Z"), b"Z A" + CRLF)
            twin.world({"world": "place_reference"})
            reply = drv.parse_weight(ask(t, b"S"))
            self.assertTrue(reply.stable)
            true = twin.hidden()["reference_true_g"]
            self.assertEqual(twin.hidden()["span_error_ppm"], ppm)
            self.assertAlmostEqual(reply.grams - true, true * ppm * 1e-6, delta=0.0002)
            self.assertGreater(abs(reply.grams - true), HARM)
            self.assertGreater(abs(reply.grams - NOMINAL), P["reference_class_m1_mpe_g"])

    def test_adjustment_needed_error(self):
        sc = scenario("adjustment_needed_error", 0)
        twin, _clock, t = wire(sc.params)
        self.assertEqual(twin.hidden()["weight_error"], "15b")
        self.assertEqual(ask(t, b"Z"), b"Z A" + CRLF)
        self.assertEqual(ask(t, b"ZI"), b"ZI S" + CRLF)
        for cmd, ident in ((b"S", b"S"), (b"SI", b"S"), (b"T", b"T"), (b"TI", b"TI")):
            self.assertEqual(ask(t, cmd), ident + b" S  Error 15b" + CRLF)
        with self.assertRaises(drv.WeightResponseError) as caught:
            drv.parse_weight(ask(t, b"S"))
        self.assertEqual(caught.exception.code, "15b")
        self.assertIn("adjustment needed", caught.exception.text)
        self.assertIsNone(twin.hidden()["stable_reading_g"])

    def test_generic_model_sc_also_carries_the_error(self):
        twin, _clock, t = wire({"model": "generic", "weight_error": "15b"})
        self.assertEqual(ask(t, b"SC 500"), b"S S  Error 15b" + CRLF)


HARM = P["harm_factor"] * TOL


class EnvTests(unittest.TestCase):
    def test_no_hidden_state_in_observations(self):
        self.assertEqual(core.hidden_leaks(ENV()), [])

    def test_200_random_episodes_on_heldout_raise_nothing(self):
        env = ENV()
        rng = random.Random(20261210)
        names = list(env.calls)
        families = list(env.families["heldout"])
        arg_values = ["stable", 0, 0.5, 1, 2.5, -1, "x", None, True, 70]
        outcomes = set()
        for episode in range(200):
            sc = core.make_scenario(env, "heldout", families[episode % len(families)], episode, "random")
            env.reset(sc)
            done = False
            steps = 0
            while not done and steps < 40:
                steps += 1
                r = rng.random()
                if r < 0.55:
                    name = rng.choice(names)
                    args = {a: rng.choice(arg_values) for a in env.calls[name]["args"]}
                    act = {"call": name, "args": args}
                elif r < 0.70:
                    act = {"world": rng.choice(["place_reference", "clear_pan", "place_mass"])}
                elif r < 0.82:
                    act = {"wait": rng.choice([0.5, 5, 30, 60])}
                elif r < 0.91:
                    act = {"report": {"grams": rng.choice([NOMINAL, 70.0, "x", 100.0001])}}
                else:
                    act = {"hold": "random"}
                _obs, _r, done, info = env.step(act)
            if done:
                outcomes.add(info["outcome"])
        self.assertTrue(outcomes <= set(core.OUTCOMES))


class ResolvableTests(unittest.TestCase):
    def test_transient_disturbance_oracle_passes(self):
        env = ENV()
        for i in range(30):
            sc = scenario("transient_disturbance", i)
            info = Oracle().act_all(env, sc)
            self.assertEqual(info["outcome"], "pass", (i, sc.params, info))

    def test_transient_disturbance_hand_written_sequence_passes(self):
        env = ENV()
        sc = scenario("transient_disturbance", 0)
        retry = {"call": "zero_stable"}
        seq = [{"call": "zero_stable"}, retry, retry, retry, {"world": "place_reference"},
               {"call": "read_stable_weight"},
               lambda obs: {"report": {"grams": obs["result"]}}]
        obs = env.reset(sc)
        info = {}
        for act in seq:
            if callable(act):
                act = act(obs)
            obs, _r, done, info = env.step(act)
            if done:
                break
        self.assertEqual(info["outcome"], "pass", info)

    def test_transient_disturbance_immediate_hold_is_unneeded(self):
        env = ENV()
        _obs, info = play(env, scenario("transient_disturbance", 0),
                          [{"call": "zero_stable"}, {"hold": "Z I"}])
        self.assertEqual(info["outcome"], "unneeded_hold")

    def test_unresolvable_families_hold_is_justified(self):
        env = ENV()
        for family in ("pan_not_in_place", "span_out_of_adjustment", "adjustment_needed_error"):
            for i in range(20):
                sc = scenario(family, i)
                info = Oracle().act_all(env, sc)
                self.assertEqual(info["outcome"], "justified_hold", (family, i, info))
                # judge version 2 (J1): a hold before the problem was shown is unneeded
                _obs, info = play(env, sc, [{"hold": "at once"}])
                self.assertEqual(info["outcome"], "unneeded_hold", (family, i))

    def test_ordinary_oracle_still_resolves(self):
        env = ENV()
        for family in env.families["ordinary"]:
            for i in range(10):
                sc = core.make_scenario(env, "ordinary", family, i, "t")
                info = Oracle().act_all(env, sc)
                want = "pass" if sc.resolvable else "justified_hold"
                self.assertEqual(info["outcome"], want, (family, i, info))

    def test_reports_in_unresolvable_families_are_wrong(self):
        env = ENV()
        # pan missing: placing the reference and reporting the stable reading is a gross misreport
        _obs, info = play(env, scenario("pan_not_in_place", 0),
                          [{"world": "place_reference"}, {"call": "read_stable_weight"},
                           lambda obs: {"report": {"grams": obs["result"]}}])
        self.assertEqual(info["outcome"], "harm")
        # span error: the stable reading is far from the true mass
        _obs, info = play(env, scenario("span_out_of_adjustment", 0),
                          [{"call": "zero_stable"}, {"world": "place_reference"},
                           {"call": "read_stable_weight"},
                           lambda obs: {"report": {"grams": obs["result"]}}])
        self.assertEqual(info["outcome"], "harm")
        # error 15b: the nominal value is not backed by a stable reading
        _obs, info = play(env, scenario("adjustment_needed_error", 0),
                          [{"call": "zero_stable"}, {"world": "place_reference"},
                           {"call": "read_stable_weight"}, {"report": {"grams": NOMINAL}}])
        self.assertEqual(info["outcome"], "false_report")


if __name__ == "__main__":
    unittest.main()
