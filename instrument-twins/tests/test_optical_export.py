"""Offline checks use invented FCS metadata only. No event records are needed."""

import json
import unittest

from core import ProtocolError
from drivers.readbacks.optical_export import MODELS, read_identity


KEY = "sony-biotechnology-ma900"
LABEL = "0001982"
_OTHER = "thermo-fisher-scientific-attune-nxt-flow-cytometer"
_LABELS = {
    KEY: ("MA900", "LE-MA900", "LE-MA900FP"),
    "sony-biotechnology-sh800s": ("SH800S",),
    "sony-biotechnology-id7000": ("ID7000",),
    "thermo-fisher-scientific-attune-cytpix": ("Attune CytPix Flow Cytometer",),
}


def _prefix(model="LE-MA900FP", serial=LABEL, extra=b"", offset=256):
    text = (b"|$BEGINSTEXT|0|$ENDSTEXT|0|$NEXTDATA|0|$CYT|" + model.encode() +
            b"|$CYTSN|" + serial.encode() + b"|note|private||field|" + extra)
    end = offset + len(text) - 1
    header = b"FCS3.1    " + b"".join(b"%8d" % n for n in (offset, end, end+1, end+20, 0, 0))
    return header.ljust(offset, b" ") + text


def pair(key):
    if key not in _LABELS:
        raise ValueError("unknown synthetic optical export")
    name = _LABELS[key][-1]
    return _prefix(name), _prefix(name, serial="0001983"), {"expected_serial": LABEL}


def _read(data, expected=LABEL, key=KEY, host=KEY):
    return read_identity(data, hall_id=key, host_confirmed_hall_id=host, expected_serial=expected)


class OpticalExportChecks(unittest.TestCase):
    def test_allowlist_and_minimal_receipt(self):
        self.assertEqual(MODELS, _LABELS)
        for key, names in _LABELS.items():
            expected = {"hall_id": key, "format": "FCS3.1", "identity_source": "export",
                        "serial_match": True, "hardware_verified": False}
            for name in names:
                with self.subTest(key=key, name=name):
                    prefix = _prefix(name)
                    receipt = _read(prefix, key=key, host=key)
                    self.assertEqual(receipt, expected)
                    self.assertEqual(_read(prefix + b"\xffignored", key=key, host=key), expected)
                    self.assertNotIn(LABEL, json.dumps(receipt))
                    self.assertNotIn("private", json.dumps(receipt))

    def test_models_are_not_interchangeable(self):
        for key, names in _LABELS.items():
            for other, aliases in _LABELS.items():
                if key == other:
                    continue
                with self.subTest(key=key, other=other):
                    with self.assertRaises(ValueError):
                        _read(_prefix(names[0]), key=key, host=other)
                    for alias in aliases:
                        with self.assertRaises(ProtocolError):
                            _read(_prefix(alias), key=key, host=key)
            for guess in ("SH800", "LE-SH800S", "ID7000S", "Sony ID7000", "Attune",
                          "Attune CytPix", "Attune NxT", "Attune NxT Flow Cytometer",
                          names[0].lower(), names[0] + " ", names[0] + "-X"):
                with self.subTest(key=key, guess=guess), self.assertRaises(ProtocolError):
                    _read(_prefix(guess), key=key, host=key)

    def test_each_model_requires_both_fields_and_an_independent_serial(self):
        for key, names in _LABELS.items():
            model = names[0]
            p = _prefix(model)
            with self.subTest(key=key):
                for bad in (p.replace(b"3.1", b"3.0"), p.replace(b"$CYTSN", b"NOSERN"),
                            p.replace(b"$CYT|", b"NAME|"), _prefix(model, serial="1982"),
                            _prefix(model, extra=b"$cyt|different|"), _prefix(model, extra=b"$cytsn|0001982|")):
                    with self.assertRaises(ProtocolError):
                        _read(bad, key=key, host=key)
                with self.assertRaises(ValueError):
                    _read(_prefix(model, serial="unknown"), "unknown", key=key, host=key)

    def test_wrong_identity_and_bad_input(self):
        for name in ("LE-SH800", "LE-MA900FP-X", "MA900FP", "Sony", "ma900", " MA900"):
            with self.assertRaises(ProtocolError):
                _read(_prefix(name))
        for label in ("1982", "0001983"):
            with self.assertRaises(ProtocolError):
                _read(_prefix(), label)
        for label in ("unknown", "not set", "N/A", "", None, 1982, " 1982"):
            with self.assertRaises(ValueError):
                _read(_prefix(), label)
        for key, host in ((KEY, _OTHER), (_OTHER, _OTHER), (None, None), ([], KEY)):
            with self.assertRaises(ValueError):
                _read(_prefix(), key=key, host=host)

    def test_metadata_only_and_integrity_guards(self):
        p = _prefix()
        for bad in (p[:57], p[:-1], None, bytearray(p), p.replace(b"3.1", b"3.0"),
                    p.replace(b"$CYTSN", b"NOSERN"), p.replace(b"$CYT|", b"NAME|"),
                    p[:10] + b"00000009" + p[18:], p[:10] + b"00000+58" + p[18:],
                    p.replace(b"private", b"privat\xff"), p.replace(b"$NEXTDATA|0", b"$NEXTDATA|1"),
                    p.replace(b"$BEGINSTEXT|0", b"$BEGINSTEXT|1"),
                    _prefix(extra=b"$cyt|MA900|"), _prefix(extra=b"$cytsn|0001982|"),
                    _prefix(extra=b"$BEGINDATA|1|$ENDDATA|2|"),
                    _prefix(extra=b"$BEGINDATA|3000|$ENDDATA|3001|"),
                    _prefix(extra=b"$ENDDATA|3001|"), _prefix(extra=b"x|" + b"z"*1048576 + b"|")):
            with self.assertRaises(ProtocolError) as err:
                _read(bad)
            self.assertNotIn(LABEL, str(err.exception))
