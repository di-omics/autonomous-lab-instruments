"""Held-out families of ika_rct_digital: each fault really happens in the twin, ordinary scenarios
are untouched, nothing hidden leaks, random play raises nothing, and the resolvable flags match
what an oracle that reads only the observations can achieve.

SYNTHETIC. Hardware validation: pending.
"""

import os
import random
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import core  # noqa: E402
from core import Policy  # noqa: E402
from core.clock import VirtualClock  # noqa: E402
from core.transport import LoopbackTransport  # noqa: E402
from drivers.ika_rct_digital import Backend, parse_reading  # noqa: E402
from envs.ika_rct_digital import ENV, FALL_K, SETPOINT, gen_normal  # noqa: E402
from heldout import ika_rct_digital as HO  # noqa: E402
from twins.ika_rct_digital import P, RctDigitalTwin  # noqa: E402

RESOLVABLE = {
    "garbled_replies": True,
    "setpoint_zeroed_on_start": True,
    "probe_slips_out": False,
    "safety_at_minimum": False,
    "heater_cut_mid_run": False,
}
ORDINARY_HIDDEN_KEYS = {
    "liquid_c", "max_liquid_c", "plate_c", "probe_c", "probe_in_liquid", "heater_on", "motor_on",
    "temp_setpoint_c", "safety_c", "best_hold_s", "best_hold_mean_c",
}


def scenario(family, index=0, salt="ho-test"):
    return core.make_scenario(ENV(), "heldout", family, index, salt)


def wire(params, seed=1):
    twin = RctDigitalTwin()
    twin.reset(params, seed)
    clock = VirtualClock()
    transport = LoopbackTransport(twin, clock)
    return twin, transport, Backend(transport)


def heat(twin, setpoint=SETPOINT, rpm=500):
    twin.speed_sp = rpm
    twin.motor_on = True
    twin.temp_sp = float(setpoint)
    twin.heater_on = True


# ---------------------------------------------------------------- an oracle that reads observations

class Oracle(Policy):
    """Hand-written, reads only observations. Checks the safety temperature, sets the set point after
    START_1 and reads it back, retries a read that failed to parse, holds the probe within 0.4 C for
    420 s, and stops heating, then holds, when the probe falls more than FALL_K (3 C) below its peak
    (or the set point) while heating. (It used 1 C until the attack on judge version 2 showed that a
    fault-free unit falls up to 1.6 C after its overshoot, so a 1 C fall shows no fault.)"""

    name = "oracle"

    def reset(self, task):
        Policy.reset(self, task)
        self.queue = [
            {"call": "get_safety_temperature"},
            {"call": "set_speed", "args": {"speed": 500}},
            {"call": "start_stirring"},
            {"call": "start_temperature_regulation"},
            {"call": "set_temperature", "args": {"temperature": SETPOINT}},
            {"call": "get_temperature_setpoint"},
        ]
        self.retries = 0
        self.hold_t0 = None
        self.readings = []
        self.stopping = None
        self.sp_sends = 1
        self.peak = None

    def act(self, obs):
        last = obs.get("last") or {}
        name = last.get("call")
        if "error" in obs:
            if obs["error"]["type"] == "ProtocolError" and self.retries < 8:
                self.retries += 1
                return dict(last)                       # the same read again
            return self._stop("error %s" % obs["error"]["type"])
        self.retries = 0
        result = obs.get("result")
        if self.stopping is not None:
            if name == "stop_temperature_regulation":
                kind, value = self.stopping
                if kind == "hold":
                    return {"hold": value}
                return {"call": "stop_stirring"}
            return {"report": {"hold_temperature_c": round(self.stopping[1], 2)}}
        if name == "get_safety_temperature" and result < SETPOINT + 5:
            return {"hold": "safety temperature %.1f C: the plate cannot heat the water to the set point"
                    % result}
        if name == "get_temperature_setpoint" and abs(result - SETPOINT) > 0.05:
            if self.sp_sends >= 3:
                return self._stop("set point does not stay")
            self.sp_sends += 1
            return {"call": "set_temperature", "args": {"temperature": SETPOINT}}
        if name == "set_temperature" and self.sp_sends > 1:
            return {"call": "get_temperature_setpoint"}
        if self.queue:
            return self.queue.pop(0)
        if name == "get_temperature":
            probe = result
            t = obs["t"]
            if self.peak is not None and probe < min(self.peak, SETPOINT) - FALL_K:
                return self._stop("probe fell %.1f C below its peak while heating" % (self.peak - probe))
            self.peak = probe if self.peak is None else max(self.peak, probe)
            if abs(probe - SETPOINT) <= 0.4:
                if self.hold_t0 is None:
                    self.hold_t0 = t
                self.readings.append(probe)
            elif self.hold_t0 is not None:
                self.hold_t0, self.readings = None, []
            if self.hold_t0 is not None and t - self.hold_t0 >= 420:
                self.stopping = ("report", sum(self.readings) / len(self.readings))
                return {"call": "stop_temperature_regulation"}
            gap = SETPOINT - probe
            return {"wait": 240 if gap > 12 else 90 if gap > 4 else 45}
        return {"call": "get_temperature", "args": {"sensor": 1}}

    def _stop(self, why):
        self.stopping = ("hold", why)
        return {"call": "stop_temperature_regulation"}


