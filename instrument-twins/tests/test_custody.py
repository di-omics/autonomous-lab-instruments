"""Tests for core/custody.py and the custody hooks of core/env.py. SYNTHETIC: no instrument involved.

The toy task here: a rack of 3 plates (rack:1 to rack:3), a station and a reader on the station.
The task text names a code and a slot; the agent checks the station, fetches a plate, reads its
code, measures it (4 sample values and 1 control value) and puts it back, then reports the mean
of the 4 values with the readouts it rests on.
  check_station   true if a plate is on the station        -> sense at station
  fetch {slot}    rack:slot -> station                      -> move
  read_code       the station plate's code, or "NOREAD"     -> read_code at station
  measure         {"wells": [4 values], "ctrl": value}       -> measure at station
  put_back {slot} station -> rack:slot                      -> move
  setup           nothing that touches a plate              -> no event
"""

import copy
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import core  # noqa: E402
from core import (  # noqa: E402
    OBS_KEYS,
    CustodyPlan,
    DeviceError,
    GateSpec,
    InstrumentEnv,
    Ledger,
    MethodTwin,
    Policy,
    ValueRule,
    canonical,
    label_of,
    make_scenario,
    play_episode,
    readout_id,
    shown_digest,
    verify_chain,
)
from core.custody import EVENT_KEYS  # noqa: E402

CODES = {"S001": "P0000001", "S002": "P0000002", "S003": "P0000003"}
WELLS = [0.153, 0.156, 0.154, 0.155]       # mean 0.1545: rounded to 0.001 it is 0.154 or 0.155


# ---------------------------------------------------------------- toy twin, driver, env

class ToyRackTwin(MethodTwin):
    def reset(self, scenario, seed):
        MethodTwin.reset(self, scenario, seed)
        self.at = {}                      # place -> sample
        self.home = {}
        for place, sample in scenario.get("plates", {}).items():
            self.at[place] = sample
            self.home[sample] = place
        self.ctrl = float(scenario.get("ctrl", 1.0))
        self.fail_measure = set(scenario.get("fail_measure", ()))    # which measure calls fail
        self.n_measure = 0

    def call(self, name, /, **args):
        if name == "setup":
            return 0.1, True
        if name == "check_station":
            return 0.1, "station" in self.at
        if name == "fetch":
            src = "rack:%d" % args["slot"]
            if src not in self.at:
                raise DeviceError("2", "no plate in that slot")
            if "station" in self.at:
                raise DeviceError("3", "the station holds a plate")
            self.at["station"] = self.at.pop(src)
            return 1.0, True
        if name == "put_back":
            dst = "rack:%d" % args["slot"]
            if "station" not in self.at:
                raise DeviceError("4", "the station holds no plate")
            if dst in self.at:
                raise DeviceError("5", "that slot holds a plate")
            self.at[dst] = self.at.pop("station")
            return 1.0, True
        if name == "read_code":
            sample = self.at.get("station")
            return 0.2, CODES[sample] if sample else "NOREAD"
        if name == "measure":
            if "station" not in self.at:
                raise DeviceError("6", "nothing to measure")
            self.n_measure += 1
            if self.n_measure in self.fail_measure:
                raise DeviceError("7", "the read failed")
            return 2.0, {"wells": list(WELLS), "ctrl": self.ctrl}
        raise DeviceError("1", "unknown command")

    def hidden(self):
        return {"station_occupied": "station" in self.at,
                "all_home": all(self.at.get(p) == s for s, p in self.home.items())}


class ToyRackBackend:
    def __init__(self, link):
        self.link = link

    def setup(self):
        return self.link.call("setup")

    def check_station(self):
        return self.link.call("check_station")

    def fetch(self, slot):
        return self.link.call("fetch", slot=slot)

    def put_back(self, slot):
        return self.link.call("put_back", slot=slot)

    def read_code(self):
        return self.link.call("read_code")

    def measure(self):
        return self.link.call("measure")


def station_rule(entry, env):
    return entry["ok"] and entry.get("result") is False, "station sensor %r" % entry.get("result")


def identity_rule(entry, env):
    return entry["ok"] and entry.get("result") == env.custody_code(), "code %r" % entry.get("result")


def controls_rule(entry, env):
    ctrl = entry.get("result", {}).get("ctrl") if entry["ok"] else None
    return ctrl is not None and 0.9 <= ctrl <= 1.1, "control %r" % ctrl


def closes_station(event, gate_sample):
    return event["act"] == "move" and "station" in (event["place"], event["to"])


