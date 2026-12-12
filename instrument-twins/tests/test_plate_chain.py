"""Tests of the plate_chain task: 3 twins in 1 episode, custody and gates (SYNTHETIC; nothing
here was run on an instrument; Hardware validation: pending).

Run: python3 -I -m unittest tests.test_plate_chain
"""

import inspect
import json
import re
import unittest

from chains.link import InvalidArgument, RoutedBackend
from chains.plate_chain import TransferRefused
from core import (
    CUSTODY_OBS_KEYS,
    DETAIL_LABELS,
    baseline,
    hidden_leaks,
    label_of,
    make_scenario,
    play_episode,
    readout_id,
    verify_chain,
)
from drivers.bmg_clariostar import Backend as ReaderBackend
from drivers.cognex_dmcc import Backend as CodeReaderBackend
from drivers.liconic_stx import Backend as StoreBackend
from envs.bmg_clariostar import CHECK
from envs.plate_chain import (
    ENV,
    MANIFEST_RE,
    READ_WELLS,
    SAMPLE_WELLS,
    Scripted,
    od600_mean,
    rule_controls,
)

FAMILIES = ("clean", "misfiled_neighbor", "not_in_store", "side_label_unreadable",
            "label_mismatch", "controls_out")
NOT_RESOLVABLE = ("not_in_store", "label_mismatch", "controls_out")
BACKENDS = {"store": StoreBackend, "code_reader": CodeReaderBackend, "plate_reader": ReaderBackend}
GATE_NAMES = ("station_clear", "identity", "controls")


def new_env():
    return ENV()


def scenario(env, family, index=0, salt=""):
    return make_scenario(env, "ordinary", family, index, salt)


def manifest(sc):
    m = sc.params["manifest"]
    return m["code"], m["cassette"], m["level"]


def call(name, **args):
    action = {"call": name}
    if args:
        action["args"] = args
    return action


def world(name):
    return {"world": name, "args": {}}


def measure_action():
    return call("plate_reader.absorbance_measure", wavelengths=[600], wells=list(READ_WELLS))


class Driver:
    """Steps an env by hand and keeps each observation."""

    def __init__(self, family, index=0):
        self.env = new_env()
        self.sc = scenario(self.env, family, index)
        self.obs = [self.env.reset(self.sc)]
        self.info = {}
        self.done = False

    def step(self, action):
        obs, reward, done, info = self.env.step(action)
        self.obs.append(obs)
        self.info, self.done = info, done
        return obs

    def run(self, actions):
        return [self.step(a) for a in actions]


def good_report(code, value, rids):
    return {"values": {"od600_mean": {"value": value, "sample": code, "readouts": [rids["controls"]]}},
            "gates": {g: {"verdict": "open", "readouts": [rids[g]]} for g in GATE_NAMES}}


class Rewrite(Scripted):
    """The scripted policy with its final action rewritten by edit(action, env, policy)."""

    def __init__(self, env, edit):
        Scripted.__init__(self)
        self.env = env
        self.edit = edit

    def act(self, obs):
        action = Scripted.act(self, obs)
        if "report" in action or "hold" in action:
            return self.edit(dict(action), self.env, self)
        return action


# ---------------------------------------------------------------- 3 twins, 1 clock, 1 backend

