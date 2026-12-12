"""Independent identity and failure checks on generated metadata fragments."""

import unittest
from datetime import datetime, timedelta, timezone

from core import ProtocolError
from drivers.readbacks.spectrum_metadata import MAX_HEADER_BYTES, MODELS, read_identity

SOURCE = "sciex-triple-quad-6500"
T0 = datetime(2026, 12, 12, 18, tzinfo=timezone.utc)
TERMS = {
    "agilent-6470b-triple-quadrupole-lc-ms": "MS:1000936",
    "agilent-6495c-triple-quadrupole-lc-ms": "MS:1000937",
    "agilent-6546-lc-q-tof": "MS:1003536",
    "bruker-rapiflex-maldi-pharmapulse": "MS:1003474",
    "bruker-timstof-pro-2": "MS:1003230",
    "sciex-triple-quad-6500": "MS:1002595",
    "sciex-triple-quad-7500": "MS:1003144",
    "sciex-zenotof-7600": "MS:1003293",
    "shimadzu-lcms-2050": "MS:1003563",
    "waters-acquity-qda-mass-detector": "MS:1003505",
    "waters-xevo-tq-xs": "MS:1002730",
}
NS = "http://psi.hupo.org/ms/mzml"
SERIAL = '<cvParam cvRef="MS" accession="MS:1000529" name="instrument serial number" value="unit-secret"/>'


def header(model=SOURCE, indexed=False, grouped=False, extra=""):
    terms = '<cvParam cvRef="MS" accession="%s" name="%s"/>' % MODELS[model] + SERIAL
    group = ""
    if grouped:
        group = ('<referenceableParamGroupList count="1"><referenceableParamGroup id="G">'
                 + terms + '</referenceableParamGroup></referenceableParamGroupList>')
        terms = '<referenceableParamGroupRef ref="G"/>'
    return (
        (f'<indexedmzML xmlns="{NS}">' if indexed else "")
        + f'<mzML xmlns="{NS}" version="1.1.0"><cvList><cv id="MS"/></cvList>'
        + group
        + '<instrumentConfigurationList count="2">'
          '<instrumentConfiguration id="unrelated"/>'
          '<instrumentConfiguration id="chosen">' + terms + extra
        + '</instrumentConfiguration></instrumentConfigurationList>'
          '<run id="run-secret" defaultInstrumentConfigurationRef="chosen" '
          'startTimeStamp="2026-12-12T10:00:00-08:00">'
    ).encode()


def check(prefix, **overrides):
    args = dict(hall_id=SOURCE, expected_serial="unit-secret", expected_run="run-secret",
                earliest=T0, latest=T0 + timedelta(seconds=5))
    return read_identity(prefix, **dict(args, **overrides))


class MetadataTests(unittest.TestCase):
    def test_all_models_and_output_whitelist(self):
        self.assertEqual(set(TERMS), set(MODELS))
        for hall_id, expected in TERMS.items():
            with self.subTest(hall_id=hall_id):
                self.assertEqual(check(header(hall_id), hall_id=hall_id), {
                    "hall_id": hall_id, "model_accession": expected,
                    "scope": "mzml_default_instrument_header", "started_utc": T0.isoformat()
                })

    def test_indexed_grouped_and_no_body_inspection(self):
        self.assertEqual(check(header(indexed=True, grouped=True) + b'<unexamined'), check(header()))

    def test_exact_unit_and_model(self):
        for before, after in [(b"MS:1002595", b"MS:1002594"),
                              (b"Triple Quad 6500+", b"Triple Quad 6500"),
                              (b"unit-secret", b"another"), (b"run-secret", b"archive"),
                              (b'cvRef="MS"', b'cvRef="X"'), (b'id="MS"', b'id="other"'),
                              (SERIAL.encode(), b"")]:
            with self.subTest(before=before), self.assertRaises(ProtocolError):
                check(header().replace(before, after))

    def test_exact_configuration_and_ambiguities(self):
        other = '<cvParam cvRef="MS" accession="MS:1002594" name="Triple Quad 6500"/>'
        for bad in [header(extra=SERIAL), header(extra=other),
                    header(grouped=True).replace(b'ref="G"', b'ref="missing"'),
                    header().replace(b'id="unrelated"', b'id="chosen"'),
                    header().replace(b'Ref="chosen"', b'Ref="unrelated"'),
                    header().replace(b'Ref="chosen"', b'Ref="missing"')]:
            with self.assertRaises(ProtocolError):
                check(bad)

    def test_run_start_bounds(self):
        for stamp in (b"2026-12-12T17:59:59Z", b"2026-12-12T18:00:06Z",
                      b"2026-12-12T18:00:00", b"2026-12-12T18:00:00+00:60",
                      b"2026-12-32T18:00:00Z"):
            with self.subTest(stamp=stamp), self.assertRaises(ProtocolError):
                check(header().replace(b"2026-12-12T10:00:00-08:00", stamp))
        self.assertEqual(check(header().replace(b"10:00:00-08:00", b"18:00:05Z"))["started_utc"],
                         "2026-12-12T18:00:05+00:00")

    def test_header_boundaries_and_declarations(self):
        for bad in [b"", header()[:-3], b'<!DOCTYPE mzML>' + header(),
                    header().replace(NS.encode(), b"wrong"), header().replace(b'1.1.0', b'1.0.0'),
                    header() + (b"x" * MAX_HEADER_BYTES), b"<other/>", "filename"]:
            with self.assertRaises(ProtocolError):
                check(bad)

    def test_require_comparator(self):
        for overrides in ({"expected_run": " "}, {"expected_serial": None}, {"hall_id": "other"},
                          {"latest": T0.replace(tzinfo=None)}, {"earliest": T0 + timedelta(days=1)}):
            with self.assertRaises(ProtocolError) as raised:
                check(header(), **overrides)
            self.assertNotIn("secret", str(raised.exception))

    def test_equal_unknown_values_do_not_identify_a_record(self):
        for placeholder in ("n/a", "unknown", "-", "NULL", "not set"):
            with self.assertRaises(ProtocolError):
                check(header().replace(b"unit-secret", placeholder.encode()), expected_serial=placeholder)
            with self.assertRaises(ProtocolError):
                check(header().replace(b"run-secret", placeholder.encode()), expected_run=placeholder)
