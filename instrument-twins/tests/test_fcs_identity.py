"""Construct metadata only. No FCS DATA segment is needed or supplied."""

import hashlib
import json
from expansion import core_lab
from datetime import datetime, timezone
from pathlib import Path
import unittest

from core import ProtocolError
from drivers.readbacks.fcs_identity import MODELS, read_identity


_START = datetime(2026, 12, 12, 4, 32, 3, 460000)
_TEXT = (b"/$BEGINSTEXT/0/$ENDSTEXT/0/$NEXTDATA/0/$cyt/CytoFLEX LX/$cytsn/Test-19/"
         b"$DATE/12-DEC-2026/$BTIM/04:32:03.46/Note/pair//test/")


def _header(text):
    end = 255 + len(text)
    return b"FCS3.1    " + b"".join(b"%8d" % i for i in (256, end, end+1, end+20, 0, 0))


def _check(text=_TEXT, header=None, **changes):
    opts = dict(hall_id="beckman-coulter-cytoflex-lx", expected_serial="Test-19",
                expected_local_start=_START)
    opts.update(changes)
    return read_identity(_header(text) if header is None else header, text, **opts)


class IdentityTests(unittest.TestCase):
    def test_multi_route_reader_rejects_the_wrong_model(self):
        from fleet.backends import BackendRegistry
        binding = BackendRegistry().readback("agilent-novocyte-quanteon")
        with self.assertRaises(ProtocolError):
            binding.operation(_header(_TEXT), _TEXT, expected_serial="Test-19", expected_local_start=_START)

    def test_models_match_catalog_and_round_trip(self):
        source = Path(__file__).resolve().parents[1] / "fleet/interfaces/catalog.json"
        rows = json.loads(source.read_text())["instruments"]
        # Core-lab cytometers join this reader once a real export shows their $CYT label.
        waiting = {p["id"] for p in core_lab.PROFILES}
        self.assertEqual(MODELS, {i: row["model"] for i, row in rows.items()
                                  if row["reference_family"] == "cytometry" and i not in waiting})
        for hall_id, model in MODELS.items():
            with self.subTest(hall_id=hall_id):
                text = _TEXT.replace(b"CytoFLEX LX", model.encode())
                self.assertEqual(_check(text, hall_id=hall_id), {
                    "hall_id": hall_id, "started_local": _START.isoformat(),
                    "metadata_sha256": hashlib.sha256(_header(text) + text).hexdigest(),
                })

    def test_second_resolution_with_custom_delimiter(self):
        text = _TEXT.replace(b"/", b"|").replace(b".46", b"")
        record = _check(text, _header(text)[:-16] + b" " * 16,
                        expected_local_start=_START.replace(microsecond=0))
        self.assertEqual(record["started_local"], "2026-12-12T04:32:03")

    def test_bad_or_missing_identity(self):
        for kwargs in (dict(expected_serial="test-19"), dict(hall_id="beckman-coulter-cytoflex-s"),
                       dict(expected_local_start=_START.replace(second=4)),
                       dict(expected_local_start=_START.replace(microsecond=460001))):
            with self.subTest(kwargs=kwargs), self.assertRaises(ProtocolError):
                _check(**kwargs)
        for key in (b"$cyt/", b"$cytsn/", b"$DATE/", b"$BTIM/"):
            with self.assertRaises(ProtocolError):
                _check(_TEXT.replace(key, b"other/"))

    def test_reject_malformed_or_ambiguous_text(self):
        for text in (_TEXT[:-1], _TEXT + b"key/", _TEXT + b"$CYT/other/",
                     _TEXT.replace(b"03.46", b"03.460"), _TEXT.replace(b"DEC", b"JAN"),
                     _TEXT.replace(b"$NEXTDATA/0", b"$NEXTDATA/1"),
                     _TEXT.replace(b"$BEGINSTEXT/0", b"$BEGINSTEXT/113"),
                     _TEXT.replace(b"Note", b"\xff"), _TEXT + b"/", b"", b"/" * 30):
            with self.assertRaises(ProtocolError):
                _check(text)

    def test_reject_bad_header_or_extra_bytes(self):
        h = _header(_TEXT)
        for header in (h.replace(b"3.1", b"3.0"), h[:-1], h + _TEXT,
                       h[:10] + b"     256" + b"       x" + h[26:],
                       h[:26] + b"     257" + h[34:], _header(_TEXT[:-1])):
            with self.assertRaises(ProtocolError):
                _check(header=header)
        with self.assertRaises(ProtocolError):
            _check(_TEXT + b"extra", header=h)

    def test_require_independent_inputs(self):
        for kwargs in (dict(expected_serial="N/A"), dict(expected_local_start=None),
                       dict(expected_local_start=_START.replace(tzinfo=timezone.utc)),
                       dict(hall_id="beckman-coulter-cytoflex-plate-loader")):
            with self.assertRaises(ValueError):
                _check(**kwargs)