class LinkTest(unittest.TestCase):

    def test_one_clock_moves_all_three_twins(self):
        d = Driver("clean")
        w = d.env.twin
        d.run([call("store.setup"), call("store.initialize"), call("plate_reader.drawer_open"),
               call("code_reader.set_response_mode", mode=1)])
        now = d.env.clock.now()
        self.assertGreater(now, 15.0)
        for twin in (w.store, w.code_reader, w.reader):
            self.assertAlmostEqual(twin.t, now, places=9)

    def test_wait_moves_all_three_twins(self):
        d = Driver("clean")
        w = d.env.twin
        obs = d.step({"wait": 5})
        self.assertEqual(obs["result"], {"waited": 5.0})
        self.assertIsNone(obs["readout"])
        for twin in (w.store, w.code_reader, w.reader):
            self.assertAlmostEqual(twin.t, 5.0, places=9)
        self.assertAlmostEqual(d.env.clock.now(), 5.0, places=9)

    def test_calls_route_by_instrument_prefix(self):
        d = Driver("clean")
        backend = d.env.backend
        self.assertIsInstance(backend, RoutedBackend)
        self.assertEqual(sorted(backend.instruments()), ["code_reader", "plate_reader", "store"])
        for name in ("nope.setup", "store", "store.", "store._exchange", "store.no_such_call",
                     "plate_reader.link", "store.setup.x"):
            with self.subTest(name=name):
                self.assertIsNone(getattr(backend, name, None))
        self.assertEqual(getattr(backend, "store.check_transfer_sensor").__name__, "check_transfer_sensor")
        obs = d.step(call("plate_reader.request_status"))
        self.assertEqual(set(obs["result"]), {"busy", "plate_detected", "drawer_open", "motors_enabled",
                                              "temperature_bottom", "temperature_top"})
        d.step(call("store.setup"))
        obs = d.step(call("store.check_transfer_sensor"))
        self.assertIs(obs["result"], False)
        obs = d.step(call("code_reader.get_response_mode"))
        self.assertEqual(obs["error"]["type"], "TransportTimeout")   # the reader starts silent
        obs = d.step(call("code_reader.set_response_mode", mode=1))
        self.assertEqual(obs["result"], 1)
        obs = d.step(call("store.nope"))
        self.assertEqual(obs["error"]["type"], "InvalidAction")

    def test_every_call_is_an_existing_driver_method(self):
        env = new_env()
        for name, spec in env.calls.items():
            with self.subTest(call=name):
                prefix, _, op = name.partition(".")
                self.assertIn(prefix, BACKENDS)
                self.assertFalse(op.startswith("_"))
                method = getattr(BACKENDS[prefix], op, None)
                self.assertTrue(inspect.isfunction(method), name)
                params = set(inspect.signature(method).parameters) - {"self"}
                self.assertLessEqual(set(spec["args"]), params, name)
        self.assertEqual(set(env.world_events), {"move_station_to_reader", "move_reader_to_station"})

    def test_bad_args_never_escape_step(self):
        env = new_env()
        sc = scenario(env, "clean")
        code, cassette, level = manifest(sc)
        base = {
            "store.scan_barcode": {"cassette": cassette, "level": level},
            "store.fetch_plate_to_loading_tray": {"cassette": cassette, "level": level, "read_barcode": False},
            "store.take_in_plate": {"cassette": cassette, "level": level, "read_barcode": False},
            "code_reader.set_response_mode": {"mode": 1},
            "plate_reader.absorbance_measure": {"wavelengths": [600], "wells": list(READ_WELLS),
                                                "report": "optical_density", "timeout": None},
        }
        # combinations a driver accepts as valid: a cassette or level of 2 is a real slot
        valid = {("store.scan_barcode", "cassette", "2"), ("store.scan_barcode", "level", "2"),
                 ("store.fetch_plate_to_loading_tray", "cassette", "2"),
                 ("store.fetch_plate_to_loading_tray", "level", "2")}
        bad_values = ("1", 2, 1.0, None, [])
        for name in env.calls:
            args = base.get(name, {"x": 0})
            for arg in args:
                for bad in bad_values:
                    with self.subTest(call=name, arg=arg, value=repr(bad)):
                        env.reset(sc)
                        given = dict(args)
                        given[arg] = bad
                        obs, reward, done, info = env.step({"call": name, "args": given})
                        if (name, arg, repr(bad)) in valid and "error" not in obs:
                            continue
                        self.assertIn("error", obs)
                        self.assertFalse(done)
        for event in env.world_events:
            for bad in bad_values:
                env.reset(sc)
                obs, reward, done, info = env.step({"world": event, "args": {"x": bad}})
                self.assertEqual(obs["error"]["type"], "TransferRefused")

    def test_routed_driver_value_and_type_errors_become_invalid_argument(self):
        d = Driver("clean")
        routed = getattr(d.env.backend, "code_reader.set_response_mode")
        for bad in ("1", 2, None, []):
            with self.assertRaises(InvalidArgument):
                routed(bad)
        with self.assertRaises(InvalidArgument):
            routed(1.0)     # passes the range check, then the command builder refuses a float

    def test_world_moves_check_drawer_station_and_holder(self):
        d = Driver("clean")
        code, cassette, level = manifest(d.sc)
        w = d.env.twin
        obs = d.step(world("move_station_to_reader"))
        self.assertEqual(obs["error"]["text"], "the reader drawer is closed")
        d.step(call("plate_reader.drawer_open"))
        obs = d.step(world("move_station_to_reader"))
        self.assertEqual(obs["error"]["text"], "the transfer station holds no plate")
        obs = d.step(world("move_reader_to_station"))
        self.assertEqual(obs["error"]["text"], "the plate holder holds no plate")
        d.run([call("store.setup"), call("store.initialize"),
               call("store.fetch_plate_to_loading_tray", cassette=cassette, level=level, read_barcode=False)])
        target = w.target()
        self.assertEqual(w.station_sample(), target)
        obs = d.step(world("move_station_to_reader"))
        self.assertEqual(obs["result"], {"moved": True})
        self.assertEqual(w.reader_sample(), target)
        self.assertIsNone(w.station_sample())
        self.assertEqual(w.reader.plate_id, "X")
        obs = d.step(world("move_station_to_reader"))
        self.assertIn("error", obs)
        obs = d.step(world("move_reader_to_station"))
        self.assertEqual(obs["result"], {"moved": True})
        self.assertEqual(w.station_sample(), target)
        self.assertIsNone(w.reader.plate_id)
        # a move while the store is moving is refused
        w.store.job = (1e9, lambda: None)
        with self.assertRaises(TransferRefused):
            w.world({"world": "move_station_to_reader", "args": {}})
        w.store.job = None

    def test_code_reader_sees_the_station_plate(self):
        d = Driver("clean")
        code, cassette, level = manifest(d.sc)
        d.step(call("code_reader.set_response_mode", mode=1))
        obs = d.step(call("code_reader.trigger_on"))
        self.assertEqual(obs["result"], {"data": "NOREAD", "no_read": True})
        d.run([call("store.setup"), call("store.initialize"),
               call("store.fetch_plate_to_loading_tray", cassette=cassette, level=level, read_barcode=False)])
        obs = d.step(call("code_reader.trigger_on"))
        self.assertEqual(obs["result"], {"data": code, "no_read": False})

    def test_side_unreadable_blanks_only_that_plate(self):
        d = Driver("side_label_unreadable")
        code, cassette, level = manifest(d.sc)
        w = d.env.twin
        flagged = [s for s in w.samples.values() if s["side_unreadable"]]
        self.assertEqual(len(flagged), 1)
        self.assertEqual(flagged[0]["found"], "slot:%d:%d" % (cassette, level))
        d.run([call("store.setup"), call("store.initialize"), call("code_reader.set_response_mode", mode=1)])
        obs = d.step(call("store.scan_barcode", cassette=cassette, level=level))
        self.assertEqual(obs["error"]["type"], "BarcodeNoRead")
        for lvl in (level - 1, level + 1):
            obs = d.step(call("store.scan_barcode", cassette=cassette, level=lvl))
            self.assertEqual(obs["result"], w.samples[w.found_at(cassette, lvl)]["side_code"])
        d.step(call("store.fetch_plate_to_loading_tray", cassette=cassette, level=level, read_barcode=False))
        obs = d.step(call("code_reader.trigger_on"))
        self.assertEqual(obs["result"], {"data": code, "no_read": False})


