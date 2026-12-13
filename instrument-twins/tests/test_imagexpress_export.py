"""Synthetic HTD headers. No images, instrument, or patient records."""

import unittest

from core import ProtocolError
from drivers.readbacks import imagexpress_export as m


KEY = "molecular-devices-imagexpress-micro-confocal"
UUID = "a103523d-0d8b-4ca1-92b3-23c2a41edf87"


def fixture(hall_id, fault=False):
    """The fault keeps the selected count and moves one selected position."""
    assert hall_id in m.MODELS
    width, height = (24, 16) if hall_id in (KEY, "molecular-devices-imagexpress-confocal-ht-ai") else (12, 8)
    rows = ['"HTSInfoFile", Version 1.0', '"Description", "synthetic, private"',
            f'"XWells", {width}', f'"YWells", {height}']
    for i in range(height):
        values = ["FALSE"] * width
        if i == 0:
            values[int(fault)] = "TRUE"
        if i == height - 1:
            values[-1] = "TRUE"
        rows.append(f'"WellsSelection{i+1}", ' + ", ".join(values))
    rows.extend([f'"UniquePlateIdentifier", "{UUID}"', '"EndFile"'])
    return ("\r\n".join(rows) + "\r\n").encode()


def pair(key):
    capacity = 384 if key in (KEY, "molecular-devices-imagexpress-confocal-ht-ai") else 96
    return fixture(key), fixture(key, True), dict(
        expected_plate_id=UUID, expected_capacity=capacity,
        expected_wells=("A01", "P24" if capacity == 384 else "H12"))


def read(data, **kw):
    options = dict(hall_id=KEY, host_confirmed_hall_id=KEY, **pair(KEY)[2])
    return m.read_identity(data, **dict(options, **kw))


class ExportChecks(unittest.TestCase):
    def test_matching_and_same_count_wrong_map(self):
        for key in m.MODELS:
            good, bad, options = pair(key)
            options.update(hall_id=key, host_confirmed_hall_id=key)
            report = m.read_identity(good, **options)
            self.assertEqual(report["selected_wells"], 2)
            self.assertEqual(report["identity_source"], "host")
            self.assertFalse(report["hardware_verified"])
            self.assertNotIn(UUID, str(report))
            self.assertNotIn("private", str(report))
            with self.assertRaises(ProtocolError):
                m.read_identity(bad, **options)

    def test_bad_reference(self):
        for overrides in [dict(hall_id="x"), dict(host_confirmed_hall_id="x"),
                          dict(expected_plate_id="unknown"), dict(expected_plate_id="0"*36),
                          dict(expected_wells=[]), dict(expected_wells=["A01", "A01"]),
                          dict(expected_wells=["P25"]), dict(expected_wells="A01"),
                          dict(expected_capacity=384.0), dict(expected_capacity=1536)]:
            with self.assertRaises(ValueError):
                read(fixture(KEY), **overrides)

    def test_plate_id_and_layout(self):
        good = fixture(KEY)
        with self.assertRaises(ProtocolError):
            read(good, expected_plate_id=UUID[:-1] + "0")
        with self.assertRaises(ProtocolError):
            read(good, expected_capacity=96, expected_wells=("A01", "H12"))
        self.assertTrue(read(good.replace(b"\r\n", b"\n"), expected_plate_id=UUID.upper())["selection_match"])

    def test_bad_headers(self):
        good = fixture(KEY)
        for data in [good + good, good[:80], good + bytes(m.LIMIT), None, good.decode(),
                     good.replace(b"Version 1.0", b"Version 2.0"), good.replace(b"TRUE", b" true"),
                     good.replace(b"TRUE, FALSE", b"FALSE"), good.replace(b"FALSE", b"\x00"),
                     good.replace(b"WellsSelection1", b"WellsSelection2", 1),
                     good.replace(b"WellsSelection1", b"WellsSelection0", 1),
                     good.replace(b"WellsSelection1", b"WellsSelection17", 1),
                     good.replace(b'"EndFile"', b'"XWells", 24\r\n"EndFile"'),
                     good.replace(b"UniquePlateIdentifier", b"Description2"),
                     good.replace(b'"synthetic, private"', b'"private'),
                     good.replace(UUID.encode(), b"unknown"), good.replace(b"24\r\n", b"24, 12\r\n")]:
            with self.assertRaises(ProtocolError) as caught:
                read(data)
            self.assertNotIn("private", str(caught.exception))
