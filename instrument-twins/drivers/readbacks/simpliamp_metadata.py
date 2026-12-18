"""Read a block identifier only on a prequalified, already open SimpliAmp metadata session."""

import asyncio

from core import ProtocolError, TransportTimeout
from .device_metadata import Route

MODEL = "thermo-fisher-scientific-simpliamp-thermal-cycler"
SOURCE = ("https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/"
          "pylabrobot/legacy/thermocycling/thermo_fisher/thermo_fisher_thermocycler.py#L649-L653")
BACKEND = "legacy.thermocycling.thermo_fisher.proflex.ProflexBackend"


def _qualified(value, name):
    return type(value).__module__ + "." + type(value).__qualname__ == "pylabrobot." + name


def _bound(handle, channel, reader, writer, expected, peer):
    try:
        return (_qualified(handle, BACKEND) and _qualified(channel, "io.socket.Socket")
                and handle.io is channel and type(handle.bid) is str and handle.bid == expected
                and reader is not None and writer is not None
                and channel._reader is reader and channel._writer is writer
                and reader.at_eof() is False and writer.is_closing() is False
                and reader.exception() is None and type(peer) is tuple and len(peer) in (2, 4)
                and type(peer[0]) is str and bool(peer[0]) and type(peer[1]) is int and 1 <= peer[1] < 65536
                and writer.get_extra_info("peername") == peer
                and type(reader._buffer) is bytearray and not reader._buffer and reader._waiter is None)
    except Exception:
        return False


async def compare_block(handle, *, hall_id, host_confirmed_hall_id, expected_block,
                        exclusive_session, profile_confirmed):
    """No creation, setup, authentication, recovery or commands that change state."""
    if (type(hall_id) is not str or hall_id != MODEL
            or type(host_confirmed_hall_id) is not str or host_confirmed_hall_id != MODEL
            or type(expected_block) is not str or expected_block not in ("12", "31")
            or exclusive_session is not True or profile_confirmed is not True):
        raise ValueError("require the independently confirmed single-block profile and exclusive session")
    channel = getattr(handle, "io", None)
    reader, writer = (getattr(channel, key, None) for key in ("_reader", "_writer"))
    try:
        peer = writer.get_extra_info("peername")
    except Exception:
        raise ValueError("unconfirmed metadata session") from None
    if not _bound(handle, channel, reader, writer, expected_block, peer):
        raise ValueError("unconfirmed or unavailable metadata channel")
    try:
        # The SDK getter discards the echoed verb and trailing arguments. Keep the full reply.
        text = await handle.send_command({"cmd": "TBC:BID?"}, response_timeout=1, read_once=True)
        stable = _bound(handle, channel, reader, writer, expected_block, peer)
    except (asyncio.TimeoutError, TimeoutError, TransportTimeout):
        raise TransportTimeout("block comparison timed out") from None
    except Exception:
        raise ProtocolError("block comparison failed") from None

    ok = "OK TBC:BID? " + expected_block
    if not stable or type(text) is not str or text not in (ok + "\n", ok + "\r\n"):
        raise ProtocolError("unavailable, different or ambiguous block report")
    return dict(hall_id=MODEL, identity_source="host", hardware_verified=False,
                block_reference_match=True, unit_verified=False)


ROUTES = {
    MODEL: Route("sdk_readback", compare_block,
                 "SimpliAmp only on a host-confirmed compatible single-block PyLabRobot session. "
                 "Compare a reported block identifier to the prior record. No instrument identity.",
                 SOURCE, "Confirm the model independently along with the installed revision, block code, "
                 "echo format and exclusive session. The SDK class name alone is insufficient."),
}
