"""Conditional, fixed metadata queries on host-owned station sessions."""

import json
from queue import Empty
import re

from core import ProtocolError, TransportTimeout
from . import luxendo_status
from .device_metadata import Route
from .sbi_weight import finite_timeout

FOURIER = "bruker-fourier-80"
MUVI = "bruker-muvi-spim"
IDOT = "dispendix-i-dot"
LYNX = "dynamic-devices-lynx"
STX = "liconic-stx88"
TELE = "inheco-teleshake-95"

_MM4 = b'{"Command": 5, "ItemName": null, "ItemValue": null, "Password": null}'
_IDOT_STATES = {"NotInitialized", "Standby", "InError", "Idle", "Dispensing", "DispensingPauseRequested"}


def _class(value):
    return type(value).__module__ + "." + type(value).__qualname__


def _confirm(model, hall_id, host_id):
    if type(hall_id) is not str or type(host_id) is not str or hall_id != model or host_id != model:
        raise ValueError("confirm the model associated with the dedicated session")


def _report(key, **fields):
    return dict(hall_id=key, identity_source="host", hardware_verified=False, **fields)


def _query(method, *args):
    try:
        return method(*args)
    except (Empty, TimeoutError, TransportTimeout):
        raise TransportTimeout("station metadata query timed out") from None
    except Exception:
        raise ProtocolError("station metadata query failed") from None


def _fourier_open(handle, top):
    return (_class(handle) == "fourier_nmr_driver.driver.driver.Fourier80"
            and top is not None and getattr(handle, "top", None) is top
            and getattr(handle, "_busy", None) is False
            and callable(getattr(top, "getVersion", None)))


def read_fourier(handle, *, hall_id, host_confirmed_hall_id, expected_software_version):
    """Only the attached TopSpin software version, restricted to numeric dotted releases."""
    _confirm(FOURIER, hall_id, host_confirmed_hall_id)
    top = getattr(handle, "top", None)
    if not _fourier_open(handle, top):
        raise ValueError("need an idle, host-confirmed Fourier80 session")
    if (type(expected_software_version) is not str
            or not re.fullmatch(r"[1-9][0-9]{0,3}(?:\.[0-9]{1,6}){1,3}", expected_software_version)):
        raise ValueError("confirm the attached TopSpin version independently")
    reply = _query(top.getVersion)
    if type(reply) is not str or reply != expected_software_version or not _fourier_open(handle, top):
        raise ProtocolError("unexpected TopSpin version or changed session")
    return _report(FOURIER, topspin_version=reply)


def read_muvi(handle, *, hall_id, host_confirmed_hall_id, expected_serial, timeout_s=5.0):
    """One Luxendo capability request, restricted to the documented MuVi-SPIM token."""
    _confirm(MUVI, hall_id, host_confirmed_hall_id)
    if (_class(handle) != "paho.mqtt.client.Client" or type(expected_serial) is not str
            or not re.fullmatch(r"[0-9A-Fa-f]{1,32}", expected_serial)
            or not expected_serial.strip("0") or not finite_timeout(timeout_s)
            or getattr(handle, "on_message", False) is not None):
        raise ValueError("need an exclusive MuVi client and confirmed topic serial")
    raw = _query(luxendo_status._request, handle, expected_serial, timeout_s)
    capabilities = luxendo_status._decode(raw, "MuVi-SPIM")
    return _report(MUVI, serial_topic_match=True, scopetype="MuVi-SPIM", capabilities=capabilities)


def _idot_bound(client, channel, feature, prop):
    try:
        return (_class(client) == "sila2.client.sila_client.SilaClient"
                and channel is not None and client._channel is channel
                and client.InstrumentStatusProvider is feature
                and client._features["InstrumentStatusProvider"] is feature
                and feature._parent_client is client
                and feature._originator == "dx.idot.sila" and feature._category == "dispensing"
                and feature._identifier == "InstrumentStatusProvider"
                and feature._feature_version == "1.0" and feature._sila2_version == "1.0"
                and feature.InstrumentStatus is prop
                and _class(prop) == "sila2.client.client_unobservable_property.ClientUnobservableProperty"
                and prop._parent_feature is feature
                and prop._wrapped_property is feature._unobservable_properties["InstrumentStatus"]
                and prop._wrapped_property._identifier == "InstrumentStatus")
    except (AttributeError, KeyError, TypeError):
        return False


