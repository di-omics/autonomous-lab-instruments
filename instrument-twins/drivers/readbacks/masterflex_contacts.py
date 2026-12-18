"""Observe only the paired 07522-20 motor status outputs on an existing isolated input mirror."""

import re

from core import ProtocolError, TransportTimeout
from ._identifiers import identified
from .device_metadata import Route

DRIVE = "cole-parmer-masterflex-l-s-07522-20"
_DOC = "https://darwin-microfluidics.com/content/pdfs/07522-20.pdf#page=34"


def _class(obj):
    cls = type(obj)
    return f"{cls.__module__}.{cls.__qualname__}"


def _pair(value):
    return type(value) is tuple and len(value) == 2 and all(type(x) is bool for x in value)


def _binding(request, chip, chip_name, consumer, offsets, polarities):
    if (_class(request) != "gpiod.line_request.LineRequest" or _class(chip) != "gpiod.chip.Chip"
            or chip.get_info().name != chip_name or request.chip_name != chip_name
            or request.num_lines != 2 or request.offsets != list(offsets)):
        raise ValueError
    fds = (chip.fd, request.fd)
    if any(type(n) is not int or n < 0 for n in fds) or fds[0] == fds[1]:
        raise ValueError
    for offset, polarity in zip(offsets, polarities):
        info = chip.get_line_info(offset)
        if (info.offset != offset or info.used is not True or info.consumer != consumer
                or info.active_low is not polarity or _class(info.direction) != "gpiod.line.Direction"
                or info.direction.name != "INPUT"):
            raise ValueError
    return fds


def read_contacts(request, *, hall_id, host_confirmed_hall_id, chip, chip_name, consumer, offsets,
                  active_low, isolated_input_mirror, confirmed_running_pattern):
    """One paired sample on a preconfigured host. Never allocate or configure lines."""
    if (type(hall_id) is not str or hall_id != DRIVE or type(host_confirmed_hall_id) is not str
            or host_confirmed_hall_id != DRIVE or isolated_input_mirror is not True
            or type(chip_name) is not str or not re.fullmatch(r"gpiochip[0-9]{1,6}", chip_name)
            or type(consumer) is not str or not identified(consumer) or len(consumer) > 31
            or type(offsets) is not tuple or len(offsets) != 2
            or any(type(n) is not int or not 0 <= n < 65536 for n in offsets) or offsets[0] == offsets[1]
            or not _pair(active_low) or not _pair(confirmed_running_pattern)
            or confirmed_running_pattern[0] == confirmed_running_pattern[1]):
        raise ValueError("confirm the exact drive, isolated input pair and independently observed logical pattern")
    pins = (request, chip, chip_name, consumer, offsets, active_low)
    try:
        original = _binding(*pins)
    except Exception:
        raise ValueError("require two exclusively mapped inputs on an existing libgpiod request") from None
    try:
        values = request.get_values(list(offsets))
        if (type(values) is not list or len(values) != 2
                or any(_class(v) != "gpiod.line.Value" or v.name not in ("ACTIVE", "INACTIVE") for v in values)
                or original != _binding(*pins)):
            raise ValueError
        pattern = tuple(v.name == "ACTIVE" for v in values)
        if pattern[0] == pattern[1]:
            raise ValueError
    except (TimeoutError, TransportTimeout):
        raise TransportTimeout("motor status mirror timed out") from None
    except Exception:
        raise ProtocolError("unverified input pair or changed mirror") from None
    return dict(hall_id=DRIVE, hardware_verified=False, identity_source="host",
                status_source="isolated contact mirror", running_pattern_observed=pattern == confirmed_running_pattern)


ROUTES = {
    DRIVE: Route("sdk_readback", read_contacts,
                 "07522-20 isolated motor status outputs only via a host-mapped libgpiod input pair. No serial or flow claim.",
                 _DOC, "Verify the exact drive and independent contact map against the panel. Confirm both states and transitions."),
}
