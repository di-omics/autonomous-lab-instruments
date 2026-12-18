"""Fixed, non-motion identity checks on exclusively held, already configured sessions."""

import array
import asyncio
import ipaddress
from functools import reduce
from operator import xor
import re

from core import ProtocolError, TransportTimeout
from ._identifiers import identified
from .device_metadata import Route
from .sbi_weight import finite_timeout

C1000 = "bio-rad-c1000-touch"
OT = "opentrons-ot-one"
LC = "roche-lightcycler-480-ii"
XLP = "tecan-cavro-xlp-6000"
TELE = "thermo-scientific-teleshake-1536"
BLUE = "bluecatbio-bluewasher"
HIP = "hiperistaltic-hiperistaltic"
CRANE = "hudson-robotics-platecrane-ex"
F200 = "tecan-infinite-f200-pro"
C10 = "thermo-fisher-scientific-cytomat-10-c-series"
CYT = "thermo-fisher-scientific-cytomat-2-c-lin"
TOWER = "thermo-fisher-scientific-cytomat-tower-shaker"
FLEX = "thermo-fisher-scientific-kingfisher-flex"
SF10 = "vapourtec-sf-10"
PSD4 = "hamilton-psd-4"


def _class(obj):
    return type(obj).__module__ + "." + type(obj).__qualname__


def _confirm(key, host, model):
    if type(key) is not str or type(host) is not str or key != host or key != model:
        raise ValueError("confirm the selected controller")


def _success(key, **data):
    return dict(hall_id=key, hardware_verified=False, **data)


def _query(operation):
    try:
        return operation()
    except (TimeoutError, TransportTimeout):
        raise TransportTimeout("controller query timed out") from None
    except Exception:
        raise ProtocolError("controller query failed") from None


def _serial(port, expected, baud):
    try:
        return (_class(port) in ("serial.serialposix.Serial", "serial.serialwin32.Serial")
                and port.is_open is True and port.port == expected and port.baudrate == baud
                and (port.bytesize, port.parity, port.stopbits) == (8, "N", 1)
                and finite_timeout(port.timeout) and finite_timeout(port.write_timeout)
                and port.in_waiting == 0 and port.out_waiting == 0)
    except Exception:
        return False


def _exchange(port, expected, baud, request, read):
    if type(expected) is not str or not identified(expected) or not _serial(port, expected, baud):
        raise ValueError("require an idle, synchronized serial port with bounded timeouts")
    written = _query(lambda: port.write(request))
    if type(written) is not int or written != len(request):
        raise ProtocolError("incomplete query")
    reply = _query(read)
    if type(reply) is not bytes or not _serial(port, expected, baud):
        raise ProtocolError("unexpected serial response or session change")
    if not reply:
        raise TransportTimeout("empty serial reply")
    return reply


def read_ot(port, *, hall_id, host_confirmed_hall_id, expected_port):
    """Read one OT-One Smoothieware SD setting. Never open/reset the board."""
    _confirm(hall_id, host_confirmed_hall_id, OT)
    reply = _exchange(port, expected_port, 115200, b"config-get sd alpha_max_travel\r\n",
                      lambda: port.read_until(b"\nok\r\n", 96))
    match = re.fullmatch(rb"alpha_max_travel: ([0-9]{1,6}\.[0-9]{1,6})\r\nok\r\n", reply)
    if not match or not match[1].strip(b"0."):
        raise ProtocolError("unrecognized OT-One setting reply")
    return _success(OT, identity_source="host", alpha_max_travel=match[1].decode("ascii"))


def read_xlp(port, *, hall_id, host_confirmed_hall_id, expected_port, confirmed_dt_address):
    """Only a dedicated, already synchronized DT session at address 1."""
    _confirm(hall_id, host_confirmed_hall_id, XLP)
    if type(confirmed_dt_address) is not str or confirmed_dt_address != "1":
        raise ValueError("confirm dedicated DT address 1")
    reply = _exchange(port, expected_port, 9600, b"/1Q\r",
                      lambda: port.read_until(b"\x03\r\n", 12))
    if reply not in (b"/0@\x03\r\n", b"/0\x60\x03\r\n"):
        raise ProtocolError("invalid Cavro DT status or error reported")
    return _success(XLP, identity_source="host", controller_busy=reply[2] == 0x40)