def read_idot(handle, *, hall_id, host_confirmed_hall_id):
    """Get the declared I.DOT status once. No discovery, subscriptions or command execution."""
    _confirm(IDOT, hall_id, host_confirmed_hall_id)
    channel = getattr(handle, "_channel", None)
    feature = getattr(handle, "InstrumentStatusProvider", None)
    prop = getattr(feature, "InstrumentStatus", None)
    if not _idot_bound(handle, channel, feature, prop):
        raise ValueError("require the I.DOT v1.0 InstrumentStatusProvider binding")
    value = _query(prop.get)
    if type(value) is not str or value not in _IDOT_STATES or not _idot_bound(handle, channel, feature, prop):
        raise ProtocolError("unexpected I.DOT status or changed session")
    return _report(IDOT, instrument_status=value)


def _stx_open(handle, sock, lock):
    try:
        return (_class(handle) == "liconic_interface.liconic_interface.LICONIC"
                and type(handle.device_ID) is str and handle.device_ID == "STX"
                and handle.c_socket is sock and sock.fileno() >= 0 and finite_timeout(sock.gettimeout())
                and handle.lock is lock and lock.locked() is False)
    except (AttributeError, OSError, TypeError):
        return False


def read_stx(handle, *, hall_id, host_confirmed_hall_id):
    """STX88 StoreX error register. A zero is not evidence of readiness."""
    _confirm(STX, hall_id, host_confirmed_hall_id)
    sock, lock = getattr(handle, "c_socket", None), getattr(handle, "lock", None)
    if not _stx_open(handle, sock, lock):
        raise ValueError("require an uncontended, bounded STX88 session")
    value = _query(handle.read_error_code)
    if type(value) is not int or value != 0 or not _stx_open(handle, sock, lock):
        raise ProtocolError("STX88 did not report zero errors on the same session")
    return _report(STX, reported_error_code=value)


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate MM4 key")
    return obj


