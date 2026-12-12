import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.backend_review import compare_review, readback_link, reconcile, render, verify_dossiers
from tools.qualification_queue import bench_evidence_type


class SnapshotGuard(unittest.TestCase):
    def test_revision_and_files_must_match(self):
        from tools.backend_review import check_snapshot
        from tools.recovery_audit import REVISED
        from unittest.mock import patch

        for outputs in ([b"unreviewed"], [REVISED.encode(), b"LEDGER.tsv"],
                        [REVISED.encode(), b"", b"specs/example.json"]):
            with self.assertRaises(ValueError), patch("subprocess.check_output", side_effect=outputs):
                check_snapshot(Path("."))
        with patch("subprocess.check_output", side_effect=[REVISED.encode(), b"", b""]):
            self.assertEqual(check_snapshot(Path(".")), REVISED)


class ReviewJoin(unittest.TestCase):
    def setUp(self):
        self.expected = {"agilent-cytation-5": {"manufacturer": "Agilent BioTek", "model": "Cytation 5"}}
        self.row = {"hall_id": "agilent-cytation-5", "manufacturer": "Agilent (BioTek)", "model": "Cytation 5"}

    def test_alias_is_limited_to_manufacturer(self):
        self.assertEqual(set(reconcile([self.row], "hall_id", self.expected, "test")), self.expected.keys())
        for wrong in (dict(model="Cytation 1"), dict(manufacturer="other"), dict(hall_id="other")):
            with self.assertRaises(ValueError):
                reconcile([{**self.row, **wrong}], "hall_id", self.expected, "test")

    def test_no_silent_overwrite_or_missing_row(self):
        for rows in ([], [self.row, self.row]):
            with self.assertRaises(ValueError):
                reconcile(rows, "hall_id", self.expected, "test")

    def test_reviewer_and_queue_must_agree(self):
        key = "keyence-bl-1300"
        record = {"driver_review": "pending_evidence", "review_receipt_sha256": "abc"}
        checks = {key: ("gap_recorded", "abc")}
        compare_review(checks, {key: record})
        for plan in ({}, {key: dict(record, driver_review="document_match_only")},
                     {key: dict(record, review_receipt_sha256="def")}):
            with self.assertRaises(ValueError):
                compare_review(checks, plan)

    def test_catalog_fields_are_data(self):
        rows = [{"model": "test </script>\n&", "id": "t"}]
        with TemporaryDirectory() as folder:
            path = Path(folder) / "review.html"
            render(rows, path)
            data = path.read_text().split("const rows=", 1)[1].split(";\nconst $", 1)[0]
            self.assertNotIn("<", data)
            self.assertEqual(json.loads(data), rows)


class SourceChecks(unittest.TestCase):
    def test_ambiguous_pair_is_not_a_local_run(self):
        public = {"physical": "1 published record pair, unit is not stated"}
        for key in ("bmg-labtech-clariostar", "bmg-labtech-clariostar-plus"):
            self.assertEqual(bench_evidence_type(key, public), "shared_public_record_model_unknown")
        self.assertEqual(bench_evidence_type("opentrons-flex", public), "needs_review")
        self.assertEqual(bench_evidence_type("opentrons-flex", {"physical": ""}), "none")
        self.assertEqual(bench_evidence_type("opentrons-flex", {"physical": "9 distinct Flex runs"}),
                         "local_controller_log")

    def test_spec_match_requires_method_and_api(self):
        key = "agilent-cytation-5"
        spec = dict(commands=["request_serial_number"], api="PyLabRobot Cytation5")
        self.assertEqual(readback_link(key, spec), "request_serial_number")
        self.assertFalse(readback_link(key, dict(spec, api="Other")))
        self.assertFalse(readback_link(key, dict(spec, commands=["request_serial"])))
        self.assertFalse(readback_link("other", spec))
        self.assertFalse(readback_link(key, None))
        gen5 = dict(commands=["get_reader_status"], api="AD-SDL epoch2_module Gen5Interface")
        self.assertIn("GetReaderStatus", readback_link("agilent-biotek-epoch-2", gen5))

    def test_note_is_matched_to_ledger_and_catalog(self):
        entry = dict(hall_id="a", manufacturer="M", model="XYZ", hall_access="none")
        partner = {"a": dict(entry, unlock_dossier="dossiers/a.json (note)"),
                   "b": dict(entry, hall_id="b", unlock_dossier="drivers/unlock.json")}
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "dossiers"
            path.mkdir()
            (path / "INDEX.json").write_text(json.dumps(dict(count=1, dossiers=[entry])))
            (path / "a.json").write_text(json.dumps(entry))
            self.assertEqual(verify_dossiers(path.parent, partner), {"a"})
            (path / "a.json").write_text(json.dumps(dict(entry, model="YZ")))
            with self.assertRaisesRegex(ValueError, "model"):
                verify_dossiers(path.parent, partner)


class PinnedRoutes(unittest.TestCase):
    def test_reviewed_alternatives_are_inside_cited_paths(self):
        from tools.inspect_hall_sdk import CORRECTIONS
        catalog = json.loads((Path(__file__).resolve().parents[1] / "fleet/interfaces/catalog.json").read_text())
        for (key, name), replacement in CORRECTIONS.items():
            refs = catalog["instruments"][key]["routes"]
            file = replacement.rpartition(".")[0].replace(".", "/") + ".py"
            self.assertTrue(any(r["name"] == name and file in r.get("code_paths", []) for r in refs))

    def test_unrelated_module_cannot_be_imported(self):
        from tools.inspect_hall_sdk import _lookup
        for name in ("sys.modules", "pylabrobot.__dict__", "pylabrobot.!.method"):
            with self.assertRaises(ValueError):
                _lookup(name)