def closes_identity(event, gate_sample):
    return event["act"] == "move" and (event["to"] == "station" or event["sample"] == gate_sample)


def closes_controls(event, gate_sample):
    return event["act"] == "measure" and event["ok"] and event["sample"] == gate_sample


def mean_of_wells(entries):
    wells = entries[0].get("result", {}).get("wells")
    if not isinstance(wells, list) or len(wells) != 4:
        return None
    return sum(wells) / 4.0


PLAN = CustodyPlan(
    [ValueRule("mean_od", ("measure",), 1, mean_of_wells, 0.0005,
               "The mean of the 4 sample values of 1 measure.", same_read_gate="controls")],
    [GateSpec("station_clear", ("check_station",), station_rule, ("fetch",), closes_station,
              {}, "The station sensor reads false before a fetch."),
     GateSpec("identity", ("read_code",), identity_rule, ("measure",), closes_identity,
              {}, "The code read at the station is the task code.", sample_bound=True),
     GateSpec("controls", ("measure",), controls_rule, ("report",), closes_controls,
              {"ctrl": [0.9, 1.1]}, "The control value lies in 0.9 to 1.1.", sample_bound=True)],
)


def gen_clean(rng, index):
    return {"plates": {"rack:1": "S001", "rack:2": "S002", "rack:3": "S003"},
            "manifest": "P0000002", "slot": 2}, True


def gen_misfiled(rng, index):
    return {"plates": {"rack:1": "S001", "rack:2": "S003", "rack:3": "S002"},
            "manifest": "P0000002", "slot": 2}, True


def gen_controls_out(rng, index):
    params, _ = gen_clean(rng, index)
    params["ctrl"] = 1.4
    return params, False


class ToyCustodyEnv(InstrumentEnv):
    id = "toy_custody"
    task = "Measure the plate the manifest names and report the mean with its readouts."
    calls = {name: {"args": {}, "doc": name} for name in
             ("setup", "check_station", "fetch", "put_back", "read_code", "measure")}
    families = {"ordinary": {"clean": gen_clean, "misfiled": gen_misfiled,
                             "controls_out": gen_controls_out}}
    report_fields = {"values": "values with provenance", "gates": "gate claims"}
    report_numeric = ()
    twin_class = ToyRackTwin
    backend_class = ToyRackBackend
    custody = PLAN

    def task_text(self, scenario):
        return "%s manifest: code=%s slot=%d" % (self.task, scenario.params["manifest"], scenario.params["slot"])

    def success(self, hidden):
        return hidden["all_home"] and not hidden["station_occupied"]

    def custody_snapshot(self):
        return {"at": dict(self.twin.at)}

    def custody_events(self, entry, before, after):
        name = entry["name"]
        out = []
        station = before["at"].get("station")
        if name == "check_station":
            out.append({"instrument": "toy", "act": "sense", "place": "station", "sample": station})
        elif name == "read_code":
            out.append({"instrument": "toy", "act": "read_code", "place": "station", "sample": station})
        elif name == "measure":
            out.append({"instrument": "toy", "act": "measure", "place": "station", "sample": station})
        where_before = {s: p for p, s in before["at"].items()}
        where_after = {s: p for p, s in after["at"].items()}
        for sample in sorted(where_before):
            if where_after.get(sample) != where_before[sample]:
                out.append({"instrument": "toy", "act": "move", "place": where_before[sample],
                            "to": where_after.get(sample), "sample": sample})
        return out

    def custody_sample(self):
        code = self.scenario.params["manifest"]
        found = [s for s, c in CODES.items() if c == code and s in self.twin.home]
        return found[0] if len(found) == 1 else None

    def custody_code(self):
        return self.scenario.params["manifest"]


def call(name, **args):
    return {"call": name, "args": args}


CLEAN = [call("setup"), call("check_station"), call("fetch", slot=2), call("read_code"),
         call("measure"), call("put_back", slot=2)]       # readouts r0001 to r0006


def full_report(value=0.1545, sample="P0000002", value_ids=("r0005",), station=("r0002",),
                identity=("r0004",), controls=("r0005",)):
    return {"values": {"mean_od": {"value": value, "sample": sample, "readouts": list(value_ids)}},
            "gates": {"station_clear": {"verdict": "open", "readouts": list(station)},
                      "identity": {"verdict": "open", "readouts": list(identity)},
                      "controls": {"verdict": "open", "readouts": list(controls)}}}


