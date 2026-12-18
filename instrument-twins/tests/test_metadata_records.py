"""Fictional metadata only. No measurement fields or real device identifiers."""

import json
import unittest

from core import ProtocolError
from drivers.readbacks import metadata_records as m


def fixture(key):
    if key == m.XENIUM:
        refs = dict(experiment_uuid="fe12524b-7f41-4bec-86b7-000000000001",
                    analysis_uuid="fe12524b-7f41-4bec-86b7-000000000002",
                    calibration_uuid="fe12524b-7f41-4bec-86b7-000000000003")
        return (dict(instrument_sn="SIM-123", instrument_sw_version="1.0.2", analysis_sw_version="1.9.0", **refs),
                dict(expected_model="Xenium Analyzer", expected_serial="SIM-123",
                     expected_instrument_version="1.0.2", expected_analysis_version="1.9.0", **refs))
    kind = "plate reader aggregate document"
    unit_field = "equipment serial number"
    revision = "0.1.143"
    if key == m.LUX:
        model = field = "Varioskan LUX"
        software, version = "SkanIt Software 7.0 RE for Microplate Readers RE", "7.0.0.50"
        converter = "allotropy_thermo_fisher_scientific_skanit"
    elif key == m.SIGHT:
        model = field = "EnSight"
        software, version = "Kaleido", "2.0.3058.126"
        converter = "allotropy_revvity_kaleido"
    elif key == m.VISION:
        model, field = "EnVision 2105", "EnVision"
        software, version = "EnVision Workstation", "1.13.3009.1409"
        converter, revision = "allotropy_perkinelmer_envision", "0.1.152"
    elif key == m.T200:
        kind, unit_field = "binding affinity analyzer aggregate document", "device identifier"
        model, field = "Biacore T200", "BiacoreT200"
        software, version = "Biacore T200 Control Software", "2.0.1"
        converter = "allotropy_cytiva_biacore_t200_control"
    else:
        raise AssertionError(key)
    return {kind: {
        "device system document": {"model number": field, unit_field: "SIM-123"},
        "data system document": {"software name": software, "software version": version,
                                 "ASM converter name": converter, "ASM converter version": revision},
    }}, dict(expected_model=model, expected_unit="SIM-123", expected_software=version)


def pair(key):
    doc, args = fixture(key)
    good = json.dumps(doc).encode()
    return good, good.replace(b"SIM-123", b"SIM-124"), args


def read(key, payload, **kw):
    args = dict(pair(key)[2], hall_id=key, host_confirmed_hall_id=key)
    return m.ROUTES[key].operation(payload, **dict(args, **kw))


class MetadataRecords(unittest.TestCase):
    def test_exact_complete_redacted_projection(self):
        for key in m.MODELS:
            valid, invalid, kw = pair(key)
            report = read(key, valid)
            self.assertFalse(report["hardware_verified"])
            self.assertFalse(report["freshness_verified"])
            self.assertNotIn("SIM-", str(report))
            self.assertNotIn("fe12524b", str(report))
            if key != m.XENIUM:
                self.assertEqual(report["exact_variant_in_file"], key != m.VISION)
            with self.assertRaises(ProtocolError):
                read(key, invalid)
            for change in (dict(host_confirmed_hall_id="unknown"), dict(expected_model="EnVision"),
                           {"expected_serial" if key == m.XENIUM else "expected_unit": "unknown"}):
                with self.assertRaises(ValueError):
                    read(key, valid, **change)

    def test_ambiguous_unknown_and_malformed(self):
        for key in m.MODELS:
            doc, _ = fixture(key)
            valid = pair(key)[0]
            first = json.dumps(next(iter(doc))).encode()
            for bad in (b'{' + first + b': null,' + valid[1:], valid + b" " * 4096,
                        valid[:-1] + b',"extra": true}', b'{"k":NaN}', b'{}', b"[]", valid.decode(),
                        valid[:-1], b"[" * 1500, b'\x80', valid.replace(b"SIM-123", b"unknown")):
                with self.assertRaises(ProtocolError):
                    read(key, bad)

    def test_versions_and_unit_are_distinct(self):
        for key in (m.LUX, m.SIGHT, m.VISION, m.T200):
            payload = pair(key)[0]
            with self.assertRaises(ValueError):
                read(key, payload, expected_software="9.9.9999")
            for tag in (b"ASM converter version", b"ASM converter name", b"software version", b"software name",
                        b"model number", b"device identifier" if key == m.T200 else b"equipment serial number"):
                with self.assertRaises(ProtocolError):
                    read(key, payload.replace(tag, b"irrelevant"))

    def test_manifest_ids_and_revisions_cannot_substitute(self):
        key = m.XENIUM
        good, _, options = pair(key)
        for field in ("experiment_uuid", "analysis_uuid", "calibration_uuid"):
            for value in (None, "mismatch", "00000000-0000-0000-0000-000000000000"):
                with self.assertRaises(ValueError):
                    read(key, good, **{field: value})
            with self.assertRaises(ProtocolError):
                read(key, good.replace(options[field].encode(), b"missing"))
        with self.assertRaises(ValueError):
            read(key, good, calibration_uuid=options["experiment_uuid"])
        with self.assertRaises(ProtocolError):
            read(key, good, expected_analysis_version="1.0.2", expected_instrument_version="1.9.0")
