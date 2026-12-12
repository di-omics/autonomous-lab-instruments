"""Offline checks for the optional Git-backed synthetic spec index."""

import hashlib
import json
import unittest
from unittest.mock import patch

from fleet.run import interface_catalog
from fleet.specs import SPEC_COMMIT, SpecUnavailable, spec_index


class SpecIndexTests(unittest.TestCase):
    def setUp(self):
        self.catalog = {"test-id": {"id": "test-id", "manufacturer": "Agilent BioTek", "model": "A"}}
        self.row = {
            "hall_id": "test-id", "manufacturer": "Agilent (BioTek)", "model": "A",
            "api": "Reader", "api_kind": "python_methods", "commands": 1,
        }
        self.spec = {
            "hall_id": "test-id", "manufacturer": "Agilent (BioTek)", "model": "A",
            "api": {"name": "Reader", "kind": "python_methods"}, "commands": {"read": {}},
            "schema": "spec-twin/1", "evidence": "spec_read",
        }

    def files(self):
        return {
            "specs/INDEX.json": json.dumps({"specs": [self.row]}).encode(),
            "specs/test-id.json": json.dumps(self.spec).encode(),
        }

    def test_metadata_uses_raw_bytes_and_named_commands(self):
        files = self.files()
        digest = hashlib.sha256(files["specs/test-id.json"]).hexdigest()
        with patch("fleet.specs._files", return_value=files):
            row = spec_index(self.catalog)["test-id"]
        self.assertEqual(row["commands"], ["read"])
        self.assertEqual(row["sha256"], digest)
        self.assertEqual(row["evidence"], "synthetic_spec")
        self.assertEqual(row["revision"], SPEC_COMMIT)

    def test_rejects_mismatches_and_unindexed_files(self):
        for field, value in (("manufacturer", "Different"), ("model", "B"), ("hall_id", "wrong"),
                             ("commands", {"a": {}, "b": {}}), ("evidence", "physical")):
            with self.subTest(field=field), patch.dict(self.spec, {field: value}):
                with patch("fleet.specs._files", return_value=self.files()):
                    with self.assertRaises(ValueError):
                        spec_index(self.catalog)
        with patch("fleet.specs._files", return_value={**self.files(), "specs/extra.json": b"{}"}):
            with self.assertRaisesRegex(ValueError, "unindexed"):
                spec_index(self.catalog)

    def test_requires_immutable_and_local_revision(self):
        with self.assertRaises(ValueError):
            spec_index(self.catalog, revision="HEAD")
        with patch("fleet.specs.subprocess.run", side_effect=FileNotFoundError):
            with self.assertRaises(SpecUnavailable):
                spec_index(self.catalog)

    def test_pinned_snapshot_if_present(self):
        try:
            index = spec_index(interface_catalog())
        except SpecUnavailable as exc:
            self.skipTest(str(exc))
        self.assertEqual(len(index), 118)
        self.assertEqual(sum(len(row["commands"]) for row in index.values()), 1789)
        self.assertIn("scan_barcode", index["keyence-bl-1300"]["commands"])
        self.assertNotIn("history", index["keyence-bl-1300"]["commands"])
