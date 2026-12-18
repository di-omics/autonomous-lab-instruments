"""Bounded standard USB IN metadata reads. No discovery, configuration or interface claim."""
import array
from contextlib import contextmanager

from core import ProtocolError, TransportTimeout


def _same(device, ctx, lock, session, location, identity):
    try:
        return (type(device).__module__ == "usb.core" and type(device).__qualname__ == "Device"
                and device._ctx is ctx and ctx.lock is lock and session is not None and ctx.handle is session
                and all(type(v) is int for v in (device.bus, device.address, device.idVendor, device.idProduct))
                and (device.bus, device.address) == location
                and (device.idVendor, device.idProduct) == identity)
    except Exception:
        return False


@contextmanager
def bound(device, bus, address, identity):
    """Keep one existing PyUSB session locked through the final metadata comparison."""
    ctx = getattr(device, "_ctx", None)
    session = getattr(ctx, "handle", None)
    lock = getattr(ctx, "lock", None)
    args = (device, ctx, lock, session, (bus, address), identity)
    if (type(bus) is not int or not 1 <= bus <= 255
            or type(address) is not int or not 1 <= address <= 127
            or not _same(*args) or not callable(getattr(lock, "acquire", None))
            or not callable(getattr(lock, "release", None)) or not lock.acquire(False)):
        raise ValueError("require a confirmed open USB endpoint")

    def check():
        if not _same(*args):
            raise ProtocolError("USB session changed")

    def standard(index=0, language=0):
        check()
        if index == language == 0:
            selector, limit = 0x0100, 18
        elif type(index) is int and 1 <= index <= 255 and type(language) is int and 1 <= language < 65535:
            selector, limit = 0x0300 | index, 255
        else:
            raise ValueError("invalid string descriptor index")
        try:
            reply = device.ctrl_transfer(0x80, 6, selector, language, limit, timeout=1000)
        except (TimeoutError, TransportTimeout):
            raise TransportTimeout("USB metadata timeout") from None
        except Exception as exc:
            if (type(exc).__module__, type(exc).__name__) == ("usb.core", "USBTimeoutError"):
                raise TransportTimeout("USB metadata timeout") from None
            raise ProtocolError("USB metadata unavailable") from None
        check()
        if (type(reply) is not array.array or reply.typecode != "B" or not 2 <= len(reply) <= limit
                or reply[0] != len(reply) or reply[1] != selector >> 8):
            raise ProtocolError("unexpected USB metadata")
        raw = bytes(reply)
        if not index and (len(raw) != 18 or raw[8:12] != b"".join(i.to_bytes(2, "little") for i in identity)):
            raise ProtocolError("USB device descriptor mismatch")
        return raw

    try:
        check()
        yield standard
        check()
    finally:
        lock.release()
