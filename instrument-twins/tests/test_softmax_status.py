"""Offline SoftMax Pro contract simulation. No .NET runtime or reader required."""

from datetime import datetime, timezone
import json
from pathlib import Path
from threading import Timer
from types import SimpleNamespace as NS
import unittest

from core import ProtocolError, TransportTimeout
from drivers.readbacks.softmax_status import MODELS, read_status


class Signal:
    def __init__(self):
        self.handlers = []

    def __iadd__(self, callback):
        self.handlers.append(callback)
        return self

    def __isub__(self, callback):
        self.handlers.remove(callback)
        return self

    def emit(self, sender, **props):
        for callback in tuple(self.handlers):
            callback(sender, NS(**props))


class SimClient:
    def __init__(self):
        self.CommandCompleted = Signal()
        self.ErrorReport = Signal()
        self.calls = 0
        self.cls = NS(FullName="SoftMaxPro.AutomationClient.SMPAutomationClient",
                      Assembly=NS(GetName=lambda: NS(Name="SoftMaxPro.AutomationClient")))
        self.reply = lambda: self.CommandCompleted.emit(self, QueueID=7, StringResult="IDLE")
        self.command_id = 7

    def GetType(self):
        return self.cls

    def GetInstrumentStatus(self):
        self.calls += 1
        self.reply()
        return self.command_id