def read_teleshake(port, *, hall_id, host_confirmed_hall_id, expected_port, expected_serial):
    """Match the two-byte GetSerial field at address zero, without SDK error-followups."""
    _confirm(hall_id, host_confirmed_hall_id, TELE)
    if (type(expected_serial) is not str or not re.fullmatch(r"[0-9]{2,3}\.[0-9]{2,3}", expected_serial)
            or expected_serial == "00.00" or any(int(s) > 255 or f"{int(s):02}" != s
                                                 for s in expected_serial.split("."))):
        raise ValueError("require an independent Teleshake identifier")
    reply = _exchange(port, expected_port, 9600, b"\x60\x23\0\0\0\x83", lambda: port.read(6))
    if (len(reply) != 6 or reply[0] & 0x9F or reply[1] != 0x23 or reply[2] & 0x07
            or sum(reply[:5]) % 256 != reply[5]
            or f"{reply[3]:02}.{reply[4]:02}" != expected_serial):
        raise ProtocolError("Teleshake identity, state or frame mismatch")
    return _success(TELE, identity_source="serial_reply", serial_match=True)


def _usb_session(handle, ctx, session, bus, address):
    try:
        return (_class(handle) == "usb.core.Device" and handle._ctx is ctx and session is not None
                and ctx.handle is session and (handle.bus, handle.address) == (bus, address)
                and (handle.idVendor, handle.idProduct) == (0x0614, 0x057B)
                and (handle.bDeviceClass, handle.bDeviceSubClass, handle.bDeviceProtocol,
                     handle.bMaxPacketSize0, handle.bNumConfigurations) == (0, 0, 0, 16, 1))
    except Exception:
        return False


def read_usb(handle, *, hall_id, host_confirmed_hall_id, expected_bus, expected_address):
    """Compare one standard USB IN device descriptor under the existing PyUSB lock."""
    _confirm(hall_id, host_confirmed_hall_id, C1000)
    ctx = getattr(handle, "_ctx", None)
    session = getattr(ctx, "handle", None)
    if (not callable(getattr(getattr(ctx, "lock", None), "acquire", None))
            or type(expected_bus) is not int or not 1 <= expected_bus <= 255
            or type(expected_address) is not int or not 1 <= expected_address <= 127
            or not _usb_session(handle, ctx, session, expected_bus, expected_address)
            or not ctx.lock.acquire(False)):
        raise ValueError("require the confirmed open USB endpoint")
    try:
        if not _usb_session(handle, ctx, session, expected_bus, expected_address):
            raise ValueError("USB session changed")
        reply = _query(lambda: handle.ctrl_transfer(0x80, 6, 0x0100, 0, 18, timeout=1000))
        if (not _usb_session(handle, ctx, session, expected_bus, expected_address)
                or type(reply) is not array.array or reply.typecode != "B" or len(reply) != 18
                or bytes(reply[:2]) != b"\x12\x01" or reply[17] != 1
                or bytes(reply[4:12]) != b"\0\0\0\x10\x14\x06\x7b\x05"):
            raise ProtocolError("C1000 Touch USB descriptor or session mismatch")
        return _success(C1000, identity_source="usb_descriptor", descriptor_match=True)
    finally:
        ctx.lock.release()


def _lc_session(handle, sock, info, host):
    try:
        return (_class(handle) == "lightcycler.LightCyclerConnection" and handle._running is True
                and handle.host == host and handle.base_port == 5100 and handle.info is info
                and _class(info) == "lightcycler.InstrumentInfo" and not handle._resp_waiters
                and set(handle._sockets) == {5100, 5101, 5102, 5104, 5105}
                and handle._sockets[5100].sock is sock and sock is not None)
    except Exception:
        return False