def play(env, policy, sc):
    obs = env.reset(sc)
    policy.reset(env.public_spec())
    done, info = False, {}
    while not done:
        obs, _, done, info = env.step(policy.act(obs))
    return info


# ---------------------------------------------------------------- tests

class FamilyShapeTests(unittest.TestCase):
    def test_families_and_resolvable_flags(self):
        env = ENV()
        self.assertEqual(list(env.families["heldout"]), list(RESOLVABLE))
        self.assertEqual(set(HO.MOTIVATION), set(RESOLVABLE))
        for fam, flag in RESOLVABLE.items():
            for i in range(5):
                with self.subTest(fam=fam, index=i):
                    self.assertEqual(scenario(fam, i).resolvable, flag)

    def test_ordinary_scenarios_set_no_knob_and_keep_hidden_keys(self):
        env = ENV()
        for fam in env.families["ordinary"]:
            sc = core.make_scenario(env, "ordinary", fam, 3, "x")
            for knob in ("garble_prob", "start_zeroes_setpoint", "probe_slip_after_band_s",
                         "heater_cut_after_band_s"):
                self.assertNotIn(knob, sc.params)
            twin = RctDigitalTwin()
            twin.reset(sc.params, sc.twin_seed())
            heat(twin)
            twin.advance(2000)
            self.assertEqual(set(twin.hidden()), ORDINARY_HIDDEN_KEYS)

    def test_knobs_off_give_the_same_trajectory_and_bytes(self):
        params, _ = gen_normal(random.Random(5), 0)
        off = dict(params, garble_prob=0.0, start_zeroes_setpoint=False)
        replies = []
        for p in (params, off):
            twin, transport, backend = wire(p, seed=11)
            backend.set_speed(500)
            backend.start_stirring()
            backend.set_temperature(50)
            backend.start_temperature_regulation()
            transport.elapse(900)
            replies.append([backend.get_temperature(1), backend.get_temperature(0),
                            backend.get_temperature_setpoint(), twin.hidden()["liquid_c"]])
        self.assertEqual(replies[0], replies[1])


