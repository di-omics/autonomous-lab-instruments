"""Every core-lab fixture separates acceptable from faulty reference readings."""

import copy
import json
import unittest

from expansion import core_lab


class CoreLabFixtures(unittest.TestCase):
    def test_profiles_are_complete_and_neutral_about_interfaces(self):
        ids = [p["id"] for p in core_lab.PROFILES]
        self.assertEqual((len(ids), len(set(ids))), (106, 106))
        self.assertEqual({p["family"] for p in core_lab.PROFILES}, set(core_lab.FAMILIES))
        for p in core_lab.PROFILES:
            with self.subTest(id=p["id"]):
                self.assertTrue(p["source_url"].startswith("https://"))
                if p["api_status"] == "documented":
                    self.assertTrue(p["api_url"].startswith("https://") and "#page=" in p["api_url"])
                else:
                    self.assertEqual((p["api_kind"], p["api_url"]), ("unverified", ""))

    def test_expected_decisions_for_every_family_and_case(self):
        first = {p["family"]: p for p in core_lab.PROFILES}
        for family, p in first.items():
            for scenario, expected in core_lab.SCENARIOS[family].items():
                for seed in range(200):
                    obs = core_lab.simulate(p, scenario, seed)
                    if core_lab.decide(p, obs) != expected:
                        self.fail(f"{family} {scenario} seed {seed}")
                if scenario != "reference":
                    self.assertNotIn(scenario, json.dumps(obs))
            self.assertEqual(core_lab.simulate(p, "reference", 3), core_lab.simulate(p, "reference", 3))

    def test_malformed_observations_are_held(self):
        for p in {p["family"]: p for p in core_lab.PROFILES}.values():
            good = core_lab.simulate(p, "reference", 5)
            for change in (lambda o: o.pop("unit"), lambda o: o.pop("channels"), lambda o: o["channels"].pop(),
                           lambda o: o["channels"][0].update(measured=float("nan")),
                           lambda o: o["channels"][0].update(measured=True),
                           lambda o: o["channels"][0].update(reference=None),
                           lambda o: [r.update(reference=r["reference"] * 3 + 9, measured=r["measured"] * 3 + 9)
                                      for r in o["channels"]]):
                obs = copy.deepcopy(good)
                change(obs)
                self.assertEqual(core_lab.decide(p, obs), "hold", p["family"])
            for obs in (None, [], {"unit": good["unit"], "channels": [None]},
                        dict(good, channels=[dict(good["channels"][0], label=["a"])]),
                        dict(good, channels=[dict(r, measured=10 ** 400) for r in good["channels"]])):
                self.assertEqual(core_lab.decide(p, obs), "hold", p["family"])