class StatusTests(unittest.TestCase):
    def read(self, client, key="molecular-devices-spectramax-i3x", **overrides):
        args = dict(hall_id=key, host_confirmed_hall_id=key, reader_token=MODELS.get(key), timeout_s=1)
        args.update(overrides)
        try:
            return read_status(client, **args)
        finally:
            self.assertFalse(client.ErrorReport.handlers)
            self.assertFalse(client.CommandCompleted.handlers)

    def test_simulated_read_and_failure_controls_for_each_reader(self):
        source = Path(__file__).resolve().parents[1] / "fleet/interfaces/catalog.json"
        catalog = json.loads(source.read_bytes())["instruments"]
        self.assertEqual(len(MODELS), 7)
        for key, token in MODELS.items():
            with self.subTest(hall_id=key):
                self.assertEqual(catalog[key]["interface_status"], "device_route_listed")
                handle = SimClient()
                with self.assertRaises(ValueError):
                    self.read(handle, key, host_confirmed_hall_id="another-model")
                with self.assertRaises(ValueError):
                    self.read(handle, key, reader_token=token.swapcase())
                self.assertEqual(handle.calls, 0)
                result = self.read(handle, key)
                self.assertEqual(datetime.fromisoformat(result.pop("host_read_utc")).tzinfo, timezone.utc)
                self.assertEqual(result, dict(hall_id=key, identity_source="host", hardware_verified=False,
                                               command_id=7, status="IDLE"))
                self.assertEqual(handle.calls, 1)

                def failed_then_completed():
                    handle.ErrorReport.emit(handle, QueueID=7, Error="synthetic failure")
                    handle.CommandCompleted.emit(handle, QueueID=7, StringResult="IDLE")

                handle.reply = failed_then_completed
                with self.assertRaisesRegex(ProtocolError, "failed status"):
                    self.read(handle, key)
                self.assertEqual(handle.calls, 2)

    def test_status_values_preserved_and_unrelated_completions_ignored(self):
        for value in ("IDLE", "INITIALIZING", "BUSY", "STOPPING", "ERROR", "TIMEOUT", "OFFLINE"):
            handle = SimClient()

            def emit():
                handle.CommandCompleted.emit(handle, QueueID=5, StringResult="IDLE")
                handle.CommandCompleted.emit(handle, QueueId=7, StringResult=value)

            handle.reply = emit
            self.assertEqual(self.read(handle)["status"], value)

    def test_conflicting_events_already_queued_for_this_command(self):
        handle = SimClient()
        for signal in (handle.ErrorReport, handle.CommandCompleted):
            def emit():
                handle.CommandCompleted.emit(handle, QueueID=7, StringResult="IDLE")
                signal.emit(handle, QueueID=7, StringResult="BUSY")

            handle.reply = emit
            with self.assertRaises(ProtocolError):
                self.read(handle)

    def test_async_delivery_and_no_stale_result(self):
        handle = SimClient()
        timer = Timer(.01, handle.reply)
        handle.reply = timer.start
        try:
            self.assertEqual(self.read(handle)["status"], "IDLE")
        finally:
            timer.join()
        handle.reply = lambda: handle.CommandCompleted.emit(handle, QueueID=6, StringResult="IDLE")
        with self.assertRaises(TransportTimeout):
            self.read(handle, timeout_s=.01)

    def test_rejects_unlisted_models_wrong_handle_and_invalid_timeout(self):
        handle = SimClient()
        for key in ("molecular-devices-spectramax-id3", "molecular-devices-spectramax-abs-plus", None):
            with self.assertRaises(ValueError):
                self.read(handle, key)
        for timeout in (False, -1, 0, float("nan"), float("inf"), 61, "1"):
            with self.assertRaises(ValueError):
                self.read(handle, timeout_s=timeout)
        handle.cls.FullName = "Other.SMPAutomationClient"
        with self.assertRaises(ValueError):
            self.read(handle)
        self.assertEqual(handle.calls, 0)
        handle.cls.FullName = "SoftMaxPro.AutomationClient.SMPAutomationClient"
        handle.cls.Assembly = NS(GetName=lambda: NS(Name="Other"))
        with self.assertRaises(ValueError):
            self.read(handle)
        self.assertEqual(handle.calls, 0)

    def test_rejects_invalid_command_and_event_fields(self):
        for key in (False, -1, 2**31, 7.0, "7", None):
            handle = SimClient()
            handle.command_id = key
            with self.assertRaises(ProtocolError):
                self.read(handle)
        for event in (dict(QueueID=False, StringResult="IDLE"), dict(QueueID=7, QueueId=9, StringResult="IDLE"),
                      dict(StringResult="IDLE"), dict(QueueID=7)):
            handle = SimClient()
            handle.reply = lambda: handle.CommandCompleted.emit(handle, **event)
            with self.assertRaises(ProtocolError):
                self.read(handle)
        for state in (None, 7, False, "READY", " IDLE", "BUSY ", "Timeout", b"IDLE"):
            handle = SimClient()
            handle.reply = lambda: handle.CommandCompleted.emit(handle, QueueID=7, StringResult=state)
            with self.assertRaises(ProtocolError):
                self.read(handle)

    def test_fail_closed_on_wrong_sender_or_overflow(self):
        handle = SimClient()
        handle.reply = lambda: handle.CommandCompleted.emit(SimClient(), QueueID=7, StringResult="IDLE")
        with self.assertRaises(ProtocolError):
            self.read(handle)
        handle.reply = lambda: [handle.CommandCompleted.emit(handle, QueueID=7, StringResult="IDLE")
                                for _ in range(33)]
        with self.assertRaises(ProtocolError):
            self.read(handle)

    def test_failure_unsubscribes_without_retry(self):
        for exc, expected in ((RuntimeError, ProtocolError), (TimeoutError, TransportTimeout)):
            handle = SimClient()

            def fail():
                raise exc()

            handle.reply = fail
            with self.assertRaises(expected):
                self.read(handle)
            self.assertEqual(handle.calls, 1)
        handle = SimClient()
        handle.CommandCompleted = None
        with self.assertRaises(ProtocolError):
            read_status(handle, hall_id="molecular-devices-filtermax-f5",
                        host_confirmed_hall_id="molecular-devices-filtermax-f5", reader_token="FilterMax F5")
        self.assertFalse(handle.ErrorReport.handlers)
        self.assertEqual(handle.calls, 0)
