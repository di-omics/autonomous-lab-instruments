"""Independent replay and fault-order checks. These are separate from the fleet count."""
import json
import unittest

from tools import readback_lab as lab


class SessionReplay(unittest.IsolatedAsyncioTestCase):
    async def test_checked_in_traces(self):
        self.assertEqual(len(lab.UNITS), 8)
        self.assertEqual(set(lab.EXPECTED), set(lab.UNITS))
        self.assertEqual(await lab.report(), json.loads(lab.REPORT.read_bytes()))

    async def test_failures_first_and_repeated(self):
        for key in lab.UNITS:
            for problem in ("unavailable", "conflict"):
                with self.subTest(key=key, problem=problem):
                    trace = await lab.replay(key, (problem, problem, "read", "rebind", "read", "read"))
                    self.assertIn(trace[0]["result"], ("timeout", "rejected"))
                    self.assertEqual([r["calls"] for r in trace], [1, 0, 0, 0, 1, 1])
                    self.assertEqual([r["result"] for r in trace[1:4]], ["blocked", "blocked", "rebound"])
                    self.assertTrue(all("receipt" not in r for r in trace[:4]))
                    self.assertEqual(trace[4]["receipt"], trace[5]["receipt"])
                    self.assertFalse(trace[4]["receipt"]["hardware_verified"])

    async def test_standby_to_busy_is_a_valid_change(self):
        trace = await lab.replay(lab.TECAN, ("read", "busy", "read"))
        self.assertEqual([r["receipt"]["status"] for r in trace], ["standby", "busy", "standby"])
        self.assertEqual([r["session"] for r in trace], [1, 1, 1])
        with self.assertRaises(ValueError):
            await lab.replay(lab.COMBI, ("busy",))
        with self.assertRaises(ValueError):
            await lab.replay(lab.TECAN, ("unknown",))
