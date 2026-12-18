"""Small, fictional headers only. No measurement, settings or sample records."""

import json
import unittest

from core import ProtocolError
from drivers.readbacks import archive_identity as a


def pair(key):
    model = a.MODELS[key]
    kw = dict(expected_model=model)
    if key in a.ECHO:
        header = (f"Run ID,RUN-273\r\nApplication Version,1.01\r\nInstrument Model,{model}\r\n"
                  "Instrument Serial Number,LAB-880\r\nInstrument Software Version,4.3.0\r\n")
        kw.update(expected_serial="LAB-880", expected_run_id="RUN-273", expected_software="4.3.0",
                  expected_application="1.01")
        bad = header.replace("RUN-273", "RUN-274")
    elif key in a.QS:
        if key == a.QS7:
            header = f"Instrument Type={model}\nInstrument Serial Number=LAB-880\nBarcode=SIM-001\n"
        else:
            header = (f"* Instrument Type = {model}\n* Instrument Serial Number = LAB-880\n"
                      "* Experiment Barcode = SIM-001\n")
        kw.update(expected_serial="LAB-880", expected_barcode="SIM-001")
        bad = header.replace("LAB-880", "LAB-881")
    else:
        header = ('<RunInfo Version="4"><Run Id="RUN-273" Number="003">'
                  '<Flowcell>SIM-001</Flowcell><Instrument>LAB-880</Instrument>'
                  '<Date>261201</Date></Run></RunInfo>')
        kw.update(expected_instrument="LAB-880", expected_run_id="RUN-273", expected_number="003",
                  expected_flowcell="SIM-001", expected_date="261201", schema_version="4")
        bad = header.replace("SIM-001", "SIM-002")
    return header.encode(), bad.encode(), kw


def read(key, payload, **changes):
    options = dict(hall_id=key, host_confirmed_hall_id=key, **pair(key)[2])
    return a.ROUTES[key].operation(payload, **dict(options, **changes))


class ArchiveTest(unittest.TestCase):
    def test_all_covered_projections_redact_identity(self):
        for key in a.MODELS:
            good, bad, _ = pair(key)
            with self.subTest(key=key):
                result = read(key, good)
                self.assertEqual(result["hall_id"], key)
                self.assertFalse(result["hardware_verified"])
                self.assertTrue(set(result).isdisjoint({"ready", "measurement", "approved"}))
                for value in ("LAB-880", "SIM-001", "RUN-273"):
                    self.assertNotIn(value, json.dumps(result))
                if key in a.ILLUMINA:
                    self.assertNotIn("serial_match", result)
                    self.assertNotIn("model_match", result)
                for raw in (bad, good + good, b"", None, good + b"\0", b"X" * 4097, b"\xff"):
                    with self.assertRaises(ProtocolError):
                        read(key, raw)
                for option in (dict(expected_model="wrong"), dict(host_confirmed_hall_id="wrong")):
                    with self.assertRaises(ValueError):
                        read(key, good, **option)

    def test_echo_fields_remain_distinct(self):
        for key in a.ECHO:
            good, _, _ = pair(key)
            for damaged in (good.replace(b"1.01", b"1.1"), good.replace(b"4.3.0", b"4.3.1"),
                            good.replace(a.ECHO[key].encode(), b"Echo 525"),
                            good.replace(b"LAB-880", b"LAB-883"),
                            good + b"Run ID,RUN-273\n", good + b"[DETAILS]\n",
                            good.replace(b"Run ID", b'"Run ID'), good.replace(b"Run ID", b"Run ID,extra")):
                with self.assertRaises(ProtocolError):
                    read(key, damaged)
            for opt in (dict(expected_serial="unknown"), dict(expected_application="1e2"),
                        dict(expected_run_id="not applicable")):
                with self.assertRaises(ValueError):
                    read(key, good, **opt)

    def test_different_quantstudio_variant_fails(self):
        for key in a.QS:
            good, _, _ = pair(key)
            for damaged in (good.replace(a.QS[key].encode(), b"QuantStudio(TM) 7 Flex System"),
                            good.replace(b"SIM-001", b"SIM-003"), good + good.splitlines()[0],
                            good + b"unexpected=yes\n", good.replace(b"Barcode", b"barcode")):
                with self.assertRaises(ProtocolError):
                    read(key, damaged)
            with self.assertRaises(ValueError):
                read(key, good, expected_barcode="0000")

    def test_runinfo_strict_envelope_and_no_extra_content(self):
        key = "illumina-nextseq-2000"
        good, _, _ = pair(key)
        for damaged in (good.replace(b"003", b"3"), good.replace(b"261201", b"261202"),
                        good.replace(b"LAB-880", b"LAB-88"), good.replace(b"RUN-273", b"RUN-2730"),
                        good.replace(b'Version="4"', b'Version="5"'),
                        good.replace(b"<Date>", b"<Date>261201</Date><Date>"),
                        good.replace(b"<Date>", b"X<Date>"), good.replace(b"<Date>", b"<Extra/><Date>"),
                        good.replace(b"LAB-880", b"LAB-&#56;80"), b"<!DOCTYPE RunInfo>" + good,
                        good.replace(b"<Run ", b'<Run xmlns="" '), good.replace(b"<Run ", b'<Run extra="0" '),
                        good.replace(b"LAB-880", b"<ID>LAB-880</ID>"), good[:-1]):
            with self.assertRaises(ProtocolError):
                read(key, damaged)
        for change in (dict(expected_date="260231"), dict(expected_number=3), dict(schema_version="04"),
                       dict(expected_instrument="unknown"), dict(expected_flowcell="0")):
            with self.assertRaises(ValueError):
                read(key, good, **change)
