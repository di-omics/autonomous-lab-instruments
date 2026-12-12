"""Regression tests for family signal checks and exact-model inventories."""

import unittest

from expansion.chemistry import PROFILES, SCENARIOS, decide, simulate


class ChemistryTests(unittest.TestCase):
    def test_reference_and_faults_across_models(self):
        for profile in PROFILES:
            for case, expected in SCENARIOS[profile["family"]].items():
                for seed in (0, 11, 511):
                    with self.subTest(profile=profile["id"], case=case, seed=seed):
                        observation = simulate(profile, case, seed)
                        self.assertEqual(decide(profile, observation), expected)
                        self.assertEqual(simulate(profile, case, seed), observation)

    def test_data_validation(self):
        for profile in PROFILES:
            with self.subTest(profile=profile["id"]):
                observation = simulate(profile, "nominal", 7)
                self.assertEqual(decide(profile, {**observation, "y_unit": "other"}), "hold")
                self.assertEqual(decide(profile, {**observation, "points": observation["points"][::-1]}), "hold")
                for value in (None, "3", True, float("nan"), float("inf")):
                    observation["points"][0][1] = value
                    self.assertEqual(decide(profile, observation), "hold")

    def test_policy_holds_unseen_gain_shift_without_losing_source_identity(self):
        # Construct this fault directly on a passing signal, independently of
        # the scenarios and their generators. Only the observed samples change.
        for profile in PROFILES:
            with self.subTest(profile=profile["id"]):
                observation = simulate(profile, "nominal", 31)
                for row in observation["points"]:
                    row[1] *= 3.8
                self.assertEqual(decide(profile, observation), "hold")

    def test_fixture_contract(self):
        ids = [row["id"] for row in PROFILES]
        self.assertEqual(len(ids), len(set(ids)))
        for profile in PROFILES:
            self.assertIn("accept", SCENARIOS[profile["family"]].values())
            self.assertIn("hold", SCENARIOS[profile["family"]].values())
            if profile["api_status"] == "documented":
                self.assertTrue(profile["api_url"].startswith("https://"))
                self.assertEqual(profile["api_kind"], "instrument_control")
            with self.assertRaises(ValueError):
                simulate(profile, "typo", 7)


class FakeOpenedSpectrometer:
    """Implements just the two calls used by the adapter. No simulator imports."""

    def __init__(self, values):
        self.values = values
        self.reads = 0

    def get_serial_number(self):
        return "SYN-OS-300"

    def get_formatted_spectrum(self):
        self.reads += 1
        if isinstance(self.values, Exception):
            raise self.values
        return self.values


class OceanDirectReadTests(unittest.TestCase):
    def test_single_spectrum_retains_pixel_order(self):
        from expansion.chemistry.oceandirect import read_pixel_spectrum
        device = FakeOpenedSpectrometer([19.75, 8.25, 6])
        reply = read_pixel_spectrum(device, expected_serial="SYN-OS-300", expected_pixels=3)
        self.assertEqual(reply, {"serial_number": "SYN-OS-300", "intensity_by_pixel": [19.75, 8.25, 6.0]})
        self.assertEqual(device.reads, 1)

    def test_serial_mismatch_prevents_acquisition(self):
        from expansion.chemistry.oceandirect import read_pixel_spectrum
        device = FakeOpenedSpectrometer([42.3])
        with self.assertRaisesRegex(ValueError, "serial"):
            read_pixel_spectrum(device, expected_serial="another-unit", expected_pixels=1)
        self.assertEqual(device.reads, 0)

    def test_malformed_and_failed_reads(self):
        from expansion.chemistry.oceandirect import read_pixel_spectrum
        for response in (None, [], [float("nan")], [None], [False]):
            with self.subTest(response=response), self.assertRaises(ValueError):
                read_pixel_spectrum(FakeOpenedSpectrometer(response), expected_serial="SYN-OS-300", expected_pixels=1)
        device = FakeOpenedSpectrometer(TimeoutError("No spectrum"))
        with self.assertRaises(TimeoutError):
            read_pixel_spectrum(device, expected_serial="SYN-OS-300", expected_pixels=1)
        self.assertEqual(device.reads, 1)
