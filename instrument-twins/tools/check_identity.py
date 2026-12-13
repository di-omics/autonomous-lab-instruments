"""Check identity metadata in one existing file offline. No hardware verification."""

import argparse
import getpass
import json
import os
import re
import stat
import sys
import warnings
from typing import NamedTuple


class Route(NamedTuple):
    reader: str
    format: str
    source: str
    serial: bool


# Deliberately independent of new registrations. No other ID can select a route.
_FCS = Route("optical_export", "FCS 3.1 header and primary TEXT", "export", True)
ROUTES = {
    "agilent-cary-60": Route("cary_export", "Cary Scan binary", "export", False),
    "bruker-d8-advance": Route("spectroscopy_export", "D8 BRML DataContainer XML", "host", True),
    "malvern-panalytical-microcal-itc200": Route("spectroscopy_export", "MicroCal iTC200 header", "host", True),
    "malvern-panalytical-microcal-vp-itc": Route("spectroscopy_export", "MicroCal VP-ITC header", "host", True),
    "cytiva-amersham-typhoon": Route("imager_export", "Typhoon TIFF", "export", False),
    "element-biosciences-aviti": Route("element_inventory", "saved inventory JSON", "inventory_record", True),
    "element-biosciences-aviti24": Route("element_inventory", "saved inventory JSON", "inventory_record", True),
    "malvern-panalytical-zetasizer-ultra": Route("metrology_export", "ZS Xplorer metadata JSON", "host", True),
    "sony-biotechnology-id7000": _FCS,
    "sony-biotechnology-ma900": _FCS,
    "sony-biotechnology-sh800s": _FCS,
    "thermo-fisher-scientific-attune-cytpix": _FCS,
    "thermo-fisher-scientific-ibright-fl1500": Route("imager_export", "iBright family TIFF", "host", False),
}


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        # argparse errors otherwise include arbitrary argv values.
        raise ValueError


def _args(argv):
    parser = _Parser(prog="check_identity.py", description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--list", action="store_true", help="list the supported metadata routes")
    mode.add_argument("--demo", action="store_true", help="run synthetic matches and mismatches")
    mode.add_argument("--model", metavar="ID", choices=ROUTES, help="use an exact ID from --list")
    parser.add_argument("--file", help="existing regular export file for the selected model")
    parser.add_argument("--host-confirmed", action="store_true",
                        help="the host independently confirmed this exact model and approved the file")
    args = parser.parse_args(argv)
    if args.model:
        if not args.file or not args.host_confirmed:
            raise ValueError
    elif args.file is not None or args.host_confirmed:
        raise ValueError
    return args


def _serial():
    if not sys.stdin.isatty():
        raise getpass.GetPassWarning
    with warnings.catch_warnings():
        # Abort before getpass can fall back to echoed input.
        warnings.simplefilter("error", getpass.GetPassWarning)
        return getpass.getpass("Independent unit identifier (hidden): ")


def _fcs_prefix(stream, size, limit):
    """Read only the declared HEADER and TEXT. Skip padding and all trailing bytes."""
    header = stream.read(58)
    if len(header) != 58 or header[:10] != b"FCS3.1    ":
        raise ValueError
    offsets = [header[i:i+8] for i in range(10, 58, 8)]
    if offsets[-2:] == [b" " * 8] * 2:
        offsets[-2:] = [b"       0"] * 2
    if not all(re.fullmatch(rb" *[0-9]+", field) for field in offsets):
        raise ValueError
    start, end, data, last, analysis, final = map(int, offsets)
    if not (58 <= start <= limit and start <= end < size and end - start < limit):
        raise ValueError
    if any(pair != (0, 0) and not end < pair[0] <= pair[1]
           for pair in ((data, last), (analysis, final))):
        raise ValueError
    stream.seek(start)
    text = stream.read(end - start + 1)
    if len(text) != end - start + 1:
        raise ValueError
    return header.ljust(start, b" ") + text


def _open_readonly(path, flags):
    for name in ("O_NOFOLLOW", "O_NONBLOCK", "O_NOCTTY"):
        flags |= getattr(os, name, 0)
    return os.open(path, flags)


def _read_file(path, reader):
    before = os.lstat(path)
    if not stat.S_ISREG(before.st_mode):
        raise ValueError
    # Unbuffered reads avoid fetching bytes beyond the requested FCS region.
    with open(path, "rb", buffering=0, opener=_open_readonly) as stream:
        current = os.fstat(stream.fileno())
        if not stat.S_ISREG(current.st_mode) or not os.path.samestat(before, current) or not current.st_size:
            raise ValueError
        size = current.st_size
        if reader.__name__ == "drivers.readbacks.optical_export":
            return _fcs_prefix(stream, size, reader._LIMIT)
        if size > reader.LIMIT:
            raise ValueError
        data = stream.read(size)
        if len(data) != size or stream.read(1):
            raise ValueError
        return data


def _binding(registry, key):
    from drivers import readbacks

    reader = getattr(readbacks, ROUTES[key].reader)
    binding = registry.readback(key)
    if binding.kind != "export_identity" or binding.source_function is not reader.read_identity:
        raise ValueError
    return reader, binding.operation


def _check(key, operation, data, kwargs):
    route = ROUTES[key]
    receipt = operation(data, host_confirmed_hall_id=key, **kwargs)
    if (receipt["hall_id"] != key or receipt["hardware_verified"] is not False
            or receipt["identity_source"] != route.source
            or (route.serial and receipt["serial_match"] is not True)):
        raise ValueError
    # Never forward reader output, including version strings or free text.
    return {"hall_id": key, "identity_source": route.source, "metadata_match": True,
            "serial_checked": route.serial}


def _demo(registry):
    from core import ProtocolError
    from tests.test_result_routes import METADATA_PAIRS

    rows = []
    for key in ROUTES:
        _, operation = _binding(registry, key)
        good, bad, kwargs = METADATA_PAIRS[key](key)
        row = _check(key, operation, good, kwargs)
        try:
            operation(bad, host_confirmed_hall_id=key, **kwargs)
        except ProtocolError:
            rows.append(dict(row, mismatch_rejected=True))
        else:
            raise ValueError
    return {"mode": "synthetic", "accepted": len(rows), "rejected": len(rows), "results": rows}


def _run(args):
    if args.list:
        return {"mode": "list", "models": [
            {"hall_id": key, "format": route.format, "identity_source": route.source,
             "serial_required": route.serial} for key, route in ROUTES.items()]}
    from fleet.backends import BackendRegistry

    registry = BackendRegistry()
    if args.demo:
        return _demo(registry)
    reader, operation = _binding(registry, args.model)
    kwargs = {"expected_serial": _serial()} if ROUTES[args.model].serial else {}
    data = _read_file(args.file, reader)
    return dict(mode="file", **_check(args.model, operation, data, kwargs))


def main(argv=None):
    try:
        args = _args(argv)
    except ValueError:
        print("Use --list, --demo or --model ID --file FILE --host-confirmed.", file=sys.stderr)
        return 2
    try:
        result = _run(args)
    except getpass.GetPassWarning:
        print("A terminal with hidden input is required for the independent serial.", file=sys.stderr)
        return 2
    except (Exception, KeyboardInterrupt):
        # Reader, file and import errors can contain sensitive identifiers.
        print("Metadata check failed. Verify the model, file and required identity evidence.", file=sys.stderr)
        return 1
    print(json.dumps(dict(result, scope="offline metadata only", hardware_verified=False)))
    return 0


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.exit(main())