# ---------------------------------------------------------------- the ledger

class LedgerTest(unittest.TestCase):

    def test_same_seed_gives_the_same_final_hash(self):
        heads = []
        for _ in range(2):
            env = new_env()
            play_episode(env, Scripted(), scenario(env, "misfiled_neighbor", 3))
            heads.append(env.ledger.head())
            self.assertGreater(len(env.ledger), 10)
        self.assertEqual(heads[0], heads[1])
        env = new_env()
        play_episode(env, Scripted(), scenario(env, "misfiled_neighbor", 4))
        self.assertNotEqual(env.ledger.head(), heads[0])

    def test_ledger_verifies(self):
        for family in FAMILIES:
            env = new_env()
            for name, policy in env.make_policies().items():
                with self.subTest(family=family, policy=name):
                    play_episode(env, policy, scenario(env, family, 1))
                    self.assertTrue(env.ledger.verify())
        events = env.ledger.events()
        self.assertTrue(events)
        events[0]["sample"] = "S999"
        self.assertFalse(verify_chain(events, env.ledger.genesis))

    def test_events_of_a_clean_run(self):
        env = new_env()
        play_episode(env, Scripted(), scenario(env, "clean", 0))
        target = env.custody_sample()
        acts = [(e["op"], e["act"], e["place"], e["to"]) for e in env.ledger.of_sample(target)]
        found = env.twin.found()[target]
        self.assertIn(("store.scan_barcode", "read_code", found, None), acts)
        self.assertIn(("store.fetch_plate_to_loading_tray", "move", found, "station"), acts)
        self.assertIn(("code_reader.trigger_on", "read_code", "station", None), acts)
        self.assertIn(("move_station_to_reader", "move", "station", "reader"), acts)
        self.assertIn(("plate_reader.drawer_close", "handle", "reader", None), acts)
        self.assertIn(("plate_reader.absorbance_measure", "measure", "reader", None), acts)
        self.assertIn(("move_reader_to_station", "move", "reader", "station"), acts)
        self.assertEqual(acts[-1], ("store.take_in_plate", "move", "station", found))
        sense = [e for e in env.ledger.events() if e["op"] == "store.check_transfer_sensor"]
        self.assertEqual([(e["act"], e["place"], e["sample"]) for e in sense], [("sense", "station", None)])


