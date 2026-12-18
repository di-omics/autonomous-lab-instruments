"""Exercise data-only routes on synthetic exports and mocked responses.

There are 100 data-only catalog IDs and 104 routes. Four NovoCyte entries expose both
a CSV column reader and an independent FCS identity check. The CSV and
Insight parsers cannot identify an instrument. Captured file labels and
host-supplied identity remain conditional. These checks cannot establish
physical control, accuracy, or export support on an installed unit.
"""

from datetime import datetime, timedelta, timezone
import io
import json
import unittest
from unittest.mock import patch

from core import ProtocolError
from drivers.readbacks import cary_export, element_inventory, imager_export, metrology_export, optical_export
from tests import test_cary_export, test_element_inventory, test_imager_export, test_metrology_export, test_optical_export
from drivers.readbacks import spectroscopy_export, imagexpress_export, octet_export
from tests import test_spectroscopy_export, test_imagexpress_export, test_octet_export
from drivers.readbacks import archive_identity, autosuite_files, metadata_records, xl20_export
from tests import test_archive_identity, test_autosuite_files, test_metadata_records, test_xl20_export
from expansion import cytometry
from expansion.biophysics import insight
from expansion.imaging import luxendo
from fleet.backends import BackendRegistry
from tests import test_fcs_identity as fcs, test_image_metadata as image
from tests import test_sevenexcellence as meter, test_spectrum_metadata as spectrum
from tests import test_result_tables as tables, test_trios_identity as trios


METADATA_PAIRS = {
    key: fixtures.pair
    for reader, fixtures in ((spectroscopy_export, test_spectroscopy_export),
                             (cary_export, test_cary_export), (element_inventory, test_element_inventory),
                             (imager_export, test_imager_export), (metrology_export, test_metrology_export),
                             (optical_export, test_optical_export))
    for key in reader.MODELS
}

# These formats need independent run or plate records. Do not expose them
# through check_identity.py, whose only secondary input is a serial number.
RECORD_PAIRS = {
    key: fixtures.pair
    for reader, fixtures in ((imagexpress_export, test_imagexpress_export),
                             (archive_identity, test_archive_identity), (autosuite_files, test_autosuite_files),
                             (metadata_records, test_metadata_records), (xl20_export, test_xl20_export),
                             (octet_export, test_octet_export))
    for key in reader.MODELS
}
ALL_PAIRS = {**METADATA_PAIRS, **RECORD_PAIRS}

CSV_IDS = {"agilent-novocyte-" + s for s in ("advanteon", "opteon", "penteon", "quanteon")}
INSIGHT_IDS = {"cytiva-biacore-" + s for s in ("1k", "1k-plus", "1s", "8k", "8s", "8s-plus")}
MICROSCOPES = {"zeiss-lightsheet-7": ("1", "test-B"), "zeiss-lattice-lightsheet-7": ("0", "test-A")}
MUVI = "bruker-muvi-spim"


def _insight_pair(check, key, read):
    """The shared transport preserves a synthetic object and rejects a non-object."""
    check.assertIs(read, insight.read_run_response)
    request = {"fixture_id": key}
    with patch("expansion.biophysics.insight.http.client.HTTPSConnection") as constructor:
        conn = constructor.return_value
        response = conn.getresponse.return_value
        response.status = 200
        response.read.side_effect = [json.dumps(request).encode(), b"[]"]
        args = ("https://server.test/api", "eA==", request)
        check.assertEqual(read(*args), request)
        with check.assertRaises(ValueError):
            read(*args)
        check.assertEqual(conn.close.call_count, 2)
        check.assertEqual(conn.request.call_count, 2)
        for call in conn.request.call_args_list:
            check.assertEqual(json.loads(call.kwargs["body"]), request)


