"""Agilent Microplate Centrifuge. Compare two version strings on an existing host session."""

import re

from core import ProtocolError, TransportTimeout
from .bmg_status import _interface_id
from .device_metadata import Route

KEY = "agilent-microplate-centrifuge"
_REFERENCE = ("https://www.agilent.com/cs/library/usermanuals/public/"
              "G5405-90003_R00_CentrifugeActiveX_UG_S_EN.pdf#page=16")


def _version(value):
    # The manual promises BSTR, not a specific format. Support only this strict numeric subset.
    return (type(value) is str and re.fullmatch(r"[0-9]{1,6}(?:\.[0-9]{1,6}){1,3}", value)
            and any(c in "123456789" for c in value))


def _bound(handle, expected, ole):
    try:
        cls = type(handle)
        return (ole is not None and handle._oleobj_ is ole and cls.__module__.startswith("win32com.gen_py.")
                and _interface_id(str(cls.CLSID)) == expected[0]
                and _interface_id(str(cls.coclass_clsid)) == expected[1])
    except (AttributeError, ValueError, TypeError):
        return False


def read_versions(handle, *, hall_id, host_confirmed_hall_id, interface_id, class_id,
                  expected_activex, expected_hardware, initialized_profile):
    """A version report does not identify a physical unit. No setup, prompts or motion."""
    if (type(hall_id) is not str or hall_id != KEY or type(host_confirmed_hall_id) is not str
            or host_confirmed_hall_id != KEY or initialized_profile is not True
            or type(interface_id) is not str or type(class_id) is not str
            or not _version(expected_activex) or not _version(expected_hardware)):
        raise ValueError("confirm profile, model and independent interface and version references")
    ids = (_interface_id(interface_id), _interface_id(class_id))
    ole = getattr(handle, "_oleobj_", None)
    if ids[0] == ids[1] or not _bound(handle, ids, ole):
        raise ValueError("require the host-confirmed generated ActiveX dispatch and class")
    try:
        client = handle.GetActiveXVersion()
        if not _version(client) or client != expected_activex or not _bound(handle, ids, ole):
            raise ProtocolError("ActiveX version or session changed")
        hardware = handle.GetHardwareVersion()
        if not _version(hardware) or hardware != expected_hardware or not _bound(handle, ids, ole):
            raise ProtocolError("hardware version or session changed")
    except (TransportTimeout, TimeoutError):
        raise TransportTimeout("centrifuge version comparison timed out") from None
    except Exception:
        raise ProtocolError("unconfirmed centrifuge version pair") from None
    return dict(hall_id=KEY, identity_source="host", software_version=client,
                hardware_version=hardware, hardware_verified=False)


ROUTES = {
    KEY: Route("sdk_readback", read_versions,
               "Agilent Microplate Centrifuge ActiveX and reported hardware revisions on a host-mapped profile.",
               _REFERENCE, "Verify the installed dispatch and class, both versions and the profile-to-unit mapping."),
}
