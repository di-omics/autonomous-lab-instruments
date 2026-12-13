"""Offline evidence checks. No network or physical instruments."""
from decimal import Decimal
from unittest import TestCase

from core_lab import CASES, PROFILES, SHAPES, SimReader, decide, read_report
from core_lab.bench import RECEIPT, encoded, run, trial
from core_lab.secura import PROFILE, read_secura


class ReferenceTests(TestCase):
    def test_frozen_scorecard_and_controls(self):
        report = run()
        self.assertEqual(encoded(report), RECEIPT.read_bytes())
        self.assertEqual((len(PROFILES), len(SHAPES), len(CASES)), (127, 19, 14))
        self.assertEqual(report["correct"], 14224)
        self.assertEqual(report["mean_only_false_accepts"], {"single_fault": 1016, "opposite_errors": 1016})
        self.assertEqual(report["hardware_runs"], 0)
        self.assertEqual(report["model_calls"], 0)
        old = report["recorded_recovery"]["scores"]
        self.assertEqual(old["total"]["seeds"], 290)
        self.assertEqual(old["total"]["scripted"], 290)
        self.assertEqual(old["delayed"]["v1_blind"], 40)
        self.assertEqual(old["delayed"]["blind"], 0)

    def test_boundaries_and_freshness(self):
        for key in ("opentrons-flex", "spt-labtech-firefly", "tecan-infinite-200-pro",
                    "tecan-fluent-780-dreamprep-ngs", "tecan-duo"):
            self.assertEqual(trial(key, "at_limit", 0)["per_channel"], "accept")
            for case in ("single_fault", "altered_reference", "wrong_model", "duplicate", "stale"):
                self.assertEqual(trial(key, case, 0)["per_channel"], "hold")
            device = SimReader(key, "delayed", 0)
            report = read_report(device)
            self.assertEqual(device.polls, 2)
            self.assertEqual(decide(key, 0, report), "accept")
            self.assertEqual(decide(key, 1, report), "hold")
            self.assertIsNone(device.read())
            never = SimReader(key, "timeout", 0)
            self.assertIsNone(read_report(never))
            self.assertEqual(never.polls, 2)

    def test_malformed_frames_fail_closed(self):
        key = "tecan-duo"
        for field, value in (("label", []), ("label", None), ("target", False),
                             ("value", float("nan")), ("value", "10"), ("value", 2**1000)):
            frame = SimReader(key, "reference", 3).read()
            frame["channels"][0][field] = value
            self.assertEqual(decide(key, 3, frame), "hold")
        for value in (None, [], {}, False, "pending"):
            self.assertEqual(decide(key, 3, value), "hold")
        for bad in (-1, 2**31, True, 1.5):
            with self.assertRaises(ValueError):
                SimReader(key, "reference", bad)
        with self.assertRaises(KeyError):
            SimReader("unregistered", "reference", 1)

    def test_ambiguous_variants_do_not_inherit_support(self):
        self.assertEqual(PROFILES["tecan-fluent-780-dreamprep-ngs"]["match"], "family")
        self.assertEqual(PROFILES["tecan-spark-cyto"]["match"], "family")
        self.assertEqual(PROFILES["spt-labtech-firefly"]["match"], "unmapped")
        self.assertEqual(PROFILES["tecan-duo"]["match"], "unmapped")
        self.assertEqual(PROFILES["thermo-fisher-quantstudio-5-384-well"]["match"], "variant")


class BalanceTests(TestCase):
    def test_positive_and_negative(self):
        for data, value in ((b"N     +   123.56 g  \r\n", "123.56"),
                            (b"N     -   0.0020 g  \r\n", "-0.0020")):
            record = read_secura(data, host_confirmed_profile=PROFILE)
            self.assertEqual(record["grams"], value)
            self.assertEqual(Decimal(record["grams"]), Decimal(value))
            self.assertFalse(record["hardware_verified"])

    def test_corrupt_or_unidentified(self):
        valid = b"N     +   123.56 g  \r\n"
        for bad in (valid[:-1], valid[6:], valid * 2, valid.decode(), b"Stat  +   123.56 g  \r\n",
                    valid.replace(b".", b","), valid.replace(b"123.56", b"12.[6]"),
                    valid.replace(b"g ", b"mg"), valid.replace(b"123.56", b"12e.56"),
                    valid.replace(b"+", b" "), valid.replace(b"1", b"\xff")):
            with self.assertRaises(ValueError):
                read_secura(bad, host_confirmed_profile=PROFILE)
        for profile in ("sartorius-cubis-ii-analytical-balances", None, "", "unknown"):
            with self.assertRaises(ValueError):
                read_secura(valid, host_confirmed_profile=profile)
