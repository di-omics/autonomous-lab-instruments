"""Single metadata reads on independently matched sessions. No startup or control calls."""

import json
import re
from urllib.parse import urlsplit

from core import ProtocolError, TransportTimeout
from .device_metadata import Route
from ._identifiers import identified
from .tempo_identity import _unique, _invalid

LC = "agilent-1290-infinity-ii-lc"
CDS = "agilent-openlab-cds"
SQUID = "cephla-squid"
PIO = "pioreactor-pioreactor-20ml"
BIOMEK = "beckman-coulter-biomek-i5"
BIOLECTOR = "beckman-coulter-biolector-xt"
MM = "micro-manager-project-pycro-manager"
KAHUNA = "unchained-labs-big-kahuna"
WATERS = "waters-acquity-uplc-i-class-plus"
LBR = "kuka-kmr-iiwa"
LD = "omron-ld-250-with-tm5"
TX = "staubli-tx2-60"


def _confirm(key, host, *allowed):
    if type(host) is not str or host != key or key not in allowed:
        raise ValueError("confirm the selected model and its dedicated session independently")


def _token(value):
    return type(value) is str and identified(value) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9 ._()+-]{0,63}", value) is not None


def _request(read):
    try:
        return read()
    except (TransportTimeout, TimeoutError):
        raise TransportTimeout("metadata timeout") from None
    except Exception:
        raise ProtocolError("metadata unavailable") from None


def _report(key, **result):
    return dict(hall_id=key, identity_source="host", hardware_verified=False, **result)


def _json(payload):
    try:
        if type(payload) is not bytes or not 0 < len(payload) <= 65536:
            raise ValueError
        doc = json.loads(payload.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_invalid)
        if type(doc) is not dict:
            raise ValueError
        return doc
    except (ValueError, RecursionError):
        raise ProtocolError("invalid status document") from None


def read_squid(handle, *, hall_id, host_confirmed_hall_id, expected_firmware):
    _confirm(hall_id, host_confirmed_hall_id, SQUID)
    if (type(expected_firmware) is not str or not re.fullmatch(r"(?:[0-9]|1[0-5])\.(?:[0-9]|1[0-5])", expected_firmware)
            or expected_firmware == "0.0"):
        raise ValueError("independently confirm the controller revision")
    if _request(lambda: handle.is_simulated) is not False:
        raise ProtocolError("require a host-confirmed controller SDK session")
    value = _request(lambda: handle.firmware_version)
    if (type(value) is not tuple or len(value) != 2 or value == (0, 0)
            or any(type(x) is not int or not 0 <= x <= 15 for x in value)):
        raise ProtocolError("no valid controller firmware tuple")
    if "%d.%d" % value != expected_firmware:
        raise ProtocolError("controller version changed")
    return _report(hall_id, firmware=expected_firmware, cached=True)


def _get(handle, root, path):
    if type(root) is not str:
        raise ValueError("require the independently confirmed HTTPS origin")
    u = urlsplit(root)
    if (u.scheme != "https" or not u.hostname or u.username is not None or root != "https://" + u.netloc + "/"
            or str(handle.base_url) != root):
        raise ValueError("use a client pinned to a verified HTTPS gateway root")
    reply = _request(lambda: handle.get(path, follow_redirects=False, timeout=5.0))
    if (str(handle.base_url) != root or str(getattr(reply, "url", "")) != root + path[1:]
            or getattr(reply, "status_code", None) != 200):
        raise ProtocolError("unexpected response source or status")
    return _json(getattr(reply, "content", None))


def read_pio(handle, *, hall_id, host_confirmed_hall_id, origin, expected_version):
    _confirm(hall_id, host_confirmed_hall_id, PIO)
    if type(expected_version) is not str or not re.fullmatch(r"[0-9]{1,3}\.[0-9]{1,3}", expected_version):
        raise ValueError("confirm assigned model revision")
    data = _get(handle, origin, "/unit_api/model")
    if data.get("model_name") != "pioreactor_20ml" or data.get("model_version") != expected_version:
        raise ProtocolError("assigned model or revision mismatch")
    return _report(hall_id, assigned_model_version=expected_version)


def read_biomek(handle, *, hall_id, host_confirmed_hall_id, origin, instrument_name):
    _confirm(hall_id, host_confirmed_hall_id, BIOMEK)
    if type(instrument_name) is not str or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,47}", instrument_name):
        raise ValueError("require the exact local instrument name")
    data = _get(handle, origin, "/instruments/" + instrument_name)
    info = data.get(instrument_name)
    if set(data) != {instrument_name} or type(info) is not dict:
        raise ProtocolError("unexpected instrument key")
    state, errors = info.get("state"), info.get("errors")
    if (state not in ("unavailable", "ready", "running", "paused", "error", "busy")
            or type(errors) is not list or any(type(e) is not str for e in errors)):
        raise ProtocolError("invalid state or error list")
    return _report(hall_id, reported_state=state, error_count=len(errors))


