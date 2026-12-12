"""Serial comparison for a host-selected PyPalmSens 1.11.0 InstrumentManager."""

from datetime import datetime, timezone
from typing import NamedTuple

from core import ProtocolError, TransportTimeout
from ._identifiers import identified


class Query(NamedTuple):
    model: str
    minimum_firmware: str
    multichannel: bool = False

    @property
    def scope(self):
        target = "one selected channel" if self.multichannel else "the selected instrument"
        return (f"PyPalmSens get_instrument_serial for {target}. Host confirms {self.model} "
                f"and firmware compatibility (minimum {self.minimum_firmware}).")


MODELS = {
    "palmsens-emstat4r": Query("EmStat4R", "1.307"),
    "palmsens-emstat4s": Query("EmStat4S", "1.307"),
    "palmsens-emstat4x": Query("EmStat4X", "1.307"),
    "palmsens-multiemstat4": Query("MultiEmStat4", "1.307", True),
    "palmsens-multipalmsens4": Query("MultiPalmSens4", "1.7", True),
    "palmsens-nexus": Query("Nexus", "1.100"),
    "palmsens-palmsens3": Query("PalmSens3", "2.8"),
    "palmsens-palmsens4": Query("PalmSens4", "1.7"),
    "palmsens-sensit-bt": Query("Sensit BT", "1.601"),
}


def _selected(instrument, device_id, channel):
    return (type(getattr(instrument, "id", None)) is str and instrument.id == device_id
            and type(getattr(instrument, "channel", None)) is int and instrument.channel == channel)


def read_identity(handle, *, hall_id, host_confirmed_hall_id, expected_model, expected_device_id,
                  expected_serial, expected_channel=None):
    """Read one SDK serial and compare locally. The host controls the lifetime of the session."""
    if not isinstance(hall_id, str) or hall_id not in MODELS or host_confirmed_hall_id != hall_id:
        raise ValueError("require a supported hall ID confirmed by the host")
    query = MODELS[hall_id]
    if expected_model != query.model:
        raise ValueError("expected model and selected hall ID differ")
    if not identified(expected_device_id) or not identified(expected_serial) or " " in expected_serial:
        raise ValueError("supply the independent device ID and expected serial")
    if query.multichannel:
        if type(expected_channel) is not int or expected_channel < 0:
            raise ValueError("require the selected channel index")
        channel = expected_channel
    elif expected_channel is not None:
        raise ValueError("a single-channel entry takes no channel index")
    else:
        channel = -1
    cls = type(handle)
    if (cls.__module__, cls.__qualname__) != ("pypalmsens._instruments.instrument_manager", "InstrumentManager"):
        raise ValueError("require a synchronous PyPalmSens InstrumentManager")
    instrument = getattr(handle, "instrument", None)
    if not _selected(instrument, expected_device_id, channel):
        raise ValueError("wrong SDK device ID or channel")
    try:
        if handle.is_connected() is not True:
            raise ConnectionError
        serial = handle.get_instrument_serial()
        if (handle.is_connected() is not True or handle.instrument is not instrument
                or not _selected(instrument, expected_device_id, channel)):
            raise ConnectionError
    except TimeoutError:
        raise TransportTimeout("PalmSens identity read timed out") from None
    except Exception:
        raise ProtocolError("PalmSens session unavailable or identity read failed") from None
    if type(serial) is not str or serial != expected_serial:
        raise ProtocolError("PalmSens serial missing or mismatched")
    return {"hall_id": hall_id, "readback": "get_instrument_serial", "model_source": "host",
            "identity_source": "serial_match", "serial_match": True, "channel": expected_channel,
            "hardware_verified": False, "host_read_utc": datetime.now(timezone.utc).isoformat()}
