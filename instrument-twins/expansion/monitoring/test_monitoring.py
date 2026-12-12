import unittest

from . import IMPEDANCE, SCENARIOS, PROFILES, decide, simulate


class MonitoringChecks(unittest.TestCase):
    def test_both_sensor_models_and_faults(self):
        for p in (PROFILES[0], PROFILES[-1]):
            for case, expected in SCENARIOS[p["family"]].items():
                for seed in range(8):
                    self.assertEqual(decide(p, simulate(p, case, seed)), expected)

    def test_reference_is_independent_of_fault(self):
        for p in (PROFILES[0], PROFILES[-1]):
            for fault in SCENARIOS[p["family"]]:
                a, b = (simulate(p, s, 50) for s in ("nominal", fault))
                if p["family"] == IMPEDANCE:
                    self.assertEqual([r["nominal_ohm"] for r in a["loads"]],
                                     [r["nominal_ohm"] for r in b["loads"]])
                else:
                    self.assertEqual(a["encoder_reference"], b["encoder_reference"])