def _mm4_state(raw):
    if type(raw) is not bytes or not 1 <= len(raw) <= 2048:
        raise ProtocolError("invalid MM4 packet")
    try:
        obj = json.loads(raw.decode("ascii"), object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        raise ProtocolError("invalid MM4 packet") from None
    if (type(obj) is not dict
            or set(obj) - {"Error", "ApplicationState", "Item", "MethodState", "LastMethodResult",
                           "Result", "Command"}
            or type(obj.get("Command")) is not int or obj["Command"] != 5
            or type(obj.get("Error")) is not int or obj["Error"] != 0
            or type(obj.get("ApplicationState")) is not int or not 0 <= obj["ApplicationState"] <= 511
            or obj.get("Item") is not None or obj.get("Result") is not None):
        raise ProtocolError("invalid MM4 state response")
    for key, limit in (("MethodState", 4), ("LastMethodResult", 3)):
        if key in obj and (type(obj[key]) is not int or not 0 <= obj[key] <= limit):
            raise ProtocolError("invalid MM4 ancillary field")
    return obj["ApplicationState"]


class LynxSession:
    """A fresh, exclusive MethodManager 4 socket. The host opens and closes it."""

    def __init__(self, sock, *, host_confirmed_hall_id):
        _confirm(LYNX, LYNX, host_confirmed_hall_id)
        self._sock = sock

    def state(self, peer):
        sock, self._sock = self._sock, None
        if (sock is None or not finite_timeout(sock.gettimeout()) or sock.getpeername() != peer):
            raise ProtocolError("require a fresh, bounded MM4 socket to the confirmed peer")
        sock.sendall(_MM4)
        raw = sock.recv(2049)
        if sock.getpeername() != peer:
            raise ProtocolError("MM4 session changed")
        return _mm4_state(raw)


def read_lynx(handle, *, hall_id, host_confirmed_hall_id, expected_peer):
    """One GetApplicationState. Treat fragmented or unsupported responses as inconclusive."""
    _confirm(LYNX, hall_id, host_confirmed_hall_id)
    if (type(handle) is not LynxSession or type(expected_peer) is not tuple or len(expected_peer) != 2
            or type(expected_peer[0]) is not str or not expected_peer[0]
            or type(expected_peer[1]) is not int or not 1 <= expected_peer[1] <= 65535):
        raise ValueError("require one host-owned MM4 session and its expected peer")
    value = _query(handle.state, expected_peer)
    return _report(LYNX, application_state=value, simulation_mode=bool(value & 2))


class TeleshakeSession:
    """Hold an already selected INHECO USB device and its vendor execution service."""

    def __init__(self, service, device, token):
        self.service, self.device, self.token = service, device, token


def _teleshake_bound(handle, service, device, token, serial):
    try:
        return (handle.service is service and handle.device is device and handle.token is token
                and token.CanBeCanceled is True and token.IsCancellationRequested is False
                and type(device.ShortName) is str and device.ShortName == serial
                and callable(service.GetArticleNumber))
    except AttributeError:
        return False


def _article(service, device, token):
    task = service.GetArticleNumber(device, token)
    if task.Wait(3000) is not True:
        raise TransportTimeout("Teleshake article query timed out")
    return task.GetAwaiter().GetResult()


def read_teleshake(handle, *, hall_id, host_confirmed_hall_id, expected_serial, expected_article):
    """Only Teleshake 95 AC USB articles 7100182 and 7100183."""
    _confirm(TELE, hall_id, host_confirmed_hall_id)
    if (type(handle) is not TeleshakeSession or type(expected_article) is not str
            or expected_article not in ("7100182", "7100183") or type(expected_serial) is not str
            or not re.fullmatch(r"[A-Za-z0-9]+(?:[-.][A-Za-z0-9]+)*", expected_serial)
            or not 1 <= len(expected_serial) <= 64 or not expected_serial.strip("0")
            or not any(ch.isdigit() for ch in expected_serial)):
        raise ValueError("confirm the Teleshake 95 AC USB article and unit serial")
    service, device, token = handle.service, handle.device, handle.token
    if not _teleshake_bound(handle, service, device, token, expected_serial):
        raise ValueError("require the selected USB unit and a live cancellation token")
    value = _query(_article, service, device, token)
    if (type(value) is not str or value != expected_article
            or not _teleshake_bound(handle, service, device, token, expected_serial)):
        raise ProtocolError("unexpected Teleshake 95 AC USB article or changed session")
    return _report(TELE, article_number=value, cached_serial_match=True)


ROUTES = {
    TELE: Route("sdk_readback", read_teleshake,
                "Teleshake 95 AC USB only. INHECO article 7100182 or 7100183 and cached device serial.",
                "https://www.inheco.com/data/pdf/teleshake-95-ac-usb-software-integration-guide-202408-0518-0932-14.pdf#page=20",
                "Confirm the AC USB variant, independent serial and article number against the unit label."),
    FOURIER: Route("sdk_readback", read_fourier,
                   "Attached Fourier 80 TopSpin software version only, conditional on a dotted numeric reply.",
                   "https://github.com/cooper-group-uol-robotics/fourier_nmr_driver/blob/d614c5de0ceb9b867f6b228f49214e67259a4946/src/fourier_nmr_driver/driver/driver.py#L662-L672",
                   "Check the installed TopSpin reply format and version against its software display."),
    MUVI: Route("sdk_readback", read_muvi,
                "Luxendo MuVi-SPIM capability list on a dedicated Paho MQTT client and confirmed serial topic.",
                "https://github.com/Luxendo/luxendo-api/blob/2e9a03cf9b2052c0ed510aaadcd1178a60b8e613/README.md#L73-L127",
                "Confirm the exact MuVi-SPIM scope token, topic and installed capability list independently."),
    IDOT: Route("sdk_readback", read_idot,
                "I.DOT SiLA 2 v1.0 InstrumentStatus property only. No readiness judgment.",
                "https://github.com/Dispendix/dx-idot-sila2-samples/blob/90529fa61ca120b86f6fff7b445177f5bc891273/csharp/Features/InstrumentStatusProvider.sila.xml#L31-L44",
                "Match the authenticated server, feature definition and status to the host display."),
    LYNX: Route("tcp_readback", read_lynx,
                "Lynx MethodManager 4 application state on a host-confirmed single-use TCP session.",
                "https://github.com/jamie-zaikov/method-manager-rest-api/blob/ff7e9d4e8d985d6a58acd67046bb23b2223e54bf/method_manager_rest_api/mm4/commands.py#L317-L321",
                "Check the peer and complete MM4 response against the host application state and simulation indicator."),
    STX: Route("sdk_readback", read_stx,
               "STX88 StoreX reported error code only on an established AD-SDL session.",
               "https://github.com/AD-SDL/liconic_module/blob/0510c952d98775cea07cc903e8a408c4f27cdeb1/src/liconic_interface/liconic_interface.py#L358-L371",
               "Compare the controller error display against the same unit and independently confirm its StoreX setup."),
}