def _export_pair(check, key, model, read):
    """Return only after a bound reader accepts a fixture and rejects a fault."""
    if key in ALL_PAIRS:
        good, bad, kw = ALL_PAIRS[key](key)
        options = dict(host_confirmed_hall_id=key, **kw)
        report = read(good, **options)
        check.assertEqual(report["hall_id"], key)
        check.assertIs(report["hardware_verified"], False)
        with check.assertRaises(ProtocolError, msg=key):
            read(bad, **options)
        return
    if key in tables.MODELS:
        tables.accept_and_reject(check, key, read)
        return
    if key in fcs.MODELS:
        payload = fcs._TEXT.replace(b"CytoFLEX LX", model.encode())
        args = (fcs._header(payload), payload)
        options = dict(expected_serial="Test-19", expected_local_start=fcs._START)
        fault = dict(expected_serial="other-unit")
        expected = {"started_local": fcs._START.isoformat()}
    elif key in spectrum.TERMS:
        args = (spectrum.header(key),)
        options = dict(expected_serial="unit-secret", expected_run="run-secret",
                       earliest=spectrum.T0, latest=spectrum.T0 + timedelta(seconds=5))
        fault = dict(expected_run="other-run")
        expected = {"model_accession": spectrum.TERMS[key]}
    elif key in trios.MODELS:
        args = (json.dumps(trios.record(kind=model)).encode(),)
        options = dict(expected_serial="SYNTHETIC", earliest=trios.T0,
                       latest=trios.T0 + timedelta(seconds=1))
        fault = dict(expected_serial="other-unit")
        expected = {"type_match": "literal_model_label"}
    elif key in MICROSCOPES:
        index, serial = MICROSCOPES[key]
        ref = "Instrument:" + index
        payload = image._XML.replace(b'InstrumentRef ID="Instrument:1"',
                                     f'InstrumentRef ID="{ref}"'.encode())
        args = (payload,)
        start = datetime(2026, 12, 12, 12, tzinfo=timezone.utc)
        options = dict(expected_serial=serial, image_id="Image:0", acquired_from=start,
                       acquired_through=start + timedelta(minutes=1))
        fault = dict(image_id="Image:9")
        expected = {"instrument_ref": ref}
    elif key == meter.HALL_ID:
        args = (meter._XML,)
        options = dict(host_confirmed_hall_id=key, expected_local_time=meter._CLOCK,
                       expected_group="MeasType1:A")
        fault = dict(expected_local_time=meter._CLOCK + timedelta(seconds=1))
        expected = {"identity_source": "host", "hardware_verified": False, "result_value": "7.0500"}
    else:
        raise AssertionError(f"no synthetic export for {key}")

    report = read(*args, **options)
    check.assertEqual(report["hall_id"], key)
    for field, value in expected.items():
        check.assertEqual(report[field], value, f"{key} {field}")
    with check.assertRaises(ProtocolError, msg=key):
        read(*args, **dict(options, **fault))


def synthetic_ids(registry):
    """Replay the exact registered routes, returning each covered data-only ID once."""
    check = unittest.TestCase()
    ids = {key for key in registry.entries if registry.describe(key)["coverage"] == "data_only"}
    exports = (set(fcs.MODELS) | set(spectrum.TERMS) | set(trios.MODELS) | set(MICROSCOPES) | {meter.HALL_ID}
               | set(tables.MODELS) | set(ALL_PAIRS))
    # An explicit export can coexist with a device reader. Test both, count only
    # the primary category under adapter_checks and never fall back to a file.
    for key in sorted(exports - ids):
        check.assertEqual(registry.describe(key)["coverage"], "device_facing")
        _export_pair(check, key, registry.entry(key)["model"], registry.export(key).operation)
    exports &= ids
    check.assertEqual(len(exports), 94)
    check.assertTrue(CSV_IDS <= set(fcs.MODELS))
    check.assertEqual(ids, exports | INSIGHT_IDS)
    completed = set()
    for key in sorted(ids):
        read = registry.adapter(key)
        if key in CSV_IDS:
            check.assertIs(read, cytometry.read_event_csv)
            check.assertEqual(read(io.StringIO("A,B\n1,2\n"), "B"), [2.0])
            with check.assertRaises(ValueError):
                read(io.StringIO("A,B\n1,NaN\n"), "B")
            read = registry.readback(key).operation

        if key in exports:
            _export_pair(check, key, registry.entry(key)["model"], read)
        elif key in INSIGHT_IDS:
            _insight_pair(check, key, read)
        else:
            raise AssertionError(f"unexpected route for {key}")
        completed.add(key)
    check.assertEqual(completed, ids)
    return completed


class ResultRoutes(unittest.TestCase):
    def test_data_only_routes(self):
        self.assertEqual(len(synthetic_ids(BackendRegistry())), 100)

    def test_muvi_legacy_export(self):
        registry = BackendRegistry()
        self.assertEqual(registry.describe(MUVI)["coverage"], "device_facing")
        read = registry.adapter(MUVI)
        check = self
        check.assertIs(read, luxendo.decode_capabilities)
        msg = json.dumps({"type": "operation", "data": {
            "device": "system", "command": "devicestatus", "scopetype": "MuVi-SPIM",
            "capabilities": ["fixture"]}})
        topic = "CAFE/embedded/system"
        report = read(topic, msg, expected_serial="CAFE")
        check.assertEqual(report, {"serial": "CAFE", "scopetype": "MuVi-SPIM",
                                   "capabilities": ["fixture"]})
        with check.assertRaises(ValueError):
            read(topic, msg, expected_serial="FACE")
