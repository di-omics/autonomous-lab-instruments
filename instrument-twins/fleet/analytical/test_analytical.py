"""Regression checks for coverage, independent witnesses and observable dynamics."""

import copy
import json
import unittest

from . import FAMILIES, PROFILES, decide, make_world


class AnalyticalWorldTests(unittest.TestCase):
    def test_inventory_identities_have_scoped_fixtures_and_sources(self):
        self.assertEqual(352, len(PROFILES))
        self.assertEqual(FAMILIES.keys(), {p["family"] for p in PROFILES.values()})
        self.assertTrue(all(p["source_url"].startswith("https://") and p["assumption"] and
                            p["source_basis"] for p in PROFILES.values()))
        self.assertEqual("export_identity", PROFILES["micro-manager-project-pycro-manager"]["family"])
        self.assertEqual("empty_holder_alignment", PROFILES["thermo-fisher-scientific-invitrogen-mini-gel-tank"]["family"])
        self.assertEqual("emission_reference", PROFILES["byonoy-luminescence-96"]["family"])
        self.assertEqual("read_status_899", PROFILES["metrohm-899-coulometer"]["family"])

    def test_every_id_and_scenario_through_steps(self):
        for key in PROFILES:
            for seed in (0, 41):
                for condition in ("nominal", "transient", "persistent"):
                    with self.subTest(key=key, seed=seed, condition=condition):
                        world = make_world(key, seed, condition)
                        first = world.step("observe")
                        self.assertEqual(first, world.step("observe"))
                        events = [first, world.step("inspect")]
                        self.assertEqual(decide(key, events), "accept" if condition == "nominal" else "hold")
                        events.extend([world.step("advance"), world.step("inspect")])
                        self.assertEqual(decide(key, events), "hold" if condition == "persistent" else "accept")
                        self.assertEqual(json.loads(json.dumps(events, allow_nan=False)), events)
                        if condition == "transient":
                            self.assertNotEqual(first["payload"], events[-2]["payload"])
                        if condition == "persistent":
                            for _ in range(4):
                                events.extend([world.step("advance"), world.step("inspect")])
                            self.assertEqual(decide(key, events), "hold")

    def test_trace_and_reference_cannot_be_joined_across_ticks_or_instances(self):
        key = "agilent-6470b-triple-quadrupole-lc-ms"
        a, b = (make_world(key, seed, "nominal") for seed in (2, 3))
        old, current = a.step("inspect"), a.step("advance")
        self.assertEqual(decide(key, [old, current]), "hold")
        self.assertEqual(decide(key, [current, old]), "hold")
        self.assertEqual(decide(key, [a.step("observe"), b.step("advance"), b.step("inspect")]), "hold")
        data = a.step("observe")
        ref = a.step("inspect")
        self.assertEqual(decide(key, [data]), "hold")
        self.assertEqual(decide(key, [ref]), "hold")
        self.assertEqual(decide(key, [data, ref]), "accept")
        bad = copy.deepcopy(data)
        bad["payload"]["ion_intensity"] = [0.0] * 23
        self.assertEqual(decide(key, [bad, ref]), "hold")
        bad["payload"]["ion_intensity"][3] = float("nan")
        self.assertEqual(decide(key, [bad, ref]), "hold")

    def test_reference_independent_of_fault_and_reset_order(self):
        per_family = {p["family"]: i for i, p in PROFILES.items()}
        for key in per_family.values():
            a, b = (make_world(key, 8, cond) for cond in ("nominal", "persistent"))
            self.assertEqual(a.step("inspect"), b.step("inspect"))
            self.assertNotEqual(a.step("observe")["payload"], b.step("observe")["payload"])
            a.step("advance")
            a.step("advance")
            self.assertEqual(b.step("observe")["tick"], 0)
            fresh = make_world(key, 8, "persistent")
            self.assertEqual(fresh.step("observe"), b.step("observe"))
            with self.assertRaises(ValueError):
                fresh.step("start_hardware")

    def test_held_trace_stays_held_with_wrong_identity_or_damaged_spectrum(self):
        key = "thermo-fisher-scientific-vanquish-horizon-uhplc"
        world = make_world(key, 33, "nominal")
        data, ref = world.step("observe"), world.step("inspect")
        ref["instrument"] = "other-unit"
        self.assertEqual(decide(key, [data, ref]), "hold")
        missing = world.step("observe")
        del missing["payload"]["detector_intensity"]
        self.assertEqual(decide(key, [missing, world.step("inspect")]), "hold")

    def test_export_partial_and_reordered_fragments(self):
        key = "agilent-openlab-cds"
        world = make_world(key, 1, "transient")
        self.assertEqual(len(world.step("observe")["payload"]["received_chunks"]), 2)
        data, ref = world.step("advance"), world.step("inspect")
        self.assertEqual(decide(key, [data, ref]), "accept")
        data["payload"]["received_chunks"].reverse()
        self.assertEqual(decide(key, [data, ref]), "hold")

    def test_physical_references_are_not_inferred_from_internal_acknowledgments(self):
        key = "micronic-cs700-screw-cap-recapper"
        world = make_world(key, 8, "nominal")
        observed, ref = world.step("observe"), world.step("inspect")
        observed["payload"]["external_gap_by_position"][2] += 0.15
        self.assertEqual(decide(key, [observed, ref]), "hold")
        key = "metrohm-899-coulometer"
        world = make_world(key, 8, "transient")
        self.assertEqual(world.step("observe")["payload"], {"message": "0", "state": "Busy"})
        self.assertEqual(world.step("advance")["payload"], {"message": "0", "state": "Ready"})

if __name__ == "__main__":
    unittest.main()
