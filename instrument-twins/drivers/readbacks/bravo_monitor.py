"""Passive identity checks on two independent configurations of Bravo accessories."""
import re
from time import monotonic

from core import ProtocolError
from drivers import vacuubrand_cvc3000 as cvc
from ._serial_mirrors import MirrorPair
from .device_metadata import Route

MODEL = "agilent-bravo-orbital-shaking-station"
VAC = "agilent-bravo-vacuum-filtration-station"
CATALOG = "https://www.alpaqua.com/wp-content/uploads/2025/06/C0011-5991-0369en.pdf#page=31"


class StationMonitor:
    """Observe one existing exchange. The two mirrors must not control the accessory."""

    def __init__(self, outgoing, incoming, *, host_confirmed_hall_id, article, option,
                 installed_component, profile_confirmed, isolated_pair, expected_ports):
        if (type(host_confirmed_hall_id) is not str or host_confirmed_hall_id != MODEL
                or type(article) is not str or article not in ("G5431B", "G5431H")
                or type(option) is not str or option != "001"
                or type(installed_component) is not str or installed_component != "Teleshake 1536"
                or profile_confirmed is not True):
            raise ValueError("confirm the high-speed accessory, installed controller and compatible reply format")
        self._tap = MirrorPair(outgoing, incoming, isolated_pair=isolated_pair,
                               expected_ports=expected_ports, shape=(9600, 8, "N", 1))


def read_component(monitor, *, hall_id, expected_identifier):
    """The addressed component's GetSerial field is a comparison value, not a unit identity."""
    if type(monitor) is not StationMonitor or type(hall_id) is not str or hall_id != MODEL:
        raise ValueError("expected the confirmed high-speed Bravo station")
    if (type(expected_identifier) is not str or not expected_identifier.isascii()
            or not expected_identifier.isprintable() or len(expected_identifier) > 7):
        raise ValueError("independent component reference required")
    parts = expected_identifier.split(".")
    if (len(parts) != 2 or expected_identifier == "00.00"
            or any(not p.isdigit() or int(p) > 255 or f"{int(p):02}" != p for p in parts)):
        raise ValueError("invalid controller reference")

    # Match the copied address-one information request. Neither line has a write path.
    frame = monitor._tap.observe(b"\x61\x23\0\0\0\x84", 6, monotonic)
    if (len(frame) != 6 or frame[0] & 0x9F != 1 or frame[1] != 0x23
            or sum(frame[:5]) % 256 != frame[5] or frame[2] & 0x17
            or f"{frame[3]:02}.{frame[4]:02}" != expected_identifier):
        raise ProtocolError("unconfirmed high-speed controller reply")
    return dict(hall_id=MODEL, identity_source="host", component_identifier_match=True,
                hardware_verified=False, freshness_verified=False, high_speed_only=True)


class ControllerMonitor:
    """A preconfirmed pump kit with a separately identified CVC 3000 controller."""

    def __init__(self, outgoing, incoming, *, host_confirmed_hall_id, station, pump, controller,
                 profile_confirmed, isolated_pair, expected_ports):
        if (type(host_confirmed_hall_id) is not str or host_confirmed_hall_id != VAC
                or type(station) is not str or station not in ("G5432B", "G5432G")
                or type(pump) is not str or pump not in ("G5498B #027", "G5498G #027")
                or type(controller) is not str or controller != "CVC 3000" or profile_confirmed is not True):
            raise ValueError("confirm the exact pump kit, controller and compatible version-report format")
        self._tap = MirrorPair(outgoing, incoming, isolated_pair=isolated_pair,
                               expected_ports=expected_ports, shape=(19200, 8, "N", 1))


def read_controller(monitor, *, hall_id, expected_version):
    if (type(monitor) is not ControllerMonitor or type(hall_id) is not str or hall_id != VAC
            or type(expected_version) is not str or not re.fullmatch(r"[0-9]\.[0-9]{2}", expected_version)
            or expected_version == "0.00"):
        raise ValueError("confirm the installed controller and its recorded revision")
    raw = monitor._tap.observe(cvc.build_read_version(), 16, monotonic)
    if raw != b"CVC 3000 V" + expected_version.encode("ascii") + b"\r\n":
        raise ProtocolError("inconsistent or ambiguous vacuum controller version")
    value = cvc.parse_version(raw)
    return dict(hall_id=VAC, identity_source="host", device_version=value["version"],
                component="CVC 3000", hardware_verified=False, freshness_verified=False)


ROUTES = {
    VAC: Route("serial_readback", read_controller,
               "G5432B/G pump kit with separately confirmed G5498B/G option 027 and CVC 3000. "
               "Passively compare one controller version. Excludes valve-only and VACUU SELECT.",
               CATALOG.replace("#page=31", "#page=20"),
               "Confirm the actual kit, pump, controller revision, message format and mirror pairing. "
               "A version report cannot verify the manifold or its performance."),
    MODEL: Route("serial_readback", read_component,
                 "High-speed G5431B/H option 001 only. Passively compare an observed Teleshake 1536 field "
                 "after host confirmation. Excludes the standard shaker.",
                 CATALOG, "Confirm the high-speed assembly, customization, address and reply meaning against "
                 "an independent record. No assumption of standalone protocol compatibility."),
}
