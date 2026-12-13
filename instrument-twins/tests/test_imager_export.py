"""Synthetic TIFF metadata and invalid variants."""
from struct import pack
import unittest

from core import ProtocolError
from drivers.readbacks.imager_export import IBRIGHT, MODELS, TYPHOON, read_identity


def _file(key, order="<", extra=()):
    fields = [(256, 1), (257, 1), (258, 16), (259, 1), (273, 8), (277, 1), (278, 1), (279, 2),
              (270, b"private\0")]
    if key == TYPHOON:
        fields.extend([(272, b"Amersham TYPHOON\0"),
                       (305, b"Amersham TYPHOON Scanner Control Software 3.0.0.2\0"), (33445, 2)])
    else:
        fields.append((305, b"iBright(TM) Imager\0"))
    fields.extend(extra)
    head = (b"II" if order == "<" else b"MM") + pack(order + "HIHH", 42, 10, 0, len(fields))
    body, strings = b"", b""
    for tag, value in sorted(fields):
        if isinstance(value, bytes):
            body += pack(order + "HHII", tag, 2, len(value), len(head) + 12*len(fields) + 4 + len(strings))
            strings += value
        else:
            body += pack(order + "HHII", tag, 4, 1, value)
    return head + body + bytes(4) + strings


def pair(key):
    if key not in MODELS:
        raise ValueError("unknown imager")
    data = _file(key)
    return data, data.replace(b"TYPHOON", b"UNKNOWN").replace(b"iBright", b"Unknown"), {}


def check(data, key):
    return read_identity(data, hall_id=key, host_confirmed_hall_id=key)


class Imagers(unittest.TestCase):
    def test_metadata_only(self):
        for key in MODELS:
            for order in ("<", ">"):
                result = check(_file(key, order), key)
                self.assertFalse(result["hardware_verified"])
                self.assertEqual(result["model_in_export"], key == TYPHOON)
                self.assertEqual(result["identity_source"], "host" if key == IBRIGHT else "export")
                self.assertNotIn("private", str(result))

    def test_ambiguous_or_truncated(self):
        for key in MODELS:
            good, bad, _ = pair(key)
            for data in (bad, good[:28], good[:-2], good[:4]+bytes(4)+good[8:],
                         _file(key, extra=[(305, b"wrong\0")]), None, b"MM*\0"+good[4:]):
                with self.assertRaises(ProtocolError):
                    check(data, key)

    def test_mismatch(self):
        with self.assertRaises(ProtocolError):
            check(_file(IBRIGHT, extra=[(272, b"CL1500\0")]), IBRIGHT)
        with self.assertRaises(ValueError):
            read_identity(_file(IBRIGHT), hall_id=IBRIGHT, host_confirmed_hall_id=TYPHOON)
        with self.assertRaises(ProtocolError):
            check(_file(TYPHOON), IBRIGHT)

    def test_strips_must_avoid_directory_and_tag_storage(self):
        for key in MODELS:
            for order in ("<", ">"):
                data = _file(key, order)
                software = data.index(b"iBright" if key == IBRIGHT else b"Amersham TYPHOON Scanner")
                for pos in (9, 10, data.index(b"private"), software):
                    strip = pack(order + "HHII", 273, 4, 1, 8)
                    bad = data.replace(strip, pack(order + "HHII", 273, 4, 1, pos))
                    with self.subTest(key=key, order=order, pos=pos), self.assertRaises(ProtocolError):
                        check(bad, key)

    def test_grayscale_only(self):
        for key in MODELS:
            for photometric in (0, 1):
                self.assertEqual(check(_file(key, extra=[(262, photometric)]), key)["hall_id"], key)
            for photometric in (2, 3):
                with self.assertRaises(ProtocolError):
                    check(_file(key, extra=[(262, photometric)]), key)
