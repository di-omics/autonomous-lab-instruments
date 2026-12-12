import io
import unittest

from . import read_event_csv, PROFILES, SCENARIOS, simulate, decide


class CytometerTest(unittest.TestCase):
    def test_column_selection(self):
        data = 'Other,"Red, Area"\r\n55,3.4\r\n22,5.9\r\n'
        self.assertEqual(read_event_csv(io.StringIO(data), "Red, Area"), [3.4, 5.9])

    def test_bad_event_rows(self):
        for table in ("A,A\n1,2\n", "B\n2\n", "A,B\n1\n", "A\nNaN\n", "A\ninf\n"):
            with self.assertRaises(ValueError):
                read_event_csv(io.StringIO(table), "A")

    def test_all_faults(self):
        p = PROFILES[0]
        for fault, expected in SCENARIOS[p["family"]].items():
            for seed in range(12):
                self.assertEqual(decide(p, simulate(p, fault, seed)), expected)
