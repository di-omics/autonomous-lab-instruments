"""Compare one pinned synthetic prediction with a later external observation offline."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from drivers.readbacks import reader_session, session_identity, tempo_identity
from drivers.readbacks._identifiers import identified
from fleet.backends import BackendRegistry
from fleet.observations import _time


_VERSION = r"[0-9]{1,8}(?:\.[0-9]{1,8}){1,3}"
_FIELDS = {
    session_identity.BRAVO: ("master_firmware", _VERSION),
    session_identity.COMBI: ("firmware", _VERSION),
    session_identity.MULTIFLO: ("serial_match", "true|false"),
    session_identity.FX: ("serial_match", "true|false"),
    session_identity.CERTUS: ("serial_match", "true|false"),
    reader_session.TECAN: ("status", "standby|busy"),
    reader_session.POWERWAVE: ("model", r"[A-Za-z0-9][A-Za-z0-9._ -]{0,63}"),
    tempo_identity.HALL_ID: ("device_version", r"[0-9]{1,8}(?:\.[0-9]{1,8}){2}"),
}


def _plan(registry, key, path):
    data = path.read_bytes()
    backend = registry.observation(key, data, pin=hashlib.sha256(data).hexdigest())
    return backend, json.loads(data.decode("utf-8-sig"))


def _check(record, pattern):
    if (record["status"] != "observed" or not identified(record["value"])
            or not re.fullmatch(pattern, record["value"])):
        raise ValueError("missing or invalid categorical observation")


def _run(args):
    registry = BackendRegistry()
    field, pattern = _FIELDS[args.id]
    if registry.readback(args.id).kind != "sdk_readback":
        raise ValueError("no matching reader")
    synthetic, plan = _plan(registry, args.id, args.expected_plan)
    observer, other = _plan(registry, args.id, args.observer_plan)
    if (plan["source"] != "synthetic" or other != dict(plan, source="external_observer")
            or plan["value_type"] != "text" or plan["unit"] != "category" or plan["operation"] != field
            or not identified(plan["configuration"])):
        raise ValueError("need one field and identical settings apart from source")

    expected = synthetic.read(args.expected)
    _check(expected, pattern)
    if ((field == "serial_match" and expected["value"] != "true")
            or (field == "model" and expected["value"] != "PowerWaveX")
            or _time(expected["observed_at"]) >= _time(plan["end"])):
        raise ValueError("unsupported prediction or no room for a later observation")

    # Fixed-length digests bind the two original plans and the exact predicted reading.
    hashes = synthetic.sha256 + expected["capture_sha256"] + observer.sha256
    pin = hashlib.sha256(("readback-pair/1:" + hashes).encode("ascii")).hexdigest()
    if args.command == "pin":
        print(pin)
        return 0
    if args.pin != pin:
        raise ValueError("prediction or plans changed")

    observed = observer.read(args.observed, raw=args.raw)
    _check(observed, pattern)
    if (observed["raw_sha256"] in (synthetic.sha256, expected["capture_sha256"])
            or _time(observed["observed_at"]) <= _time(expected["observed_at"])):
        raise ValueError("expected a separate and later observation")
    matched = expected["value"] == observed["value"]
    print(json.dumps(dict(outcome="match" if matched else "mismatch", field=field,
                          raw_digest_matched=True, raw_content_verified=False, hardware_verified=False)))
    return 0 if matched else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("pin", "compare"):
        action = commands.add_parser(name)
        action.add_argument("id", help="public Hall ID")
        action.add_argument("expected_plan", type=Path)
        action.add_argument("expected", type=Path)
        action.add_argument("observer_plan", type=Path)
        if name == "compare":
            action.add_argument("observed", type=Path)
            action.add_argument("--pin", required=True)
            action.add_argument("--raw", type=Path, required=True)
    try:
        return _run(parser.parse_args(argv))
    except (ValueError, LookupError, OSError, csv.Error, RecursionError):
        # Reader errors may contain private identifiers, filenames or timestamps.
        print(json.dumps(dict(outcome="inconclusive", hardware_verified=False)))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
