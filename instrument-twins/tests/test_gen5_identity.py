"""Focused SDK contract tests for BioTek. Synthetic handles only."""

import asyncio
from datetime import datetime, timezone
import unittest
from unittest.mock import AsyncMock, Mock, call

from core import ProtocolError, TransportTimeout
from drivers.readbacks.gen5_identity import read_biotek_serial, read_epoch2_status


CYT5 = "agilent-cytation-5"
EPOCH2 = "agilent-biotek-epoch-2"
SERIAL = "001234"


def fake_reader(module="cytation.cytation5", name="Cytation5"):
    # Synthetic classes bind to the exact paths in the reviewed SDK.
    cls = type(name, (), {"__module__": "pylabrobot.agilent.biotek." + module})
    reader = cls()
    reader.request_serial_number = AsyncMock(return_value=SERIAL)
    return reader


class BioTekSerialTests(unittest.IsolatedAsyncioTestCase):
    async def test_supported_handles_read_the_serial_once(self):
        cases = [(CYT5, "cytation.cytation5", "Cytation5"),
                 ("agilent-biotek-cytation-1-cell-imaging-multi-mode-reader", "cytation.cytation1", "Cytation1"),
                 ("agilent-synergy-h1", "synergy.synergy_h1", "SynergyH1"),
                 ("agilent-synergy-ht", "synergy_ht", "SynergyHT")]
        for hall_id, module, cls in cases:
            reader = fake_reader(module, cls)
            result = await read_biotek_serial(reader, hall_id=hall_id, expected_serial=SERIAL)
            self.assertEqual(result["serial"], SERIAL)
            self.assertEqual(result["hall_id"], hall_id)
            self.assertEqual(datetime.fromisoformat(result["host_read_utc"]).tzinfo, timezone.utc)
            reader.request_serial_number.assert_awaited_once_with()

    async def test_bad_binding_no_query(self):
        for hall, serial in [(EPOCH2, SERIAL), ("agilent-synergy-h1", SERIAL),
                             (CYT5, None), (CYT5, ""), (CYT5, " 001234"), (CYT5, 1234),
                             (CYT5, "０１２３"), (CYT5, "1" * 33)]:
            reader = fake_reader()
            with self.assertRaises(ValueError):
                await read_biotek_serial(reader, hall_id=hall, expected_serial=serial)
            reader.request_serial_number.assert_not_awaited()

    async def test_mismatched_result_and_stale_cache(self):
        reader = fake_reader()
        reader.serial_number = SERIAL
        for result in (None, 1234, "1234", "001234 ", b"001234", "001235"):
            reader.request_serial_number.return_value = result
            with self.assertRaises(ProtocolError):
                await read_biotek_serial(reader, hall_id=CYT5, expected_serial=SERIAL)

    async def test_failure_is_final_and_cancellation_propagates(self):
        for fault, error in [(TimeoutError(), TransportTimeout), (ValueError(), ProtocolError),
                             (asyncio.CancelledError(), asyncio.CancelledError)]:
            reader = fake_reader()
            reader.request_serial_number.side_effect = fault
            with self.assertRaises(error):
                await read_biotek_serial(reader, hall_id=CYT5, expected_serial=SERIAL)
            reader.request_serial_number.assert_awaited_once_with()


class EpochStatusTests(unittest.TestCase):
    def test_status_codes_from_gen5(self):
        states = {0: "ready", -1: "busy", -2: "not_communicating", -3: "not_configured",
                  1: "reader_error", 65535: "reader_error"}
        for code, status in states.items():
            app = Mock(spec_set=["GetReaderStatus"])
            app.GetReaderStatus.return_value = code
            result = read_epoch2_status(app, host_confirmed_hall_id=EPOCH2)
            self.assertEqual(app.mock_calls, [call.GetReaderStatus()])
            self.assertEqual(datetime.fromisoformat(result.pop("host_read_utc")).tzinfo, timezone.utc)
            self.assertEqual(result, {"hall_id": EPOCH2, "identity_source": "host",
                                      "code": code, "status": status})

    def test_requires_host_selected_epoch2(self):
        app = Mock()
        for value in (CYT5, "agilent-biotek-epoch", None):
            with self.assertRaises(ValueError):
                read_epoch2_status(app, host_confirmed_hall_id=value)
        self.assertEqual(app.mock_calls, [])

    def test_invalid_codes_and_sdk_failures(self):
        for value in (False, True, None, 0.0, "0", -4, 65536):
            app = Mock()
            app.GetReaderStatus.return_value = value
            with self.assertRaises(ProtocolError):
                read_epoch2_status(app, host_confirmed_hall_id=EPOCH2)
        for fault, error in ((RuntimeError(), ProtocolError), (TimeoutError(), TransportTimeout)):
            app = Mock()
            app.GetReaderStatus.side_effect = fault
            with self.assertRaises(error):
                read_epoch2_status(app, host_confirmed_hall_id=EPOCH2)
            app.GetReaderStatus.assert_called_once_with()
