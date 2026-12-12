"""Tests for the Cognex DataMan DMCC slice. SYNTHETIC. Hardware validation: pending.

Driver tests check command building, reply parsing and typed errors against the examples in
evidence/cognex_dmcc.json (each names a page of the maker's DMCC reference). Lines the pages do
not show (error replies, the command-id echo, most command lines) are assembled here from the
printed rules and are marked as assembled. Twin tests drive the backend against the wire twin on
a virtual line. No reader was involved.
"""

import base64
import json
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import core  # noqa: E402
from core import (  # noqa: E402
    CommandRejected,
    DeviceError,
    LoopbackTransport,
    ProtocolError,
    TransportTimeout,
    VirtualClock,
)
from drivers import cognex_dmcc as drv  # noqa: E402
from twins.cognex_dmcc import TWIN, P  # noqa: E402

with open(os.path.join(ROOT, "evidence", "cognex_dmcc.json")) as _f:
    EVIDENCE = json.load(_f)
EX = {e["id"]: e for e in EVIDENCE}


def b(text):
    return text.encode("ascii")


def assembled(e):
    """An assembled_command: built from the printed syntax rules, not shown on any page."""
    assert e["command"] is None and e["assembled_command"], e["id"]
    return b(e["assembled_command"])


RULE = EX["response_header_rule"]


def error_line(code, command_id=None):
    """Assembled from "||checksum:command-id[status]" and the status list: no page shows it."""
    head = "||" if command_id is None else "||0:%d" % command_id
    return b(head + "[%d]\r\n" % code)


class EvidenceFileTests(unittest.TestCase):
    def test_every_example_names_an_openable_source(self):
        self.assertGreaterEqual(len(EVIDENCE), 20)
        for e in EVIDENCE:
            for key in ("id", "kind", "command", "reply", "meaning", "source", "status"):
                self.assertIn(key, e, e.get("id"))
            self.assertIn(e["kind"], ("command", "reply", "error", "exchange"))
            self.assertEqual(e["status"], "document")
            src = e["source"]
            for key in ("title", "url", "where", "revision"):
                self.assertTrue(src.get(key), (e["id"], key))
            self.assertTrue(src["url"].startswith("https://docs.cognex.com/"), e["id"])

    def test_ids_unique_and_ascii(self):
        self.assertEqual(len(EX), len(EVIDENCE))
        with open(os.path.join(ROOT, "evidence", "cognex_dmcc.json"), "rb") as f:
            self.assertTrue(all(c < 128 for c in f.read()))


class BuildTests(unittest.TestCase):
    def test_headers(self):
        self.assertEqual(drv.build_header(), b(EX["header_default"]["command"]))
        self.assertEqual(drv.build_header(0, 123), b(EX["header_command_id"]["command"]))
        self.assertEqual(drv.build_header(1), b(EX["header_checksum"]["command"]))

    def test_checksum_mode_is_not_built(self):
        with self.assertRaises(NotImplementedError):
            drv.build_command("TRIGGER", None, (True,), checksum=1)

    def test_trigger_commands(self):
        self.assertEqual(drv.build_trigger(True), b(EX["trigger_on_command"]["command"]))
        self.assertEqual(drv.build_trigger(True), b(EX["trigger_extended_exchange"]["command"]))
        # the overview's lower-case example: names are case insensitive
        self.assertEqual(drv.build_trigger(True).lower(), b(EX["footer_example"]["command"]))
        self.assertEqual(drv.build_trigger(False), assembled(EX["trigger_off_command"]))

    def test_get_and_set_commands(self):
        self.assertEqual(drv.build_get("SYMBOL.DATAMATRIX"), b(EX["get_datamatrix_extended"]["command"]))
        self.assertEqual(drv.build_set("SYMBOL.DATAMATRIX", True), b(EX["set_datamatrix_extended"]["command"]))
        # assembled: the header example ||0:123> plus the GET example body
        self.assertEqual(drv.build_get("SYMBOL.DATAMATRIX", 123),
                         b(EX["header_command_id"]["command"]) + b"GET SYMBOL.DATAMATRIX\r\n")
        self.assertEqual(drv.build_get("DEVICE.TYPE"), assembled(EX["get_device_type"]))
        self.assertEqual(drv.build_get("DEVICE.FIRMWARE-VER"), assembled(EX["get_firmware_version"]))
        self.assertEqual(drv.build_get("DEVICE.NAME"), assembled(EX["get_device_name"]))
        self.assertEqual(drv.build_set("DEVICE.NAME", "line-3"), assembled(EX["set_device_name"]))
        self.assertEqual(drv.build_set("COM.DMCC-RESPONSE", 1), assembled(EX["set_response_extended"]))
        self.assertEqual(drv.build_get("COM.DMCC-RESPONSE"), assembled(EX["get_response_mode"]))
        self.assertEqual(drv.build_get("TRIGGER"), assembled(EX["get_trigger_state"]))
        for key in ("get_device_type", "get_firmware_version", "get_device_name", "set_device_name",
                    "set_response_extended", "get_response_mode", "get_trigger_state"):
            self.assertIn(EX[key]["page_shows"]["name"], EX[key]["assembled_command"])

    def test_string_escapes(self):
        for raw, esc in EX["string_escapes"]["escapes"].items():
            self.assertEqual(drv.escape_string(raw), esc)
            self.assertEqual(drv.unescape_string(esc), raw)
        cmd = drv.build_set("DEVICE.NAME", 'a"b\\c|d')
        self.assertEqual(cmd, b'||>SET DEVICE.NAME "a\\"b\\\\c\\|d"\r\n')

    def test_non_printable_body_refused(self):
        with self.assertRaises(ValueError):
            drv.build_command("GET", "DEVICE\tNAME")


