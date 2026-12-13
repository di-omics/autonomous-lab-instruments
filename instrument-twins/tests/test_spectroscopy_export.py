"""Invented unit IDs, XML fields and opaque header placeholders."""

import unittest

from core import ProtocolError
from drivers.readbacks.spectroscopy_export import D8, ITC, LIMIT, MODELS, VP, read_identity


_SERIAL = {D8: "009817", VP: "VPITC98.00.004", ITC: "ITC200_99.00.008"}
_XML = b"""<?xml version="1.0"?>
<DataContainer><Identifier><Comment>private</Comment></Identifier>
<ExperimentInfo><InstrumentDescription>
<InstrumentName>XRD Platform D8 Advance</InstrumentName><SerialNo>009817</SerialNo>
<BootDevType>A25</BootDevType><DeviceType>A25</DeviceType>
<DeviceTypeDesc>Bruker AXS D8 with DAVINCI Diffractometer</DeviceTypeDesc>
</InstrumentDescription></ExperimentInfo></DataContainer>"""


def pair(key):
    serial = _SERIAL[key]
    if key == D8:
        good = _XML
        bad = good.replace(b"D8 Advance", b"D8 Discover")
    else:
        writer = b"VPViewer2000" if key == VP else b"ITC200"
        good = (b"$ITC\n$placeholder\n#\n?private\n% " + serial.encode("ascii") + b"\n"
                + b"% 0\n" * (14 if key == VP else 15) + b"% " + writer + b" Ver: 1.4.8\n@0")
        bad = good.replace(writer + b" Ver:", b"Other Ver:")
    return good, bad, {"expected_serial": serial}


def _read(data, key):
    return read_identity(data, hall_id=key, host_confirmed_hall_id=key, expected_serial=_SERIAL[key])


class SavedMetadata(unittest.TestCase):
    def test_profiles_and_unit_mismatch(self):
        for key in MODELS:
            good, bad, _ = pair(key)
            report = _read(good, key)
            self.assertEqual(report["hall_id"], key)
            self.assertTrue(report["serial_match"])
            self.assertIs(report["hardware_verified"], False)
            self.assertNotIn("private", repr(report))
            self.assertNotIn(_SERIAL[key], repr(report))
            for data in (bad, good.replace(_SERIAL[key].encode(), b"000000"), good[:-2],
                         b"", b" " * (LIMIT + 1), bytearray(good), good + good):
                with self.assertRaises(ProtocolError):
                    _read(data, key)

    def test_requires_independent_identity(self):
        for key, empty in ((VP, "VPITC00.00.000"), (ITC, "ITC200_00.00.000"), (D8, "000000")):
            raw = pair(key)[0]
            for host, serial in (("other", _SERIAL[key]), (key, None), (key, "unknown"), (key, empty)):
                with self.assertRaises(ValueError):
                    read_identity(raw, hall_id=key, host_confirmed_hall_id=host, expected_serial=serial)
            for sibling in MODELS.keys() - {key}:
                with self.assertRaises(ProtocolError):
                    _read(pair(sibling)[0], key)

    def test_header_only(self):
        for key in (ITC, VP):
            data = pair(key)[0]
            self.assertTrue(_read(data.replace(b"\n", b"\r\n") + b"\r\n", key)["serial_match"])
            for bad in (data.replace(b"?private", b"?private\n% VPITC00.01.009"),
                        data.replace(b"$ITC", b"ITC"), data.replace(b"% 0\n", b"", 1),
                        data.replace(b"1.4.8", b"1.4.8 private"), data + b"\nprivate"):
                with self.assertRaises(ProtocolError):
                    _read(bad, key)

    def test_xml_scope_and_ambiguity(self):
        for bad in (
                _XML.replace(b"?>", b' encoding="UTF-16"?>'),
                _XML.replace(b"A25", b"A26", 1),
                _XML.replace(b"Advance", b"Advance Plus"),
                _XML.replace(b"</SerialNo>", b"</SerialNo><SerialNo>123456</SerialNo>"),
                _XML.replace(b"</Comment>", b"</Comment><serialno>123456</serialno>"),
                _XML.replace(b"<SerialNo>", b'<SerialNo unit="private">'),
                _XML.replace(b"009817", b"009817<x/>"),
                _XML.replace(b"<DataContainer>", b"<!DOCTYPE DataContainer><DataContainer>"),
                _XML.replace(b"ExperimentInfo", b"Other"),
                b"PK\x03\x04" + _XML):
            with self.assertRaises(ProtocolError):
                _read(bad, D8)
