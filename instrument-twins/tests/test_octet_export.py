"""Synthetic FRD header checks. Type labels illustrate the supported profile only."""

import unittest

from core import ProtocolError
from drivers.readbacks import octet_export as m


KEY = "sartorius-octet-r8"
SERIAL = "X-7783-SIM"
RUN_ID = "c80d070d-52d8-4001-a0a5-c5ab95a95829"


def fixture(hall_id, fault=False):
    serial = "X-7784-SIM" if fault else SERIAL
    return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<ExperimentResults><ExperimentInfo Name="private"><RTDVersion>2.0</RTDVersion>'
            f'<RunID>{RUN_ID}</RunID><InstrumentType>{m.MODELS[hall_id]}</InstrumentType>'
            f'<InstrumentSerial>{serial}</InstrumentSerial></ExperimentInfo></ExperimentResults>').encode()


def pair(key):
    return fixture(key), fixture(key, True), dict(
        expected_type=m.MODELS[key], expected_serial=SERIAL, expected_run_id=RUN_ID)


def read(data, **kw):
    opts = dict(hall_id=KEY, host_confirmed_hall_id=KEY, **pair(KEY)[2])
    return m.read_identity(data, **dict(opts, **kw))


class ExportChecks(unittest.TestCase):
    def test_serial_pair_and_receipt(self):
        for key in m.MODELS:
            good, bad, opts = pair(key)
            opts.update(hall_id=key, host_confirmed_hall_id=key)
            receipt = m.read_identity(good, **opts)
            self.assertEqual(receipt["hall_id"], key)
            self.assertTrue(receipt["serial_match"] and receipt["run_id_match"])
            self.assertFalse(receipt["hardware_verified"])
            for text in ("private", SERIAL, RUN_ID):
                self.assertNotIn(text, str(receipt))
            with self.assertRaises(ProtocolError):
                m.read_identity(bad, **opts)

    def test_no_assumed_aliases(self):
        good = fixture(KEY)
        compact = good.replace(b"Octet R8", b"OctetR8")
        self.assertTrue(read(compact, expected_type="OctetR8")["type_match"])
        for data in (compact, fixture("sartorius-octet-r8e"),
                     good.replace(b"Octet R8", b"OctetRED96"), good.replace(RUN_ID.encode(), b"stale")):
            with self.assertRaises(ProtocolError):
                read(data)

    def test_reference_checks(self):
        for kw in (dict(hall_id="sartorius-octet-n1"), dict(expected_type="Octet R8e"),
                   dict(host_confirmed_hall_id="sartorius-octet-r8e"), dict(expected_serial="000"),
                   dict(expected_run_id="unspecified"), dict(expected_serial="unknown"),
                   dict(expected_run_id="00000000-0000-0000-0000-000000000000")):
            with self.assertRaises(ValueError):
                read(fixture(KEY), **kw)

    def test_structure(self):
        good = fixture(KEY)
        for data in (good[:-2], b"<invalid>", None, good+b" " * m.LIMIT, good+good,
                     good.replace(b"ExperimentResults", b"Other"),
                     good.replace(b"InstrumentType", b"Type"),
                     good.replace(b"2.0", b"unknown"),
                     good.replace(b"<RunID>", b"<RunID/><RunID>"),
                     good.replace(b"<RunID>", b"<RunID><Foreign/>"),
                     good.replace(b"Octet R8", b"Octet<!--x--> R8"),
                     good.replace(b"<ExperimentResults>", b'<!DOCTYPE d><ExperimentResults>'),
                     good.replace(b"<ExperimentResults>", b'<ExperimentResults xmlns="other">'),
                     good.replace(b"</ExperimentResults>", b"<ExperimentInfo/></ExperimentResults>"),
                     good.replace(b"</ExperimentResults>", b"<RunID>alt</RunID></ExperimentResults>")):
            with self.assertRaises(ProtocolError) as caught:
                read(data)
            self.assertNotIn("private", str(caught.exception))
