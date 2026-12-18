"""Synthetic, read-only checks of registry selection and reply handling.

The 39 Hall IDs resolve to 21 shared implementations. In particular the two
CLARIOstar entries, ten CORIO CD units, three MT-SICS entries and seven Ocean
Optics entries use family fixtures. None distinguishes physical models. The
OceanDirect tests cover only the serial guard. No device or SDK is opened.
The generic RV 10 and Temperature Module rows exercise the V-C and GEN2
implementations only. The BL-1300 response is a synthetic assumption.
"""

import importlib
import unittest
from unittest.mock import Mock

from core import ProtocolError
from drivers.opentrons_temp_gen2 import ACK
from fleet.backends import BackendRegistry
from tests.test_yolink_ys8003 import CLOCK_EPOCH, METHOD, SENSOR_ID, TWIN
from expansion.gap_readback.test_heracell import ScriptedPort, RESPONSE


CORIO = "expansion.circulators.driver.Backend.temperature"
OCEAN = "expansion.chemistry.oceandirect.read_pixel_spectrum"
HERACELL = "expansion.gap_readback.heracell.Backend.temperatures"
FAMILIES = {
    "agilent_minihub": ["agilent-labware-minihub"],
    "bmg_clariostar": ["bmg-labtech-clariostar", "bmg-labtech-clariostar-plus"],
    "cognex_dmcc": ["cognex-dataman-370"],
    "huber_petite_fleur": ["huber-petite-fleur"],
    "ika_microstar_75_control": ["ika-microstar-7-5-control"],
    "ika_rct_digital": ["ika-rct-digital"],
    "ika_rv10_digital": ["ika-rv-10"],
    CORIO: ["julabo-corio-cd-" + n for n in
            ("1000f", "1200f", "1200fw", "200f", "300f", "310f", "449f", "450f", "600f", "800f")],
    "julabo_magio_ms_1000f": ["julabo-magio-ms-1000f"],
    "keyence_bl_1300": ["keyence-bl-1300"],
    "keyence_sr_1000": ["keyence-sr-1000"],
    "liconic_stx": ["liconic-stx220"],
    "metrohm_899": ["metrohm-899-coulometer"],
    "mettler_mtsics": [
        "mettler-toledo-laboratory-balances-with-mt-sics-excellence-xpr-xsr-and",
        "mettler-toledo-wx-and-wm-series-weigh-modules-mt-sics",
        "mettler-toledo-wxs205sdu-15"],
    OCEAN: ["ocean-optics-" + n for n in ("hr2", "hr4", "hr6", "sr2", "sr4", "sr6", "st")],
    "opentrons_temp_gen2": ["opentrons-temperature-module"],
    "kx2_barcode_version": ["paa-kx2-onboard-barcode-reader"],
    "sartorius_entris_ii": ["sartorius-entris-ii"],
    HERACELL: ["thermo-fisher-scientific-heracell-vios-160i-250i"],
    "vacuubrand_cvc3000": ["vacuubrand-cvc-3000"],
    "yolink_ys8003": ["yolink-ys8003-uc"],
}

# Adapter, known good reply, result, malformed reply. All transports are mocks.
SAMPLES = {
    "cognex_dmcc": ("get_device_type", b'||[0]"DM370"\r\n', "DM370", b"||x[0]\r\n"),
    "huber_petite_fleur": ("temperature", b"{S01FE70\r\n", -4.0, b"{S0209C4\r\n"),
    "ika_microstar_75_control": ("speed", b"412.0 4\r\n", {"rpm": 412}, b"7 1\r\n"),
    "ika_rct_digital": ("get_name", b"RCT digital\r\n", "RCT digital", b"\xff\n"),
    "ika_rv10_digital": ("speed", b"280 4\r\n", {"rpm": 280}, b"120 2\r\n"),
    CORIO: ("temperature", b" -12.8 \r\n", -12.8, b"NaN\r\n"),
    "julabo_magio_ms_1000f": ("temperature", [b"1\r\n", b" 72.6 \r\n"],
                              {"value": 72.6, "unit": "F"}, [b"2\r\n"]),
    "keyence_bl_1300": ("history", b"OK/NG/ERR/TIMING = 0/2/1/65535\r",
                         {"verification_ok": 0, "verification_ng": 2, "read_errors": 1, "trigger_inputs": 65535},
                         b"OK/NG/ERR/TIMING = 1/2/3/65536\r"),
    "keyence_sr_1000": ("firmware_version", b"OK,KEYENCE,SR-1000,2.01\r", "2.01", b"invalid\r"),
    "liconic_stx": ("check_transfer_sensor", b"1\r\n", True, b"2\r\n"),
    "metrohm_899": ("get_status", b"Ready;0\r\n", {"state": "Ready", "message": "0"}, b"Unknown;0\r\n"),
    "mettler_mtsics": ("request_serial_number", b'I4 A "SIM0123"\r\n', "SIM0123", b'ZZ A "SIM0123"\r\n'),
    "opentrons_temp_gen2": ("temperature", b"T:none C:21.378\r\n" + ACK,
                            {"current_c": 21.378, "target_c": None}, b"T:none C:nan\r\n" + ACK),
    "kx2_barcode_version": ("request_software_version", b"SIM 2.4\r", "SIM 2.4", b"\r"),
    "sartorius_entris_ii": ("weight", b"+   123.56 g  \r\n", {"grams": 123.56}, b"not a weight\r\n"),
    "vacuubrand_cvc3000": ("get_version", b"CVC 3000 V 1.23\r\n",
                           {"name": "CVC 3000", "version": "1.23"}, b"unknown\r\n"),
}


