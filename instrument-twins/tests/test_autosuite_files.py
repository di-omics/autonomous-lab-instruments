"""Synthetic file pairs. No access to a manager, filesystem or controller."""

from hashlib import sha256
import json
import unittest

from core import ProtocolError
from drivers.readbacks import autosuite_files as reader


def digest(rows):
    return {k: sha256(v).hexdigest() for k, v in rows.items()}


def pair(key):
    good = {"response.csv": b"1,end\r\n", "status.csv": b"fixture-103,state-8,end\n"}
    bad = dict(good, **{"status.csv": b"fixture-104,state-8,end\n"})
    return good, bad, dict(snapshot_hall_id=key, expected_digests=digest(good),
                           expected_idle_marker=True, independent_pair_confirmed=True)


class PairedFiles(unittest.TestCase):
    def setUp(self):
        self.key = next(iter(reader.MODELS))
        self.files, self.bad, self.reference = pair(self.key)

    def check_record(self, files, **opts):
        return reader.read_capture(files, hall_id=self.key, host_confirmed_hall_id=self.key,
                                    **dict(self.reference, **opts))

    def test_known_capture_is_not_device_identity(self):
        for key in reader.MODELS:
            good, bad, pins = pair(key)
            check = dict(hall_id=key, host_confirmed_hall_id=key, **pins)
            out = reader.read_capture(good, **check)
            self.assertEqual(out["identity_source"], "host_only")
            self.assertFalse(out["hardware_verified"])
            self.assertNotIn("ready", out)
            self.assertNotIn("fixture-103", json.dumps(out))
            with self.assertRaises(ProtocolError):
                reader.read_capture(bad, **check)
        data = {**self.files, "response.csv": b"0"}
        self.assertTrue(self.check_record(data, expected_digests=digest(data),
                                         expected_idle_marker=False)["marker_match"])

    def test_integrity_does_not_bypass_structure_or_independent_marker(self):
        for field, record in (("status.csv", b"end"), ("status.csv", b"state,end,end"),
                              ("status.csv", b"state"), ("status.csv", b"state,,end"),
                              ("status.csv", b"a" * 5000 + b",end"),
                              ("response.csv", b"0,end"), ("response.csv", b"01,end"),
                              ("response.csv", b"1,end\n0,end"), ("response.csv", b'1,"quoted"')):
            data = {**self.files, field: record}
            with self.assertRaises(ProtocolError):
                self.check_record(data, expected_digests=digest(data))

    def test_reject_mixed_ambiguous_and_unbound_snapshots(self):
        for bad in [None, self.bad, {}, {**self.files, "other": b""},
                    {**self.files, "response.csv": b"1,end\n"}]:
            with self.assertRaises(ProtocolError):
                self.check_record(bad)
        for opts in (dict(snapshot_hall_id="other"), dict(expected_idle_marker=1),
                     dict(independent_pair_confirmed=1), dict(expected_digests={}),
                     dict(expected_digests=dict.fromkeys(self.files, "b" * 64))):
            with self.assertRaises(ValueError):
                self.check_record(self.files, **opts)