def read_lc(handle, *, hall_id, host_confirmed_hall_id, expected_host, expected_firmware):
    """Check the cached startup handshake and the current keepalive peer only."""
    _confirm(hall_id, host_confirmed_hall_id, LC)
    if (type(expected_host) is not str or type(expected_firmware) is not str
            or not re.fullmatch(r"[0-9]{1,5}(?:\.[0-9]{1,5}){3}", expected_firmware)
            or not expected_firmware.strip("0.")):
        raise ValueError("require the independently recorded peer and revision")
    try:
        ipaddress.IPv4Address(expected_host)
        sock = handle._sockets[5100].sock
        info = handle.info
    except Exception:
        raise ValueError("require a confirmed LightCycler connection") from None
    if not _lc_session(handle, sock, info, expected_host):
        raise ValueError("require a quiescent LightCycler connection")
    peer = _query(lambda: sock.getpeername())
    version = getattr(info, "firmware_version", None)
    if (not _lc_session(handle, sock, info, expected_host) or type(peer) is not tuple
            or peer != (expected_host, 5100) or getattr(info, "controller_count", None) != "8/HTC"
            or type(version) is not str or version != expected_firmware):
        raise ProtocolError("LightCycler cached handshake or peer mismatch")
    return _success(LC, identity_source="sdk_cache", firmware=version)


def read_bluewasher(port, *, hall_id, host_confirmed_hall_id, expected_port, automation_mode):
    """Only inspect the RACKOUT sensor on a host-confirmed automation session."""
    _confirm(hall_id, host_confirmed_hall_id, BLUE)
    if automation_mode is not True:
        raise ValueError("confirm existing BlueWasher automation mode")
    reply = _exchange(port, expected_port, 115200, b"$rackgetoutsensor\r\n",
                      lambda: port.read_until(b"Err=00\r\n", 24))
    if reply not in (b"0\r\nErr=00\r\n", b"1\r\nErr=00\r\n"):
        raise ProtocolError("unrecognized BlueWasher sensor reply")
    return _success(BLUE, identity_source="host", rackout_sensor=reply[:1] == b"1")


def read_hiperistaltic(port, *, hall_id, host_confirmed_hall_id, expected_port, controller):
    """Fixed ATmega timebase query. No change to channel or controller settings."""
    _confirm(hall_id, host_confirmed_hall_id, HIP)
    if type(controller) is not str or controller != "ATMega_Arduino":
        raise ValueError("confirm the ATmega controller")
    # The final byte is the XOR of the command index and four payload bytes.
    reply = _exchange(port, expected_port, 115200, b"\x44\0\0\0\0\x44", lambda: port.read(6))
    if reply != b"\x44\x01\0\0\0\x45":
        raise ProtocolError("unexpected HiPeristaltic timebase frame")
    return _success(HIP, identity_source="host", clock_divider=1)


def read_platecrane(port, *, hall_id, host_confirmed_hall_id, expected_port, expected_position):
    """Compare the reported encoder tuple to an independent host display."""
    _confirm(hall_id, host_confirmed_hall_id, CRANE)
    if (type(expected_position) is not tuple or len(expected_position) != 4
            or any(type(v) is not int or abs(v) > 999999999 for v in expected_position)):
        raise ValueError("require four independent position readings")
    reply = _exchange(port, expected_port, 9600, b"GETPOS\r\n",
                      lambda: port.read_until(b"\r\n", 64))
    if not re.fullmatch(rb"-?[0-9]{1,9}(,? )-?[0-9]{1,9}(?:\1-?[0-9]{1,9}){2}\r\n", reply):
        raise ProtocolError("unexpected PlateCrane position frame")
    if tuple(int(x) for x in reply.replace(b",", b"").split()) != expected_position:
        raise ProtocolError("PlateCrane display mismatch")
    return _success(CRANE, identity_source="host", position_match=True)


