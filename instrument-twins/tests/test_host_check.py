"""The host tool asks first, makes one read, closes the client and logs a receipt."""

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile
from types import ModuleType
import unittest
from unittest.mock import patch

from tests.test_result_tables import FILES
from tools.host_check import main


def washer_module(serial):
    name = "pylabrobot.agilent.biotek.lhc.devices.washer_405ts"
    events = []

    async def record(self, event):
        events.append(event)

    async def number(self):
        events.append("read")
        return serial

    cls = type("Washer405TS", (), {"__module__": name, "__init__": lambda self, port: events.append(port),
                                   "setup": lambda self: record(self, "setup"), "stop": lambda self: record(self, "stop"),
                                   "get_serial_number": number})
    parts = name.split(".")
    modules = {".".join(parts[:i + 1]): ModuleType(parts[i]) for i in range(len(parts))}
    modules[name].Washer405TS = cls
    return modules, events


class HostChecks(unittest.TestCase):
    def run_tool(self, *argv, answer="yes"):
        asked = []
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(io.StringIO()):
            log = Path(folder) / "log.jsonl"
            code = main(["--log", str(log), *argv], ask=lambda text: asked.append(text) or answer)
            rows = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
        return code, rows, asked

    def test_declined_confirmation_opens_nothing(self):
        modules, events = washer_module("A1")
        with patch.dict(sys.modules, modules):
            self.assertEqual(self.run_tool("washer", "--port", "X", "--serial", "A1", answer="no")[:2], (1, []))
        self.assertEqual(events, [])

    def test_washer_is_read_once_and_always_closed(self):
        for label, code, field in (("A1", 0, "receipt"), ("B2", 2, "error")):
            modules, events = washer_module("A1")
            with self.subTest(label=label), patch.dict(sys.modules, modules):
                result, rows, _ = self.run_tool("washer", "--port", "X", "--serial", label)
                self.assertEqual((result, len(rows)), (code, 1))
                self.assertIn(field, rows[0])
                self.assertEqual(events, ["X", "setup", "read", "stop"])
                self.assertNotIn("A1", json.dumps(rows))

    def test_exports_need_no_connection_prompt(self):
        key = "qiagen-qiacuity"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "result.csv"
            path.write_bytes(FILES[key][0])
            code, rows, asked = self.run_tool("export", "--model", key, "--file", str(path))
            self.assertEqual((code, asked, rows[0]["receipt"]["values"]), (0, [], [42.5]))
            path.write_bytes(b"unrelated")
            code, rows, _ = self.run_tool("export", "--model", key, "--file", str(path))
            self.assertEqual((code, rows[0]["error"]["type"]), (2, "ProtocolError"))
