"""Invented SiLA connector profiles. The optional SDK check uses an in-memory channel."""

from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock

from core import ProtocolError, TransportTimeout
from drivers.readbacks.sila_service import ROUTES


MODELS = tuple(ROUTES)
_KEY = "hettich-sbs-300-r-robotic"
_ID = "b12d77e0-aa56-40f6-8a28-aa63338a44f9"
_OTHER = "acaf8eea-660e-4735-a65e-b9007a32fffe"
_FEATURES = ["org.silastandard/core/SiLAService/v1", "org.example/demo/ConnectorStatus/v1"]
_PROP = "sila2.client.client_unobservable_property"
_CLIENT = "sila2.client.sila_client"
_EXPECTED = ("ServerUUID", "ServerType", "ServerVersion", "ImplementedFeatures", "ServerUUID")


def _values(key, fault):
    return dict(ServerUUID=_ID, ServerType="ExampleConnector" + str(MODELS.index(key)),
                ServerVersion="2.0" if fault else "1.0", ImplementedFeatures=_FEATURES.copy())


def _args(key):
    return dict(host_confirmed_hall_id=key, exclusive_mapping=True, expected_server_uuid=_ID,
                exclusive_child_order="109682" if key == "kuhner-mps-z-automated" else None,
                expected_server_type=_values(key, False)["ServerType"],
                expected_version="1.0", expected_features=tuple(reversed(_FEATURES)))


def fixture(key, fault=False):
    client = type("SilaClient", (), {"__module__": _CLIENT})()
    feature = NS(_originator="org.silastandard", _category="core", _identifier="SiLAService",
                 _sila2_version="1.0", _feature_version="1.0", _parent_client=client, _grpc_stub=NS(),
                 _client_properties={}, _unobservable_properties={})
    client._channel = object()
    client._features = {"SiLAService": feature}
    client.SiLAService = feature
    for name, value in _values(key, fault).items():
        wrapper = NS(_identifier=name, parent_feature=feature, get_parameters_message=lambda: b"",
                     to_native_type=lambda v: v)
        prop = type("ClientUnobservableProperty", (), {"__module__": _PROP})()
        prop._wrapped_property = wrapper
        prop._parent_feature = feature
        feature._client_properties[name] = prop
        feature._unobservable_properties[name] = wrapper
        setattr(feature, name, prop)
        setattr(feature._grpc_stub, "Get_" + name, Mock(return_value=value))
    return client, _args(key)


def _read(key, client, args):
    return ROUTES[key].operation(client, hall_id=key, **args)


