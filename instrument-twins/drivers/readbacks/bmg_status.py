"""One SPECTROstar Nano ActiveX status read on a caller's preselected reader."""

from datetime import datetime, timezone
from uuid import UUID

from core import ProtocolError, TransportTimeout


MODELS = {"bmg-labtech-spectrostar-nano": "SPECTROstar Nano"}


def _interface_id(text):
    try:
        value = UUID(text)
    except (TypeError, AttributeError, ValueError) as exc:
        raise ValueError("expected a host-verified COM interface GUID") from exc
    if value.int in (0, 2**128 - 1) or text.lower() not in (str(value), "{" + str(value) + "}"):
        raise ValueError("invalid COM interface GUID")
    return value


def read_status(handle, *, hall_id, host_confirmed_hall_id, control_name, expected_interface_id):
    """Read only the two documented example states. Identity is attested by the host."""
    if (type(hall_id) is not str or hall_id not in MODELS
            or type(host_confirmed_hall_id) is not str or hall_id != host_confirmed_hall_id
            or type(control_name) is not str or control_name != MODELS[hall_id]):
        raise ValueError("confirm the selected BMG control and model")
    cls = type(handle)
    if not cls.__module__.startswith("win32com.gen_py.") or type(expected_interface_id) is not str:
        raise ValueError("require a generated pywin32 handle and an independent interface ID")
    if _interface_id(str(getattr(cls, "CLSID", ""))) != _interface_id(expected_interface_id):
        raise ValueError("unexpected BMG automation interface")
    try:
        reply = handle.GetInfoV("Status")
    except TimeoutError as exc:
        raise TransportTimeout("BMG status timed out") from exc
    except Exception as exc:
        raise ProtocolError("BMG status request failed") from exc
    if type(reply) is not str or len(reply) > 64 or reply.strip(" \t\r\n") not in ("Ready", "Busy"):
        raise ProtocolError("unrecognized SPECTROstar Nano status")
    return {"hall_id": hall_id, "identity_source": "host", "hardware_verified": False,
            "status": reply.strip(" \t\r\n"), "host_read_utc": datetime.now(timezone.utc).isoformat()}
