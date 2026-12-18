"""Local comparison of a pinned prediction and a separately captured position trace."""

import argparse
import json
import time
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path

from .core import DOF, Hold, finite, require, tag
from .transfer import PHASES, _unique

LIMIT = 65536


def _bytes(record):
    return json.dumps(record, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()


def digest(data):
    return sha256(data).hexdigest()


def prediction(transfer, *, elapsed_tolerance_us):
    """Private bytes, including positions. Write the digest separately before observation."""
    require(transfer.phase == "complete" and transfer.hold is None, "unfinished")
    identity = transfer.profile.identity
    record = dict(
        version=1,
        source="synthetic",
        model=identity.model,
        created_ns=time.time_ns(),
        plan=digest(_bytes([asdict(transfer.job), asdict(transfer.profile)])),
        elapsed_tolerance_us=elapsed_tolerance_us,
        events=[asdict(event) for event in transfer.events],
    )
    result = _bytes(record)
    _decode(result, "synthetic")
    return result


def _decode(data, source):
    require(type(data) is bytes and 0 < len(data) <= LIMIT, "record-size")
    r = json.loads(data.decode("utf-8"), object_pairs_hook=_unique)
    keys = {"version", "source", "model", "created_ns", "plan", "elapsed_tolerance_us", "events"}
    if source == "external_observer":
        keys.add("original_sha256")
    require(type(r) is dict and set(r) == keys, "schema")
    require(
        type(r["version"]) is int
        and r["version"] == 1
        and r["source"] == source
        and r["model"] in DOF
        and type(r["created_ns"]) is int
        and 0 < r["created_ns"] <= time.time_ns(),
        "metadata",
    )
    require(
        type(r["elapsed_tolerance_us"]) is int and 0 <= r["elapsed_tolerance_us"] <= 60_000_000,
        "time-window",
    )
    pin = r["plan"]
    require(type(pin) is str and len(pin) == 64 and set(pin) <= set("0123456789abcdef"), "plan")
    events = r["events"]
    require(type(events) is list and len(events) == len(PHASES), "missing-stage")
    last = 0
    for phase, e in zip(PHASES, events):
        require(
            type(e) is dict
            and set(e)
            == {
                "phase",
                "elapsed_us",
                "pose",
                "retained_before",
                "supported_before",
                "custody_after",
            },
            "event",
        )
        require(
            e["phase"] == phase
            and type(e["elapsed_us"]) is int
            and last < e["elapsed_us"] <= 86_400_000_000
            and type(e["retained_before"]) is bool
            and type(e["supported_before"]) is bool
            and tag(e["custody_after"]),
            "event-data",
        )
        last = e["elapsed_us"]
        p = e["pose"]
        require(
            type(p) is dict
            and set(p) == {"q", "rail", "gap"}
            and type(p["q"]) is list
            and len(p["q"]) == DOF[r["model"]]
            and all(map(finite, p["q"]))
            and finite(p["gap"])
            and p["gap"] >= 0
            and (p["rail"] is None or finite(p["rail"])),
            "pose",
        )
    return r


def compare(before, after, *, pin, original, original_sha256):
    """Return only agreement categories. No raw values, identifiers or paths in the output."""
    try:
        require(
            type(original) is bytes
            and 0 < len(original) <= 8 * 1024**2
            and original not in (before, after)
            and digest(original) == original_sha256,
            "original",
        )
        require(digest(before) == pin, "prediction-pin")
        predicted = _decode(before, "synthetic")
        observed = _decode(after, "external_observer")
        require(observed["original_sha256"] == original_sha256, "original-reference")
        require(
            predicted["created_ns"] < observed["created_ns"]
            and all(predicted[k] == observed[k] for k in ("plan", "model", "elapsed_tolerance_us")),
            "different-plan",
        )
        differences = set()
        for a, b in zip(predicted["events"], observed["events"]):
            if abs(a["elapsed_us"] - b["elapsed_us"]) > predicted["elapsed_tolerance_us"]:
                differences.add("timing")
            if any(a[k] != b[k] for k in ("custody_after", "supported_before", "retained_before")):
                differences.add("custody")
            x, y = a["pose"], b["pose"]
            for i, (u, v) in enumerate(zip(x["q"], y["q"])):
                linear = predicted["model"].startswith("pf") and i == 0
                if abs(u - v) > (0.0005 if linear else 0.003):
                    differences.add("lift" if linear else "joints")
            require((x["rail"] is None) == (y["rail"] is None), "different-layout")
            if x["rail"] is not None and abs(x["rail"] - y["rail"]) > 0.0005:
                differences.add("rail")
            if abs(x["gap"] - y["gap"]) > 0.00075:
                differences.add("jaw")
        return {"result": "mismatch" if differences else "agreement", "fields": sorted(differences)}
    except (Hold, ValueError, TypeError, OverflowError, RecursionError):
        return {"result": "inconclusive", "fields": []}


def _read(path, limit):
    require(path.is_file() and path.stat().st_size <= limit, "file-size")
    with path.open("rb") as stream:
        return stream.read(limit + 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prediction", type=Path)
    parser.add_argument("observed", type=Path)
    parser.add_argument("--pin", required=True)
    parser.add_argument("--original", type=Path, required=True)
    parser.add_argument("--original-sha256", required=True)
    args = parser.parse_args()
    try:
        report = compare(
            _read(args.prediction, LIMIT),
            _read(args.observed, LIMIT),
            pin=args.pin,
            original=_read(args.original, 8 * 1024**2),
            original_sha256=args.original_sha256,
        )
    except (OSError, Hold):
        report = {"result": "inconclusive", "fields": []}
    print(json.dumps(report))
    return {"agreement": 0, "mismatch": 1, "inconclusive": 2}[report["result"]]


if __name__ == "__main__":
    raise SystemExit(main())
