"""In-memory reference checks. Signals are invented integer ticks, never instrument settings."""
import csv
import hashlib
from pathlib import Path
import re
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
MODELS = HERE / "models.tsv"
SHAPES = {
    "relative_mass": (500,) * 8, "block_offset": (440, 660, 880),
    "chamber_offset": (610, 605, 609), "relative_speed": (210, 430, 870),
    "count_pattern": (130, 370, 730), "peak_pattern": (170, 390, 830),
    "emission": (220, 510, 930), "optical_density": (160, 460, 760),
    "image_steps": (130, 330, 480, 650, 860), "band_position": (170, 240, 360, 550, 825),
    "response_trace": (375, 765, 295), "size_pattern": (160, 360, 710),
    "mass_pattern": (170, 365, 910), "load_cell": (120, 475, 880),
    "resistivity": (820, 825, 821), "cold_storage": (310, 320, 330),
    "signal_ratio": (410, 408, 411), "alignment": (260, 260, 260),
    "thickness": (320, 320, 320),
}
LIMIT = 10
CASES = {
    "reference": "accept", "reordered": "accept", "at_limit": "accept", "delayed": "accept",
    "shift": "hold", "single_fault": "hold", "opposite_errors": "hold", "duplicate": "hold",
    "missing": "hold", "wrong_unit": "hold", "wrong_model": "hold", "stale": "hold",
    "altered_reference": "hold", "timeout": "hold",
}


def load_models(path=MODELS):
    models = {}
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            key = row["profile"]
            link = urlsplit(row["reference"])
            if (not re.fullmatch("[a-z0-9]+(?:-[a-z0-9]+)*", key) or key in models
                    or row["fixture"] not in SHAPES or link.scheme != "https" or not link.hostname
                    or link.username or link.query or not row["model"] or not row["manufacturer"]
                    or row["match"] not in ("exact", "family", "variant", "unspecified", "unmapped")
                    or bool(row["hall_candidate"]) != (row["match"] != "unmapped")):
                raise ValueError("Invalid or repeated reference profile: " + key)
            models[key] = row
    return models


PROFILES = load_models()


def reference(key, seed):
    if type(seed) is not int or not 0 <= seed < 2**31:
        raise ValueError("Expected a nonnegative 31-bit integer seed")
    shape = SHAPES[PROFILES[key]["fixture"]]
    bits = hashlib.sha256(f"reference-v1/{key}/{seed}".encode("ascii")).digest()
    return {"c%d" % (i + 1): n + bits[i] % 15 - 7 for i, n in enumerate(shape)}


class SimReader:
    """One in-memory report per instance. Pending reads never return a previous result."""
    def __init__(self, key, case, seed):
        if case not in CASES:
            raise ValueError("Unknown synthetic case")
        targets = reference(key, seed)
        self.polls = 0
        self._ready = {"delayed": 2, "timeout": None}.get(case, 1)
        bits = hashlib.sha256(f"noise-v1/{key}/{seed}".encode("ascii")).digest()
        rows = [{"label": label, "target": x, "value": x + bits[i] % 5 - 2}
                for i, (label, x) in enumerate(targets.items())]
        i = bits[-1] % len(rows)
        j = (i + 1) % len(rows)
        if case == "reordered":
            rows.reverse()
        elif case == "shift":
            for row in rows:
                row["value"] += 20
        elif case in ("at_limit", "single_fault"):
            rows[i]["value"] = rows[i]["target"] + (10 if case == "at_limit" else 11)
        elif case == "opposite_errors":
            rows[i]["value"] = rows[i]["target"] + 24
            rows[j]["value"] = rows[j]["target"] - 24
        elif case == "duplicate":
            rows[j]["label"] = rows[i]["label"]
        elif case == "missing":
            rows.pop(i)
        elif case == "altered_reference":
            rows[i]["target"] += 30
            rows[i]["value"] += 30
        self._frame = {
            "profile": "mismatched-profile" if case == "wrong_model" else key,
            "trial": seed - 1 if case == "stale" else seed,
            "unit": "unknown" if case == "wrong_unit" else "synthetic_ticks",
            "channels": rows,
        }

    def read(self):
        self.polls += 1
        if self.polls == self._ready:
            return self._frame
        return None


def decide(key, seed, frame, *, mean_only=False):
    expected = reference(key, seed)
    if (type(frame) is not dict or frame.keys() != {"profile", "trial", "unit", "channels"}
            or frame["profile"] != key or type(frame["trial"]) is not int or frame["trial"] != seed
            or frame["unit"] != "synthetic_ticks" or type(frame["channels"]) is not list
            or len(frame["channels"]) != len(expected)):
        return "hold"
    errors = []
    for row in frame["channels"]:
        if (type(row) is not dict or row.keys() != {"label", "target", "value"}
                or type(row["label"]) is not str or row["label"] not in expected
                or type(row["target"]) is not int or type(row["value"]) is not int):
            return "hold"
        x = expected.pop(row["label"])
        if row["target"] != x:
            return "hold"
        errors.append(row["value"] - x)
    if mean_only:
        return "accept" if abs(sum(errors)) <= LIMIT * len(errors) else "hold"
    return "accept" if max(map(abs, errors)) <= LIMIT else "hold"


def read_report(reader):
    """Two polls at most. A timeout returns no report."""
    first = reader.read()
    return reader.read() if first is None else first
