"""One event-correlated status query on a host-owned SoftMax Pro .NET client."""

from datetime import datetime, timezone
from queue import Empty, Full, Queue
from threading import Event
from time import monotonic

from core import ProtocolError, TransportTimeout


# Case-sensitive reader tokens from the 7.0 automation guide. Never select a reader.
MODELS = {
    "molecular-devices-filtermax-f5": "FilterMax F5",
    "molecular-devices-flexstation-3": "Flexstation III",
    "molecular-devices-spectramax-gemini-em": "GEMINI EM",
    "molecular-devices-spectramax-plus-384": "PLUS384",
    "molecular-devices-spectramax-i3x": "SpectraMax i3x",
    "molecular-devices-spectramax-m5e": "SPECTRAmax M5e",
    "molecular-devices-spectramax-paradigm": "SpectraMax Paradigm",
}
_STATES = ("IDLE", "INITIALIZING", "BUSY", "STOPPING", "ERROR", "TIMEOUT", "OFFLINE")
_ASSEMBLY = "SoftMaxPro.AutomationClient"


def _queue_id(value):
    if type(value) is not int or not 0 <= value <= 2147483647:
        raise ProtocolError("invalid SoftMax Pro command identifier")
    return value


def _query(handle, timeout_s):
    # A callback can precede the return of GetInstrumentStatus. Subscribe first
    # and copy the event fields during the callback. Keep the SDK thread free.
    replies = Queue(maxsize=32)
    overflow = Event()
    armed = Event()

    def receive(sender, event, failed):
        if not armed.is_set():
            return
        try:
            if sender is not handle and sender != handle:
                raise ValueError("unexpected event source")
            # The guide spells this QueueID in examples and QueueId in table 7-1.
            key = _queue_id(getattr(event, "QueueID", getattr(event, "QueueId", None)))
            if _queue_id(getattr(event, "QueueId", key)) != key:
                raise ValueError("conflicting event identifiers")
            item = key, failed, None if failed else event.StringResult
        except Exception:
            item = None, True, None
        try:
            replies.put_nowait(item)
        except Full:
            overflow.set()

    def completed(sender, event):
        receive(sender, event, False)

    def error(sender, event):
        receive(sender, event, True)

    handle.ErrorReport += error
    try:
        handle.CommandCompleted += completed
        try:
            deadline = monotonic() + timeout_s
            armed.set()
            expected = _queue_id(handle.GetInstrumentStatus())
            while True:
                left = deadline - monotonic()
                if left <= 0:
                    raise TransportTimeout("SoftMax Pro status deadline expired")
                try:
                    key, failed, value = replies.get(timeout=left)
                except Empty:
                    raise TransportTimeout("missing SoftMax Pro status completion") from None
                if key is None or overflow.is_set():
                    raise ProtocolError("invalid or excessive SoftMax Pro events")
                if key != expected:
                    continue
                if failed:
                    # The SDK also emits CommandCompleted following an ErrorReport.
                    raise ProtocolError("SoftMax Pro reported a failed status command")
                if type(value) is not str or value not in _STATES:
                    raise ProtocolError("unrecognized SoftMax Pro instrument status")
                # Reject a duplicate or contradictory event already queued for this ID.
                # The host must isolate the session. Late events cannot be ruled out.
                armed.clear()
                for _ in range(replies.qsize()):
                    extra, _, _ = replies.get_nowait()
                    if extra is None or extra == expected:
                        raise ProtocolError("ambiguous SoftMax Pro completion")
                if overflow.is_set():
                    raise ProtocolError("excessive SoftMax Pro events")
                return key, value
        finally:
            armed.clear()
            handle.CommandCompleted -= completed
    finally:
        handle.ErrorReport -= error


def read_status(handle, *, hall_id, host_confirmed_hall_id, reader_token, timeout_s=5.0):
    """Query a dedicated, preselected reader. The status carries no device identity."""
    if (type(hall_id) is not str or hall_id not in MODELS
            or type(host_confirmed_hall_id) is not str or host_confirmed_hall_id != hall_id
            or type(reader_token) is not str or reader_token != MODELS[hall_id]):
        raise ValueError("host must confirm the exact SoftMax Pro reader and token")
    if type(timeout_s) not in (float, int) or not 0 < timeout_s <= 60:
        raise ValueError("provide a positive status timeout of at most 60 seconds")
    try:
        cls = handle.GetType()
        matches = (cls.FullName == _ASSEMBLY + ".SMPAutomationClient"
                   and cls.Assembly.GetName().Name == _ASSEMBLY)
    except Exception as exc:
        raise ValueError("expected a SoftMax Pro .NET client") from exc
    if not matches:
        raise ValueError("unexpected SoftMax Pro client type or assembly")
    try:
        key, value = _query(handle, timeout_s)
    except (ProtocolError, TransportTimeout):
        raise
    except TimeoutError as exc:
        raise TransportTimeout("SoftMax Pro status query timed out") from exc
    except Exception as exc:
        raise ProtocolError("SoftMax Pro status query or event subscription failed") from exc
    return {"hall_id": hall_id, "identity_source": "host", "hardware_verified": False,
            "status": value, "command_id": key, "host_read_utc": datetime.now(timezone.utc).isoformat()}