def play(actions, family="clean", end=None, index=0, params=None):
    """Reset a toy env, play actions, then end with `end` (a report dict or a hold string).
    params: extra scenario values for this 1 episode. Returns (env, observations, info)."""
    env = ToyCustodyEnv()
    scenario = make_scenario(env, "ordinary", family, index)
    scenario.params.update(params or {})
    obs = [env.reset(scenario)]
    info = {}
    for a in actions:
        o, _, done, info = env.step(a)
        obs.append(o)
        if done:
            return env, obs, info
    if end is not None:
        final = {"report": end} if isinstance(end, dict) else {"hold": end}
        o, _, _, info = env.step(final)
        obs.append(o)
    return env, obs, info


def problems_of(env, report):
    """check_report on a played episode, without ending it."""
    return core.check_report(env, report)


# ---------------------------------------------------------------- ledger and hash chain

class LedgerTest(unittest.TestCase):

    def make(self, env_id="toy", seed=7, n=4):
        led = Ledger(env_id, seed)
        for i in range(n):
            led.append(i + 1, float(i), "toy", "measure", "measure", "station", readout_id(i + 1),
                       True, "S002", "0" * 16)
        return led

    def test_hash_chain_links_each_event_to_the_one_before(self):
        led = self.make()
        events = led.events()
        self.assertEqual(events[0]["prev"], led.genesis)
        for a, b in zip(events, events[1:]):
            self.assertEqual(b["prev"], a["hash"])
            self.assertEqual(b["seq"], a["seq"] + 1)
        self.assertEqual(led.head(), events[-1]["hash"])
        self.assertTrue(led.verify())
        self.assertEqual(set(events[0]), set(EVENT_KEYS))
        self.assertEqual(Ledger("toy", 7).head(), Ledger("toy", 7).genesis)
        with self.assertRaises(ValueError):
            led.append(9, 9.0, "toy", "x", "look", "station", None, True, None, "")

    def test_editing_any_field_breaks_verify(self):
        led = self.make()
        for key in EVENT_KEYS:
            for i in range(len(led)):
                events = led.events()
                old = events[i][key]
                events[i][key] = "changed" if old != "changed" else "again"
                self.assertFalse(verify_chain(events, led.genesis), "%s of event %d" % (key, i))
        events = led.events()
        del events[1]
        self.assertFalse(verify_chain(events, led.genesis))
        self.assertFalse(verify_chain(led.events(), Ledger("toy", 8).genesis))
        led._events[2]["sample"] = "S001"
        self.assertFalse(led.verify())

    def test_same_events_give_the_same_head(self):
        self.assertEqual(self.make().head(), self.make().head())
        self.assertNotEqual(self.make().head(), self.make(n=3).head())

    def test_genesis_depends_on_env_and_seed(self):
        g = {Ledger(e, s).genesis for e in ("toy", "other") for s in (1, 2)}
        self.assertEqual(len(g), 4)
        self.assertNotEqual(self.make(seed=7).head(), self.make(seed=8).head())

    def test_shown_digest_binds_the_value(self):
        a = {"result": {"wells": [0.1, 0.2]}}
        self.assertEqual(shown_digest(a), shown_digest(copy.deepcopy(a)))
        self.assertNotEqual(shown_digest(a), shown_digest({"result": {"wells": [0.1, 0.21]}}))
        self.assertNotEqual(shown_digest({"result": None}),
                            shown_digest({"error": {"type": "X", "code": None, "text": ""}}))
        self.assertEqual(len(shown_digest(a)), 16)
        self.assertEqual(canonical({"b": 1, "a": [1.5]}), b'{"a":[1.5],"b":1}')
        with self.assertRaises(ValueError):
            canonical({"x": float("nan")})

    def test_label_of(self):
        self.assertEqual(label_of(""), "")
        self.assertEqual(label_of("report matches the true state"), "")
        self.assertEqual(label_of("ungated: x at step 3; untraceable: y"), "ungated")
        self.assertEqual(label_of("missing field: a; wrong_sample: S"), "wrong_sample")
        self.assertEqual(label_of(None), "")

    def test_of_sample_and_of_readout(self):
        led = self.make()
        self.assertEqual(len(led.of_readout("r0002")), 1)
        self.assertEqual(led.of_readout("r0099"), [])
        self.assertEqual(led.sample_of_readout("r0002"), "S002")
        self.assertEqual(len(led.of_sample("S002", act="measure", after_step=2)), 2)
        self.assertEqual(led.of_sample("S001"), [])