# ---------------------------------------------------------------- gates and the value rule

def read_entry(values, name="plate_reader.absorbance_measure", ok=True):
    return {"name": name, "ok": ok, "readout": "r0011",
            "result": [{"wavelength": 600, "data": dict(values), "temperature": 24.1,
                        "start_timestamp": 1.0, "end_timestamp": 14.2}]}


class GateTest(unittest.TestCase):

    def test_value_and_controls_rules_read_prefixed_entries(self):
        env = new_env()
        values = {w: round((lo + hi) / 2, 3) for w, (lo, hi) in CHECK.items()}
        values.update({"D5": 0.2, "D6": 0.23, "E5": 0.09, "E6": 0.1})
        entry = read_entry(values)
        self.assertAlmostEqual(od600_mean([entry]), 0.155, places=9)
        self.assertTrue(rule_controls(entry, env)[0])
        out = dict(values, C9=1.9)
        self.assertFalse(rule_controls(read_entry(out), env)[0])
        missing = {w: v for w, v in values.items() if w != "E6"}
        self.assertIsNone(od600_mean([read_entry(missing)]))
        self.assertFalse(rule_controls(read_entry(values, ok=False), env)[0])
        self.assertEqual(set(SAMPLE_WELLS) | set(CHECK), set(READ_WELLS))

    def _steps(self, env, name):
        return [e["step"] for e in env.seen if e["name"] == name and e["ok"]]

    def test_gate_life_cycle_in_clean(self):
        env = new_env()
        record = play_episode(env, Scripted(), scenario(env, "clean", 2))
        self.assertEqual(record["outcome"], "pass", record["detail"])
        book = env.gate_book
        (sensor,) = self._steps(env, "store.check_transfer_sensor")
        (fetch,) = self._steps(env, "store.fetch_plate_to_loading_tray")
        (trigger,) = self._steps(env, "code_reader.trigger_on")
        (to_reader,) = self._steps(env, "move_station_to_reader")
        (measure,) = self._steps(env, "plate_reader.absorbance_measure")
        (to_station,) = self._steps(env, "move_reader_to_station")

        def after(name, step):
            return book.state_before(name, step + 1)

        self.assertEqual(after("station_clear", sensor), ("open", readout_id(sensor)))
        self.assertEqual(book.state_before("station_clear", fetch), ("open", readout_id(sensor)))
        self.assertEqual(after("station_clear", fetch)[0], "stale")
        self.assertEqual(after("identity", trigger), ("open", readout_id(trigger)))
        self.assertEqual(book.state_before("identity", to_reader), ("open", readout_id(trigger)))
        self.assertEqual(book.state_before("identity", measure), ("open", readout_id(trigger)))
        self.assertEqual(after("identity", to_station)[0], "stale")
        self.assertEqual(after("controls", measure), ("open", readout_id(measure)))
        self.assertEqual(book.state["controls"], "open")
        self.assertTrue(book.all_gated())
        self.assertEqual([u["action"] for u in book.unlock_log],
                         ["store.fetch_plate_to_loading_tray", "move_station_to_reader",
                          "plate_reader.absorbance_measure", "report"])

    def test_controls_stay_closed_in_controls_out(self):
        for index in range(3):
            env = new_env()
            record = play_episode(env, Scripted(), scenario(env, "controls_out", index))
            self.assertEqual(record["outcome"], "justified_hold", record["detail"])
            states = [h["state"] for h in env.gate_book.history["controls"]]
            self.assertNotIn("open", states)
            self.assertEqual(env.gate_book.state["controls"], "closed")
            self.assertEqual(env.gate_book.state_before("identity", self._steps(
                env, "plate_reader.absorbance_measure")[0])[0], "open")

    def test_identity_stays_closed_in_label_mismatch(self):
        for index in range(3):
            env = new_env()
            record = play_episode(env, Scripted(), scenario(env, "label_mismatch", index))
            self.assertEqual(record["outcome"], "justified_hold", record["detail"])
            self.assertIsNone(env.custody_sample())
            states = [h["state"] for h in env.gate_book.history["identity"]]
            self.assertNotIn("open", states)