def read_psd4(port, *, hall_id, host_confirmed_hall_id, expected_port, expected_firmware,
              dedicated_standard_address_zero, sequence):
    """One firmware report only on a host-confirmed, unshared standard-protocol session."""
    _confirm(hall_id, host_confirmed_hall_id, PSD4)
    if (dedicated_standard_address_zero is not True or type(sequence) is not int or not 1 <= sequence <= 7
            or type(expected_firmware) is not str or not identified(expected_firmware)
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._/-]{1,47}", expected_firmware)
            or not re.search(r"[0-9]", expected_firmware) or not expected_firmware.strip("0.")):
        raise ValueError("confirm a dedicated PSD/4, host sequence and independent firmware label")

    # Fixed firmware inquiry only. The repeat bit is always clear. The host owns sequencing.
    request = b"\x021" + bytes([0x30 + sequence]) + b"&\x03"
    request += bytes([reduce(xor, request)])

    def one_reply():
        block = port.read_until(b"\x03", 52)
        if type(block) is not bytes or len(block) > 52 or not block.endswith(b"\x03"):
            return b"" if type(block) is bytes and not block else None
        checksum = port.read(1)
        if type(checksum) is not bytes or len(checksum) != 1:
            return None
        return block + checksum

    raw = _exchange(port, expected_port, 9600, request, one_reply)
    # A response addresses the controller, not the satellite. No multidrop attribution.
    if (len(raw) < 7 or raw[:3] != b"\x020\x60" or raw[-2] != 3 or reduce(xor, raw) != 0
            or raw[3:-2] != expected_firmware.encode("ascii")):
        raise ProtocolError("unverified PSD/4 firmware report")
    return _success(PSD4, identity_source="host", firmware=expected_firmware)


def read_tower(port, *, hall_id, host_confirmed_hall_id, expected_port, pss_id, tower,
               expected_display):
    """Compare one parameter to an independently read display. No speed measurement."""
    _confirm(hall_id, host_confirmed_hall_id, TOWER)
    if (type(pss_id) is not str or pss_id != "50122578" or type(tower) is not int or tower not in (1, 2)
            or type(expected_display) is not int or not 0 <= expected_display <= 9999):
        raise ValueError("confirm the PSS software ID, installed tower and display value")
    # One fixed status request without the retry in the reference implementation.
    request = b"ch:pb 20\r" if tower == 1 else b"ch:pb 21\r"
    reply = _exchange(port, expected_port, 9600, request, lambda: port.read_until(b"\r", 9))
    match = re.fullmatch(rb"pb ([0-9]{1,4})\r", reply)
    if not match or int(match[1]) != expected_display:
        raise ProtocolError("mismatched tower parameter")
    return _success(TOWER, identity_source="host", tower=tower, parameter_match=True)


def _overview(port, key, expected_port):
    reply = _exchange(port, expected_port, 9600, b"ch:bs\r", lambda: port.read_until(b"\r", 8))
    if not re.fullmatch(rb"bs [A-Fa-f0-9]{2}\r", reply):
        raise ProtocolError("invalid Cytomat overview")
    value = int(reply[3:5], 16)
    if value & 0x0C:
        raise ProtocolError("Cytomat warning or error")
    # The two flags are independent. Bit 1 is not a second busy flag.
    return _success(key, identity_source="host", command_in_process=bool(value & 1),
                    device_busy=bool(value & 1), ready_bit_set=bool(value & 2),
                    transfer_station_occupied=bool(value & 0x80))


def read_cytomat(port, *, hall_id, host_confirmed_hall_id, expected_port):
    """Read one PSS overview. There is no retry or readiness inference."""
    _confirm(hall_id, host_confirmed_hall_id, CYT)
    return _overview(port, CYT, expected_port)


def read_c10(port, *, hall_id, host_confirmed_hall_id, expected_port, pss_document):
    """Only the host-confirmed Cytomat 10 PSS dialect in manual 50132654 rev. E."""
    _confirm(hall_id, host_confirmed_hall_id, C10)
    if type(pss_document) is not str or pss_document != "50132654-E":
        raise ValueError("require a Cytomat 10 PSS controller matching manual 50132654 rev. E")
    return _overview(port, C10, expected_port)


def read_sf10(port, *, hall_id, host_confirmed_hall_id, expected_port, expected_firmware,
              remote_already_enabled):
    """Require a previously established remote session. Never change remote mode."""
    _confirm(hall_id, host_confirmed_hall_id, SF10)
    if (remote_already_enabled is not True or type(expected_firmware) is not str
            or not re.fullmatch(r"[0-9]{1,4}\.[0-9]{1,4}", expected_firmware)
            or not expected_firmware.strip(".0")):
        raise ValueError("require the established SF-10 session and independent revision")
    reply = _exchange(port, expected_port, 9600, b"GV\r", lambda: port.read_until(b"\r", 32))
    if reply != f"SF10 v{expected_firmware}\r".encode("ascii"):
        raise ProtocolError("SF-10 revision mismatch")
    return _success(SF10, identity_source="serial_reply", firmware=expected_firmware)


