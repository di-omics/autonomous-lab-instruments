"""Read one attached scanner type from a host-selected Ziath DataPaq server."""

import asyncio
from datetime import datetime, timezone

from core import ProtocolError, TransportTimeout
from ._identifiers import identified


_CUBE = "ziath-datapaq-cube"
_EXPRESS = "ziath-datapaq-express-dp5-express"
_MIRAGE = "ziath-datapaq-mirage-dp5-mirage"
MODELS = {
    _CUBE: "DataPaq Cube",
    _EXPRESS: "DataPaq Express",
    _MIRAGE: "DataPaq Mirage",
}
# Exact host inventory descriptions, independent of the server's type token.
_VARIANTS = {
    "DataPaq Cube v1": (_CUBE, "CUBE"),
    "DataPaq Cube v2": (_CUBE, "CUBE_V2"),
    "DataPaq Express": (_EXPRESS, "CAMERA"),
    "DataPaq Mirage": (_MIRAGE, "MIRAGE"),
}


class Session:
    """A single attempt on exclusive, synchronized, host-owned asyncio streams."""

    def __init__(self, reader, writer, *, model, unit_id, idle, datapaq_version, timeout=3.0):
        if type(model) is not str or model not in _VARIANTS:
            raise ValueError("require the exact host-confirmed Ziath variant")
        if not identified(unit_id) or not unit_id.strip("0"):
            raise ValueError("require a host inventory unit ID")
        if idle is not True or datapaq_version != "3.18":
            raise ValueError("require an idle DataPaq 3.18 server")
        if type(timeout) not in (int, float) or not 0.1 <= timeout <= 30:
            raise ValueError("unsupported response timeout")
        self.model = model
        self.unit_id = unit_id
        self.timeout = timeout
        self._streams = reader, writer

    async def _query(self, expected):
        if self._streams is None:
            raise ProtocolError("spent Ziath session")
        (reader, writer), self._streams = self._streams, None

        async def exchange():
            if writer.is_closing() or reader.at_eof():
                raise ProtocolError("closed Ziath stream")
            writer.write(b"GET_CONNECTED_SCANNERS\r\n")
            await writer.drain()
            line = await reader.readuntil(b"\n")
            if line != b"|" + expected.encode("ascii") + b"|\r\n":
                raise ProtocolError("require one matching Ziath scanner type")
            if await reader.readuntil(b"\n") != b"OK\r\n":
                raise ProtocolError("missing DataPaq success marker")

        try:
            await asyncio.wait_for(exchange(), timeout=self.timeout)
        except (asyncio.TimeoutError, TimeoutError) as exc:
            raise TransportTimeout("Ziath scanner type query timed out") from exc
        except ProtocolError:
            raise
        except Exception as exc:
            raise ProtocolError("Ziath scanner type exchange failed") from exc


async def read_identity(handle, *, hall_id, host_confirmed_hall_id, expected_unit_id):
    """Confirm one scanner type. The unit and exact model come from host inventory."""
    if (type(handle) is not Session or type(hall_id) is not str
            or hall_id not in MODELS or host_confirmed_hall_id != hall_id
            or not identified(expected_unit_id) or handle.unit_id != expected_unit_id):
        raise ValueError("require a matching host unit and Ziath session")
    model_id, token = _VARIANTS[handle.model]
    if model_id != hall_id:
        raise ValueError("host model does not match the Ziath hall entry")
    await handle._query(token)
    return {"hall_id": hall_id, "readback": "scanner_type", "scanner_type": token,
            "identity_source": "host", "hardware_verified": False,
            "host_read_utc": datetime.now(timezone.utc).isoformat()}
