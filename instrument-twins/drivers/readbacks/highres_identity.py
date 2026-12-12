"""Read a HighRes sample store's version once on a host-provided PyLabRobot handle."""

import asyncio
from datetime import datetime, timezone
import re
from typing import NamedTuple

from core import ProtocolError, TransportTimeout
from ._identifiers import identified


class Model(NamedTuple):
    module: str
    product: str


MODELS = {
    "highres-biosolutions-ambistore": Model("ambi_store", "AmbiStore"),
    "highres-biosolutions-steristore": Model("steri_store", "SteriStore"),
    "highres-biosolutions-tundrastore": Model("tundra_store", "TundraStore"),
}


def _check_handle(handle, model):
    cls = type(handle)
    if (cls.__module__ != "pylabrobot.high_res.sample_storage." + model.module
            or cls.__qualname__ != model.product or getattr(handle, "model", None) != model.product):
        raise ValueError("expected the selected HighRes class and configured model")


async def read_version(handle, *, hall_id, host_confirmed_hall_id, expected_serial):
    """Check product and serial, then return only the non-serial version metadata."""
    if not isinstance(hall_id, str) or hall_id not in MODELS or hall_id != host_confirmed_hall_id:
        raise ValueError("operator must confirm the exact HighRes store")
    if (not identified(expected_serial)
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", expected_serial)
            or not re.search("[1-9]", expected_serial)):
        raise ValueError("supply the physical store's label serial")
    model = MODELS[hall_id]
    _check_handle(handle, model)
    try:
        version = await handle.request_version()
    except (asyncio.TimeoutError, TimeoutError) as exc:
        raise TransportTimeout("HighRes version request timed out") from exc
    except Exception as exc:
        raise ProtocolError("HighRes version request failed") from exc
    _check_handle(handle, model)
    raw = getattr(version, "raw", None)
    product = getattr(version, "product_name", None)
    serial = getattr(version, "serial_number", None)
    firmware = getattr(version, "firmware_version", None)
    if (type(product) is not str or product != model.product
            or type(serial) is not str or serial != expected_serial):
        raise ProtocolError("HighRes product or serial missing or mismatched")
    if (type(firmware) is not str or not re.fullmatch(r"[0-9]{1,6}(?:\.[0-9]{1,6}){1,3}", firmware)
            or not re.search("[1-9]", firmware)):
        raise ProtocolError("unsupported HighRes firmware identifier")
    if (not isinstance(raw, dict) or raw.get("Product Name") != product
            or raw.get("Serial Number") != serial or raw.get("Firmware Version") != firmware):
        raise ProtocolError("HighRes version fields disagree with the parsed response")
    return {"hall_id": hall_id, "readback": "request_version", "product_name": product,
            "firmware_version": firmware, "identity_source": "serial_match",
            "serial_match": True, "hardware_verified": False,
            "host_read_utc": datetime.now(timezone.utc).isoformat()}
