"""Read a host-selected connector's link flag, without any session setup."""

import asyncio

from core import ProtocolError, TransportTimeout


HALL_ID = "bionex-solutions-hig4"


async def read_link(controller, *, host_confirmed_hall_id):
    if type(host_confirmed_hall_id) is not str or host_confirmed_hall_id != HALL_ID:
        raise ValueError("require the independently confirmed HiG4")
    try:
        connected = await controller.get_is_connected()
    except (TimeoutError, asyncio.TimeoutError):
        raise TransportTimeout("connector response timed out") from None
    except Exception:
        raise ProtocolError("connector response failed") from None
    if type(connected) is not bool:
        raise ProtocolError("expected a boolean link flag")
    return {"hall_id": HALL_ID, "connected": connected, "identity_source": "host",
            "hardware_verified": False}