def read_cover(handle, *, hall_id, host_confirmed_hall_id, empty):
    _confirm(hall_id, host_confirmed_hall_id, BIOLECTOR)
    if getattr(getattr(empty, "DESCRIPTOR", None), "full_name", None) != "google.protobuf.Empty":
        raise ValueError("require the host protobuf Empty message")
    reply = _request(lambda: handle.GetCoverState(empty, timeout=5.0))
    state = getattr(reply, "cover_state", None)
    if (getattr(getattr(reply, "DESCRIPTOR", None), "full_name", None)
            != "biolectorxt.api.GetCoverStateResponse" or type(state) is not int or state not in range(1, 5)):
        raise ProtocolError("unknown cover state")
    return _report(hall_id, cover_code=state)


def compare_token(handle, *, hall_id, host_confirmed_hall_id, expected, label=None):
    _confirm(hall_id, host_confirmed_hall_id, MM, LC, CDS, KAHUNA)
    if not _token(expected) or (hall_id == MM and not _token(label)) or (hall_id != MM and label is not None):
        raise ValueError("require independent exact token and correct label scope")
    if hall_id == MM:
        actual = _request(lambda: handle.get_device_name(label))
    elif hall_id == KAHUNA:
        raw = _request(lambda: handle.GetStatus().ReturnValue)
        if type(raw) is not str or not raw.isascii():
            raise ProtocolError("invalid Automation Studio status")
        reply = _json(raw.encode("ascii"))
        if (reply.get("Status") != "Success" or type(reply.get("StatusCode")) is not int
                or reply["StatusCode"] != 0 or reply.get("Error") != ""):
            raise ProtocolError("unsuccessful status")
        actual = reply.get("Content")
    else:
        actual = _request(lambda: handle.status())
    if type(actual) is not str or actual != expected:
        raise ProtocolError("unexpected host report")
    return _report(hall_id, token_match=True)


def read_empower(handle, *, hall_id, host_confirmed_hall_id, node, system, field, expected):
    _confirm(hall_id, host_confirmed_hall_id, WATERS)
    if not all(_token(t) for t in (node, system, field, expected)):
        raise ValueError("independently confirm the system and the status pair")
    values = _request(lambda: handle.GetStatus(node, system))
    if type(values) is not dict or type(values.get(field)) is not str or values[field] != expected:
        raise ProtocolError("invalid Empower system report")
    return _report(hall_id, token_match=True)


# Component telemetry only. The host supplies its ROS library, message type and isolated namespace.
_TOPICS = {LBR: ("lbr_state", "LBRState"), LD: ("ldarcl_status", "Status"), TX: ("robot_status", "RobotStatus")}


def read_telemetry(handle, *, hall_id, host_confirmed_hall_id, message_type, node=None):
    _confirm(hall_id, host_confirmed_hall_id, *_TOPICS)
    topic, name = _TOPICS[hall_id]
    package = {LBR: "lbr_fri_idl.msg.", LD: "om_aiv_msg.msg.", TX: "industrial_msgs.msg."}[hall_id]
    if (not isinstance(message_type, type) or message_type.__name__ != name
            or not message_type.__module__.startswith(package)
            or (node is None) != (hall_id == TX)):
        raise ValueError("confirm the ROS message and middleware")
    if hall_id == TX:
        msg = _request(lambda: handle.wait_for_message(topic, message_type, timeout=5.0))
        value = getattr(msg, "error_code", None)
        valid = type(value) is int and -(2**31) <= value < 2**31
        field = "error_code"
    else:
        pair = _request(lambda: handle.wait_for_message(message_type, node, topic, time_to_wait=5.0))
        if type(pair) is not tuple or len(pair) != 2:
            raise ProtocolError("invalid ROS receipt")
        if pair[0] is not True:
            raise TransportTimeout("no ROS message received")
        msg = pair[1]
        if hall_id == LBR:
            field = "connection_quality"
            value = getattr(msg, field, None)
            valid = type(value) is int and value in range(4)
        else:
            field = "state_of_charge"
            value = getattr(msg, field, None)
            # The upstream finally block can publish a default message after a missing field.
            valid = (type(value) is float and 0 <= value <= 100
                     and all(identified(getattr(msg, attr, None)) for attr in ("status", "extended_status")))
    if type(msg) is not message_type or not valid:
        raise ProtocolError("unexpected component message")
    return _report(hall_id, **{field: value})


