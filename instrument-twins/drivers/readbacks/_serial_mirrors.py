"""One bounded exchange on an isolated pair of host-owned serial mirrors."""

from threading import Lock

from core import ProtocolError, TransportTimeout
from .sbi_weight import finite_timeout


def _check(stream, expected, shape, empty=True):
    count = stream.in_waiting
    if (type(stream.port) is not str or stream.port != expected or stream.is_open is not True
            or not finite_timeout(stream.timeout) or stream.timeout > 2
            or stream.xonxoff is not False or stream.rtscts is not False or stream.dsrdtr is not False
            or type(count) is not int or count < 0 or (empty and count != 0)):
        raise ValueError
    if shape is not None:
        if (type(stream.stopbits) not in (int, float)
                or (stream.baudrate, stream.bytesize, stream.parity, stream.stopbits) != shape):
            raise ValueError


class MirrorPair:
    """Does not touch the host's primary buffers or send data on either line."""

    def __init__(self, request_mirror, reply_mirror, *, expected_ports, isolated_pair, shape=None):
        if (isolated_pair is not True or type(expected_ports) is not tuple or len(expected_ports) != 2
                or any(type(p) is not str or not p or p.strip() != p or not p.isprintable()
                       or len(p) > 192 for p in expected_ports)
                or expected_ports[0].casefold() == expected_ports[1].casefold()
                or request_mirror is reply_mirror):
            raise ValueError("require two distinct, isolated, receive-only mirrors")
        self._streams = request_mirror, reply_mirror
        self._expected = expected_ports
        self._shape = shape
        self._lock = Lock()

    def observe(self, marker, longest_reply, clock):
        with self._lock:
            pair, self._streams = self._streams, None
        if pair is None:
            raise ProtocolError("observation already consumed")
        request, reply = pair
        try:
            for stream, name in zip(pair, self._expected):
                _check(stream, name, self._shape)
            start = clock()
            raw = request.read(len(marker))
            if type(raw) is bytes and not raw:
                raise TransportTimeout()
            if type(raw) is not bytes or raw != marker:
                raise ValueError
            _check(request, self._expected[0], self._shape)
            _check(reply, self._expected[1], self._shape, empty=False)
            frame = reply.read(longest_reply + 1)
            for stream, name in zip(pair, self._expected):
                _check(stream, name, self._shape)
            if not 0 <= clock() - start <= 4.0 or (type(frame) is bytes and not frame):
                raise TransportTimeout()
            if type(frame) is not bytes or len(frame) > longest_reply:
                raise ValueError
            return frame
        except (TimeoutError, TransportTimeout):
            raise TransportTimeout("no timely mirror reply") from None
        except Exception:
            raise ProtocolError("unrecognized or ambiguous mirror exchange") from None
