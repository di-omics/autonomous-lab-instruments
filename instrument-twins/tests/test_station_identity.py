"""Synthetic replies only. No hardware, client setup or sockets."""

import json
from time import monotonic
from types import SimpleNamespace as Box
from unittest import TestCase
from unittest.mock import Mock

from core import ProtocolError, TransportTimeout
from drivers.readbacks.station_identity import FOURIER, MUVI, IDOT, LYNX, STX, TELE, LynxSession, TeleshakeSession, ROUTES

MODELS = tuple(ROUTES)
_PEER = ("192.0.2.42", 5111)


def _fake(path, **fields):
    module, name = path.rsplit(".", 1)
    obj = type(name, (), {"__module__": module})()
    vars(obj).update(fields)
    return obj


def fixture(key, fault=False):
    args = dict(host_confirmed_hall_id=key)
    if key == TELE:
        args.update(expected_serial="SIM-973", expected_article="7100182")
        task = Box(Wait=Mock(return_value=True),
                   GetAwaiter=lambda: Box(GetResult=lambda: "7100180" if fault else "7100182"))
        handle = TeleshakeSession(Box(GetArticleNumber=Mock(return_value=task)), Box(ShortName="SIM-973"),
                                  Box(CanBeCanceled=True, IsCancellationRequested=False))
    elif key == STX:
        sock = Box(gettimeout=lambda: 1, fileno=lambda: 14)
        handle = _fake("liconic_interface.liconic_interface.LICONIC", c_socket=sock, device_ID="STX",
                       lock=Box(locked=lambda: False), read_error_code=Mock(return_value=-1 if fault else 0))
    elif key == IDOT:
        handle = _fake("sila2.client.sila_client.SilaClient", _channel=object())
        wrapped = Box(_identifier="InstrumentStatus")
        feature = Box(_parent_client=handle, _originator="dx.idot.sila", _category="dispensing",
                      _identifier="InstrumentStatusProvider", _feature_version="1.0", _sila2_version="1.0",
                      _unobservable_properties={"InstrumentStatus": wrapped})
        feature.InstrumentStatus = _fake("sila2.client.client_unobservable_property.ClientUnobservableProperty",
                                         _parent_feature=feature, _wrapped_property=wrapped,
                                         get=Mock(return_value="OK" if fault else "Standby"))
        handle.InstrumentStatusProvider = feature
        handle._features = {"InstrumentStatusProvider": feature}
    elif key == LYNX:
        args["expected_peer"] = _PEER
        raw = json.dumps(dict(Command=3 if fault else 5, Error=0, ApplicationState=2, MethodState=0,
                              LastMethodResult=0, Result=None, Item=None)).encode()
        sock = Box(gettimeout=lambda: 3, getpeername=lambda: _PEER, sendall=Mock(), recv=Mock(return_value=raw))
        handle = LynxSession(sock, host_confirmed_hall_id=key)
        handle.mock_socket = sock
    elif key == FOURIER:
        args["expected_software_version"] = "4.3.1"
        handle = _fake("fourier_nmr_driver.driver.driver.Fourier80", _busy=False,
                       top=Box(getVersion=Mock(return_value="4.3.2" if fault else "4.3.1")))
    elif key == MUVI:
        args.update(expected_serial="0CAFEB01", timeout_s=0.1)
        handle = _fake("paho.mqtt.client.Client", on_message=None, is_connected=lambda: True)
        handle.packet = {"type": "operation", "data": {
            "device": "system", "command": "devicestatus", "capabilities": ["stage", "timings"],
            "scopetype": "Other" if fault else "MuVi-SPIM"}}

        def publish(topic, payload, *, qos, retain):
            msg = Box(topic="0CAFEB01/embedded/system", payload=json.dumps(handle.packet).encode(),
                      retain=False, dup=False, timestamp=monotonic())
            handle.on_message(handle, None, msg)
            return Box(rc=0)

        handle.publish = Mock(side_effect=publish)
    else:
        raise ValueError(key)
    return handle, args


def method(handle, key):
    if key == TELE:
        return handle.service.GetArticleNumber
    if key == FOURIER:
        return handle.top.getVersion
    if key == IDOT:
        return handle.InstrumentStatusProvider.InstrumentStatus.get
    if key == LYNX:
        return handle.mock_socket.recv
    if key == STX:
        return handle.read_error_code
    if key == MUVI:
        return handle.publish
    raise ValueError(key)


def read(key, handle, args, **kwargs):
    return ROUTES[key].operation(handle, **dict({"hall_id": key, **args}, **kwargs))