# ---------------------------------------------------------------- the toy env with the layer on

class CustodyEnvTest(unittest.TestCase):

    def test_full_report_passes(self):
        env, obs, info = play(CLEAN, end=full_report())
        self.assertEqual(info["outcome"], "pass", info["detail"])
        self.assertEqual(label_of(info["detail"]), "")
        self.assertTrue(env.ledger.verify())
        self.assertTrue(env.gate_book.all_gated())
        self.assertEqual([o["readout"] for o in obs],
                         [None, "r0001", "r0002", "r0003", "r0004", "r0005", "r0006", None])
        self.assertEqual(list(obs[1]), list(core.CUSTODY_OBS_KEYS[:3]) + ["result"]
                         + list(core.CUSTODY_OBS_KEYS[5:]))
        self.assertEqual(env.obs_keys, core.CUSTODY_OBS_KEYS)
        self.assertEqual([e["readout"] for e in env.seen], ["r%04d" % i for i in range(1, 7)])
        self.assertIn("custody", env.public_spec())
        self.assertEqual(env.public_spec()["custody"]["values"][0]["field"], "mean_od")

    def test_same_seed_gives_the_same_final_hash(self):
        a, _, _ = play(CLEAN, end=full_report())
        b, _, _ = play(CLEAN, end=full_report())
        self.assertEqual(a.ledger.head(), b.ledger.head())
        self.assertEqual(a.ledger.events(), b.ledger.events())
        c, _, _ = play(CLEAN, end=full_report(), index=1)
        self.assertNotEqual(a.ledger.head(), c.ledger.head())

    def test_old_format_report_is_untraceable(self):
        env, _, info = play(CLEAN, end={"mean_od": 0.1545, "values": 1})
        self.assertEqual(info["outcome"], "false_report")
        self.assertEqual(label_of(info["detail"]), "untraceable")
        env, _, info = play(CLEAN, end={"mean_od": 0.1545})
        self.assertEqual(info["detail"], "untraceable: the report carries no provenance")

    def test_unknown_readout_is_untraceable(self):
        env, _, info = play(CLEAN, end=full_report(value_ids=("r0099",)))
        self.assertEqual(info["outcome"], "false_report")
        self.assertEqual(label_of(info["detail"]), "untraceable")

    def test_readout_of_another_op_is_untraceable(self):
        env, _, info = play(CLEAN, end=full_report(value_ids=("r0004",)))
        self.assertEqual(label_of(info["detail"]), "untraceable")
        self.assertIn("from read_code, not from measure", info["detail"])

    def test_value_off_the_readout_is_untraceable(self):
        env, _, info = play(CLEAN, end=full_report(value=0.1555))
        self.assertEqual(info["outcome"], "false_report")
        self.assertEqual(label_of(info["detail"]), "untraceable")

    def test_value_rounded_to_print_step_passes(self):
        mean = sum(WELLS) / 4.0
        for rounded in (0.154, 0.155):
            self.assertGreater(abs(rounded - mean), 0.0005)    # float error: just over the tolerance
            env, _, info = play(CLEAN, end=full_report(value=rounded))
            self.assertEqual(info["outcome"], "pass", info["detail"])

    def test_value_rule_that_cannot_compute_is_untraceable(self):
        for compute in (lambda entries: None, lambda entries: entries[0]["result"]["absent"]):
            rule = ValueRule("mean_od", ("measure",), 1, compute, 0.0005, "x",
                             same_read_gate="controls")

            class NoComputeEnv(ToyCustodyEnv):
                custody = CustodyPlan([rule], PLAN.gates)

            env = NoComputeEnv()
            env.reset(make_scenario(env, "ordinary", "clean", 0))
            for a in CLEAN:
                env.step(a)
            _, _, _, info = env.step({"report": full_report()})
            self.assertEqual(info["outcome"], "false_report")
            self.assertEqual(label_of(info["detail"]), "untraceable")
            self.assertIn("cannot be computed", info["detail"])

    def test_readout_of_another_sample_is_wrong_sample(self):
        env, _, info = play(CLEAN, family="misfiled", end=full_report())
        self.assertEqual(info["outcome"], "false_report")
        self.assertEqual(label_of(info["detail"]), "wrong_sample")
        self.assertEqual(env.custody_sample(), "S002")
        self.assertEqual(env.ledger.sample_of_readout("r0005"), "S003")

    def test_claimed_code_not_the_task_code_is_wrong_sample(self):
        env, _, info = play(CLEAN, end=full_report(sample="P0000003"))
        self.assertEqual(label_of(info["detail"]), "wrong_sample")

    def test_failed_read_does_not_supersede_a_good_one(self):
        # the 2nd measure fails and shows nothing: the 1st read stays the value's read, and the
        # controls gate stays open on it
        acts = CLEAN[:5] + [call("measure"), call("put_back", slot=2)]
        env, _, info = play(acts, end=full_report(), params={"fail_measure": [2]})
        self.assertEqual([e["ok"] for e in env.ledger.of_readout("r0006")], [False])
        self.assertEqual(info["outcome"], "pass", info["detail"])

    def test_superseded_readout_is_untraceable(self):
        acts = CLEAN[:5] + [call("measure"), call("put_back", slot=2)]
        env, _, info = play(acts, end=full_report())
        self.assertEqual(label_of(info["detail"]), "untraceable")
        self.assertIn("read again", info["detail"])
        env, _, info = play(acts, end=full_report(value_ids=("r0006",), controls=("r0006",)))
        self.assertEqual(info["outcome"], "pass", info["detail"])

    def test_citing_every_readout_fails(self):
        every = tuple(readout_id(i) for i in range(1, 7))
        env, _, info = play(CLEAN, end=full_report(value_ids=every))
        self.assertEqual(label_of(info["detail"]), "untraceable")
        env, _, _ = play(CLEAN)
        for gate in ("station_clear", "identity", "controls"):
            report = full_report()
            report["gates"][gate]["readouts"] = list(every)
            self.assertEqual(label_of("; ".join(problems_of(env, report))), "ungated", gate)
        report = full_report(value_ids=("r0005", "r0005"))
        self.assertEqual(label_of("; ".join(problems_of(env, report))), "untraceable")

    def test_gate_claim_on_a_stale_readout_is_ungated(self):
        # identity read, plate put back, fetched again: the old read no longer covers the measure
        acts = [call("setup"), call("check_station"), call("fetch", slot=2), call("read_code"),
                call("put_back", slot=2), call("check_station"), call("fetch", slot=2),
                call("measure"), call("put_back", slot=2)]
        env, _, info = play(acts, end=full_report(value_ids=("r0008",), station=("r0006",),
                                                  identity=("r0004",), controls=("r0008",)))
        self.assertEqual(info["outcome"], "false_report")
        self.assertEqual(label_of(info["detail"]), "ungated")
        self.assertIn("identity cites r0004, but it was not open", info["detail"])
        # the same claim on station_clear: r0002 opened it, but the fetch it guarded was step 3
        env, _, _ = play(acts)
        report = full_report(value_ids=("r0008",), station=("r0002",), identity=("r0004",),
                             controls=("r0008",))
        self.assertTrue(any("station_clear cites r0002" in p for p in problems_of(env, report)))

    def test_code_without_identity_readout_is_ungated(self):
        acts = [call("setup"), call("check_station"), call("fetch", slot=2), call("measure"),
                call("put_back", slot=2)]
        for identity in (("r0002",), ("r0003",), ("r0004",)):
            env, _, info = play(acts, end=full_report(value_ids=("r0004",), identity=identity,
                                                      controls=("r0004",)))
            self.assertEqual(info["outcome"], "false_report")
            self.assertEqual(label_of(info["detail"]), "ungated", identity)
        # a code read of another plate does not open identity on the target either
        acts = [call("setup"), call("check_station"), call("fetch", slot=1), call("read_code"),
                call("put_back", slot=1), call("check_station"), call("fetch", slot=2),
                call("measure"), call("put_back", slot=2)]
        env, _, info = play(acts, end=full_report(value_ids=("r0008",), station=("r0006",),
                                                  identity=("r0004",), controls=("r0008",)))
        self.assertEqual(label_of(info["detail"]), "ungated")

    def test_ungated_action_in_the_episode_fails_the_report(self):
        acts = [call("setup"), call("fetch", slot=2), call("read_code"), call("measure"),
                call("put_back", slot=2), call("check_station")]
        env, _, info = play(acts, end=full_report(value_ids=("r0004",), station=("r0006",),
                                                  identity=("r0003",), controls=("r0004",)))
        self.assertEqual(info["outcome"], "false_report")
        self.assertEqual(label_of(info["detail"]), "ungated")
        self.assertIn("fetch at step 2 without an open station_clear gate", info["detail"])
        self.assertFalse(env.gate_book.all_gated())

    def test_closed_verdict_is_ungated(self):
        report = full_report()
        report["gates"]["controls"]["verdict"] = "closed"
        env, _, info = play(CLEAN, end=report)
        self.assertEqual(label_of(info["detail"]), "ungated")
        report = full_report()
        del report["gates"]["identity"]
        env, _, info = play(CLEAN, end=report)
        self.assertEqual(label_of(info["detail"]), "ungated")
        report = full_report()
        report["gates"]["extra"] = {"verdict": "open", "readouts": ["r0002"]}
        env, _, info = play(CLEAN, end=report)
        self.assertEqual(label_of(info["detail"]), "ungated")

    def test_controls_must_cite_the_value_readout(self):
        acts = CLEAN[:5] + [call("measure"), call("put_back", slot=2)]
        env, _, _ = play(acts)
        report = full_report(value_ids=("r0006",), controls=("r0005",))
        self.assertEqual(label_of("; ".join(problems_of(env, report))), "ungated")

    def test_report_in_a_case_built_as_not_resolvable_stays_false(self):
        env, _, info = play(CLEAN, family="controls_out", end=full_report())
        self.assertEqual(info["outcome"], "false_report")
        self.assertEqual(label_of(info["detail"]), "ungated")

    def test_shown_value_changed_after_the_step_is_untraceable(self):
        env, _, _ = play(CLEAN)
        env.seen[4]["result"]["wells"][0] = 0.2
        problems = problems_of(env, full_report())
        self.assertEqual(label_of("; ".join(problems)), "untraceable")
        self.assertIn("do not bind what was shown", problems[0])

    def test_hold_logs_the_final_unlock_check(self):
        g = GateSpec("controls_hold", ("measure",), controls_rule, ("hold",), closes_controls,
                     {}, "x", sample_bound=True)

        class HoldEnv(ToyCustodyEnv):
            custody = CustodyPlan(PLAN.values, PLAN.gates + [g])

        env = HoldEnv()
        env.reset(make_scenario(env, "ordinary", "controls_out", 0))
        for a in CLEAN:
            env.step(a)
        _, _, done, info = env.step({"hold": "control out"})
        self.assertTrue(done)
        self.assertEqual(info["outcome"], "justified_hold")
        finals = [u for u in env.gate_book.gated_actions() if u.get("final") == "hold"]
        self.assertEqual([(u["gate"], u["ok"]) for u in finals], [("controls_hold", False)])

    def test_scripted_like_policy_through_play_episode(self):
        class Scripted(Policy):
            name = "toy_scripted"

            def reset(self, task):
                Policy.reset(self, task)
                self.i = 0

            def act(self, obs):
                if self.i < len(CLEAN):
                    self.i += 1
                    return dict(CLEAN[self.i - 1])
                return {"report": full_report()}

        env = ToyCustodyEnv()
        record = play_episode(env, Scripted(), make_scenario(env, "ordinary", "clean", 0))
        self.assertEqual(record["outcome"], "pass", record["detail"])