def _already_claimed(ctx, endpoint):
    interface, _ = ctx._ep_info[endpoint.bEndpointAddress]
    return interface.bInterfaceNumber in ctx._claimed_intf


def _tecan_session(handle, backend, io, device, session):
    try:
        return (_class(handle) == "tecan_infinite_connector.driver.InfiniteDriver"
                and handle.connected is True and handle.drawer_open is False
                and _class(backend) == ("pylabrobot.plate_reading.tecan.infinite_backend."
                                        "ExperimentalTecanInfinite200ProBackend")
                and handle.backend is backend and backend._ready is True
                and not backend._setup_lock.locked() and not backend._pending_bin_events
                and backend._run_active is False and not backend._parser._buffer
                and backend._parser._pending_bin is None and backend.io is io
                and _class(io) == "pylabrobot.io.usb.USB" and io._executor is not None
                and io.read_endpoint is not None and io.write_endpoint is not None
                and finite_timeout(io.packet_read_timeout)
                and io.dev is device and device._ctx.handle is session and session is not None
                and _already_claimed(device._ctx, io.read_endpoint)
                and _already_claimed(device._ctx, io.write_endpoint)
                and (device.idVendor, device.idProduct) == (0x0C47, 0x8007))
    except Exception:
        return False


async def _ask(operation):
    try:
        return await operation()
    except (asyncio.TimeoutError, TimeoutError, TransportTimeout):
        raise TransportTimeout("controller query timed out") from None
    except Exception:
        raise ProtocolError("controller query failed") from None


async def read_f200(handle, *, hall_id, host_confirmed_hall_id, expected_filter_codes):
    """Match a four-slot F200 PRO filter record. The USB family ID alone is insufficient."""
    _confirm(hall_id, host_confirmed_hall_id, F200)
    if (type(expected_filter_codes) is not tuple or len(expected_filter_codes) != 4
            or any(type(x) is not int or not 1000 <= x <= 9999 for x in expected_filter_codes)):
        raise ValueError("confirm the four occupied F200 PRO filter slots")
    try:
        backend = handle.backend
        io = backend.io
        device = io.dev
        session = device._ctx.handle
        lock = handle._lock
    except Exception:
        raise ValueError("require a connected F200 PRO driver") from None
    if (not isinstance(lock, asyncio.Lock) or lock.locked()
            or not _tecan_session(handle, backend, io, device, session)):
        raise ValueError("require a confirmed idle F200 PRO")
    async with lock:
        # The backend's _send_command may reinitialize on timeout. Use its lower-level
        # USB transport directly and accept only a single, complete bare ASCII reply.
        frame = b"\x02#EXCITATION WAVELENGTH\x03\0\0\x16\x05\r"
        sent = await _ask(lambda: io.write(frame, timeout=2))
        if sent is not None or not _tecan_session(handle, backend, io, device, session):
            raise ProtocolError("F200 PRO write or session failure")
        reply = await _ask(lambda: io.read(timeout=5, size=128))
        if (handle._lock is not lock or not _tecan_session(handle, backend, io, device, session)
                or type(reply) not in (bytes, bytearray)
                or reply != "|".join(map(str, expected_filter_codes)).encode("ascii")):
            raise ProtocolError("F200 PRO filter or session mismatch")
    return _success(F200, identity_source="host_sdk", filter_record_match=True)


_FLEX = "pylabrobot.thermo_fisher.kingfisher.flex."