class StationTests(TestCase):
    def test_fixed_reads(self):
        for key in MODELS:
            h, args = fixture(key)
            reply = read(key, h, args)
            self.assertEqual(reply["hall_id"], key)
            self.assertEqual(reply["identity_source"], "host")
            self.assertIs(reply["hardware_verified"], False)
            method(h, key).assert_called_once()
            if key == LYNX:
                h.mock_socket.sendall.assert_called_once_with(
                    b'{"Command": 5, "ItemName": null, "ItemValue": null, "Password": null}')
                self.assertIs(reply["simulation_mode"], True)
                with self.assertRaises(ProtocolError):
                    read(key, h, args)
                h.mock_socket.sendall.assert_called_once()
            elif key == TELE:
                method(h, key).assert_called_once_with(h.device, h.token)
                self.assertTrue(reply["cached_serial_match"])
            elif key == MUVI:
                self.assertIsNone(h.on_message)
                h.publish.assert_called_once_with("0CAFEB01/gui",
                    b'{"type":"operation","data":{"device":"system","command":"scopeconfig"}}', qos=0, retain=False)
                self.assertEqual(reply["capabilities"], ["stage", "timings"])
            else:
                method(h, key).assert_called_once_with()

    def test_reject_wrong_host_and_session_before_read(self):
        for key in MODELS:
            h, args = fixture(key)
            with self.assertRaises(ValueError):
                read(key, h, args, host_confirmed_hall_id="other")
            with self.assertRaises(ValueError):
                read(key, h, args, hall_id="other", host_confirmed_hall_id="other")
            if key == LYNX:
                h.mock_socket.getpeername = lambda: ("192.0.2.50", 5111)
            if key == IDOT:
                h.InstrumentStatusProvider._originator = "unrelated"
            if key == STX:
                h.lock.locked = lambda: True
            if key == MUVI:
                args["expected_serial"] = "ABC/#"
            if key == TELE:
                h.device.ShortName = "SIM-974"
            if key == FOURIER:
                h._busy = True
            with self.assertRaises(ProtocolError if key == LYNX else ValueError):
                read(key, h, args)
            method(h, key).assert_not_called()
            if key == LYNX:
                h.mock_socket.sendall.assert_not_called()

    def test_faults(self):
        for key in MODELS:
            h, args = fixture(key, fault=True)
            with self.assertRaises(ProtocolError):
                read(key, h, args)
            method(h, key).assert_called_once()
            for exception in (TimeoutError, RuntimeError):
                h, args = fixture(key)
                method(h, key).side_effect = exception("private detail")
                with self.assertRaises(TransportTimeout if exception is TimeoutError else ProtocolError) as err:
                    read(key, h, args)
                self.assertNotIn("private detail", str(err.exception))
                method(h, key).assert_called_once()

    def test_article_is_variant_specific_and_task_is_bounded(self):
        h, args = fixture(TELE)
        for value in ("7100181", 7100183, "7100182 ", "unknown"):
            with self.assertRaises(ValueError):
                read(TELE, h, args, expected_article=value)
        method(h, TELE).assert_not_called()
        method(h, TELE).return_value.Wait.return_value = False
        with self.assertRaises(TransportTimeout):
            read(TELE, h, args)
        method(h, TELE).assert_called_once()

    def test_status_is_not_readiness(self):
        h, args = fixture(IDOT)
        method(h, IDOT).return_value = "InError"
        result = read(IDOT, h, args)
        self.assertEqual(result["instrument_status"], "InError")
        self.assertNotIn("ready", result)
        h.InstrumentStatusProvider._feature_version = "1.1"
        with self.assertRaises(ValueError):
            read(IDOT, h, args)
        method(h, IDOT).assert_called_once()

    def test_session_changes_and_wrong_typed_data(self):
        for key in (IDOT, FOURIER, STX):
            h, args = fixture(key)
            call = method(h, key)
            original = call.return_value
            for value in (None, {}, False, "0", b"Idle"):
                call.return_value = value
                with self.assertRaises(ProtocolError):
                    read(key, h, args)

            def swap():
                if key == STX:
                    h.c_socket = None
                if key == FOURIER:
                    h.top = None
                if key == IDOT:
                    h._channel = object()
                return original

            call.side_effect = swap
            with self.assertRaises(ProtocolError):
                read(key, h, args)

    def test_mm4_ambiguous_or_unknown_fields(self):
        for value in (b"{}", b'{"Command":5,"Error":0,"ApplicationState":true}',
                      b'{"Command":5,"Error":0,"Command":5,"ApplicationState":0}',
                      b'{"Command":5,"Error":0,"ApplicationState":512}',
                      b'{"Command":5,"Error":1,"ApplicationState":0}',
                      b'{"Command":5,"Error":0,"ApplicationState":0,"X":0}',
                      b'{"Command":5,"Error":0,"ApplicationState":0}{}', b"x" * 2050):
            h, args = fixture(LYNX)
            method(h, LYNX).return_value = value
            with self.assertRaises(ProtocolError):
                read(LYNX, h, args)