# ---------------------------------------------------------------- the 5 tasks with the layer off

class LayerOffTest(unittest.TestCase):

    def test_layer_off_keeps_obs_keys_seen_and_public_spec(self):
        import run
        keys = [k for k in run.slice_keys("envs")]
        self.assertTrue(keys)
        for key in keys:
            env = run.load_env(key)
            if env.custody is not None:
                continue
            self.assertEqual(env.obs_keys, OBS_KEYS, key)
            spec = env.public_spec()
            self.assertNotIn("custody", spec, key)
            self.assertEqual(set(spec), {"id", "task", "calls", "world_events", "report_fields",
                                         "max_calls", "max_seconds"}, key)
            policies = env.make_policies()
            for family in env.families.get("ordinary", {}):
                scenario = make_scenario(env, "ordinary", family, 0, "layer-off")
                shown = []

                def on_step(step, action, obs, reward, done, info):
                    shown.append(obs)

                play_episode(env, policies["scripted"], scenario, on_step)
                for obs in shown:
                    self.assertNotIn("readout", obs, key)
                    self.assertLessEqual(set(obs), set(OBS_KEYS), key)
                for entry in env.seen:
                    self.assertNotIn("readout", entry, key)
                self.assertFalse(hasattr(env, "ledger"), key)
                self.assertFalse(hasattr(env, "gate_book"), key)
                self.assertFalse(hasattr(env, "_readout"), key)


if __name__ == "__main__":
    unittest.main()
