"""Exercise the offline CLI with synthetic files and mocked private input."""

import contextlib
import getpass
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import warnings

from drivers.readbacks import cary_export, element_inventory, imager_export, metrology_export, optical_export
from fleet.backends import BackendRegistry
from tests.test_result_routes import METADATA_PAIRS
from tools import check_identity as cli


CARY = "agilent-cary-60"
ELEMENT = "element-biosciences-aviti"
SONY = "sony-biotechnology-ma900"


def invoke(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(args)
    return code, out.getvalue(), err.getvalue()


def options(key, path):
    return "--model", key, "--file", str(path), "--host-confirmed"


class CheckIdentity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = BackendRegistry()

    def test_exact_list_and_isolated_demo(self):
        code, out, err = invoke("--list")
        self.assertEqual((code, err), (0, ""))
        rows = json.loads(out)["models"]
        self.assertEqual(len(rows), 13)
        self.assertEqual({r["hall_id"] for r in rows}, set(METADATA_PAIRS))
        self.assertEqual(sum(r["serial_required"] for r in rows), 10)
        script = Path(__file__).resolve().parents[1] / "tools" / "check_identity.py"
        result = subprocess.run([sys.executable, "-B", "-I", str(script), "--demo"],
                                stdin=subprocess.DEVNULL, capture_output=True, check=True, timeout=30)
        self.assertFalse(result.stderr)
        demo = json.loads(result.stdout)
        self.assertEqual((demo["mode"], demo["accepted"], demo["rejected"]), ("synthetic", 13, 13))
        self.assertFalse(demo["hardware_verified"])
        self.assertEqual({row["hall_id"] for row in demo["results"]}, set(cli.ROUTES))
        self.assertTrue(all(row["mismatch_rejected"] for row in demo["results"]))

    def test_demo_never_counts_unexpected_outcomes(self):
        good, bad, kw = METADATA_PAIRS[CARY](CARY)
        for pair in ((good, good, kw), (bad, bad, kw)):
            with patch.dict(METADATA_PAIRS, {CARY: lambda key: pair}):
                with self.assertRaises(Exception):
                    cli._demo(self.registry)

    def test_file_routes_redacted(self):
        with tempfile.TemporaryDirectory() as root, patch("fleet.backends.BackendRegistry", return_value=self.registry):
            path = Path(root) / "PRIVATE-PATH"
            for key, pair in METADATA_PAIRS.items():
                good, bad, kwargs = pair(key)
                serial = kwargs.get("expected_serial", "PRIVATE-SERIAL")
                for payload, expected in ((good, 0), (bad, 1)):
                    path.write_bytes(payload)
                    with patch.object(sys, "stdin", isatty=lambda: True), patch.object(
                            getpass, "getpass", return_value=serial) as ask:
                        code, out, err = invoke(*options(key, path))
                    self.assertEqual(code, expected, key)
                    self.assertEqual(ask.call_count, int("expected_serial" in kwargs))
                    for hidden in (serial, str(path), "private", "5.0.0.999", "1.22.333"):
                        self.assertNotIn(hidden.lower(), (out + err).lower())
                    if expected:
                        self.assertFalse(out)
                    else:
                        row = json.loads(out)
                        self.assertEqual(row["mode"], "file")
                        self.assertEqual(row["hall_id"], key)
                        self.assertFalse(row["hardware_verified"])
                        self.assertTrue(row["metadata_match"])

    def test_private_serial_required_without_echo_fallback(self):
        def fallback(prompt):
            warnings.warn("PRIVATE", getpass.GetPassWarning)
            self.fail("must stop before an echo fallback")

        with patch("fleet.backends.BackendRegistry", return_value=self.registry), patch.object(
                cli, "_read_file") as read, patch.object(getpass, "getpass", side_effect=fallback) as ask:
            for tty in (False, True):
                with patch.object(sys, "stdin", isatty=lambda: tty):
                    code, out, err = invoke(*options(ELEMENT, "PRIVATE"))
                self.assertEqual((code, out), (2, ""))
                self.assertIn("terminal", err)
                self.assertNotIn("PRIVATE", err)
            ask.assert_called_once()
            read.assert_not_called()

    def test_invalid_args_rejected_before_access(self):
        with patch.object(cli, "_run") as run:
            for args in ((), ("--list", "--file", "PRIVATE"), ("--demo", "--host-confirmed"),
                         ("--model", CARY, "--file", "PRIVATE"), ("--list", "--demo"),
                         options("bionex-solutions-hig4", "PRIVATE"), options("PRIVATE", "PRIVATE"),
                         options(CARY, "PRIVATE") + ("--serial", "PRIVATE"), ("--host",)):
                code, out, err = invoke(*args)
                self.assertEqual((code, out), (2, ""))
                self.assertNotIn("PRIVATE", err)
            run.assert_not_called()

    def test_nonregular_and_size_limits(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "data"
            for reader in (cary_export, imager_export, element_inventory, metrology_export):
                with path.open("wb") as stream:
                    stream.truncate(reader.LIMIT + 1)
                with self.assertRaises(ValueError):
                    cli._read_file(path, reader)
            blocked = [Path(root)]
            if hasattr(os, "mkfifo"):
                fifo = Path(root) / "fifo"
                os.mkfifo(fifo)
                blocked.append(fifo)
            if os.name == "posix":
                link = Path(root) / "link"
                link.symlink_to(path)
                blocked.append(link)
            with patch("builtins.open") as opened:
                for item in blocked:
                    with self.assertRaises(ValueError):
                        cli._read_file(item, cary_export)
                opened.assert_not_called()

    def test_fcs_reads_only_header_and_primary_text(self):
        for key in optical_export.MODELS:
            with self.subTest(key=key):
                prefix = METADATA_PAIRS[key](key)[0]
                start = int(prefix[10:18])
                raw = prefix[:58] + b"x" * (start - 58) + prefix[start:] + b"PRIVATE-TRAILER"
                stream = Mock(wraps=io.BytesIO(raw))
                self.assertEqual(cli._fcs_prefix(stream, len(raw), optical_export._LIMIT), prefix)
                self.assertEqual([c.args for c in stream.read.call_args_list], [(58,), (len(prefix) - start,)])
                stream.seek.assert_called_once_with(start)

    def test_fcs_rejects_bad_header_before_reading_text(self):
        raw = METADATA_PAIRS[SONY](SONY)[0]
        for invalid in (raw[:57], raw[:18] + b"99999999" + raw[26:],
                        raw[:26] + b"     100" + raw[34:], raw[:10] + b"00000+58" + raw[18:]):
            stream = Mock(wraps=io.BytesIO(invalid))
            with self.assertRaises(ValueError):
                cli._fcs_prefix(stream, len(invalid), optical_export._LIMIT)
            stream.read.assert_called_once_with(58)

    def test_wrong_binding_blocked_and_error_redacted(self):
        registry = Mock()
        registry.readback.return_value = self.registry.readback(ELEMENT)
        with patch("fleet.backends.BackendRegistry", return_value=registry), patch.object(cli, "_read_file") as read:
            self.assertEqual(invoke(*options(CARY, "PRIVATE"))[0], 1)
            read.assert_not_called()
        with patch.object(cli, "_run", side_effect=OSError("PRIVATE")):
            code, out, err = invoke(*options(CARY, "PRIVATE"))
        self.assertEqual((code, out), (1, ""))
        self.assertNotIn("PRIVATE", err)
