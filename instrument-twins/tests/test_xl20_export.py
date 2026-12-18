"""Synthetic, deidentified single-row tickets. No device, files or live inventory."""
from datetime import datetime, timezone
from hashlib import sha256
import unittest

from core import ProtocolError
from drivers.readbacks import xl20_export as xl

GOOD = b"JOB-A,002,11/23/26,15:01:02,01234567,A1,08901234,B02,TEST-1,TEST-1,,,\r\n"


def pair(key):
    expected = dict(snapshot_hall_id=key, expected_job="JOB-A", expected_step="002",
                    expected_local_time=datetime(2026, 11, 23, 15, 1, 2),
                    expected_from=("01234567", "A1"), expected_to=("08901234", "B02"),
                    expected_label="TEST-1", expected_digest=sha256(GOOD).hexdigest())
    return GOOD, GOOD.replace(b"TEST-1,,,", b"OTHER,,,"), expected


def check(raw, **kw):
    options = dict(pair(xl.MODEL)[2], host_confirmed_hall_id=xl.MODEL)
    # A matching digest alone must never conceal conflicts inside the line.
    options.update(expected_digest=sha256(raw).hexdigest())
    return xl.compare_record(raw, hall_id=xl.MODEL, **dict(options, **kw))


class Export(unittest.TestCase):
    def test_only_matched_summary_leaves_reader(self):
        for raw in (GOOD, GOOD[:-2], GOOD[:-2] + b"\n"):
            result = check(raw)
            self.assertIs(result["hardware_verified"], False)
            self.assertTrue(result["snapshot_match"])
            for label in ("TEST-1", "JOB-A", "01234567", "15:01:02"):
                self.assertNotIn(label, str(result))

    def test_holds_reported_errors_wrong_jobs_or_wrong_labels(self):
        for i in range(13):
            fields = GOOD[:-2].split(b",")
            fields[i] += b"x"
            with self.subTest(column=i), self.assertRaises(ProtocolError):
                check(b",".join(fields))
        for raw in (GOOD + GOOD, GOOD[:-4], GOOD[2:], GOOD + b"\n", b"\0", b"",
                    GOOD.replace(b"002", b"2"), GOOD.replace(b"TEST-1", b'"TEST-1"')):
            with self.assertRaises(ProtocolError):
                check(raw)
        with self.assertRaises(ProtocolError):
            check(GOOD, expected_digest="0" * 64)

    def test_no_partial_references(self):
        for kw in (dict(expected_local_time=datetime(1926, 11, 23, 15, 1, 2)),
                   dict(expected_local_time=datetime(2026, 11, 23, 15, 1, 2, tzinfo=timezone.utc)),
                   dict(expected_step=2), dict(expected_from=("01234567", "A0")),
                   dict(expected_to=("01234567", "A01")), dict(snapshot_hall_id="other"),
                   dict(host_confirmed_hall_id=None), dict(expected_job="unknown"),
                   dict(expected_label=""), dict(expected_digest="")):
            with self.assertRaises(ValueError):
                check(GOOD, **kw)
