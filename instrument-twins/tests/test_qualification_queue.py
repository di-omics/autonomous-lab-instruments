"""Offline checks for the handoff between the registry and the review ledger."""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fleet.run import interface_catalog
from tools.qualification_queue import ROOT, attach_reviews, make_queue


class QueueTests(unittest.TestCase):
    def setUp(self):
        self.catalog = interface_catalog()
        self.ledger = {}
        self.reference = {}
        for key, item in self.catalog.items():
            identity = dict(model=item["model"], manufacturer=item["manufacturer"])
            self.ledger[key] = dict(identity, wire_slice="", driver_on_simulator="", physical="",
                                    gap_in_tolerance="", spec_twin="", codex_loopback="")
            self.reference[key] = dict(identity, status="unassessed")

    def test_scope_and_receipts_are_preserved(self):
        key = "agilent-novocyte-quanteon"
        self.ledger[key]["codex_loopback"] = "recorded"
        for row in self.ledger.values():
            if row["manufacturer"] == "Agilent BioTek":
                row["manufacturer"] = "Agilent (BioTek)"
            if row["manufacturer"] == "Bio-Techne (ProteinSimple)":
                row["manufacturer"] = "ProteinSimple (Bio-Techne)"
        rows = make_queue(self.catalog, self.ledger, self.reference)
        self.assertEqual(len(rows), 669)
        by_id = {row["id"]: row for row in rows}
        self.assertEqual(set(by_id), set(self.catalog))
        self.assertEqual(by_id[key]["claude_loopback"], "recorded")
        self.assertEqual(by_id[key]["readback_kind"], "export_identity")
        self.assertEqual(by_id[key]["backend_coverage"], "data_only")
        self.assertEqual(by_id[key]["reference_result"], "unassessed")
        self.assertEqual(by_id[key]["physical_evidence"], "")
        self.assertTrue(by_id[key]["codex_adapter"])
        self.assertTrue(all(row["observation_backend"] for row in rows))

    def test_an_id_alone_cannot_match_a_different_model(self):
        key = "opentrons-flex"
        self.ledger[key]["model"] = "OT-2"
        with self.assertRaisesRegex(ValueError, "ledger model"):
            make_queue(self.catalog, self.ledger, self.reference)
        self.ledger[key]["model"] = self.catalog[key]["model"]
        self.reference[key]["manufacturer"] = "other"
        with self.assertRaisesRegex(ValueError, "reference model"):
            make_queue(self.catalog, self.ledger, self.reference)
        del self.reference[key]
        with self.assertRaisesRegex(ValueError, "same exact model IDs"):
            make_queue(self.catalog, self.ledger, self.reference)

    def test_review_is_tied_to_the_current_driver_and_receipt(self):
        key = "keyence-bl-1300"
        adapter = self.catalog[key]["local_adapter"]
        files = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                 for name in (f"drivers/{adapter}.py", f"twins/{adapter}.py")}
        receipt = dict(hall_id=key, schema="exchange-receipt/1",
                       source=dict(commit="a" * 40, files_sha256=files))
        raw = json.dumps(receipt).encode()
        record = dict(path=f"loopbacks/receipts/{key}.json", sha256=hashlib.sha256(raw).hexdigest())
        item = dict(hall_id=key, adapter=adapter, files_sha256=files, receipt=record,
                    review_verdict="gap_recorded")
        batch = dict(slices=[item], source=dict(commit="a" * 40))
        rows = [dict(id=key, codex_adapter=adapter, physical_evidence="")]
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "receipts").mkdir()
            path = folder / "receipts" / f"{key}.json"
            path.write_bytes(raw)
            attach_reviews(rows, batch, folder)
            self.assertEqual(rows[0]["driver_review"], "pending_evidence")
            self.assertEqual(rows[0]["physical_evidence"], "")
            item["review_verdict"] = "review_passes"
            attach_reviews(rows, batch, folder)
            self.assertEqual(rows[0]["driver_review"], "document_match_only")
            files[f"drivers/{adapter}.py"] = "0" * 64
            with self.assertRaisesRegex(ValueError, "outdated"):
                attach_reviews(rows, batch, folder)
            path.write_bytes(raw + b" ")
            with self.assertRaisesRegex(ValueError, "digest"):
                attach_reviews(rows, batch, folder)