class Connector(unittest.TestCase):
    def test_only_the_standard_read_only_properties(self):
        for key in MODELS:
            client, args = fixture(key)
            result = _read(key, client, args)
            self.assertEqual(result, dict(hall_id=key, hardware_verified=False, identity_source="host",
                                          server_version="1.0", feature_count=2, connector_uuid_match=True))
            for name, rpc in vars(client.SiLAService._grpc_stub).items():
                self.assertEqual(rpc.call_count, _EXPECTED.count(name[4:]))
                rpc.assert_called_with(b"", timeout=1.0, wait_for_ready=False)

    def test_host_and_release_requirements_precede_any_calls(self):
        for change in (dict(host_confirmed_hall_id="unknown"), dict(exclusive_mapping=1),
                       dict(expected_server_uuid="0" * 36), dict(expected_server_uuid=_ID.upper()),
                       dict(expected_server_type="demo"), dict(expected_version="1.3.0-rc1"),
                       dict(expected_features=_FEATURES[1:]), dict(expected_features=_FEATURES[:1]),
                       dict(expected_features=_FEATURES * 2), dict(expected_features=[_FEATURES[0], False])):
            client, args = fixture(_KEY)
            with self.assertRaises(ValueError):
                _read(_KEY, client, dict(args, **change))
            client.SiLAService._grpc_stub.Get_ServerUUID.assert_not_called()

    def test_exclusive_child_confirmation_before_connector_calls(self):
        key = "kuhner-mps-z-automated"
        client, args = fixture(key)
        del args["exclusive_child_order"]
        with self.assertRaises(ValueError):
            _read(key, client, args)
        for value in (None, True, "107274", "109682 ", 109682):
            with self.assertRaises(ValueError):
                _read(key, client, dict(args, exclusive_child_order=value))
        with self.assertRaises(ValueError):
            _read(key, client, dict(args, exclusive_child_order="109682", exclusive_mapping=False))
        client.SiLAService._grpc_stub.Get_ServerUUID.assert_not_called()
        client, args = fixture(_KEY)
        with self.assertRaises(ValueError):
            _read(_KEY, client, dict(args, exclusive_child_order="109682"))
        client.SiLAService._grpc_stub.Get_ServerUUID.assert_not_called()

    def test_foreign_client_or_altered_property_binding(self):
        first, args = fixture(_KEY)
        second, _ = fixture(_KEY)
        first.SiLAService.ServerType = second.SiLAService.ServerType
        with self.assertRaises(ValueError):
            _read(_KEY, first, args)
        first.SiLAService._grpc_stub.Get_ServerUUID.assert_not_called()

    def test_wrong_uuid_type_revision_feature_and_redaction(self):
        for name, data in (("ServerUUID", [_OTHER]), ("ServerUUID", [_ID, _OTHER]),
                           ("ServerType", ["ExampleConnectorMismatch"]), ("ServerVersion", ["1.0.1"]),
                           ("ImplementedFeatures", [_FEATURES * 2]), ("ImplementedFeatures", [_FEATURES[1:]]),
                           ("ImplementedFeatures", [_FEATURES + ["org.example/demo/Extra/v1"]]),
                           ("ImplementedFeatures", [False]), ("ServerType", [Exception("private")])):
            client, args = fixture(_KEY)
            getattr(client.SiLAService._grpc_stub, "Get_" + name).side_effect = data
            with self.assertRaises(ProtocolError) as caught:
                _read(_KEY, client, args)
            self.assertNotIn(_OTHER, str(caught.exception))
            self.assertNotIn("private", str(caught.exception))

    def test_changed_session_or_timeout(self):
        client, args = fixture(_KEY)
        stub = client.SiLAService._grpc_stub

        def switch(*args, **kwargs):
            client._channel = object()
            return _ID

        stub.Get_ServerUUID.side_effect = switch
        with self.assertRaises(ProtocolError):
            _read(_KEY, client, args)
        stub.Get_ServerType.assert_not_called()
        client, args = fixture(_KEY)
        client.SiLAService._grpc_stub.Get_ServerUUID.side_effect = TimeoutError
        with self.assertRaises(TransportTimeout):
            _read(_KEY, client, args)
        self.assertEqual(client.SiLAService._grpc_stub.Get_ServerUUID.call_count, 1)

    def test_optional_real_generated_getters_without_sockets(self):
        try:
            import sila2
        except ImportError:
            self.skipTest("optional SiLA Python SDK")
        if sila2.__version__ != "0.14.0":
            self.skipTest("this check uses sila2 0.14.0")
        from sila2.client.sila_client import SilaClient
        from sila2.client.client_feature import ClientFeature
        from sila2.features.silaservice import SiLAServiceFeature

        for key in MODELS:
            values = _values(key, False)
            calls = []

            class NoNetwork:
                def unary_unary(self, path, request_serializer, response_deserializer, **unused):
                    def rpc(request, *, timeout, wait_for_ready):
                        name = path.rsplit("/Get_", 1)[1]
                        calls.append((name, timeout, wait_for_ready))
                        if request_serializer(request) != b"":
                            raise AssertionError("unexpected request body")
                        prop = SiLAServiceFeature._unobservable_properties[name]
                        raw = prop.to_message(values[name]).SerializeToString()
                        return response_deserializer(raw)
                    return rpc

            client = object.__new__(SilaClient)
            client._channel = NoNetwork()
            client._binary_transfer_handler = None
            client.SiLAService = ClientFeature(SiLAServiceFeature._feature_definition, client)
            client._features = {"SiLAService": client.SiLAService}
            self.assertTrue(_read(key, client, _args(key))["connector_uuid_match"])
            self.assertEqual(calls, [(name, 1.0, False) for name in _EXPECTED])
            values["ServerVersion"] = "1.1"
            with self.assertRaises(ProtocolError):
                _read(key, client, _args(key))