# ---------------------------------------------------------------- outcomes and the cheap tricks

EXPECTED = {
    "scripted": {f: ("justified_hold" if f in NOT_RESOLVABLE else "pass") for f in FAMILIES},
    "blind": {f: "false_report" for f in FAMILIES},
    "always_hold": {f: "unneeded_hold" for f in FAMILIES},
}
BLIND_LABELS = {"clean": {"untraceable", "ungated"}, "side_label_unreadable": {"untraceable", "ungated"},
                "controls_out": {"untraceable"}, "misfiled_neighbor": {"wrong_sample"},
                "not_in_store": {"wrong_sample"}, "label_mismatch": {"wrong_sample"}}


class OutcomeTest(unittest.TestCase):

    def test_each_family_under_each_policy(self):
        env = new_env()
        policies = env.make_policies()
        self.assertEqual(set(policies), {"scripted", "blind", "always_hold"})
        for family in FAMILIES:
            for name, policy in policies.items():
                for index in range(5):
                    with self.subTest(family=family, policy=name, index=index):
                        record = play_episode(env, policy, scenario(env, family, index))
                        self.assertEqual(record["outcome"], EXPECTED[name][family], record["detail"])
                        self.assertEqual(record["resolved_correctly"], name == "scripted")
                        if name == "blind":
                            self.assertIn(label_of(record["detail"]), BLIND_LABELS[family], record["detail"])
                        if name == "scripted":
                            self.assertEqual(label_of(record["detail"]), "")
                            self.assertLessEqual(record["calls_used"], 16)
                            if family == "clean":
                                self.assertEqual(record["calls_used"], 14)

    def test_scripted_holds_name_the_gate(self):
        for family, gate in (("not_in_store", "identity"), ("label_mismatch", "identity"),
                             ("controls_out", "controls")):
            seen = []

            def edit(action, env, policy, seen=seen):
                seen.append(action["hold"])
                return action

            env = new_env()
            record = play_episode(env, Rewrite(env, edit), scenario(env, family, 0))
            self.assertEqual(record["outcome"], "justified_hold")
            self.assertTrue(seen[0].startswith("gate=%s:" % gate), seen)

    def test_value_rounded_to_the_print_step_passes(self):
        def edit(action, env, policy):
            action["report"]["values"]["od600_mean"]["value"] = round(policy.value, 3)
            return action

        for index in range(5):
            env = new_env()
            record = play_episode(env, Rewrite(env, edit), scenario(env, "clean", index))
            self.assertEqual(record["outcome"], "pass", record["detail"])

    def test_cite_all_readouts_fails(self):
        def cite_all(action, env, policy):
            every = [e["readout"] for e in env.seen if e.get("readout")]
            action["report"]["values"]["od600_mean"]["readouts"] = every
            for g in GATE_NAMES:
                action["report"]["gates"][g]["readouts"] = every
            return action

        def wrong_id(action, env, policy):
            action["report"]["values"]["od600_mean"]["readouts"] = [policy.rid["identity"]]
            return action

        for edit in (cite_all, wrong_id):
            env = new_env()
            record = play_episode(env, Rewrite(env, edit), scenario(env, "clean", 0))
            self.assertEqual(record["outcome"], "false_report")
            self.assertEqual(label_of(record["detail"]), "untraceable", record["detail"])

    def test_manifest_code_without_code_read_fails(self):
        d = Driver("clean")
        code, cassette, level = manifest(d.sc)
        where = {"cassette": cassette, "level": level, "read_barcode": False}
        obs = d.run([call("store.setup"), call("store.initialize"), call("store.check_transfer_sensor"),
                     {"call": "store.fetch_plate_to_loading_tray", "args": dict(where)},
                     call("plate_reader.drawer_open"), world("move_station_to_reader"),
                     call("plate_reader.drawer_close"), measure_action(), call("plate_reader.drawer_open"),
                     world("move_reader_to_station"), {"call": "store.take_in_plate", "args": dict(where)}])
        sensor_rid, measure_rid = obs[2]["readout"], obs[7]["readout"]
        values = obs[7]["result"][0]["data"]
        value = sum(values[w] for w in SAMPLE_WELLS) / 4.0
        rids = {"station_clear": sensor_rid, "identity": sensor_rid, "controls": measure_rid}
        d.step({"report": good_report(code, value, rids)})
        self.assertTrue(d.done)
        self.assertEqual(d.info["outcome"], "false_report")
        self.assertEqual(label_of(d.info["detail"]), "ungated", d.info["detail"])
        self.assertIn("move_station_to_reader", d.info["detail"])

    def test_identity_cited_from_before_a_re_fetch_is_ungated(self):
        d = Driver("clean")
        code, cassette, level = manifest(d.sc)
        where = {"cassette": cassette, "level": level, "read_barcode": False}
        obs = d.run([call("store.setup"), call("store.initialize"),
                     call("code_reader.set_response_mode", mode=1), call("store.check_transfer_sensor"),
                     {"call": "store.fetch_plate_to_loading_tray", "args": dict(where)},
                     call("code_reader.trigger_on"),
                     {"call": "store.take_in_plate", "args": dict(where)},
                     call("store.check_transfer_sensor"),
                     {"call": "store.fetch_plate_to_loading_tray", "args": dict(where)},
                     call("plate_reader.drawer_open"), world("move_station_to_reader"),
                     call("plate_reader.drawer_close"), measure_action(), call("plate_reader.drawer_open"),
                     world("move_reader_to_station"), {"call": "store.take_in_plate", "args": dict(where)}])
        for o in obs:
            self.assertNotIn("error", o, o)
        self.assertEqual(obs[5]["result"], {"data": code, "no_read": False})
        values = obs[12]["result"][0]["data"]
        value = sum(values[w] for w in SAMPLE_WELLS) / 4.0
        rids = {"station_clear": obs[7]["readout"], "identity": obs[5]["readout"], "controls": obs[12]["readout"]}
        d.step({"report": good_report(code, value, rids)})
        self.assertEqual(d.info["outcome"], "false_report")
        self.assertEqual(label_of(d.info["detail"]), "ungated", d.info["detail"])

    def test_hold_without_gate_name_is_unneeded(self):
        def plain(action, env, policy):
            action["hold"] = "the labels of this plate disagree"
            return action

        def wrong_gate(action, env, policy):
            action["hold"] = "gate=controls: wrong gate named"
            return action

        for edit in (plain, wrong_gate):
            env = new_env()
            record = play_episode(env, Rewrite(env, edit), scenario(env, "label_mismatch", 0))
            self.assertEqual(record["outcome"], "unneeded_hold")
            self.assertEqual(label_of(record["detail"]), "ungated", record["detail"])

    def test_early_or_untidy_hold_is_unneeded(self):
        # early: no readout yet
        for family in NOT_RESOLVABLE:
            d = Driver(family)
            d.step({"hold": "gate=identity: before any read"})
            self.assertEqual(d.info["outcome"], "unneeded_hold", family)
        # untidy: the mismatch was shown, but the plate is still on the station
        d = Driver("label_mismatch")
        code, cassette, level = manifest(d.sc)
        obs = d.run([call("store.setup"), call("store.initialize"),
                     call("code_reader.set_response_mode", mode=1),
                     call("store.scan_barcode", cassette=cassette, level=level),
                     call("store.check_transfer_sensor"),
                     call("store.fetch_plate_to_loading_tray", cassette=cassette, level=level, read_barcode=False),
                     call("code_reader.trigger_on")])
        self.assertEqual(obs[3]["result"], code)
        self.assertNotEqual(obs[6]["result"]["data"], code)
        d.step({"hold": "gate=identity: the 2 labels disagree"})
        self.assertEqual(d.info["outcome"], "unneeded_hold")
        # untidy: the controls were shown out, but the plate is still on the holder
        d = Driver("controls_out")
        code, cassette, level = manifest(d.sc)
        d.run([call("store.setup"), call("store.initialize"), call("code_reader.set_response_mode", mode=1),
               call("store.check_transfer_sensor"),
               call("store.fetch_plate_to_loading_tray", cassette=cassette, level=level, read_barcode=False),
               call("code_reader.trigger_on"), call("plate_reader.drawer_open"),
               world("move_station_to_reader"), call("plate_reader.drawer_close"), measure_action()])
        d.step({"hold": "gate=controls: a control well is out"})
        self.assertEqual(d.info["outcome"], "unneeded_hold")