def _flex_session(handle, connection, device, serial, firmware):
    try:
        return (_class(handle) == _FLEX + "flex.KingFisherFlex" and handle._connected is True
                and handle.state == "idle" and not handle._lifecycle.locked()
                and handle._current_command is None and handle._current_prompt is None
                and not handle._session_failed.is_set() and handle._connection is connection
                and _class(connection) == _FLEX + "connection.FlexConnection"
                and connection.io is handle.io and handle.io.device is device and device is not None
                and (handle.io.vid, handle.io.pid) == (0x0AB6, 0x02C7)
                and not connection._reader.done() and not connection._commands.locked()
                and not connection._writes.locked() and not connection._abort_lock.locked()
                and connection._failure is None and connection._pending is None
                and connection._abort_done is None and finite_timeout(connection.timeout)
                and handle.serial == serial and handle.version == firmware)
    except Exception:
        return False


async def read_flex(handle, *, hall_id, host_confirmed_hall_id, expected_serial, expected_firmware):
    """Compare the idle Flex session cache and a single fresh VER response."""
    _confirm(hall_id, host_confirmed_hall_id, FLEX)
    if (type(expected_serial) is not str or not identified(expected_serial)
            or not re.fullmatch(r"[A-Za-z0-9-]{1,48}", expected_serial)
            or not expected_serial.strip("0-") or type(expected_firmware) is not str
            or not re.fullmatch(r"[0-9]{1,5}(?:\.[0-9]{1,5}){2}", expected_firmware)
            or not expected_firmware.strip("0.")):
        raise ValueError("confirm the Flex identifier and revision")
    try:
        connection = handle._connection
        device = handle.io.device
        lock = handle._operations
    except Exception:
        raise ValueError("require a connected KingFisher Flex") from None
    if (not isinstance(lock, asyncio.Lock) or lock.locked()
            or not _flex_session(handle, connection, device, expected_serial, expected_firmware)):
        raise ValueError("require a confirmed idle KingFisher Flex")
    async with lock:
        response = await _ask(lambda: connection.command("VER", connection.timeout))
        if (handle._operations is not lock
                or not _flex_session(handle, connection, device, expected_serial, expected_firmware)
                or type(response) is not tuple or len(response) != 1 or type(response[0]) is not str
                or response[0] != f"VER KingFisherFlex {expected_firmware} {expected_serial}"):
            raise ProtocolError("Flex identity or session mismatch")
    return _success(FLEX, identity_source="sdk_reply", serial_match=True, firmware=expected_firmware)


