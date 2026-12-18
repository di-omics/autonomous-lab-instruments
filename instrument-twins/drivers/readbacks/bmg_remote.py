"""Host-selected BMG Remote Control 1.0 type library. No COM setup or instrument commands."""

from dataclasses import dataclass
import re

from core import ProtocolError, TransportTimeout
from ._identifiers import identified
from .bmg_status import _interface_id
from .device_metadata import Route

MODELS = {
    "bmg-labtech-fluostar-omega": "FLUOstar Omega",
    "bmg-labtech-pherastar-fsx": "PHERAstar FSX",
    "bmg-labtech-nephelostar-plus": "NEPHELOstar Plus",
}
_SOURCE = ("https://github.com/sciencecorp/galago-tools/blob/86e5d725dd7e55f4b52ec3466822d07dc10cecd9/"
           "tools/clariostar/CLARIOstar.py#L23-L81")
_MODULE = "win32com.gen_py.A7A3B4FA-10E4-4879-A0EF-7618FF0B2042x0x1x0"
_DISPATCH = _interface_id("9BDB8CCE-8681-435B-BA4A-5F1E5629DFF7")
_CLASS = _interface_id("A78E3CF5-8712-4945-BC07-0363BF8BEAC2")
_VERSION = re.compile(r"[1-9][0-9]{0,2}(?:\.[0-9]{1,5}){1,3}")
_STATES = frozenset({"Ready", "Busy"})


@dataclass(frozen=True)
class Selection:
    """Exclusive session and control assignment recorded separately by its host."""
    handle: object
    hall_id: str
    control: str


def _bound(handle, ole):
    cls = type(handle)
    try:
        mod = cls.__module__
        return (type(mod) is str and (mod == _MODULE or mod.startswith(_MODULE + "."))
                and _interface_id(str(cls.CLSID)) == _DISPATCH
                and _interface_id(str(cls.coclass_clsid)) == _CLASS
                and ole is not None and handle._oleobj_ is ole)
    except (TypeError, AttributeError, ValueError):
        return False


def _token(reply):
    if type(reply) is not str or len(reply) > 64:
        raise ValueError
    return reply.strip(" \t\r\n")


def compare_remote(selection, *, hall_id, host_confirmed_hall_id, expected_control,
                   remote_version, expected_status):
    """Check one host-mapped COM assignment, Remote Control version and displayed status."""
    if (type(hall_id) is not str or hall_id not in MODELS or type(host_confirmed_hall_id) is not str
            or host_confirmed_hall_id != hall_id or type(selection) is not Selection
            or type(selection.hall_id) is not str or selection.hall_id != hall_id
            or type(expected_control) is not str or not identified(expected_control)
            or type(selection.control) is not str or selection.control != expected_control
            or type(remote_version) is not str or not _VERSION.fullmatch(remote_version)
            or type(expected_status) is not str or expected_status not in _STATES):
        raise ValueError("require a confirmed BMG model, control assignment, software version and status")
    handle = selection.handle
    ole = getattr(handle, "_oleobj_", None)
    if not _bound(handle, ole):
        raise ValueError("confirm the BMG Remote Control type library and dispatch wrapper")
    try:
        version = _token(handle.GetVersion())
        if version != remote_version or not _bound(handle, ole):
            raise ValueError
        status = _token(handle.GetInfoV("Status"))
        if status != expected_status or not _bound(handle, ole):
            raise ValueError
    except (TransportTimeout, TimeoutError):
        raise TransportTimeout("BMG observation timed out") from None
    except Exception:
        raise ProtocolError("unexpected BMG Remote Control version, status or session") from None
    return dict(hall_id=hall_id, identity_source="host", hardware_verified=False,
                software_version=version, reported_status=status, type_library_version="1.0")


ROUTES = {
    key: Route("sdk_readback", compare_remote,
               f"{name}, only through a host-qualified BMG ActiveX session. Remote version and status comparison.",
               _SOURCE, "Match the installed type library, control name, version and status shape for this exact "
               "reader. Confirm the attached unit independently.")
    for key, name in MODELS.items()
}