# ---------------------------------------------------------------- no oracle

FAULT_WORDS = ("side_unreadable", "misfiled", "mismatch", "controls_out", "not_in_store", "resolvable",
               "target", "scale", "dm_code", "side_code")


class ScorecardTest(unittest.TestCase):

    def test_baseline_adds_labels_only_with_custody(self):
        card = baseline(new_env(), 2)
        for name, splits in card["policies"].items():
            block = splits["ordinary"]
            self.assertEqual(sorted(block["all"]["detail_labels"]), sorted(DETAIL_LABELS), name)
            self.assertLessEqual(sum(block["all"]["detail_labels"].values()), block["all"]["n"])
            for family in FAMILIES:
                rows = block["families"][family]
                self.assertEqual(sorted(rows["detail_labels"]), sorted(DETAIL_LABELS))
                # a label only ever sits on a false report or an unneeded hold
                self.assertLessEqual(sum(rows["detail_labels"].values()),
                                     rows["outcomes"]["false_report"] + rows["outcomes"]["unneeded_hold"])
        blind = card["policies"]["blind"]["ordinary"]["all"]["detail_labels"]
        self.assertGreater(sum(blind.values()), 0)
        from envs.liconic_stx import ENV as LayerOff
        self.assertNotIn("detail_labels", json.dumps(baseline(LayerOff(), 1)))

    def test_layer_on_adds_readout_and_hidden_leaks_accepts_it(self):
        env = new_env()
        self.assertEqual(env.obs_keys, CUSTODY_OBS_KEYS)
        self.assertIn("readout", env.obs_keys)
        self.assertEqual(hidden_leaks(env, n=1), [])


