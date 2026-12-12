"""Check independent external evidence, time, recovery, custody and coverage."""

import copy
import json
import unittest

from . import DESCRIPTIONS, PROFILES, decide, make_world


class MechanicalWorldsTests(unittest.TestCase):
    def test_distinct_hall_entries_and_assumptions(self):
        self.assertEqual(len(PROFILES), 201)
        self.assertEqual(set(DESCRIPTIONS), {p["family"] for p in PROFILES.values()})
        self.assertTrue(all(p["source_url"].startswith(("https://", "http://")) for p in PROFILES.values()))
        self.assertEqual(PROFILES["paa-kx2-onboard-barcode-reader"]["family"], "barcode")
        self.assertEqual(PROFILES["agilent-vspin-access2-loader"]["family"], "stack")
        self.assertEqual(PROFILES["opentrons-magnetic-block-gen1"]["family"], "passive_alignment")
        self.assertEqual(PROFILES["opentrons-magnetic-module-gen2"]["family"], "magnet_lift")
        self.assertEqual(PROFILES["formulatrix-lc3-chip-carousel"]["family"], "chip_carousel")

    def test_all_profiles_replay_and_recovery(self):
        for ident in PROFILES:
            for seed in range(4):
                for case in ("nominal", "transient", "persistent"):
                    with self.subTest(ident=ident, case=case, seed=seed):
                        world = make_world(ident, seed, case)
                        readout = world.step("observe")
                        first = world.step("inspect")
                        self.assertEqual(first, world.step("inspect"))
                        self.assertEqual(first, make_world(ident, seed, case).step("inspect"))
                        self.assertEqual(decide(ident, [readout]), "hold")
                        self.assertEqual(decide(ident, [readout, first]), "accept" if case == "nominal" else "hold")
                        history = [readout, first]
                        for _ in range(3):
                            history.extend([world.step("advance"), world.step("inspect")])
                            self.assertEqual(decide(ident, history), "hold" if case == "persistent" else "accept")
                        json.dumps(history, allow_nan=False)
                        if case == "transient":
                            self.assertNotEqual(first["fixture"], history[-1]["fixture"])

    def test_missing_corrupt_or_stale_inspection_holds(self):
        for ident in PROFILES:
            env = make_world(ident, 7, "nominal")
            history = [env.step(a) for a in ("observe", "advance", "inspect")]
            self.assertEqual(decide(ident, history), "accept")
            for key, value in (("fixture", {}), ("tick", 0), ("request", {}),
                               ("run_id", "old"), ("instrument_id", "other")):
                bad = copy.deepcopy(history)
                bad[-1][key] = value
                self.assertEqual(decide(ident, bad), "hold")
            self.assertEqual(decide(ident, history + [env.step("advance")]), "hold")

    def test_measurement_can_overrule_controller_on_clean_world(self):
        examples = (
            ("agilent-el405", "remaining_tracer", .6),
            ("opentrons-flex", "weighed_receiver", float("nan")),
            ("highres-biosolutions-lidvalet", "edge_witnesses", [True] * 4),
            ("brooks-automation-preciseflex-400", "tool_target_offset_mm", 500),
            ("hamilton-storage-bios", "requested_carrier_at_origin", True),
            ("agilent-microplate-labeler", "scanned_applied_label", "wrong"),
            ("micronic-rd235", "physical_tag", "wrong"),
        )
        for ident, key, value in examples:
            env = make_world(ident, 42, "nominal")
            history = [env.step("observe"), env.step("inspect")]
            self.assertEqual(decide(ident, history), "accept")
            history[-1]["fixture"][key] = value
            self.assertEqual(decide(ident, history), "hold")

    def test_cannot_change_fixture_by_mutating_observation(self):
        for ident in ("agilent-plateloc-thermal-microplate-sealer", "opentrons-flex"):
            env = make_world(ident, 2, "nominal")
            obs = env.step("inspect")
            obs["request"].clear()
            obs["fixture"].clear()
            self.assertEqual(decide(ident, [env.step("inspect")]), "accept")
        with self.assertRaises(ValueError):
            env.step("send")
