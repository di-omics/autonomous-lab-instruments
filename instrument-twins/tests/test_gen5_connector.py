"""Offline simulations of the documented Gen5 SDK response shape."""

import json
import unittest
from unittest.mock import AsyncMock, Mock, call

from core import ProtocolError, TransportTimeout
from drivers.readbacks import binding_for, gen5_connector


MODEL = "agilent-cytation-c10"
LABEL = "00044671"


def fake(key=MODEL, *, fault=False):
    service = Mock(spec_set=["get_device_connected", "get_device_info"])
    service.get_device_connected = AsyncMock(return_value=True)
    service.get_device_info = AsyncMock(return_value=json.dumps({
        "eInstrumentName": gen5_connector.MODELS[key][0],
        "eSerialNumber": "00044672" if fault else LABEL, "extra": "private"
    }))
    return service


async def read(service, key=MODEL, serial=LABEL, host=None):
    return await binding_for(key).operation(service, host_confirmed_hall_id=host or key,
                                             expected_serial=serial)


class ConnectorTests(unittest.IsolatedAsyncioTestCase):
    async def test_exact_model_serial_and_minimal_receipt(self):
        for key, names in gen5_connector.MODELS.items():
            for name in names:
                service = fake(key)
                service.get_device_info.return_value = json.dumps(dict(eInstrumentName=name,
                                                                       eSerialNumber=LABEL, other="private"))
                receipt = await read(service, key)
                self.assertEqual(receipt["hall_id"], key)
                self.assertIs(receipt["serial_match"], True)
                self.assertIs(receipt["hardware_verified"], False)
                self.assertNotIn(LABEL, json.dumps(receipt))
                self.assertNotIn("private", json.dumps(receipt))
                self.assertEqual(service.mock_calls, [call.get_device_connected(), call.get_device_info()])

    async def test_unconfirmed_or_placeholder_stops_before_io(self):
        service = fake()
        with self.assertRaises(ValueError):
            await read(service, host="agilent-cytation-5")
        for value in (None, "", "unknown", "N/A", " 001", True):
            with self.assertRaises(ValueError):
                await read(service, serial=value)
        self.assertEqual(service.mock_calls, [])

    async def test_offline_simulation_or_bad_connection_response(self):
        for value in (False, None, 1, "True"):
            service = fake()
            service.get_device_connected.return_value = value
            with self.assertRaises(ProtocolError):
                await read(service)
            service.get_device_info.assert_not_awaited()

    async def test_sibling_is_not_an_exact_model(self):
        for key in gen5_connector.MODELS:
            other = "agilent-biotek-epoch" if key == MODEL else MODEL
            with self.assertRaises(ProtocolError):
                await read(fake(other), key)
        service = fake()
        service.get_device_info.return_value = json.dumps(dict(eInstrumentName="Epoch 2", eSerialNumber=LABEL))
        with self.assertRaises(ProtocolError):
            await read(service, "agilent-biotek-epoch")

    async def test_bad_json_and_lossy_identifiers(self):
        for value in ("", [], 42, "[]", "null", "{" * 65537, "NaN", "{",
                      '{"eInstrumentName":"Cytation C10","eSerialNumber":"44671"}',
                      '{"eInstrumentName":"Cytation C10","eSerialNumber":44671}',
                      '{"eInstrumentName":"Cytation C10","eSerialNumber":"x","eSerialNumber":"00044671"}'):
            service = fake()
            service.get_device_info.return_value = value
            with self.assertRaises(ProtocolError):
                await read(service)

    async def test_sdk_exception_redacted_no_retries(self):
        for method in ("get_device_connected", "get_device_info"):
            for error, kind in [(TimeoutError, TransportTimeout), (RuntimeError, ProtocolError)]:
                service = fake()
                getattr(service, method).side_effect = error("private")
                with self.assertRaises(kind) as caught:
                    await read(service)
                self.assertNotIn("private", str(caught.exception))
                getattr(service, method).assert_awaited_once_with()
