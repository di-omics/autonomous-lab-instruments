"""Offline checks use invented FCS metadata only. No event records are needed."""

import json
import unittest

from core import ProtocolError
from drivers.readbacks.optical_export import MODELS, read_identity


KEY = "sony-biotechnology-ma900"
LABEL = "0001982"
_OTHER = "thermo-fisher-scientific-attune-cytpix"


def _prefix(model="LE-MA900FP", serial=LABEL, extra=b"", offset=256):
    text = (b"|$BEGINSTEXT|0|$ENDSTEXT|0|$NEXTDATA|0|$CYT|" + model.encode() +
            b"|$CYTSN|" + serial.encode() + b"|note|private||field|" + extra)
    end = offset + len(text) - 1
    header = b"FCS3.1    " + b"".join(b"%8d" % n for n in (offset, end, end+1, end+20, 0, 0))
    return header.ljust(offset, b" ") + text


def pair(key):
    if key != KEY:
        raise ValueError("unknown synthetic optical export")
    return _prefix(), _prefix(serial="0001983"), {"expected_serial": LABEL}


def _read(data, expected=LABEL, key=KEY, host=KEY):
    return read_identity(data, hall_id=key, host_confirmed_hall_id=host, expected_serial=expected)


class OpticalExportChecks(unittest.TestCase):
    def test_allowlist_and_minimal_receipt(self):
        self.assertEqual(set(MODELS), {KEY})
        for name in ("MA900", "LE-MA900", "LE-MA900FP"):
            prefix = _prefix(name)
            expected = {"hall_id": KEY, "format": "FCS3.1", "identity_source": "export",
                        "serial_match": True, "hardware_verified": False}
            self.assertEqual(_read(prefix), expected)
            self.assertEqual(_read(prefix + b"\xffignored"), expected)
            self.assertNotIn(LABEL, json.dumps(expected))
            self.assertNotIn("private", json.dumps(expected))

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
