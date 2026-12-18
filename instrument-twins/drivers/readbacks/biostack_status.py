"""BioStack 4. Check a host-mapped BTIAutoStacker session without constructing a COM client."""

from core import ProtocolError, TransportTimeout
from .bmg_status import _interface_id
from .device_metadata import Route

STACK = "agilent-biostack-4"
_SOURCE = ("https://github.com/AD-SDL/biostack_module/blob/637a6456b8ad2add97616f3d244c2d29d9daa0a1/"
           "biostack_module/BioStackDriver.cs#L41-L46")
_LIB = "39011A82-721D-11D6-89DA-00A0C9BB7AE8"
_MODULE = "win32com.gen_py." + _LIB + "x0x1x0"


def _bound(handle, expected):
    """Pin the 1.0 type library *and* independently supplied dispatch interface."""
    cls = type(handle)
    wrapper = cls.__module__
    if type(wrapper) is not str or not (wrapper == _MODULE or wrapper.startswith(_MODULE + ".")):
        return False
    try:
        return _interface_id(str(cls.CLSID)) == expected
    except (AttributeError, ValueError):
        return False


def read_status(handle, *, hall_id, host_confirmed_hall_id, expected_interface_id):
    """One system status check. A status cannot identify the attached stacker."""
    if (type(hall_id) is not str or hall_id != STACK or type(host_confirmed_hall_id) is not str
            or host_confirmed_hall_id != STACK or type(expected_interface_id) is not str):
        raise ValueError("confirm the installed BioStack 4 and its generated dispatch interface")
    expected = _interface_id(expected_interface_id)
    if expected == _interface_id(_LIB) or not _bound(handle, expected):
        raise ValueError("require the pinned BTIAutoStacker wrapper and dispatch interface")
    try:
        status = handle.GetSystemStatus()
    except (TimeoutError, TransportTimeout):
        raise TransportTimeout("BioStack system status timed out") from None
    except Exception:
        raise ProtocolError("BioStack system status failed") from None
    if type(status) is not int or status != 1 or not _bound(handle, expected):
        raise ProtocolError("unverified BioStack status or interface")
    return {"hall_id": STACK, "hardware_verified": False, "identity_source": "host",
            "reported_system_status": status, "type_library_version": "1.0"}


ROUTES = {
    STACK: Route("sdk_readback", read_status,
                 "BioStack 4 only if the host confirms BTIAutoStacker v1.0. COM system status code only.",
                 _SOURCE, "Confirm the model, dispatch interface and status mapping on an approved installation."),
}
