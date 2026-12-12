"""Read one PalmSens SDK identity on an existing async manager. No discovery or setup."""

import asyncio
from datetime import datetime, timezone
import re
from typing import NamedTuple

from core import ProtocolError, TransportTimeout
from ._identifiers import identified


class Profile(NamedTuple):
    device_types: tuple
    multichannel: bool = False


# Retail names may share a hardware family. The host must bind the exact Hall ID
# to an independently inventoried serial and, for a multi-unit, a channel.
_EMSTAT = ("EmStat4LR", "EmStat4HR")
MODELS = {
    "palmsens-emstat4r": Profile(_EMSTAT),
    "palmsens-emstat4s": Profile(_EMSTAT),
    "palmsens-emstat4x": Profile(_EMSTAT),
    "palmsens-multiemstat4": Profile(_EMSTAT, True),
    "palmsens-multipalmsens4": Profile(("PalmSens4",), True),
    "palmsens-nexus": Profile(("Nexus",)),
    "palmsens-palmsens3": Profile(("PalmSens3",)),
    "palmsens-palmsens4": Profile(("PalmSens4",)),
    "palmsens-sensit-bt": Profile(("EmStatPico",)),
}
_MANAGER = "pypalmsens._instruments.instrument_manager_async.InstrumentManagerAsync"


def _metadata(handle, instrument, profile, channel, serial):
    if handle.is_connected() is not True or handle.instrument is not instrument:
        raise ProtocolError("PalmSens manager unavailable or instrument changed")
    actual_channel = instrument.channel
    if type(actual_channel) is not int or actual_channel != channel:
        raise ProtocolError("PalmSens channel mismatch")
    caps = handle.capabilities
    family = caps.device_type
    if type(family) is not str or family not in profile.device_types:
        raise ProtocolError("unexpected PalmSens hardware family")
    cached_serial = caps.serial_number
    if type(cached_serial) is not str or cached_serial != serial:
        raise ProtocolError("PalmSens capability serial mismatch")
    return family


async def read_identity(handle, *, hall_id, host_confirmed_hall_id,
                        expected_serial, expected_channel=None):
    """Check a single PyPalmSens channel. Return only non-serial inventory metadata."""
    if (type(hall_id) is not str or hall_id not in MODELS
            or type(host_confirmed_hall_id) is not str or host_confirmed_hall_id != hall_id):
        raise ValueError("provide the exact host-confirmed PalmSens Hall ID")
    if (type(expected_serial) is not str or not identified(expected_serial)
            or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", expected_serial)
            or not any(c.isdigit() for c in expected_serial) or not expected_serial.strip("0")):
        raise ValueError("provide an independent, non-placeholder device serial")
    profile = MODELS[hall_id]
    if profile.multichannel:
        if type(expected_channel) is not int or expected_channel < 0:
            raise ValueError("provide the exact channel index from the host inventory")
    elif expected_channel is not None:
        raise ValueError("single-channel entry requires expected_channel=None")
    cls = type(handle)
    if f"{cls.__module__}.{cls.__qualname__}" != _MANAGER:
        raise ValueError("expected an existing PyPalmSens InstrumentManagerAsync")
    channel = expected_channel if profile.multichannel else -1
    try:
        instrument = handle.instrument
        family = _metadata(handle, instrument, profile, channel, expected_serial)
        actual = await handle.get_instrument_serial()
        if type(actual) is not str or actual != expected_serial:
            raise ProtocolError("PalmSens serial readback mismatch")
        if _metadata(handle, instrument, profile, channel, expected_serial) != family:
            raise ProtocolError("PalmSens type changed during readback")
    except ProtocolError:
        raise
    except (asyncio.TimeoutError, TimeoutError) as exc:
        raise TransportTimeout("PalmSens serial query timed out") from exc
    except Exception as exc:
        raise ProtocolError("PalmSens SDK identity query failed") from exc
    return {"hall_id": hall_id, "serial_match": True, "device_type": family,
            "model_source": "host", "channel": expected_channel,
            "host_read_utc": datetime.now(timezone.utc).isoformat()}