class ParseTests(unittest.TestCase):
    def test_get_reply(self):
        e = EX["get_datamatrix_extended"]
        self.assertEqual(drv.parse_value(b(e["reply"])), "ON")
        self.assertTrue(drv.parse_bool(drv.parse_value(b(e["reply"]))))
        self.assertEqual(drv.parse_value(b(EX["get_datamatrix_extended_guide"]["reply"])), "ON")

    def test_set_ack(self):
        r = drv.parse_ack(b(EX["set_datamatrix_extended"]["reply"]))
        self.assertEqual((r.status, r.data), (0, ""))
        with self.assertRaises(ProtocolError):
            drv.parse_ack(b"||[0]ON\r\n")

    def test_command_id_echo(self):
        # assembled from the rule; no page shows a reply line with a command id
        self.assertIn("command-id", RULE["header_format"])
        r = drv.parse_reply(b"||0:123[0]ON\r\n")
        self.assertEqual((r.status, r.command_id, r.data), (0, 123, "ON"))

    def test_silent_reply_is_typed(self):
        with self.assertRaises(drv.DmccSilentReply):
            drv.parse_reply(b(EX["get_datamatrix_silent"]["reply"]))

    def test_trigger_exchange_shape(self):
        e = EX["trigger_extended_exchange"]
        ack, rest = e["reply"].split("\r\n", 1)
        self.assertEqual(drv.parse_ack(b(ack + "\r\n")).status, 0)
        self.assertTrue(rest.startswith("||[1]"))
        # the document gives a placeholder, so the data here is an instance chosen for the test
        line = b"||[1]" + base64.b64encode(b"ABC-123") + b"\r\n"
        self.assertEqual(drv.parse_read_string(line), "ABC-123")
        with self.assertRaises(ProtocolError):
            drv.parse_read_string(b"||[1]not base64!\r\n")
        with self.assertRaises(ProtocolError):
            drv.parse_read_string(b"||[0]\r\n")

    def test_status_codes_become_typed_errors(self):
        expect = {100: drv.DmccUnidentifiedError, 101: drv.DmccCommandInvalid,
                  102: drv.DmccParameterInvalid, 103: drv.DmccChecksumIncorrect,
                  104: drv.DmccParameterRejected, 105: drv.DmccReaderUnavailable}
        for code, cls in expect.items():
            self.assertIn(str(code), RULE["codes"])
            with self.assertRaises(cls) as cm:
                drv.parse_reply(error_line(code))
            self.assertIsInstance(cm.exception, DeviceError)
            self.assertEqual(cm.exception.code, code)
            self.assertEqual(core.error_to_dict(cm.exception)["type"], cls.__name__)
        self.assertTrue(issubclass(drv.DmccParameterRejected, CommandRejected))
        self.assertEqual(drv.parse_reply(b(EX["status_0"]["reply"])).status, 0)

    def test_unknown_status_and_garbage(self):
        with self.assertRaises(DeviceError):
            drv.parse_reply(b"||[42]\r\n")
        with self.assertRaises(ProtocolError):
            drv.parse_reply(b"||x[0]\r\n")
        with self.assertRaises(ProtocolError):
            drv.parse_reply(b"||1[0]ON\r\n")  # checksum replies are not verified
        with self.assertRaises(ProtocolError):
            drv.parse_bool("MAYBE")
        self.assertEqual(drv.parse_string('"a\\"b"'), 'a"b')


