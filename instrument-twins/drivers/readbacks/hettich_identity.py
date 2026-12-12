"""Cached Hettich identity metadata from a host-supplied PyLabRobot PR 1217 handle."""

from datetime import datetime, timezone
import hashlib
import inspect
from pathlib import Path
import re
from typing import NamedTuple

from core import ProtocolError


PIN = "f489493bcc3c43d7f7d036e2e55ac9b737036a90"
SOURCE_SHA256 = "aa1f594d92b4906ccde3af2aaa8215218d3221448d5959ef6393e950e724f4f5"
_MODULE = "pylabrobot.hettich.centrifuge."


class Query(NamedTuple):
    cls: str
    model: str
    codes: tuple

    @property
    def scope(self):
        return (f"PyLabRobot PR 1217, {self.model} only. Cached device type and software version "
                "on a host-confirmed handle. No live read, unit serial or readiness check.")


MODELS = {
    "hettich-mikro-220-robotic": Query(_MODULE + "HettichMikro220RoboticCentrifuge",
                                       "MIKRO 220 POS", (0xE800, 0xE801)),
    "hettich-rotanta-460-robotic": Query(_MODULE + "HettichRotanta460RoboticCentrifuge",
                                         "ROTANTA 460 R POS", (0xC901,)),
    "hettich-rotina-380-robotic": Query(_MODULE + "HettichRotina380RoboticCentrifuge",
                                        "ROTINA 380 POS", (0x8800,)),
}


def _source_digest(cls):
    try:
        source = inspect.getsourcefile(cls)
        if source:
            return hashlib.sha256(Path(source).read_bytes()).hexdigest()
    except (TypeError, OSError):
        pass
    raise ValueError("the reviewed SDK source is required")


async def read_identity(handle, *, hall_id, host_confirmed_hall_id):
    """Inspect existing data only. A cached identity cannot verify a particular physical unit."""
    if (type(hall_id) is not str or type(host_confirmed_hall_id) is not str
            or hall_id != host_confirmed_hall_id or hall_id not in MODELS):
        raise ValueError("host must confirm the supported Hettich model")
    q = MODELS[hall_id]
    cls = type(handle)
    if cls.__module__ + "." + cls.__qualname__ != q.cls or _source_digest(cls) != SOURCE_SHA256:
        raise ValueError("require the exact reviewed Hettich driver class and source")
    try:
        state = handle.state
        connected = (state.connection == "connected" and state.activity == "idle"
                     and state.recovery_required is False)
        cache = vars(handle)
        code, model, version = (cache.get(k) for k in ("device_type_code", "device_type", "software_version"))
        stable = handle.state is state
    except Exception:
        raise ProtocolError("SDK metadata unavailable") from None
    if not connected or not stable:
        raise ProtocolError("require an idle, stable host session")
    if type(code) is not int or code not in q.codes or type(model) is not str or model != q.model:
        raise ProtocolError("cached device type does not match the selected model")
    if type(version) is not str or not re.fullmatch(r"01\.[0-9]{2}", version):
        raise ProtocolError("missing or unsupported cached software version")
    return dict(hall_id=hall_id, model=model, readback="cached_software_version", firmware=version,
                identity_source="host_and_sdk_cache", live_read=False, hardware_verified=False,
                host_read_utc=datetime.now(timezone.utc).isoformat())
