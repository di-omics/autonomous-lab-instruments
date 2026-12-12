"""Synthetic and independent reference checks. Run with python3 -m unittest expansion.imaging.test_imaging."""

import json
import unittest

from expansion.imaging import MULTI_VIEW, PROFILES, SCENARIOS, SIDE, decide, simulate
from expansion.imaging.luxendo import decode_capabilities


class ImagingTests(unittest.TestCase):
    def setUp(self):
        self.example = {p["family"]: p for p in PROFILES}

    def test_fixture_labels_through_json(self):
        for profile in PROFILES:
            for scenario, expected in SCENARIOS[profile["family"]].items():
                with self.subTest(instrument=profile["id"], case=scenario):
                    result = simulate(profile, scenario, 191)
                    self.assertEqual(expected, decide(profile, json.loads(json.dumps(result))))

    def test_replay_and_seed(self):
        for profile in self.example.values():
            nominal = next(iter(SCENARIOS[profile["family"]]))
            a = simulate(profile, nominal, 9169)
            self.assertEqual(a, simulate(profile, nominal, 9169))
            self.assertNotEqual(a, simulate(profile, nominal, 9170))

    def test_manual_grid_and_partial_second_view(self):
        plane = [[90 if (x + y) % 2 else 40 for x in range(SIDE)] for y in range(SIDE)]
        full = [{"z": z, "pixels": plane} for z in range(5)]
        for profile in (p for p in PROFILES if p["id"] in MULTI_VIEW):
            self.assertEqual("accept", decide(profile, {"views": [full, full]}))
            self.assertEqual("hold", decide(profile, {"views": [full, full[:2] + full[3:]]}))

    def test_manual_optical_locus(self):
        profile = self.example["planar_optical_image"]
        dark = [[45] * SIDE for _ in range(SIDE)]
        signal = [row.copy() for row in dark]
        for y in (5, 6):
            for x in (5, 6):
                signal[y][x] = 130
        self.assertEqual("accept", decide(profile, {"signal": signal, "dark": dark}))
        signal[0][1] = 255
        self.assertEqual("hold", decide(profile, {"signal": signal, "dark": dark}))

    def test_manual_echo_jump(self):
        profile = self.example["ultrasound_cine"]
        image = [[130 if y == 3 else 10 for _ in range(SIDE)] for y in range(SIDE)]
        series = [{"tick": t, "pixels": image} for t in (60, 70, 80, 90)]
        self.assertEqual("accept", decide(profile, {"frames": series}))
        series[2]["pixels"] = list(reversed(image))
        self.assertEqual("hold", decide(profile, {"frames": series}))

    def test_manual_transmitted_light_target(self):
        profile = self.example["brightfield_time_lapse"]
        grid = [[25 if 4 <= x < 8 and 4 <= y < 8 else 160 for x in range(SIDE)] for y in range(SIDE)]
        series = [{"tick": t, "pixels": grid} for t in (170, 180, 190, 200)]
        self.assertEqual("accept", decide(profile, {"frames": series}))
        series[3]["tick"] = 210
        self.assertEqual("hold", decide(profile, {"frames": series}))

    def test_reject_incomplete_observation(self):
        for profile in self.example.values():
            for bad in (None, {}, {"frames": [{}]}, {"views": [[]]}, {"dark": [[None]]}):
                self.assertEqual("hold", decide(profile, bad))


class CapabilitiesTests(unittest.TestCase):
    def setUp(self):
        self.topic = "CAFE/embedded/system"
        self.data = {
            "type": "operation",
            "data": {"device": "system", "command": "devicestatus", "scopetype": "MuVi-SPIM",
                     "capabilities": ["stage", "filterwheels", "extra-module"]},
        }

    def test_decode_vendor_shape(self):
        out = decode_capabilities(self.topic, json.dumps(self.data).encode(), expected_serial="CAFE")
        self.assertEqual(out, {"serial": "CAFE", "scopetype": "MuVi-SPIM",
                               "capabilities": ["stage", "filterwheels", "extra-module"]})

    def test_reject_wrong_unit_topic_and_message(self):
        payload = json.dumps(self.data)
        for topic in ("FACE/embedded/system", "CAFE/gui", "CAFE/embedded/stages"):
            with self.assertRaises(ValueError):
                decode_capabilities(topic, payload, expected_serial="CAFE")
        self.data["data"]["command"] = "scopeconfig"
        with self.assertRaises(ValueError):
            decode_capabilities(self.topic, json.dumps(self.data), expected_serial="CAFE")

    def test_reject_invalid_data_and_allow_empty_inventory(self):
        for payload in (b"\xff", "not json", "[]", "null", '{"type":"operation","data":null}'):
            with self.assertRaises(ValueError):
                decode_capabilities(self.topic, payload, expected_serial="CAFE")
        for value in ({"stage": True}, [None], [" "]):
            self.data["data"]["capabilities"] = value
            with self.assertRaises(ValueError):
                decode_capabilities(self.topic, json.dumps(self.data), expected_serial="CAFE")
        self.data["data"]["capabilities"] = []
        self.assertEqual([], decode_capabilities(
            self.topic, json.dumps(self.data), expected_serial="CAFE")["capabilities"])


if __name__ == "__main__":
    unittest.main()
