"""Typed errors a driver raises.

DriverError            base class for every error a driver call can raise
  TransportTimeout     no complete reply within the read timeout
  ProtocolError        a reply arrived but does not parse
  DeviceError          the device itself reported an error (.code, .text)
    CommandRejected    the device said "not now" (busy, door open, not ready)

The env turns any DriverError into the observation field
"error": {"type", "code", "text"} and the episode goes on.
A slice may subclass any of these; "type" is then the subclass name.
"""


class DriverError(Exception):
    """Base class. text is a short human readable message, code is optional."""

    def __init__(self, text="", code=None):
        Exception.__init__(self, text)
        self.text = text
        self.code = code


class TransportTimeout(DriverError):
    """No complete reply arrived within the read timeout."""


class ProtocolError(DriverError):
    """A reply arrived but does not parse."""


class DeviceError(DriverError):
    """An error the device itself reports. code is the device's error code."""

    def __init__(self, code, text=""):
        DriverError.__init__(self, text, code)


class CommandRejected(DeviceError):
    """The device refused the command for now (busy, not ready, door open)."""


def error_to_dict(err):
    """The observation form of a DriverError: {"type", "code", "text"}."""
    code = err.code
    if code is not None and not isinstance(code, (str, int)):
        code = str(code)
    return {"type": type(err).__name__, "code": code, "text": str(err.text)}
