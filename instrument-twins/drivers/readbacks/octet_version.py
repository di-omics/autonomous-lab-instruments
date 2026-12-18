"""One read-only Octet BLI Discovery version report on a host-owned connection."""
import re
import threading
import time

from core import ProtocolError, TransportTimeout
from ._identifiers import identified
from .device_metadata import Route
from .sbi_weight import finite_timeout

MODELS = ("sartorius-octet-rh16", "sartorius-octet-rh96")
SOURCE = "https://apps.thermofisher.com/apps/lahr/LA_Online_Help_Resource/en-us/Content/Resources/Third-Party/Readers/SD%20Octet%20Dis.pdf#page=559"
_PRODUCT = re.compile(r"[1-9][0-9]{0,3}(?:\.[0-9]{1,6}){3}")
_TOKEN = re.compile(r"[A-Za-z][A-Za-z0-9._-]{0,39}")
_FRAME = b"Version\r\n"
_LIMIT = 128


class VersionSession:
    """Exclusive fresh stream. The host owns endpoint trust, deadlines and disposal."""

    def __init__(self, sock, *, host_confirmed_hall_id, fresh_exclusive_stream):
        if (type(host_confirmed_hall_id) is not str or host_confirmed_hall_id not in MODELS
                or fresh_exclusive_stream is not True):
            raise ValueError("confirm the selected Octet system and an unused Discovery stream")
        self._hall = host_confirmed_hall_id
        self._sock = sock
        self._lock = threading.Lock()

    def _receive(self, peer):
        with self._lock:
            sock, self._sock = self._sock, None
        if sock is None:
            raise ProtocolError("use a fresh stream for every comparison")
        timeout = sock.gettimeout()
        if not finite_timeout(timeout) or sock.getpeername() != peer:
            raise ProtocolError("require a known peer and a finite timeout")
        deadline = time.monotonic() + timeout
        sock.sendall(_FRAME)
        frame = bytearray()
        while len(frame) < _LIMIT:
            if time.monotonic() >= deadline:
                raise TransportTimeout("version response exceeded the deadline")
            chunk = sock.recv(_LIMIT + 1 - len(frame))
            if type(chunk) is not bytes or not chunk or len(frame) + len(chunk) > _LIMIT:
                raise ProtocolError("incomplete version response")
            frame.extend(chunk)
            if b"\n" in frame:
                break
        if time.monotonic() >= deadline:
            raise TransportTimeout("version response exceeded the deadline")
        if sock.getpeername() != peer or not frame.endswith(b"\r\n"):
            raise ProtocolError("unconfirmed endpoint or response framing")
        return bytes(frame[:-2])


def read_version(session, *, hall_id, host_confirmed_hall_id, expected_peer,
                 expected_platform, expected_software, expected_api):
    """Compare all three fields exactly. Platform aliases may be shared by different models."""
    if (type(hall_id) is not str or hall_id not in MODELS or type(host_confirmed_hall_id) is not str
            or host_confirmed_hall_id != hall_id or type(session) is not VersionSession or session._hall != hall_id
            or type(expected_peer) is not tuple or len(expected_peer) != 2
            or type(expected_peer[0]) is not str or not identified(expected_peer[0])
            or type(expected_peer[1]) is not int or not 1 <= expected_peer[1] <= 65535
            or type(expected_platform) is not str or not identified(expected_platform)
            or not _TOKEN.fullmatch(expected_platform)
            or type(expected_software) is not str or not _PRODUCT.fullmatch(expected_software)
            or type(expected_api) is not str or expected_api not in ("1.0", "1.1")):
        raise ValueError("confirm exact host assignment, peer, platform and both revisions")
    expected = f"{expected_software} {expected_platform} {expected_api}".encode("ascii")
    try:
        raw = session._receive(expected_peer)
    except (TimeoutError, TransportTimeout):
        raise TransportTimeout("Octet version read timed out") from None
    except Exception:
        raise ProtocolError("Octet version report unavailable") from None
    if raw != expected:
        raise ProtocolError("Octet application, platform or API version does not match")
    return dict(hall_id=hall_id, hardware_verified=False, identity_source="host",
                software_version=expected_software, api_version=expected_api, platform_match=True)


ROUTES = {
    key: Route("tcp_readback", read_version,
               "BLI Discovery only. Compare the application version, host-pinned platform token and API version.",
               SOURCE, "Verify the physical model, exclusive peer, exact three-field Discovery reply and "
               "platform token independently. A software token is not a unit serial.")
    for key in MODELS
}