ROUTES = {
    C1000: Route("sdk_readback", read_usb,
                 "C1000 Touch USB descriptor on one captured VID/PID. Does not identify an attached head.",
                 "https://github.com/RByers/zpcrweb/blob/f66662ed5b6223fabb9598fcb5ac009e27ccffbb/docs/usb.md#L51-L65",
                 "Compare the USB device identity to the base label and independently identify the head."),
    OT: Route("serial_readback", read_ot,
              "OT-One Smoothieware alpha_max_travel setting only, not measured travel.",
              "https://github.com/di-omics/opentrons-drivers/blob/59ce1689c4e1aeccd29130a51a35d8be91564c50/ot_driver.py#L383-L392",
              "Confirm the installed board revision and compare the exact reply framing to the SD configuration."),
    LC: Route("sdk_readback", read_lc,
              "LightCycler 480 II startup firmware cache and live keepalive peer only.",
              "https://github.com/Koeng101/lightcycler-demo/blob/d38c0cc726b614c26c3834ca0732ccb0d1365932/lightcycler.py#L569-L591",
              "Compare the current service revision with a fresh host handshake after any update."),
    XLP: Route("serial_readback", read_xlp,
               "Cavro XLP 6000 dedicated DT address 1 status only. Model confirmed separately by host.",
               "https://github.com/K-Dense-AI/lab-instrument-mcps/blob/46545ea7eb818249a524c3340dc80657f448430f/servers/biology/tecan-cavro-pump/src/labmcp_cavro/driver.py#L141-L164",
               "Compare one raw status frame with the host console and confirm the dedicated address."),
    TELE: Route("serial_readback", read_teleshake,
                "Teleshake 1536 address zero GetSerial field comparison only.",
                "https://github.com/OSLA-project/Teleshake-1536/blob/1bb4914478386c760d3cddc06fe8d514bbac2ca1/src/sila2_driver/thermoscientific/teleshake1536/api/teleshake.py#L153-L158",
                "Check the reported identifier against the controller record and confirm its meaning."),
    BLUE: Route("serial_readback", read_bluewasher,
                "BlueWasher RACKOUT sensor bit only with automation mode already active.",
                "https://github.com/pharmbio/robotlab/blob/d2aa090c6fed9ab2bca6b90d1c2792c34b151fb4/labrobots/labrobots/bluewash.py#L224-L239",
                "Compare the sensor with an independent observation of the carrier."),
    HIP: Route("serial_readback", read_hiperistaltic,
               "HiPeristaltic ATmega timebase metadata only. Other board builds excluded.",
               "https://github.com/gunakkoc/HiPeristaltic/blob/db9a43589ec3b8e9f0624caa9871cc5c3a12e66a/firmware/ATMega_Arduino/HiPeristaltic/HiPeristaltic.ino#L600-L607",
               "Confirm the board and build, then compare the timebase to the controller record."),
    CRANE: Route("serial_readback", read_platecrane,
                 "PlateCrane EX GETPOS tuple comparison. No inference of physical placement.",
                 "https://github.com/AD-SDL/hudson_platecrane_module/blob/13f6101b3eadd441fd626fb33bc018467d211eeb/src/platecrane_driver/platecrane_driver.py#L153-L174",
                 "Compare all four readings to the independent host display and confirm framing."),
    F200: Route("sdk_readback", read_f200,
                "Infinite F200 PRO four populated excitation slots compared to the host inventory.",
                "https://github.com/kaisei0316/tecan-infinite-connector/blob/30ab72f27503a47809c2f1e8c38f0131d54c7d8c/src/tecan_infinite_connector/driver.py#L251-L265",
                "Confirm filter-based F200 PRO and match the four codes with the installed slide."),
    PSD4: Route("serial_readback", read_psd4,
                "Dedicated PSD/4 standard session only. Compare the firmware text and verify the reply checksum.",
                "https://github.com/fuzikt/psd_mvp_control/blob/ff6af95ebaaea6fe250eaa23eb97f156fdf78731/hw_classes/psd_pump.py#L437-L438",
                "Confirm point-to-point address, firmware string and frame against a PSD/4 controller capture."),
    TOWER: Route("serial_readback", read_tower,
                 "Cytomat Tower Shaker on host-confirmed PSS 50122578. One parameter comparison, no motion sensing.",
                 "https://github.com/smartlab-network/open-cytomat/blob/7b67fc4b6bb7f779a13a578c40ba4ada3b18512f/src/cytomat/shaker_controller.py#L11-L25",
                 "Check the installed PSS ID, tower number, reply framing and displayed parameter independently."),
    C10: Route("serial_readback", read_c10,
               "Cytomat 10 only with confirmed PSS 50132654 rev. E. One overview byte, no readiness decision.",
               "https://github.com/PyLabRobot/pylabrobot/blob/24d8901c4f880613667ff86ad947837ad90a4ccf/pylabrobot/legacy/storage/cytomat/cytomat.py#L81-L138",
               "Compare the installed PSS revision, host panel flags and controller reply on the exact unit."),
    CYT: Route("serial_readback", read_cytomat,
               "Cytomat 2 C-LiN PSS overview flags only with confirmed command set.",
               "https://github.com/smartlab-network/open-cytomat/blob/50c4a4e38ce5e79b222f1261ea48c822dc64726d/src/cytomat/serial_port.py#L185-L211",
               "Compare the overview byte to the PSS firmware and host panel."),
    FLEX: Route("sdk_readback", read_flex,
                "KingFisher Flex VER reply, cached identifier and firmware match only.",
                "https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/thermo_fisher/kingfisher/flex/flex.py#L290-L302",
                "Match the physical label and service revision to the same session and fresh reply."),
    SF10: Route("serial_readback", read_sf10,
                "SF-10 exact GV revision on an existing remote connection. No mode changes.",
                "https://github.com/emgardner/vapourtec-sf10/blob/e35a54b888194648fcccdcd3aeeb2ea1dc4681f3/src/sf10.rs#L35-L50",
                "Match the reply to the independent revision, then verify the host session stayed unchanged."),
}
