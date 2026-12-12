"""Read the G5584A MiniHub position through an operator-provided ActiveX bridge."""

from core import DeviceError, ProtocolError


class Backend:
    """The bridge returns the vendor status and position out parameter as a pair."""

    def __init__(self, link):
        self.link = link

    def position_degrees(self):
        """Read the reported position in degrees from an initialized MiniHub."""
        reply = self.link.call("GetCurrentPosition")
        if not isinstance(reply, (tuple, list)) or len(reply) != 2:
            raise ProtocolError("expected a MiniHub status and position pair")
        status, angle = reply
        if type(status) is not int:
            raise ProtocolError("expected a numeric MiniHub status code")
        if status != 0:
            raise DeviceError(status, "MiniHub position query failed")
        if type(angle) not in (int, float) or not 0 <= angle <= 360:
            raise ProtocolError("MiniHub position must be between 0 and 360 degrees")
        return float(angle)