ROUTES = {
    LC: Route("sdk_readback", compare_token,
        "OpenLab shim state token on a preconfigured 1290 II session. No module identity.",
        "https://github.com/ombayley/ChromTroller/blob/1247d08af6f0204a08de552fd65cd26377c34004/docs/openlab_integration/shim/python/openlab_device.py#L168-L180",
        "Verify the installed shim assembly and an independent state token for this LC."),
    CDS: Route("sdk_readback", compare_token,
        "OpenLab Acquisition shim session only. Shares the LC route.",
        "https://github.com/ombayley/ChromTroller/blob/1247d08af6f0204a08de552fd65cd26377c34004/docs/openlab_integration/shim/OpenLabShim/Program.cs#L164",
        "Match the installed SDK and its current state independently."),
    SQUID: Route("sdk_readback", read_squid,
        "Squid controller cached firmware tuple only. No freshness claim.",
        "https://github.com/Cephla-Lab/Squid/blob/4347e56af04695be48dc21d5b96cf911e91437c9/software/control/microcontroller.py#L2171",
        "Verify the board revision and version against a fresh connection record."),
    PIO: Route("sdk_readback", read_pio,
        "Configured Pioreactor 20ml model revision only. No firmware or serial check.",
        "https://github.com/Pioreactor/pioreactor/blob/9bcebe2174b33d79c82ed860c88b2e0ecb9ece71/core/pioreactor/web/unit_api.py#L197-L209",
        "Match the gateway to the labeled unit and its assigned revision."),
    BIOMEK: Route("sdk_readback", read_biomek,
        "Biomek software status and error count on a host-mapped i5 only.",
        "https://github.com/becls/biomek-software-web-api/blob/1997c858d2fdf54d8e8f64af93fb27cff0265ad0/docs/openapi.json",
        "Verify i5 mapping on a protected gateway with Web API service 6.0.5 or later."),
    BIOLECTOR: Route("sdk_readback", read_cover,
        "BioLector XT reported cover code only. No interlock assertion.",
        "https://github.com/Constellab/gws_plate_reader/blob/8ebea7954fb13d8c99855eec5e84edc80a7f9385/src/gws_plate_reader/biolector_xt/grpc/biolectorxtremotecontrol.proto#L313-L325",
        "Confirm the host service schema and verify an independent status record."),
    MM: Route("sdk_readback", compare_token,
        "Java-backed Micro-Manager Core adapter name only. No equipment identity.",
        "https://github.com/micro-manager/pycro-manager/blob/c9c8acd1969fb5e55619d8284b6c1fd96fc236b4/docs/source/core.rst",
        "Confirm an existing scope session, exact device label and adapter name."),
    KAHUNA: Route("sdk_readback", compare_token,
        "Automation Studio status token on a host-confirmed Big Kahuna session.",
        "https://github.com/AD-SDL/big_kahuna_module/blob/6299bdb7c445bd1c4399b4ffa85a17c80b75e955/big_kahuna_interface/automation_studio.py#L257-L268",
        "Check the dedicated ESS session and independent status text."),
    WATERS: Route("sdk_readback", read_empower,
        "Empower system status comparison only on a host-mapped I-Class PLUS.",
        "https://github.com/novonordisk-research/OptiHPLCHandler/blob/8fe201fba2e71dea42d42ea88089bc8f95e5505b/src/OptiHPLCHandler/empower_handler.py#L533-L539",
        "Confirm node, system, exact field and independent status on the installed release."),
    LBR: Route("sdk_readback", read_telemetry,
        "KMR iiwa arm component only. ROS 2 FRI connection quality code.",
        "https://github.com/lbr-stack/lbr_fri_ros2_stack/blob/d37b75142d5390132a6092305e6753f569e21f6a/lbr_ros2_control/src/controllers/lbr_state_broadcaster.cpp",
        "Confirm LBR component, dedicated namespace, publisher and message revision."),
    LD: Route("sdk_readback", read_telemetry,
        "ROS 2 LD base reported charge only. No TM5 or navigation status.",
        "https://github.com/OmronAPAC/Omron_AMR_ROS2/blob/bdcb1c3fbc7c88b27afc5ad824b67eb0b454fd9d/src/om_aiv_util/om_aiv_util/ld_states_publisher.py",
        "Confirm the LD-250 base, dedicated publisher and charge representation."),
    TX: Route("sdk_readback", read_telemetry,
        "ROS 1 VAL3 error code only on a confirmed TX2-60 and CS9 pair.",
        "https://github.com/ros-industrial/staubli_val3_driver/blob/6bff9410c0ac103a4df77c86eb790f1639e53ba4/staubli_val3_driver/launch/robot_state.launch",
        "Confirm the CS9 driver exposes the RobotStatus topic in an isolated namespace."),
}
