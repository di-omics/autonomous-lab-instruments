import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock

from core import ProtocolError, TransportTimeout
from drivers.readbacks.plr_status import MODELS, read_status


def handle(q):
    module, _, name = q.cls.rpartition(".")
    obj = type(name, (), {"__module__": "pylabrobot." + module})()
    obj.model = SimpleNamespace(value=q.variant)
    setattr(obj, q.method, AsyncMock())
    return obj


def selected(key):
    return dict(hall_id=key, host_confirmed_hall_id=key)


def fixture(key):
    q = MODELS[key]
    obj, kwargs = handle(q), selected(key)
    serial = "0001"
    if q.field in ("software_version", "serial_match"):
        kwargs["expected_serial"] = serial
    mock = getattr(obj, q.method)
    mock.return_value = {
        "error_codes": (0, 1, 2), "api_version": 3,
        "gripper_position_raw": SimpleNamespace(raw_payload=bytes(66), gripper_position=0.0),
        "scanner_state": SimpleNamespace(state="Failed", current_user="private-test"),
        "temperature_c": 0, "signed_rpm": -1, "cycle_flag": False,
        "software_version": SimpleNamespace(model=q.variant, serial_number=serial, software_version="7.0.1"),
        "serial_match": serial, "firmware": "v2.1",
        "versions": SimpleNamespace(unit="0002", touchscreen="0003", light_curtain="0004"),
        "available_nm": [450],
    }[q.field]
    return obj, mock, kwargs


class StatusChecks(unittest.IsolatedAsyncioTestCase):
    async def test_all_exact_ids_one_call_and_bad_response(self):
        catalog = json.loads((Path(__file__).resolve().parents[1] / "fleet/interfaces/catalog.json").read_text())
        self.assertEqual(len(MODELS), 28)
        for key, q in MODELS.items():
            with self.subTest(key=key):
                item = catalog["instruments"][key]
                self.assertEqual(item["interface_status"], "device_route_listed")
                path = "pylabrobot/" + q.cls.rsplit(".", 1)[0].replace(".", "/") + ".py"
                self.assertTrue(any(path in r.get("code_paths", []) for r in item["routes"]), path)
                obj, mock, kwargs = fixture(key)
                result = await read_status(obj, **kwargs)
                mock.assert_awaited_once_with()
                self.assertIn(q.field, result)
                self.assertFalse(result["hardware_verified"])
                self.assertNotIn("private-test", str(result))
                if q.field == "error_codes":
                    self.assertEqual(result[q.field], [0, 1, 2])
                if q.field == "scanner_state":
                    self.assertEqual(result[q.field], "Failed")
                self.assertNotIn("serial", result)
                self.assertEqual(result["hall_id"], key)
                mock.return_value = None
                with self.assertRaises(ProtocolError):
                    await read_status(obj, **kwargs)

    async def test_reject_wrong_selection_before_read(self):
        key = "thermo-fisher-scientific-cytomat-6000"
        obj = handle(MODELS[key])
        with self.assertRaises(ValueError):
            await read_status(obj, **selected("thermo-fisher-scientific-cytomat-6002"))
        with self.assertRaises(ValueError):
            await read_status(obj, **selected("agilent-vspin"))
        with self.assertRaises(ValueError):
            await read_status(obj, hall_id=key, host_confirmed_hall_id="other")
        obj.get_temperature.assert_not_awaited()

    async def test_failed_read_does_not_retry(self):
        key = "opentrons-flex"
        obj = handle(MODELS[key])
        with self.assertRaises(ValueError):
            await read_status(obj, **selected(key))
        obj.get_health.assert_not_awaited()
        obj.get_health.side_effect = TimeoutError()
        with self.assertRaises(TransportTimeout):
            await read_status(obj, expected_serial="A", **selected(key))
        obj.get_health.assert_awaited_once_with()

    async def test_strict_output_types_and_serial(self):
        for key, value, args in [
                ("agilent-benchcel-4r", SimpleNamespace(raw_payload=bytes(66), gripper_position=4.0), {}),
                ("byonoy-luminescence-96-automate", True, {}),
                ("byonoy-luminescence-96-automate", 2**32, {}),
                ("azenta-life-sciences-xpeel-automated-plate-seal-remover", (0, True, 0), {}),
                ("li-cor-odyssey-classic", SimpleNamespace(state="Unknown"), {}),
                ("agilent-vspin", float("nan"), {}),
                ("agilent-vspin", True, {}),
                ("kbiosystems-ultraseal-pro", 20.5, {}),
                ("kbiosystems-ultraseal-xt-pro", 21.0, {}),
                ("agilent-el406", "01", {"expected_serial": "1"}),
                ("agilent-plateloc-thermal-microplate-sealer", 1, {}),
                ("highres-biosolutions-lidvalet", "ERROR 04", {}),
                ("byonoy-absorbance-96-automate", [float("inf")], {}),
                ("opentrons-flex", SimpleNamespace(model="OT-2 Standard", serial_number="123",
                                                   software_version="7.0"), {"expected_serial": "123"})]:
            q = MODELS[key]
            obj = handle(q)
            getattr(obj, q.method).return_value = value
            with self.assertRaises(ProtocolError):
                await read_status(obj, **selected(key), **args)