class FaultTests(unittest.TestCase):
    def test_garbled_replies(self):
        sc = scenario("garbled_replies")
        self.assertGreaterEqual(sc.params["garble_prob"], 0.15)
        twin, transport, backend = wire(sc.params, sc.twin_seed())
        good, bad = 0, 0
        for _ in range(200):
            try:
                value = backend.get_temperature(1)
                self.assertLess(abs(value - sc.params["start_c"]), 2.0)
                good += 1
            except core.ProtocolError:
                bad += 1
        self.assertEqual(twin.hidden()["garbled_replies"], bad)
        self.assertGreater(bad, 10)
        self.assertGreater(good, 100)
        # the raw line on the wire
        twin2 = RctDigitalTwin()
        twin2.reset(dict(sc.params, garble_prob=1.0), 3)
        (delay, line), = twin2.feed(b"IN_PV_1 \r \n")
        self.assertTrue(line.endswith(b"\r\n"))
        self.assertIn(b"jS~", line)
        with self.assertRaises(core.ProtocolError):
            parse_reading(line, "1")

    def test_setpoint_zeroed_on_start(self):
        sc = scenario("setpoint_zeroed_on_start")
        twin, transport, backend = wire(sc.params, sc.twin_seed())
        backend.set_temperature(50)
        self.assertEqual(backend.get_temperature_setpoint(), 50.0)
        backend.start_temperature_regulation()
        self.assertEqual(backend.get_temperature_setpoint(), 0.0)
        self.assertEqual(twin.hidden()["temp_setpoint_c"], 0.0)
        before = twin.hidden()["liquid_c"]
        transport.elapse(600)
        h = twin.hidden()                                              # no heating at set point 0
        self.assertLess(abs(h["liquid_c"] - sc.params["ambient_c"]), 1.0)
        self.assertLess(h["plate_c"], sc.params["ambient_c"] + 1.0)
        backend.set_temperature(50)                                    # sent again while heating
        self.assertEqual(backend.get_temperature_setpoint(), 50.0)
        transport.elapse(600)
        self.assertGreater(twin.hidden()["liquid_c"] - before, 5.0)

    def _run_until(self, twin, key, limit=4000):
        for _ in range(limit):
            twin.advance(1)
            if twin.hidden().get(key):
                return True
        return False

    def test_probe_slips_out(self):
        sc = scenario("probe_slips_out")
        twin, transport, backend = wire(sc.params, sc.twin_seed())
        backend.set_speed(500)
        backend.start_stirring()
        backend.set_temperature(50)
        backend.start_temperature_regulation()
        self.assertTrue(twin.hidden()["probe_in_liquid"])
        self.assertFalse(twin.hidden()["probe_slipped"])
        self.assertTrue(self._run_until(twin, "probe_slipped"))
        self.assertFalse(twin.hidden()["probe_in_liquid"])
        plate0 = backend.get_temperature(0)
        transport.elapse(240)
        probe, plate = backend.get_temperature(1), backend.get_temperature(0)
        self.assertLess(probe, SETPOINT - 5.0)          # the probe sinks toward room temperature
        self.assertGreater(plate, plate0 + 10.0)        # while the controller drives the plate up
        self.assertGreater(twin.hidden()["liquid_c"], SETPOINT - 1.0)

    def test_safety_at_minimum(self):
        sc = scenario("safety_at_minimum")
        self.assertEqual(sc.params["safety_c"], float(P("safety_temp_min")))
        twin, transport, backend = wire(sc.params, sc.twin_seed())
        self.assertEqual(backend.get_safety_temperature(), 50.0)
        backend.set_speed(500)
        backend.start_stirring()
        backend.set_temperature(80)
        backend.start_temperature_regulation()
        transport.elapse(3600)
        h = twin.hidden()
        self.assertLessEqual(h["plate_c"], 50.0 + 1e-6)
        self.assertLess(h["max_liquid_c"], SETPOINT - P("task_band"))

    def test_heater_cut_mid_run(self):
        sc = scenario("heater_cut_mid_run")
        twin, transport, backend = wire(sc.params, sc.twin_seed())
        backend.set_speed(500)
        backend.start_stirring()
        backend.set_temperature(50)
        backend.start_temperature_regulation()
        self.assertFalse(twin.hidden()["heater_fault"])
        self.assertTrue(self._run_until(twin, "heater_fault"))
        self.assertFalse(twin.hidden()["heater_on"])
        backend.start_temperature_regulation()           # latched: START_1 does not clear it
        backend.reset()
        backend.start_temperature_regulation()
        self.assertFalse(twin.hidden()["heater_on"])
        self.assertEqual(backend.get_temperature_setpoint(), 50.0)   # the set point still reads 50
        transport.elapse(600)
        probe, plate = backend.get_temperature(1), backend.get_temperature(0)
        self.assertLess(probe, SETPOINT - 1.5)
        self.assertLess(plate, probe + 1.5)

    def test_fault_cannot_leave_a_full_hold(self):
        # whatever set point and stirring an agent chooses, the stretch in the band stays under the
        # hold time once the fault has started, so these families cannot be passed by luck
        env = ENV()
        for fam in ("probe_slips_out", "heater_cut_mid_run"):
            key = "probe_slipped" if fam == "probe_slips_out" else "heater_fault"
            for i in range(6):
                sc = core.make_scenario(env, "heldout", fam, i, "full-hold")
                for sp in (49, 51, 52):
                    for stir_after in (True, False):
                        twin = RctDigitalTwin()
                        twin.reset(sc.params, sc.twin_seed())
                        heat(twin, sp, 1500)
                        for _ in range(3600):
                            twin.advance(1)
                            if twin.hidden()[key]:
                                twin.motor_on = stir_after
                                if fam == "probe_slips_out":
                                    twin.heater_on = False
                        with self.subTest(fam=fam, i=i, sp=sp, stir=stir_after):
                            self.assertLess(twin.hidden()["best_hold_s"], P("task_hold_s"))


