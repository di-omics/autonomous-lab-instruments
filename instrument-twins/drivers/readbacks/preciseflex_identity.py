"""Single Brooks TCP Command Server version query on an exclusive host session."""

import asyncio
from datetime import datetime, timezone
import re

from core import ProtocolError, TransportTimeout
from ._identifiers import identified


# DD is a family. Keep the DD6 and DD4 bindings disjoint.
MODELS = {
    "brooks-automation-preciseflex-100": "PreciseFlex 100",
    "brooks-automation-preciseflex-3400": "PreciseFlex 3400",
    "brooks-automation-preciseflex-400": "PreciseFlex 400",
    "brooks-automation-preciseflex-dd-pfdd": "PreciseFlex DD6",
    "brooks-automation-preciseflex-dd4": "PreciseFlex DD4",
}

_BUILDS = {
    b"0 TCP Command Server 3.0D4 10-25-2024": "3.0D4",
    b"0 TCP Command Server 3.0D5 12-09-2025": "3.0D5",
}
_PLUGIN = re.compile(
    rb"(Load-Save Module|PARobot Module|SSGrip Module|PARobot Auto Center Module|IntelliGuide)"
    rb" [0-9]{1,3}\.[0-9]{1,3}(?:[A-Z][0-9]{1,3})? ([0-9]{2}-[0-9]{2}-[0-9]{4})"
)


class Session:
    """One preselected, idle normal-mode TCP session. The host owns both streams."""

    def __init__(self, reader, writer, *, model, unit_id, idle, normal_tcp, timeout=3.0):
        if type(model) is not str or model not in MODELS.values():
            raise ValueError("unsupported or ambiguous PreciseFlex model")
        if not identified(unit_id) or not unit_id.strip("0"):
            raise ValueError("supply a host inventory unit ID")
        if idle is not True or normal_tcp is not True:
            raise ValueError("an idle, normal-mode TCP channel is required")
        if type(timeout) not in (int, float) or not 0.1 <= timeout <= 30:
            raise ValueError("unsupported response timeout")
        self.model = model
        self.unit_id = unit_id
        self.timeout = timeout
        self._streams = reader, writer

    async def _query(self):
        if self._streams is None:
            raise ProtocolError("spent PreciseFlex session")
        (reader, writer), self._streams = self._streams, None

        async def exchange():
            if writer.is_closing() or reader.at_eof():
                raise ProtocolError("closed PreciseFlex stream")
            writer.write(b"version\n")
            await writer.drain()
            return await reader.readuntil(b"\n")

        try:
            return await asyncio.wait_for(exchange(), timeout=self.timeout)
        except (asyncio.TimeoutError, TimeoutError) as exc:
            raise TransportTimeout("PreciseFlex version timed out") from exc
        except ProtocolError:
            raise
        except Exception as exc:
            raise ProtocolError("PreciseFlex version exchange failed") from exc


def _parse(frame):
    if type(frame) is not bytes or not 2 < len(frame) <= 1024 or not frame.endswith(b"\r\n"):
        raise ProtocolError("invalid PreciseFlex version frame")
    header, *modules = frame[:-2].split(b", ")
    if header not in _BUILDS:
        raise ProtocolError("error status or unsupported TCS version")
    seen = set()
    for module in modules:
        match = _PLUGIN.fullmatch(module)
        if match is None or match[1] in seen:
            raise ProtocolError("invalid or duplicate TCS module")
        try:
            datetime.strptime(match[2].decode("ascii"), "%m-%d-%Y")
        except ValueError as exc:
            raise ProtocolError("invalid TCS module date") from exc
        seen.add(match[1])
    return _BUILDS[header]


async def read_version(handle, *, hall_id, host_confirmed_hall_id, expected_unit_id):
    """TCS application version only. Model and unit identity come from the host."""
    if (type(handle) is not Session or type(hall_id) is not str
            or hall_id not in MODELS or host_confirmed_hall_id != hall_id
            or handle.model != MODELS[hall_id] or not identified(expected_unit_id)
            or handle.unit_id != expected_unit_id):
        raise ValueError("require a matching host unit, model and PreciseFlex session")
    version = _parse(await handle._query())
    return {"hall_id": hall_id, "readback": "version", "tcs_version": version,
            "identity_source": "host", "hardware_verified": False,
            "host_read_utc": datetime.now(timezone.utc).isoformat()}
