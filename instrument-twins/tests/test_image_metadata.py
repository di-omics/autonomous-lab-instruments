"""Manufactured metadata fixtures, without any images or real instrument records."""

import hashlib
import unittest
from datetime import datetime, timezone

from core import ProtocolError
from drivers.readbacks.image_metadata import read_ome_metadata


_XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<OME xmlns="http://www.openmicroscopy.org/Schemas/OME/2016-06">
  <Instrument ID="Instrument:0">
    <Microscope Manufacturer="ZEISS" Model="Lattice Lightsheet 7" SerialNumber="test-A"/>
  </Instrument>
  <Instrument ID="Instrument:1">
    <Microscope Manufacturer="Carl Zeiss" Model="Lightsheet 7" SerialNumber="test-B"/>
  </Instrument>
  <Image ID="Image:0">
    <AcquisitionDate>2026-12-12T13:00:00.1+01:00</AcquisitionDate>
    <InstrumentRef ID="Instrument:1"/>
    <Pixels ID="Pixels:0" Type="uint16" DimensionOrder="XYTCZ" SizeX="128"
      SizeY="64" SizeZ="5" SizeC="1" SizeT="2"><MetadataOnly/></Pixels>
  </Image>
</OME>"""


def read(payload=_XML, **overrides):
    args = dict(hall_id="zeiss-lightsheet-7", image_id="Image:0", expected_serial="test-B",
                acquired_from=datetime(2026, 12, 12, 12, 0, tzinfo=timezone.utc),
                acquired_through=datetime(2026, 12, 12, 12, 1, tzinfo=timezone.utc))
    args.update(overrides)
    return read_ome_metadata(payload, **args)


class TestImageMetadata(unittest.TestCase):
    def test_linked_instrument_and_image_shape(self):
        record = read()
        self.assertEqual(record["instrument_ref"], "Instrument:1")
        self.assertEqual(record["metadata_sha256"], hashlib.sha256(_XML).hexdigest())
        self.assertEqual(record["sizes"], dict(X=128, Y=64, Z=5, C=1, T=2))
        self.assertEqual(record["dimension_order"], "XYTCZ")
        self.assertEqual(record["acquired_at"], "2026-12-12T13:00:00.100000+01:00")
        self.assertNotIn("test-B", str(record))

    def test_lattice_variant_and_utc(self):
        payload = _XML.replace(b'InstrumentRef ID="Instrument:1"', b'InstrumentRef ID="Instrument:0"')
        payload = payload.replace(b"13:00:00.1+01:00", b"12:01:00Z")
        self.assertEqual(read(payload, hall_id="zeiss-lattice-lightsheet-7",
                              expected_serial="test-A")["instrument_ref"], "Instrument:0")

    def test_identity_and_references_fail_closed(self):
        for kwargs in (dict(image_id="Image:1"), dict(expected_serial="test-A"),
                       dict(hall_id="zeiss-lattice-lightsheet-7")):
            with self.subTest(kwargs=kwargs), self.assertRaises(ProtocolError):
                read(**kwargs)
        for before, after in (
            (b"Instrument:0", b"Instrument:1"), (b"InstrumentRef", b"OtherRef"),
            (b"Carl Zeiss", b"Unknown"), (b'SerialNumber="test-B"', b""),
            (b'<Image ID="Image:0">', b'<Image ID="Image:0"/><Image ID="Image:0">'),
            (b"2016-06", b"2015-01"),
        ):
            with self.subTest(before=before), self.assertRaises(ProtocolError):
                read(_XML.replace(before, after))

    def test_time_shape_and_invalid_input(self):
        for before, after in (
            (b"13:00", b"12:59"), (b"13:00", b"13:02"), (b"+01:00", b""),
            (b"+01:00", b"+00:60"), (b"2026-12", b"2026-14"), (b"XYTCZ", b"XYCCC"),
            (b'SizeC="1"', b""), (b'128', b'0'), (b'128', b'2147483648'),
        ):
            with self.subTest(after=after), self.assertRaises(ProtocolError):
                read(_XML.replace(before, after))
        for payload in (_XML[:-8], _XML + b"\xff", _XML.decode().encode("utf-16"),
                        _XML.replace(b"<OME ", b"<!DOCTYPE OME><OME "),
                        b" " * (2 * 1024 * 1024 + 1), b"", None):
            with self.assertRaises(ProtocolError):
                read(payload)

    def test_caller_must_supply_real_expectations(self):
        for kwargs in (dict(expected_serial="unknown"), dict(expected_serial=""),
                       dict(hall_id="zeiss"), dict(image_id=""), dict(acquired_from=datetime(2026, 1, 1)),
                       dict(acquired_from=datetime(2027, 1, 1, tzinfo=timezone.utc))):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                read(**kwargs)