def _expected_adapter(name):
    if name.isidentifier():
        return importlib.import_module("drivers." + name).Backend
    module, _, attr = name.rpartition(".")
    if module.endswith(".Backend"):
        return importlib.import_module(module.rsplit(".", 1)[0]).Backend
    return getattr(importlib.import_module(module), attr)


def _probe(test, adapter, name, fault, *, version=None):
    """Assert the expected interpretation and return the actual result for recovery checks."""
    bus = Mock()
    if name in SAMPLES:
        method, good, expected, bad = SAMPLES[name]
        if version is not None:
            packet = {
                "keyence_sr_1000": ("OK,KEYENCE,SR-1000," + version + "\r", version),
                "kx2_barcode_version": (version + "\r", version),
                "vacuubrand_cvc3000": ("CVC 3000 V " + version + "\r\n",
                                     {"name": "CVC 3000", "version": version}),
            }
            raw, expected = packet[name]
            good = raw.encode("ascii")
        value = bad if fault else good
        if name == "huber_petite_fleur":
            bus.read.return_value = value
        elif isinstance(value, list):
            bus.read_until.side_effect = value
        else:
            bus.read_until.return_value = value
        args = {"model": "RV 10 digital V-C"} if name == "ika_rv10_digital" else {}
        actual = getattr(adapter(bus, **args), method)()
        test.assertEqual(actual, expected)
    elif name == "agilent_minihub":
        bus.call.return_value = (0, None) if fault else (0, 90)
        actual = adapter(bus).position_degrees()
        test.assertEqual(actual, 90.0)
    elif name == "bmg_clariostar":
        status = {"busy": False, "plate_detected": True, "drawer_open": False, "motors_enabled": True,
                  "temperature_bottom": None, "temperature_top": None}
        bus.call.return_value = {"busy": False} if fault else status.copy()
        actual = adapter(bus).request_status()
        test.assertEqual(actual, status)
    elif name == HERACELL:
        port = ScriptedPort(RESPONSE.replace(b"e9", b"00") if fault else RESPONSE)
        actual = adapter(port).temperatures()["actual_c"]
        test.assertEqual(actual, 24.99)
    elif name == "yolink_ys8003":
        twin = TWIN()
        twin.reset({}, 0)
        _, packet = twin.call(METHOD, targetDevice=SENSOR_ID)
        if fault:
            packet["data"]["state"]["humidity"] = -1
        bus.call.return_value = packet
        actual = adapter(bus, device_id=SENSOR_ID, now=lambda: CLOCK_EPOCH).read()
        test.assertEqual(actual["relative_humidity_pct"], 43.0)
    else:
        raise AssertionError("missing telemetry check for " + name)
    return actual


def check_serial_only(adapter, matches):
    """Stop the SDK double at the boundary after the serial check."""
    class EndOfIdentityCheck(Exception):
        pass

    device = Mock(spec_set=["get_serial_number", "get_formatted_spectrum"])
    device.get_serial_number.return_value = "demo" if matches else "wrong"
    device.get_formatted_spectrum.side_effect = EndOfIdentityCheck
    try:
        adapter(device, expected_serial="demo", expected_pixels=1)
    except EndOfIdentityCheck:
        if not matches:
            raise AssertionError("serial guard bypassed")
        return True
    except ValueError as exc:
        if matches or str(exc) != "Device serial number does not match the requested instrument":
            raise
        return False
    finally:
        device.get_serial_number.assert_called_once_with()
        if device.get_formatted_spectrum.call_count != int(matches):
            raise AssertionError("unexpected boundary after serial comparison")
    raise AssertionError("acquisition should be unreachable")


def synthetic_ids(registry):
    """Return only IDs with a verified mapping and a passing pair of mock controls."""
    test = unittest.TestCase()
    seen = set()
    for name, ids in FAMILIES.items():
        expected = _expected_adapter(name)
        for key in ids:
            test.assertNotIn(key, seen)
            row = registry.describe(key)
            test.assertEqual((row["hall_id"], row["local_adapter"], row["coverage"]),
                             (key, name, "device_facing"))
            adapter = registry.adapter(key)
            test.assertIs(adapter, expected, key)
            if name == OCEAN:
                for match in (True, False):
                    test.assertIs(check_serial_only(adapter, match), match)
            else:
                _probe(test, adapter, name, False)
                with test.assertRaises(ProtocolError, msg=key):
                    _probe(test, adapter, name, True)
            seen.add(key)
    return seen


class CatalogRoutes(unittest.TestCase):
    def test_shared_read_only_paths(self):
        registry = BackendRegistry()
        expected = {key for key in registry.entries if registry.describe(key)["local_role"]
                    in ("local_readback", "local_device_adapter")}
        self.assertEqual(synthetic_ids(registry), expected)
        self.assertEqual((len(expected), len(FAMILIES)), (39, 21))
