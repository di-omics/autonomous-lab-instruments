"""Conditional Luxendo capability query on one host-owned Paho client."""

from datetime import datetime, timezone
import json
from queue import Empty, Full, Queue
import re
from time import monotonic

from core import ProtocolError, TransportTimeout

# Product names, not claims about the spelling used by installed firmware.
MODELS = {
    "bruker-invi-spim-lattice-pro": "InVi SPIM Lattice Pro",
    "bruker-lcs-spim": "LCS SPIM",
    "bruker-papilio5d": "Papilio5D",
    "bruker-trulive3d-imager": "TruLive3D Imager",
}
_QUERY = b'{"type":"operation","data":{"device":"system","command":"scopeconfig"}}'


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ProtocolError("duplicate Luxendo field")
    return result


def _decode(payload, expected_scope):
    if type(payload) is not bytes or not 1 <= len(payload) <= 16384:
        raise ProtocolError("invalid Luxendo packet size or type")
    try:
        packet = json.loads(payload.decode("utf8"), object_pairs_hook=_unique)
    except (ValueError, RecursionError) as exc:
        raise ProtocolError("invalid Luxendo message") from exc
    if (type(packet) is not dict or set(packet) != {"type", "data"}
            or packet["type"] != "operation"):
        raise ProtocolError("expected a Luxendo operation packet")
    data = packet["data"]
    if (type(data) is not dict or set(data) != {"device", "command", "scopetype", "capabilities"}
            or data["device"] != "system" or data["command"] != "devicestatus"
            or data["scopetype"] != expected_scope):
        raise ProtocolError("wrong Luxendo system response or microscope token")
    modules = data["capabilities"]
    if (type(modules) is not list or not 1 <= len(modules) <= 128
            or not all(type(m) is str and re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]{0,63}", m)
                       for m in modules)
            or len(set(m.lower() for m in modules)) != len(modules)):
        raise ProtocolError("invalid or ambiguous Luxendo capability list")
    return modules


def _request(client, serial, timeout_s):
    replies = Queue(maxsize=2)
    start = None

    def capture(sender, userdata, msg):
        # Copy just the reply fields, never block the MQTT network thread.
        try:
            valid = (start is not None and sender is client
                     and msg.topic == serial + "/embedded/system"
                     and msg.retain is False and msg.dup is False
                     and type(msg.timestamp) in (int, float)
                     and start <= msg.timestamp <= monotonic())
            item = msg.payload if valid else None
        except Exception:
            item = None
        try:
            replies.put_nowait(item)
        except Full:
            pass  # Two pending replies already force a rejection.

    if client.on_message is not None or client.is_connected() is not True:
        raise ValueError("require an exclusive connected Luxendo client with no default callback")
    client.on_message = capture
    try:
        start = monotonic()
        info = client.publish(serial + "/gui", _QUERY, qos=0, retain=False)
        if not isinstance(info.rc, int) or isinstance(info.rc, bool) or info.rc != 0:
            raise ProtocolError("Luxendo capabilities query was not accepted")
        payload = replies.get(timeout=max(0.0, timeout_s - (monotonic() - start)))
        if monotonic() - start > timeout_s:
            raise TransportTimeout("Luxendo reply missed deadline")
    finally:
        if client.on_message is not capture:
            raise ProtocolError("Luxendo callback ownership changed")
        client.on_message = None
    if payload is None or not replies.empty() or client.is_connected() is not True:
        raise ProtocolError("missing or ambiguous Luxendo message provenance")
    return payload


def read_status(handle, *, hall_id, host_confirmed_hall_id, expected_serial,
                expected_scope, timeout_s=5.0):
    """Request only advertised modules. The host must pre-confirm the scope token."""
    if (type(hall_id) is not str or hall_id not in MODELS
            or type(host_confirmed_hall_id) is not str or host_confirmed_hall_id != hall_id
            or type(expected_serial) is not str or not expected_serial.strip("0")
            or not re.fullmatch(r"[0-9A-Fa-f]{1,32}", expected_serial)):
        raise ValueError("check the host-confirmed Luxendo model and serial")
    if (type(expected_scope) is not str or not re.fullmatch(r"[A-Za-z0-9]+(?:[ -][A-Za-z0-9]+)*", expected_scope)
            or re.sub(r"[ -]", "", expected_scope).lower() != MODELS[hall_id].replace(" ", "").lower()):
        raise ValueError("unsupported LuxLogger scope token for selected microscope")
    if type(timeout_s) not in (float, int) or not 0 < timeout_s <= 30:
        raise ValueError("provide a positive timeout of at most 30 seconds")
    if (type(handle).__module__, type(handle).__name__) != ("paho.mqtt.client", "Client"):
        raise ValueError("expected a dedicated Eclipse Paho client")
    try:
        payload = _request(handle, expected_serial, timeout_s)
    except (Empty, TimeoutError) as exc:
        raise TransportTimeout("Luxendo capabilities timed out") from exc
    except (ProtocolError, TransportTimeout, ValueError):
        raise
    except Exception as exc:
        raise ProtocolError("Luxendo capability request failed") from exc
    return {"hall_id": hall_id, "identity_source": "host", "hardware_verified": False,
            "serial_topic_match": True, "scopetype": expected_scope,
            "capabilities": _decode(payload, expected_scope), "host_read_utc": datetime.now(timezone.utc).isoformat()}
