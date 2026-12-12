"""Review checks for the Cognex DataMan DMCC slice. SYNTHETIC. Hardware validation: pending.

Regression checks for the review fixes, and cheats: each cheat breaks the driver or the twin in
1 way and must make at least 1 slice test fail. Nothing here touches a reader.
"""

import json
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core import LoopbackTransport, ProtocolError, TransportTimeout, VirtualClock  # noqa: E402
from drivers import cognex_dmcc as drv  # noqa: E402
from tests import test_cognex_dmcc as base  # noqa: E402
from twins import cognex_dmcc as twinmod  # noqa: E402
from twins.cognex_dmcc import TWIN, P  # noqa: E402

with open(os.path.join(ROOT, "evidence", "cognex_dmcc.json")) as _f:
    EVIDENCE = json.load(_f)


def link(scenario=None, **kw):
    clock = VirtualClock()
    twin = TWIN()
    twin.reset(scenario or {}, 7)
    t = LoopbackTransport(twin, clock)
    return twin, t, clock, drv.Backend(t, **kw)


def failures_under(patchers, names):
    """Run the named slice tests with the patches applied; return failures + errors."""
    suite = unittest.TestSuite()
    loader = unittest.TestLoader()
    for name in names:
        suite.addTests(loader.loadTestsFromName(name, base))
    for p in patchers:
        p.start()
    try:
        result = unittest.TestResult()
        suite.run(result)
    finally:
        for p in reversed(patchers):
            p.stop()
    return len(result.failures) + len(result.errors)


class EvidenceRegressionTests(unittest.TestCase):
    def test_no_assembled_line_is_labelled_as_shown(self):
        for e in EVIDENCE:
            self.assertNotIn("assembled", e, e["id"])
            if "assembled_command" in e:
                self.assertIsNone(e["command"], e["id"])
                self.assertIn("page_shows", e, e["id"])

    def test_removed_examples_stay_out(self):
        ids = {e["id"] for e in EVIDENCE}
        for gone in ("status_100", "status_101", "status_102", "status_103", "status_104",
                     "status_105", "reply_with_command_id"):
            self.assertNotIn(gone, ids)

    def test_silent_examples_say_no_footer(self):
        ids = {e["id"]: e for e in EVIDENCE}
        self.assertIn("without a header or footer", ids["trigger_silent_reply"]["meaning"])
        self.assertNotIn("\r\n", ids["get_datamatrix_silent"]["reply"])


class TwinRegressionTests(unittest.TestCase):
    def test_silent_get_has_no_footer(self):
        twin, t, clock, be = link()
        t.write(drv.build_get("DEVICE.TYPE"))
        self.assertEqual(t.read(len(P["device_type"]), 1.0), P["device_type"].encode("ascii"))
        with self.assertRaises(TransportTimeout):
            t.read_until(b"\r\n", 1.0)

    def test_driver_command_id_must_be_echoed(self):
        be = drv.Backend(None, use_command_ids=True)
        with self.assertRaises(ProtocolError):
            be._check_id(drv.parse_reply(b"||[0]\r\n"), 5)
        with self.assertRaises(ProtocolError):
            be._check_id(drv.parse_reply(b"||0:4[0]\r\n"), 5)
        be._check_id(drv.parse_reply(b"||0:5[0]\r\n"), 5)
        be._check_id(drv.parse_reply(b"||[0]\r\n"), None)


TWIN_TESTS = "TwinTests"
PARSE_TESTS = "ParseTests"


class CheatTests(unittest.TestCase):
    def test_cheat_twin_ignores_show_code(self):
        def world(self, event):
            return {"code_in_view": True}
        n = failures_under([mock.patch.object(twinmod.DataManTwin, "world", world)],
                           [TWIN_TESTS + ".test_world_code_changes_the_readout"])
        self.assertGreater(n, 0)

    def test_cheat_twin_ignores_datamatrix_setting(self):
        orig = twinmod.DataManTwin._set

        def _set(self, param, arg):
            if param == "SYMBOL.DATAMATRIX":
                return 0
            return orig(self, param, arg)
        n = failures_under([mock.patch.object(twinmod.DataManTwin, "_set", _set)],
                           [TWIN_TESTS + ".test_datamatrix_off_misses_a_datamatrix_code"])
        self.assertGreater(n, 0)

    def test_cheat_twin_trigger_never_busy(self):
        orig = twinmod.DataManTwin._get_value

        def _get_value(self, param):
            return "0" if param == "TRIGGER" else orig(self, param)
        n = failures_under([mock.patch.object(twinmod.DataManTwin, "_get_value", _get_value)],
                           [TWIN_TESTS + ".test_trigger_while_reading_is_rejected_104"])
        self.assertGreater(n, 0)

    def test_cheat_driver_104_untyped(self):
        classes = dict(drv.ERROR_CLASSES)
        classes[104] = drv.DeviceError
        n = failures_under([mock.patch.dict(drv.ERROR_CLASSES, classes)],
                           [PARSE_TESTS + ".test_status_codes_become_typed_errors"])
        self.assertGreater(n, 0)

    def test_cheat_driver_ignores_status(self):
        def parse_reply(line):
            raw = bytes(line).rstrip(b"\r\n")
            head, _, data = raw.partition(b"]")
            return drv.Reply(0, data.decode("latin-1"))
        n = failures_under([mock.patch.object(drv, "parse_reply", parse_reply)],
                           [PARSE_TESTS + ".test_status_codes_become_typed_errors",
                            TWIN_TESTS + ".test_read_only_and_unknown"])
        self.assertGreater(n, 0)

    def test_cheat_twin_silent_footer_restored(self):
        orig = twinmod.DataManTwin._reply

        def _reply(self, mode, command_id, status, data=b""):
            r = orig(self, mode, command_id, status, data)
            if mode == 0 and r:
                return r + twinmod.FOOTER
            return r
        n = failures_under([mock.patch.object(twinmod.DataManTwin, "_reply", _reply)],
                           [TWIN_TESTS + ".test_starts_silent_and_switches_to_extended"])
        self.assertGreater(n, 0)


if __name__ == "__main__":
    unittest.main()
