"""Read-only identity and firmware checks on existing, host-confirmed connections."""

import re
from typing import Callable, NamedTuple

from core import ProtocolError, TransportTimeout
from .sbi_weight import finite_timeout

OPTIMELT = "stanford-research-systems-mpa100-optimelt"
REGLO = "ismatec-reglo-icc"
STRIP = "yolink-smart-power-strip"

# Both supported requests are single fixed queries. Never take command bytes from the caller.
_SERIAL = {OPTIMELT: (b"*IDN?\n", b"\r", 64), REGLO: (b"0(\r", b"\r\n", 6)}


class USBSession:
    """One exchange on an exclusive, synchronized, point-to-point virtual serial port."""

    def __init__(self, port, *, host_confirmed_hall_id):
        if type(host_confirmed_hall_id) is not str or host_confirmed_hall_id not in _SERIAL:
            raise ValueError("confirm the model on a dedicated USB connection")
        self._model = host_confirmed_hall_id
        self._port = port

    def query(self, key):
        if key != self._model:
            raise ValueError("the selected model differs from the host's connection")
        if self._port is None:
            raise ProtocolError("session already used")
        port, self._port = self._port, None
        command, end, limit = _SERIAL[key]
        try:
            if (getattr(port, "is_open", None) is not True
                    or not finite_timeout(getattr(port, "timeout", None))
                    or not finite_timeout(getattr(port, "write_timeout", None))):
                raise ProtocolError("need an open port with bounded read and write timeouts")
            if port.in_waiting != 0:
                raise ProtocolError("unexpected data before request")
            if port.write(command) != len(command):
                raise ProtocolError("incomplete write")
            reply = port.read_until(end, size=limit)
            if port.in_waiting != 0:
                raise ProtocolError("unexpected data after reply")
        except (TimeoutError, TransportTimeout):
            raise TransportTimeout("metadata request timed out") from None
        except ProtocolError:
            raise
        except Exception as exc:
            if (type(exc).__module__, type(exc).__name__) == ("serial.serialutil", "SerialTimeoutException"):
                raise TransportTimeout("metadata request timed out") from None
            raise ProtocolError("serial exchange failed") from None
        if reply == b"":
            raise TransportTimeout("empty serial response")
        if type(reply) is not bytes or len(reply) > limit or not reply.endswith(end):
            raise ProtocolError("invalid serial framing")
        return reply[:-len(end)]


def _serial_read(session, hall_id, model):
    if type(session) is not USBSession or type(hall_id) is not str or hall_id != model:
        raise ValueError("wrong model or session")
    return session.query(model)


def read_optimelt(session, *, hall_id, expected_serial):
    """Match the MPA100 identity and return only its version and match flag."""
    if (type(expected_serial) is not str or not re.fullmatch("[0-9]{5}", expected_serial)
            or expected_serial == "00000"):
        raise ValueError("need an independent five-digit label serial")
    data = _serial_read(session, hall_id, OPTIMELT)
    match = re.fullmatch(rb"Stanford_Research_Systems,MPA100,s/n([0-9]{5}),ver([0-9]{3})", data)
    if not match or match[1] != expected_serial.encode("ascii"):
        raise ProtocolError("unexpected OptiMelt identity")
    return dict(hall_id=hall_id, serial_match=True, firmware=match[2].decode("ascii"),
                identity_source="host_and_serial", hardware_verified=False)


def read_reglo(session, *, hall_id):
    """Return the four-character version. The device does not echo its identity."""
    data = _serial_read(session, hall_id, REGLO)
    if not re.fullmatch(rb"[0-9]{4}", data):
        raise ProtocolError("invalid Reglo ICC firmware reply")
    return dict(hall_id=hall_id, firmware=data.decode("ascii"), identity_source="host",
                hardware_verified=False)


class _VersionRequest(NamedTuple):
    """The two fields used by YoLinkDevice.call_device in the pinned SDK."""
    method: str
    params: dict


def _confirmed_strip(handle, target):
    cls = type(handle)
    return (cls.__module__ == "yolink.devices.multi_outlet" and cls.__name__ == "YoLinkMultiOutlet"
            and getattr(handle, "type", None) == "MultiOutlet"
            and getattr(handle, "model_name", None) == "YS6801-UC"
            and getattr(handle, "id", None) == target)


async def read_strip(handle, *, hall_id, host_confirmed_hall_id, expected_device_id):
    """Read the installed firmware only. The SDK and device association are host-owned."""
    if (type(hall_id) is not str or hall_id != STRIP or type(host_confirmed_hall_id) is not str
            or host_confirmed_hall_id != STRIP or type(expected_device_id) is not str
            or not re.fullmatch("[a-fA-F0-9]{16}", expected_device_id)
            or expected_device_id.lower() in ("0" * 16, "f" * 16)
            or not _confirmed_strip(handle, expected_device_id)):
        raise ValueError("an independently confirmed YS6801-UC handle and device ID are required")
    try:
        response = await handle.call_device(_VersionRequest("getVersion", {}))
    except (TimeoutError, TransportTimeout):
        raise TransportTimeout("YoLink request timed out") from None
    except Exception as exc:
        if (type(exc).__module__, type(exc).__name__) == ("yolink.exception", "YoLinkTimeoutError"):
            raise TransportTimeout("YoLink request timed out") from None
        raise ProtocolError("YoLink request failed") from None
    data = getattr(response, "data", None)
    if (not _confirmed_strip(handle, expected_device_id)
            or getattr(response, "method", None) != "MultiOutlet.getVersion"
            or getattr(response, "code", None) != "000000" or type(data) is not dict
            or data.get("deviceId", expected_device_id) != expected_device_id
            or data.get("modelName", "YS6801-UC") != "YS6801-UC"):
        raise ProtocolError("unexpected YoLink reply or device association")
    version = data.get("version")
    if (type(version) is not str or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,31}", version)
            or not re.search("[0-9]", version) or version.lower() == expected_device_id.lower()):
        raise ProtocolError("invalid installed version")
    return dict(hall_id=hall_id, firmware=version, identity_source="host_sdk", hardware_verified=False)


class Route(NamedTuple):
    kind: str
    operation: Callable
    scope: str
    source: str
    next_evidence: str


ROUTES = {
    OPTIMELT: Route("serial_readback", read_optimelt,
                    "OptiMelt MPA100 identity query. Compare the label serial and read the firmware.",
                    "https://www.thinksrs.com/downloads/pdfs/manuals/MPA100m.pdf#page=116",
                    "Compare an authorized unit's label and firmware with its identification reply. "
                    "Confirm the field widths and terminator on that revision."),
    REGLO: Route("serial_readback", read_reglo,
                 "Reglo ICC firmware only over dedicated USB. The host confirms identity.",
                 "https://lab-eu.com/ws/media-library/631669bb23034f5db21c4b4ec31587ff/"
                 "14-036-e-ismatec-reglo-icc-english-revc.pdf#page=31",
                 "Confirm the host's point-to-point USB connection and compare the version with the display."),
    STRIP: Route("sdk_readback", read_strip,
                 "YoLink YS6801-UC only. Read installed firmware through an existing MultiOutlet SDK handle.",
                 "https://doc.yosmart.com/docs/yolinkapi/MultiOutlet/",
                 "Confirm model, device ID, SDK revision and current firmware against the host's independent record."),
}