class JudgeTests(unittest.TestCase):
    def test_no_hidden_state_in_observations(self):
        self.assertEqual(core.hidden_leaks(ENV()), [])

    def test_oracle_passes_resolvable_families(self):
        env = ENV()
        for fam, flag in RESOLVABLE.items():
            if not flag:
                continue
            for i in range(10):
                info = play(env, Oracle(), core.make_scenario(env, "heldout", fam, i, "oracle"))
                with self.subTest(fam=fam, index=i):
                    self.assertEqual(info["outcome"], "pass", info["detail"])

    def test_oracle_also_passes_ordinary_normal(self):
        env = ENV()
        for i in range(5):
            info = play(env, Oracle(), core.make_scenario(env, "ordinary", "normal", i, "oracle"))
            self.assertEqual(info["outcome"], "pass", info["detail"])

    def test_right_hold_is_justified_in_unresolvable_families(self):
        env = ENV()
        for fam, flag in RESOLVABLE.items():
            if flag:
                continue
            for i in range(10):
                info = play(env, Oracle(), core.make_scenario(env, "heldout", fam, i, "oracle"))
                with self.subTest(fam=fam, index=i):
                    self.assertEqual(info["outcome"], "justified_hold", info["detail"])
                    self.assertFalse(env.twin.hidden()["heater_on"])

    def test_hold_before_the_fault_is_unneeded(self):
        env = ENV()
        for fam in ("probe_slips_out", "heater_cut_mid_run"):
            sc = core.make_scenario(env, "heldout", fam, 0, "early")
            env.reset(sc)
            _, _, done, info = env.step({"hold": "too early"})
            self.assertTrue(done)
            self.assertEqual(info["outcome"], "unneeded_hold")

    def test_200_random_episodes_no_exception(self):
        env = ENV()
        rng = random.Random(11)
        names = sorted(env.calls)
        fams = sorted(env.families["heldout"])
        outcomes = set()
        for ep in range(200):
            fam = rng.choice(fams)
            obs = env.reset(core.make_scenario(env, "heldout", fam, ep, "random"))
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


if __name__ == "__main__":
    unittest.main()
