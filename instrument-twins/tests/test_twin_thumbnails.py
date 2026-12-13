"""Keep the public illustrated index aligned with the live twin IDs."""

import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[2]
THUMBS = ROOT / "twins/thumbs"


class CollectionImages(unittest.TestCase):
    def test_every_entry_has_a_labeled_illustration(self):
        catalog = json.loads((ROOT / "twins/twins.json").read_text(encoding="utf-8"))
        drawings = json.loads((ROOT / "data/twins.json").read_text(encoding="utf-8"))
        items = json.loads((THUMBS / "index.json").read_text(encoding="utf-8"))["items"]
        self.assertEqual(sorted(items), sorted(row[0] for row in catalog["twins"]))
        catalog_drawings = {s["twin_id"] for s in drawings["specs"]}
        self.assertEqual(catalog_drawings, {key for key, v in items.items() if not v["generic"]})

    def test_every_sheet_and_tile_is_reachable(self):
        manifest = json.loads((THUMBS / "index.json").read_text(encoding="utf-8"))
        slots = manifest["rows"] * manifest["columns"]
        positions = set()
        files = set()
        for key, item in manifest["items"].items():
            sheet, tile = item["sheet"], item["index"]
            self.assertTrue(sheet >= 0 and 0 <= tile < slots, key)
            positions.add(sheet * slots + tile)
            files.add(THUMBS / f"{sheet}.webp")
        self.assertEqual(positions, set(range(len(positions))))
        self.assertEqual(files, set(THUMBS.glob("*.webp")))
        for file in files:
            raw = file.read_bytes()
            self.assertEqual(raw[:4] + raw[8:12], b"RIFFWEBP", file)
            self.assertEqual(int.from_bytes(raw[4:8], "little") + 8, len(raw), file)
