"""Compare a pinned SiLA 2 service on an existing, host-selected Python client.

This is a connector check. It cannot distinguish the simulator from an instrument.
"""

import re
from uuid import UUID

from core import ProtocolError, TransportTimeout
from ._identifiers import identified
from .device_metadata import Route

_KUHNER = "kuhner-mps-z-automated"
_ROOT = "org.silastandard/core/SiLAService/v1"
_FIELDS = ("ServerUUID", "ServerType", "ServerVersion", "ImplementedFeatures")
_NUMBER = r"(?:0|[1-9][0-9]*)"
_VERSION = re.compile(rf"{_NUMBER}\.{_NUMBER}(?:\.{_NUMBER})?(?:_[_a-zA-Z0-9]+)?")
_FEATURE = re.compile(r"[A-Za-z0-9_.-]+/[a-zA-Z0-9_.-]+/[A-Z][a-zA-Z0-9]*/v[1-9][0-9]*")


def _feature_set(names):
    if (type(names) not in (tuple, list) or not 2 <= len(names) <= 256
            or any(type(name) is not str or len(name) > 192 or not _FEATURE.fullmatch(name) for name in names)
            or len(set(names)) != len(names) or _ROOT not in names
            or not any(not name.startswith("org.silastandard/core/") for name in names)):
        raise ValueError("require all distinct connector features including SiLAService")
    return frozenset(names)


def _is_connector_uuid(text):
    if type(text) is not str or len(text) != 36:
        return False
    try:
        value = UUID(text)
    except ValueError:
        return False
    return bool(value.int and value.int != 2**128 - 1 and str(value) == text)


def _class(value):
    return type(value).__module__ + "." + type(value).__name__


def _bindings(client):
    """Pin each client feature and each generated Get RPC before any observation."""
    try:
        service = client.SiLAService
        stub = service._grpc_stub
        if not (_class(client) == "sila2.client.sila_client.SilaClient"
                and client._channel is not None and client._features["SiLAService"] is service
                and service._parent_client is client and service._identifier == "SiLAService"
                and service._originator == "org.silastandard" and service._category == "core"
                and service._feature_version == "1.0" and service._sila2_version == "1.0"):
            raise ValueError
        refs = [client._channel, service, stub]
        for name in _FIELDS:
            prop = getattr(service, name)
            wrapped = prop._wrapped_property
            rpc = getattr(stub, "Get_" + name)
            if not (_class(prop) == "sila2.client.client_unobservable_property.ClientUnobservableProperty"
                    and prop._parent_feature is service and prop is service._client_properties[name]
                    and wrapped is service._unobservable_properties[name] and wrapped._identifier == name
                    and wrapped.parent_feature is service and callable(rpc)):
                raise ValueError
            refs.extend((prop, wrapped, rpc))
        return refs
    except (AttributeError, KeyError, TypeError, ValueError):
        raise ValueError("require the bound SiLA 2 Python service with four metadata getters") from None


def read_connector(client, *, hall_id, host_confirmed_hall_id, exclusive_mapping,
                   expected_server_uuid, expected_server_type, expected_version, expected_features,
                   exclusive_child_order=None):
    """Compare the connector's identity, software version and exact advertised feature set."""
    if (type(hall_id) is not str or hall_id not in ROUTES or type(host_confirmed_hall_id) is not str
            or host_confirmed_hall_id != hall_id or exclusive_mapping is not True
            or not _is_connector_uuid(expected_server_uuid)
            or type(expected_server_type) is not str or not identified(expected_server_type)
            or not re.fullmatch(r"[A-Z][a-zA-Z0-9]*", expected_server_type)
            or type(expected_version) is not str or len(expected_version) > 80
            or not _VERSION.fullmatch(expected_version)):
        raise ValueError("require an independently matched model, exclusive connector and software revision")
    # The model has no parent role. A controller for multiple children cannot
    # establish this association, even if its UUID and features match.
    if hall_id == _KUHNER:
        if type(exclusive_child_order) is not str or exclusive_child_order != "109682":
            raise ValueError("require an exclusive MPS-Z Automated child and independent order label")
    elif exclusive_child_order is not None:
        raise ValueError("child order confirmation applies only to MPS-Z Automated")
    features = _feature_set(expected_features)
    refs = _bindings(client)

    def observe(name):
        offset = 3 + _FIELDS.index(name) * 3
        wrapped, rpc = refs[offset + 1:offset + 3]
        # Use the generated unary getter directly so every call has a finite deadline.
        response = rpc(wrapped.get_parameters_message(), timeout=1.0, wait_for_ready=False)
        value = wrapped.to_native_type(response)
        if any(a is not b for a, b in zip(refs, _bindings(client))):
            raise ValueError
        return value

    try:
        for name, expected in (("ServerUUID", expected_server_uuid), ("ServerType", expected_server_type),
                               ("ServerVersion", expected_version), ("ImplementedFeatures", features),
                               ("ServerUUID", expected_server_uuid)):
            value = observe(name)
            if name == "ImplementedFeatures":
                if type(value) is not list or _feature_set(value) != expected:
                    raise ValueError
            elif type(value) is not str or value != expected:
                raise ValueError
    except TimeoutError:
        raise TransportTimeout("SiLA service read timed out") from None
    except Exception:
        raise ProtocolError("SiLA service read, connector match or capability check failed") from None
    return dict(hall_id=hall_id, hardware_verified=False, identity_source="host",
                connector_uuid_match=True, server_version=expected_version, feature_count=len(features))


def _route(label, link, *, extra=""):
    return Route("sdk_readback", read_connector,
                 f"{label}. SiLA 2 service UUID, software revision and advertised features only.",
                 link, "Confirm exclusive installed connector, model, UUID, server type, version and features. "
                 "Independently verify the physical unit and simulator setting." + extra)


ROUTES = {
    "agilent-microplate-labeler": _route("Agilent V-Code labeler, EQUIcon connector",
                                        "https://sila-standard.com/sila_device/v-code-labeler/"),
    "hettich-sbs-300-r-robotic": _route("SBS 300 R, UniteLabs Gen 2 C-control connector",
                                        "https://unitelabs.io/hub/hettich-sbs-300/"),
    "thermo-fisher-scientific-cytomat-2-c-50": _route("Cytomat 2 C_50, host-confirmed UniteLabs Cytomat 2 variant",
                                                       "https://unitelabs.io/hub/thermo-cytomat-2/"),
    _KUHNER: _route("MPS-Z Automated, exclusive child service",
                    "https://kuhner.com/wAssets/docs/download/Maschinendokumentation/KHA_Broschuere_MPS-Z-Automated.pdf#page=7",
                    extra=" Confirm one dedicated child with order label 109682. Exclude MPS-ZC and shared services."),
}
