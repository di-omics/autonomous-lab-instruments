"""Synthetic Cary containers. No sample files, operator identities or spectra required."""

import unittest
from struct import pack

from core import ProtocolError
from drivers.readbacks.cary_export import LIMIT, read_identity


KEY = "agilent-cary-60"
HEADER = b"\x11Varian UV-VIS-NIR".ljust(62, b"\0")
MODEL = b"  Instrument  Cary 60"
APP = b"Scan Version 5.0.0.999"


def _text(data):
    return pack("<I", len(data)) + data


def _store(kind, payload):
    name = _text(kind)
    return name + pack("<I", len(name) + 4 + len(payload)) + payload


def _sample(kind=b"TContinuumStore", model=MODEL, app=APP, extra=(), points=1, version=149):
    fields = (b"private", b"Collection Time: private", b"Operator Name : private", app,
              b"Parameter List : ", b"", model, b"  Instrument Version  2.00", *extra,
              b"Method Log     :", b"End Method Modifications", b"private")
    header = pack("<II16xI", 0, version, points).ljust(1028, b"\0")
    tail = pack("<I96x", 100) if kind == b"TContinuumStore" and app == APP else b""
    return _store(kind, header + bytes(8) + b"".join(map(_text, fields)) + tail)


def _file(*stores):
    return HEADER + b"".join(stores) + bytes(4)


def pair(key):
    if key != KEY:
        raise ValueError("unexpected Cary model")
    return _file(_sample()), _file(_sample(model=b"  Instrument  Cary 4000")), {}


def _read(data, key=KEY, host=KEY):
    return read_identity(data, hall_id=key, host_confirmed_hall_id=host)


class CaryExport(unittest.TestCase):
    def test_identity_only(self):
        for app, label in [(APP, "Scan"), (b"Scanning Kinetics Version 5.0.0.999", "Scanning Kinetics")]:
            data = _file(_sample(app=app), _sample(app=app), _store(b"TGraphStore", b"private"),
                         _sample(kind=b"TBaselineStore", app=app))
            self.assertEqual(_read(data), {"hall_id": KEY, "model": "Cary 60", "application": label,
                                          "software_version": "5.0.0.999", "identity_source": "export",
                                          "hardware_verified": False})

    def test_reject_mismatched_models_or_software(self):
        good, bad, _ = pair(KEY)
        self.assertEqual(_read(good)["hall_id"], KEY)
        for data in (bad, _file(_sample(model=b"  Instrument  Cary 600")),
                     _file(_sample(extra=(MODEL,))), _file(_sample(extra=(b"  Instrument  Cary 4000",))),
                     _file(_sample(), _sample(kind=b"TBaselineStore", model=b"  Instrument  Cary 4000")),
                     _file(_sample(), _sample(app=b"Scan Version 5.0.0.100")),
                     _file(_sample(app=b"Scan Version 3.0.0.999"))):
            with self.assertRaises(ProtocolError):
                _read(data)

    def test_bad_extent_or_unsupported_structure(self):
        good, _, _ = pair(KEY)
        for data in (None, bytearray(good), b"X" + good[1:], _file(), good + b"x", good[:-1],
                     _file(_sample(points=0)), _file(_sample(points=0xFFFFFFFF)),
                     _file(_sample(version=150)), _file(_sample(extra=(bytes(4097),))),
                     _file(_sample(kind=b"TBaselineStore")), _file(_store(b"TUnknown", MODEL)),
                     _file(_store(b"TGraphStore", b"x") * 513, _sample()),
                     _file(_sample(), b"\x01\0\0\0x"), _file(_sample()[:-8]), good + bytes(LIMIT)):
            with self.assertRaises(ProtocolError):
                _read(data)

    def test_conflicting_declarations_with_other_separators(self):
        for separator in (b" ", b"\t", b": ", b"=", b" : "):
            extra = b"  Instrument" + separator + b"Cary 4000"
            with self.subTest(separator=separator), self.assertRaises(ProtocolError):
                _read(_file(_sample(extra=(extra,))))

    def test_host_confirmation_precedes_file_access(self):
        for key, host in [(KEY, None), (KEY, "other"), ("other", "other"), ([], KEY)]:
            with self.assertRaises(ValueError):
                _read(None, key, host)