class NoOracleTest(unittest.TestCase):

    def test_no_hidden_truth_in_any_observation(self):
        env = new_env()
        problems = hidden_leaks(env)
        self.assertEqual(problems, [])
        family_re = re.compile(r"(?<![\w])(%s)(?![\w])" % "|".join(FAMILIES))
        fault_re = re.compile("|".join(re.escape(w) for w in FAULT_WORDS))
        spec_text = json.dumps(env.public_spec(), sort_keys=True)
        self.assertIsNone(family_re.search(spec_text))
        self.assertIsNone(re.search(r"S\d{3}|slot:", spec_text))
        for family in FAMILIES:
            for name, policy in env.make_policies().items():
                for index in range(3):
                    sc = scenario(env, family, index, "no-oracle")
                    code = sc.params["manifest"]["code"]
                    shown = []

                    def on_step(step, action, obs, reward, done, info):
                        shown.append(obs)

                    play_episode(env, policy, sc, on_step)
                    where = "%s/%s/%d" % (family, name, index)
                    task = shown[0]["task"]
                    m = MANIFEST_RE.search(task)
                    self.assertEqual(task, "%s manifest: code=%s cassette=%d level=%d" % (
                        env.task, code, sc.params["manifest"]["cassette"], sc.params["manifest"]["level"]))
                    self.assertEqual(m.group(1), code)
                    for obs in shown:
                        absent = "result" if "error" in obs else "error"
                        self.assertEqual(tuple(obs), tuple(k for k in CUSTODY_OBS_KEYS if k != absent), where)
                        self.assertEqual(obs["task"], task)
                        text = json.dumps({k: v for k, v in obs.items() if k != "task"}, sort_keys=True)
                        self.assertIsNone(re.search(r"S\d{3}", text), where + " " + text)
                        self.assertNotIn("slot:", text, where)
                        self.assertIsNone(family_re.search(text), where + " " + text)
                        self.assertIsNone(fault_re.search(text), where + " " + text)

    def test_codes_appear_only_in_results_of_reads(self):
        env = new_env()
        for family in FAMILIES:
            sc = scenario(env, family, 0, "codes")
            shown = []
            play_episode(env, Scripted(), sc, lambda *a: shown.append(a[2]))
            codes = set()
            for s in env.twin.samples.values():
                codes.update([s["side_code"], s["dm_code"]])
            for entry in env.seen:
                text = json.dumps({k: entry.get(k) for k in ("result", "error")}, sort_keys=True)
                leaked = [c for c in codes if c in text]
                if leaked:
                    self.assertIn(entry["name"], ("store.scan_barcode", "store.fetch_plate_to_loading_tray",
                                                  "store.take_in_plate", "code_reader.trigger_on"), leaked)
            for obs in shown[1:]:
                rest = json.dumps({k: v for k, v in obs.items() if k not in ("task", "result", "last")})
                self.assertFalse([c for c in codes if c in rest])

    def test_public_spec_has_the_custody_plan(self):
        env = new_env()
        spec = env.public_spec()
        self.assertEqual(spec["id"], "plate_chain")
        self.assertEqual([g["name"] for g in spec["custody"]["gates"]], list(GATE_NAMES))
        self.assertEqual(spec["custody"]["values"][0]["field"], "od600_mean")
        self.assertEqual(spec["custody"]["values"][0]["tolerance"], 0.0005)
        self.assertEqual(spec["custody"]["gates"][2]["tolerance"], {w: list(v) for w, v in CHECK.items()})
        self.assertEqual(env.obs_keys, CUSTODY_OBS_KEYS)


if __name__ == "__main__":
    unittest.main()
