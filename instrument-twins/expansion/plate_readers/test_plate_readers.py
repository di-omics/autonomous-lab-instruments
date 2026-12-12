"""Regression tests for fresh, correctly registered plate exports."""

import copy
import json
import unittest

from expansion.plate_readers import FAMILY, PROFILES, SCENARIOS, decide, simulate


class ReferencePlateTests(unittest.TestCase):
    def setUp(self):
        self.profile = PROFILES[0]
        self.observation = simulate(self.profile, "reference_plate", 41237)

    def test_every_registered_profile_scenario(self):
        for profile in PROFILES:
            for scenario, expected in SCENARIOS[FAMILY].items():
                with self.subTest(instrument=profile["id"], scenario=scenario):
                    observed = json.loads(json.dumps(simulate(profile, scenario, 974)))
                    self.assertEqual(decide(profile, observed), expected)

    def test_deterministic_replay_and_distinct_noise(self):
        self.assertEqual(self.observation, simulate(self.profile, "reference_plate", 41237))
        self.assertNotEqual(self.observation["result"]["readings"],
                            simulate(self.profile, "reference_plate", 41238)["result"]["readings"])

    def test_swapping_two_independently_selected_wells_keeps_distribution(self):
        readings = self.observation["result"]["readings"]
        self.assertEqual("accept", decide(self.profile, self.observation))
        values = sorted(v for _, v in readings)
        readings[0][1], readings[73][1] = readings[73][1], readings[0][1]
        self.assertEqual(values, sorted(v for _, v in readings))
        self.assertEqual("hold", decide(self.profile, self.observation))

    def test_rows_are_keyed_by_well(self):
        rows = self.observation["result"]["readings"]
        rows.reverse()
        self.assertEqual("accept", decide(self.profile, self.observation))
        rows[0][0] = rows[1][0]
        self.assertEqual("hold", decide(self.profile, self.observation))

    def test_mean_bias_can_fail_when_each_well_is_in_tolerance(self):
        for pair in self.observation["result"]["readings"]:
            pair[1] += .0031
        self.assertEqual("hold", decide(self.profile, self.observation))

    def test_reject_invalid_values_and_metadata(self):
        for bad in (None, float("nan"), float("inf"), True, "nan", -1, 10**400):
            sample = copy.deepcopy(self.observation)
            sample["result"]["readings"][0][1] = bad
            self.assertEqual("hold", decide(self.profile, sample))
        for key in ("unit", "instrument", "capture_tick", "request_id", "plate", "wavelength_nm"):
            sample = copy.deepcopy(self.observation)
            del sample["result"][key]
            self.assertEqual("hold", decide(self.profile, sample))
        sample = self.observation
        sample["result"]["capture_tick"] = sample["request"]["review_tick"] + 1
        self.assertEqual("hold", decide(self.profile, sample))

    def test_model_binding_and_non_absorbance_exclusions(self):
        keys = {p["id"] for p in PROFILES}
        for unsupported in ("byonoy-luminescence-96", "byonoy-luminescence-96-automate",
                            "molecular-devices-spectramax-gemini-em", "bmg-labtech-nephelostar-plus"):
            self.assertNotIn(unsupported, keys)
        self.assertEqual(len(PROFILES), len(keys))
        self.assertTrue(all(p["id"] == p["hall_id"] for p in PROFILES))
        self.assertEqual("hold", decide(PROFILES[1], self.observation))


if __name__ == "__main__":
    unittest.main()
