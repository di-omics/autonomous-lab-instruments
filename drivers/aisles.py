"""Build or check the small, public category index from the published Hall."""
import argparse
import csv
import json
from pathlib import Path
from collections import Counter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / 'aisles.json'
CODE = ROOT / 'instrument-twins'


def metadata():
    hall = json.loads((ROOT / "data/inventory.json").read_bytes())
    aisles = hall['meta']['aisle_order']
    if len(set(aisles)) != 17 or len(aisles) != 17:
        raise ValueError("Check the edited Hall categories")
    positions = {entry["id"]: aisles.index(entry["category"]) for entry in hall["instruments"]}
    with (CODE / "fleet/results/adapter_coverage.tsv").open(encoding='utf-8') as stream:
        rows = list(csv.DictReader(stream, delimiter='\t'))
    if (len(rows) != len(hall["instruments"]) or len(positions) != 775
            or positions.keys() != {r["hall_id"] for r in rows}):
        raise ValueError("The Hall and driver models differ")
    if Counter(r["coverage"] for r in rows) != {"device_facing":321,"data_only":100,"observation_only":354}:
        raise ValueError("Update the three figures in index.html and regenerate the social image")
    for r in rows:
        for key in ("readback_notes", "inventory_notes"):
            if r[key] and not (CODE / r[key]).is_file():
                raise ValueError(f"Missing source note on {r['hall_id']}")
    return {"aisles": [hall["meta"]["category_names"][c] for c in aisles], "lookup": positions}


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    data=json.dumps(metadata(),sort_keys=True,separators=(',',':'))+'\n'
    if parser.parse_args().write:
        OUT.write_text(data, encoding="utf-8")
    elif OUT.read_text(encoding="utf-8") != data:
        raise SystemExit("Stale directory. Run python3 drivers/aisles.py --write")
    print("Verified 775 entries and linked notes across 17 aisles.")
