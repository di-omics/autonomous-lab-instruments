"""Single metadata reads on exclusively held PyLabRobot reader sessions."""

import asyncio

from core import ProtocolError, TransportTimeout
from .device_metadata import Route

TECAN = "tecan-infinite-m1000-pro"
POWERWAVE = "agilent-powerwave-x"
_SDK = "https://github.com/PyLabRobot/pylabrobot/blob/"
_TECAN = "pylabrobot.tecan.infinite_m1000_pro.InfiniteM1000Pro"
_POWERWAVE = "pylabrobot.agilent.biotek.powerwave.powerwave.PowerWaveX"


def _matches(handle, path):
    return type(handle).__module__ + "." + type(handle).__qualname__ == path


def _confirm(key, hall_id, host_id):
    if type(hall_id) is not str or type(host_id) is not str or key != hall_id or key != host_id:
        raise ValueError("confirm the selected reader model")


async def _query(method):
    try:
        return await method()
    except (asyncio.TimeoutError, TimeoutError, TransportTimeout):
        raise TransportTimeout("reader query timed out") from None
    except Exception:
        raise ProtocolError("reader query failed") from None


def _tecan_open(handle, usb, lock, buffer):
    return (_matches(handle, _TECAN)
            and usb is not None and getattr(handle, "usb", None) is usb
            and isinstance(lock, asyncio.Lock) and getattr(handle, "_lock", None) is lock
            and not lock.locked()
            and type(buffer) is bytearray and getattr(handle, "_buffer", None) is buffer and not buffer
            and all(getattr(handle, flag, None) is True for flag in ("_ready", "_initialized", "_startup_done")))


async def read_status(handle, *, hall_id, host_confirmed_hall_id):
    """Report the SDK state. Reject pending bytes before the SDK can discard them."""
    _confirm(TECAN, hall_id, host_confirmed_hall_id)
    usb = getattr(handle, "usb", None)
    lock = getattr(handle, "_lock", None)
    buffer = getattr(handle, "_buffer", None)
    if not _tecan_open(handle, usb, lock, buffer):
        raise ValueError("require an initialized, uncontended M1000 Pro with an empty SDK buffer")
    state = await _query(getattr(handle, "request_instrument_status", None))
    if not _tecan_open(handle, usb, lock, buffer) or type(state) is not str or state not in ("standby", "busy"):
        raise ProtocolError("unexpected M1000 Pro state or changed session")
    return dict(hall_id=hall_id, status=state, identity_source="host", hardware_verified=False)


def _powerwave_open(handle, io, port):
    try:
        return (_matches(handle, _POWERWAVE)
                and io is not None and handle.io is io
                and handle.connected is True and type(handle.port) is str and handle.port == port
                and handle._port_owner is None and handle._halt_owner is None
                and type(handle.model) is str and handle.model == "PowerWaveX")
    except (AttributeError, RuntimeError):
        # The model property raises when setup has not yet established a model.
        return False


async def read_model(handle, *, hall_id, host_confirmed_hall_id, expected_port):
    """Compare the base X model with the cached and newly reported configurations."""
    _confirm(POWERWAVE, hall_id, host_confirmed_hall_id)
    io = getattr(handle, "io", None)
    if (type(expected_port) is not str or not expected_port or not expected_port.isprintable()
            or expected_port != expected_port.strip() or not _powerwave_open(handle, io, expected_port)):
        raise ValueError("confirm the base PowerWaveX on its idle serial port")
    model = await _query(getattr(handle, "request_model", None))
    if not _powerwave_open(handle, io, expected_port) or type(model) is not str or model != "PowerWaveX":
        raise ProtocolError("unexpected PowerWaveX configuration or changed session")
    return dict(hall_id=hall_id, model=model, identity_source="host", hardware_verified=False)


ROUTES = {
    TECAN: Route("sdk_readback", read_status,
                 "PyLabRobot Infinite M1000 Pro standby or busy report on an existing USB session.",
                 _SDK + "dbf70055a7d06a64bcdcd80de0601653336c50c2/pylabrobot/tecan/infinite_m1000_pro.py#L999-L1016",
                 "Compare standby and busy reports with independent, timestamped observations of the same unit."),
    POWERWAVE: Route("sdk_readback", read_model,
                     "PyLabRobot PowerWaveX base model only. Compare cached and fresh configuration on a confirmed port.",
                     _SDK + "7e186f41df3130f42e2e370d71b3954ba5ee062e/pylabrobot/agilent/biotek/powerwave/powerwave.py#L674-L685",
                     "Compare the configuration with the unit label and independently recorded serial port mapping."),
}