class TwinTests(unittest.TestCase):
    def link(self, scenario=None, **kw):
        clock = VirtualClock()
        twin = TWIN()
        twin.reset(scenario or {}, 7)
        t = LoopbackTransport(twin, clock)
        return twin, t, clock, drv.Backend(t, **kw)

    def extended(self, scenario=None, **kw):
        twin, t, clock, be = self.link(scenario, **kw)
        be.set_response_mode(1)
        return twin, t, clock, be

    def test_starts_silent_and_switches_to_extended(self):
        twin, t, clock, be = self.link()
        # silent replies have no footer (reference), so a GET cannot be framed and times out
        with self.assertRaises(TransportTimeout):
            be.get_device_type()
        self.assertEqual(be.set_response_mode(1), 1)
        self.assertEqual(be.get_response_mode(), 1)
        self.assertEqual(twin.hidden()["response_mode"], 1)

    def test_silent_set_and_invalid_get_no_reply(self):
        twin, t, clock, be = self.link()
        t.write(drv.build_set("SYMBOL.DATAMATRIX", False))
        with self.assertRaises(TransportTimeout):
            t.read_until(b"\r\n", 0.5)
        t.write(b"||>FROB IT\r\n")
        with self.assertRaises(TransportTimeout):
            t.read_until(b"\r\n", 0.5)
        self.assertFalse(twin.hidden()["datamatrix_enabled"])

    def test_identity_reads(self):
        twin, t, clock, be = self.extended()
        self.assertEqual(be.get_device_type(), P["device_type"])
        self.assertEqual(be.get_firmware_version(), P["firmware_version"])
        self.assertEqual(be.get_device_name(), P["device_name"])

    def test_name_round_trip_with_escapes(self):
        twin, t, clock, be = self.extended()
        be.set_device_name('line "3" | A')
        self.assertEqual(be.get_device_name(), 'line "3" | A')
        with self.assertRaises(drv.DmccParameterInvalid):
            be.set_device_name("x" * (int(P["device_name_max_chars"]) + 1))

    def test_read_only_and_unknown(self):
        twin, t, clock, be = self.extended()
        with self.assertRaises(drv.DmccParameterInvalid):
            be._set("DEVICE.TYPE", "X")
        with self.assertRaises(drv.DmccParameterInvalid):
            be._get("NO.SUCH-PARAM")
        be._send(b"||>FROB IT\r\n")
        with self.assertRaises(drv.DmccCommandInvalid):
            drv.parse_reply(be._read_line())
        be._send(b"||>TRIGGER MAYBE\r\n")
        with self.assertRaises(drv.DmccParameterInvalid):
            drv.parse_reply(be._read_line())

    def test_checksum_header_gets_103(self):
        twin, t, clock, be = self.extended()
        be._send(b"||1>GET DEVICE.TYPE\r\n")
        with self.assertRaises(drv.DmccChecksumIncorrect) as cm:
            drv.parse_reply(be._read_line())
        self.assertEqual(cm.exception.code, 103)

    def test_command_ids_echo(self):
        twin, t, clock, be = self.extended(use_command_ids=True)
        self.assertEqual(be.get_device_type(), P["device_type"])
        be._send(drv.build_get("DEVICE.NAME", 77))
        self.assertEqual(drv.parse_reply(be._read_line()).command_id, 77)

    def test_no_code_gives_no_read(self):
        twin, t, clock, be = self.extended(noread_string=P["noread_string"])
        t0 = clock.now()
        r = be.trigger_on()
        self.assertEqual((r.data, r.no_read), (P["noread_string"], True))
        self.assertAlmostEqual(clock.now() - t0, P["noread_timeout_s"], places=6)
        self.assertEqual(twin.hidden()["no_reads"], 1)

    def test_world_code_changes_the_readout(self):
        twin, t, clock, be = self.extended(noread_string=P["noread_string"])
        self.assertTrue(be.trigger_on().no_read)
        twin.world({"world": "show_code", "args": {"data": "LOT-42|A"}})
        r = be.trigger_on()
        self.assertEqual((r.data, r.no_read), ("LOT-42|A", False))
        twin.world({"world": "remove_code", "args": {}})
        self.assertTrue(be.trigger_on().no_read)
        h = twin.hidden()
        self.assertEqual((h["triggers"], h["good_reads"], h["no_reads"]), (3, 1, 2))

    def test_datamatrix_off_misses_a_datamatrix_code(self):
        twin, t, clock, be = self.extended({"code_in_view": True, "code_data": "SN-9"},
                                           noread_string=P["noread_string"])
        self.assertTrue(be.get_datamatrix_enabled())
        self.assertEqual(be.trigger_on().data, "SN-9")
        be.set_datamatrix_enabled(False)
        self.assertFalse(be.get_datamatrix_enabled())
        self.assertTrue(be.trigger_on().no_read)
        twin.world({"world": "show_code", "args": {"data": "CODE128-1", "symbology": "other"}})
        self.assertEqual(be.trigger_on().data, "CODE128-1")

    def test_unknown_noread_text_leaves_no_read_open(self):
        twin, t, clock, be = self.extended()
        self.assertIsNone(be.trigger_on().no_read)

    def test_trigger_while_reading_is_rejected_104(self):
        twin, t, clock, be = self.extended()
        t.write(drv.build_trigger(True))
        self.assertEqual(drv.parse_ack(t.read_until(b"\r\n", 1.0)).status, 0)
        self.assertEqual(twin.hidden()["reading"], True)
        t.write(drv.build_get("TRIGGER"))
        self.assertEqual(drv.parse_value(t.read_until(b"\r\n", 0.1)), "1")
        t.write(drv.build_trigger(True))
        with self.assertRaises(drv.DmccParameterRejected) as cm:
            drv.parse_reply(t.read_until(b"\r\n", 0.1))
        self.assertIsInstance(cm.exception, CommandRejected)
        self.assertEqual(drv.parse_read_string(t.read_until(b"\r\n", 5.0)), P["noread_string"])
        self.assertEqual(be.get_trigger_state(), 0)
        be.trigger_off()
        self.assertEqual(twin.hidden()["rejected_triggers"], 1)

    def test_silent_trigger_sends_raw_data(self):
        twin, t, clock, be = self.link({"code_in_view": True, "code_data": "RAW-1"})
        t.write(drv.build_trigger(True))
        # bare data, no header and no footer (reference, silent format)
        self.assertEqual(t.read(5, 1.0), b"RAW-1")
        with self.assertRaises(TransportTimeout):
            t.read(1, 5.0)

    def test_twin_accepts_empty_scenario_and_never_reads_wall_clock(self):
        with mock.patch("time.time", side_effect=AssertionError("wall clock")), \
                mock.patch("time.monotonic", side_effect=AssertionError("wall clock")):
            twin, t, clock, be = self.extended({})
            be.trigger_on()
            json.dumps(twin.hidden())

    def test_partial_frames_buffer(self):
        twin, t, clock, be = self.extended()
        t.write(b"||>GET DEVI")
        t.write(b"CE.TYPE\r\n")
        self.assertEqual(drv.parse_value(t.read_until(b"\r\n", 1.0)), P["device_type"])

    def test_params_have_sources(self):
        with open(os.path.join(ROOT, "params", "cognex_dmcc.json")) as f:
            raw = json.load(f)
        for k, v in raw.items():
            if k.startswith("_"):
                continue
            self.assertIn(v["source"], ("published", "derived", "assumed"), k)
            for key in ("value", "unit", "url", "note"):
                self.assertIn(key, v, k)
            if v["source"] == "published":
                self.assertTrue(v["url"].startswith("https://"), k)


if __name__ == "__main__":
    unittest.main()
