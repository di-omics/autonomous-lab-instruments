"""Synthetic serial, USB and socket doubles. No SDK, hardware discovery or setup."""

from array import array
import asyncio
import inspect
from threading import RLock
from types import SimpleNamespace as Box
import unittest
from unittest.mock import AsyncMock, Mock

from core import ProtocolError, TransportTimeout
from drivers.readbacks.controller_identity import (
    BLUE, C1000, CRANE, CYT, C10, TOWER, PSD4, F200, FLEX, HIP, OT, LC, SF10, XLP, TELE, ROUTES,
)

MODELS = tuple(ROUTES)


def _fake(path, **fields):
    module, name = path.rsplit(".", 1)
    obj = type(name, (), {"__module__": module})()
    vars(obj).update(fields)
    return obj


def psd_frame(port, version, *, address=0x30, status=0x60, corrupt=False):
    frame = bytes([2, address, status]) + version.encode("ascii") + b"\x03"
    check = 1 if corrupt else 0
    for char in frame:
        check ^= char
    port.read_until = Mock(return_value=frame)
    port.read = Mock(return_value=bytes([check]))


def fixture(key, fault=False):
    args = dict(host_confirmed_hall_id=key)
    if key == C1000:
        args.update(expected_bus=3, expected_address=6)
        descriptor = array("B", bytes.fromhex("12 01 00 02 00 00 00 10 14 06 7b 05 00 01 01 02 03 01"))
        if fault:
            descriptor[10] = 0x7C
        handle = _fake("usb.core.Device", _ctx=Box(handle=object(), lock=RLock()), bus=3, address=6,
                       idVendor=0x0614, idProduct=0x057B, bDeviceClass=0, bDeviceSubClass=0,
                       bDeviceProtocol=0, bMaxPacketSize0=16, bNumConfigurations=1,
                       ctrl_transfer=Mock(return_value=descriptor))
    elif key == LC:
        args.update(expected_host="192.0.2.1", expected_firmware="1.2.3.4")
        peer = ("192.0.2.2" if fault else "192.0.2.1", 5100)
        sockets = {n: Box(sock=Box(getpeername=Mock(return_value=peer))) for n in (5100, 5101, 5102, 5104, 5105)}
        info = _fake("lightcycler.InstrumentInfo", controller_count="8/HTC", firmware_version="1.2.3.4")
        handle = _fake("lightcycler.LightCyclerConnection", host="192.0.2.1", base_port=5100, _running=True,
                       _sockets=sockets, _resp_waiters={}, info=info)
    elif key == F200:
        args.update(expected_filter_codes=(3600, 4850, 5350, 5800))
        claimed = (Box(bInterfaceNumber=0), object())
        ctx = Box(handle=object(), _claimed_intf={0}, _ep_info={129: claimed, 2: claimed})
        device = Box(idVendor=0x0C47, idProduct=0x8007, _ctx=ctx)
        reply = b"3600|4850|5350|5801" if fault else b"3600|4850|5350|5800"
        io = _fake("pylabrobot.io.usb.USB", dev=device, read_endpoint=Box(bEndpointAddress=129),
                   write_endpoint=Box(bEndpointAddress=2),
                   packet_read_timeout=3, _executor=object(), write=AsyncMock(return_value=None),
                   read=AsyncMock(return_value=reply))
        backend = _fake("pylabrobot.plate_reading.tecan.infinite_backend.ExperimentalTecanInfinite200ProBackend",
                        io=io, _ready=True, _setup_lock=asyncio.Lock(), _run_active=False,
                        _pending_bin_events=[], _parser=Box(_buffer=b"", _pending_bin=None))
        handle = _fake("tecan_infinite_connector.driver.InfiniteDriver", connected=True, drawer_open=False,
                       backend=backend, _lock=asyncio.Lock())
    elif key == FLEX:
        args.update(expected_serial="SIM-402", expected_firmware="1.01.0")
        module = "pylabrobot.thermo_fisher.kingfisher.flex."
        reply = ("VER KingFisherFlex 1.01.0 SIM-403" if fault else "VER KingFisherFlex 1.01.0 SIM-402",)
        io = Box(vid=0x0AB6, pid=0x02C7, device=object())
        link = _fake(module + "connection.FlexConnection", io=io, timeout=2, _commands=asyncio.Lock(),
                     _writes=asyncio.Lock(), _abort_lock=asyncio.Lock(), _reader=Box(done=lambda: False),
                     _failure=None, _pending=None, _abort_done=None, command=AsyncMock(return_value=reply))
        handle = _fake(module + "flex.KingFisherFlex", io=io, _connected=True, state="idle",
                       _operations=asyncio.Lock(), _lifecycle=asyncio.Lock(), _current_command=None,
                       _current_prompt=None, _session_failed=asyncio.Event(), _connection=link,
                       serial="SIM-402", version="1.01.0")
    else:
        args.update(expected_port="SIM-11")
        handle = _fake("serial.serialposix.Serial", port="SIM-11", baudrate=115200 if key in (OT, BLUE, HIP) else 9600,
                       is_open=True, timeout=1, write_timeout=1, bytesize=8, parity="N", stopbits=1,
                       in_waiting=0, out_waiting=0, write=Mock(side_effect=len))
        if key == TELE:
            args.update(expected_serial="12.34")
            handle.read = Mock(return_value=bytes.fromhex("60 23 00 0c 22 b0" if fault else "60 23 00 0c 22 b1"))
        elif key == BLUE:
            args.update(automation_mode=True)
            handle.read_until = Mock(return_value=b"Err=33\r\n" if fault else b"1\r\nErr=00\r\n")
        elif key == CRANE:
            args.update(expected_position=(10, -2, 3, 4))
            handle.read_until = Mock(return_value=b"10, -2, 3, 5\r\n" if fault else b"10, -2, 3, 4\r\n")
        elif key == HIP:
            args.update(controller="ATMega_Arduino")
            handle.read = Mock(return_value=bytes.fromhex("44 01 00 00 00 43" if fault else "44 01 00 00 00 45"))
        elif key == PSD4:
            args.update(expected_firmware="SIM1.2", dedicated_standard_address_zero=True, sequence=1)
            psd_frame(handle, args["expected_firmware"], corrupt=fault)
        elif key == TOWER:
            args.update(pss_id="50122578", tower=1, expected_display=123)
            handle.read_until = Mock(return_value=b"pb 0124\r" if fault else b"pb 0123\r")
        elif key == C10:
            args.update(pss_document="50132654-E")
            handle.read_until = Mock(return_value=b"bs 86\r" if fault else b"bs 82\r")
        elif key == CYT:
            handle.read_until = Mock(return_value=b"bs 08\r" if fault else b"bs 00\r")
        elif key == SF10:
            args.update(remote_already_enabled=True, expected_firmware="1.8")
            handle.read_until = Mock(return_value=b"SF10 v1.9\r" if fault else b"SF10 v1.8\r")
        elif key == XLP:
            args.update(confirmed_dt_address="1")
            handle.read_until = Mock(return_value=b"/0a\x03\r\n" if fault else b"/0\x60\x03\r\n")
        elif key == OT:
            handle.read_until = Mock(return_value=b"ok\r\n" if fault else b"alpha_max_travel: 400.0000\r\nok\r\n")
        else:
            raise ValueError("unexpected fixture")
    return handle, args


def method(handle, key):
    if key == C1000:
        return handle.ctrl_transfer
    if key == LC:
        return handle._sockets[5100].sock.getpeername
    if key == FLEX:
        return handle._connection.command
    if key == F200:
        return handle.backend.io.read
    return handle.read if key in (TELE, HIP) else handle.read_until


async def read(key, handle, args):
    value = ROUTES[key].operation(handle, hall_id=key, **args)
    return await value if inspect.isawaitable(value) else value


class ControllerChecks(unittest.IsolatedAsyncioTestCase):
    async def test_supported(self):
        for key in MODELS:
            with self.subTest(key=key):
                handle, args = fixture(key)
                receipt = await read(key, handle, args)
                self.assertEqual(receipt["hall_id"], key)
                self.assertIs(receipt["hardware_verified"], False)
                method(handle, key).assert_called_once()
                if key == C1000:
                    handle.ctrl_transfer.assert_called_once_with(0x80, 6, 0x0100, 0, 18, timeout=1000)
                elif key == LC:
                    self.assertEqual(receipt["firmware"], args["expected_firmware"])
                    self.assertNotIn(args["expected_host"], repr(receipt))
                elif key == FLEX:
                    handle._connection.command.assert_awaited_once_with("VER", 2)
                    self.assertNotIn(args["expected_serial"], repr(receipt))
                elif key == F200:
                    handle.backend.io.write.assert_awaited_once_with(
                        b"\x02#EXCITATION WAVELENGTH\x03\0\0\x16\x05\r", timeout=2)
                    handle.backend.io.read.assert_awaited_once_with(timeout=5, size=128)
                else:
                    expected = {PSD4: bytes.fromhex("02 31 31 26 03 27"), BLUE: b"$rackgetoutsensor\r\n", CRANE: b"GETPOS\r\n",
                                CYT: b"ch:bs\r", C10: b"ch:bs\r", TOWER: b"ch:pb 20\r", HIP: bytes.fromhex("44 00 00 00 00 44"), SF10: b"GV\r",
                                OT: b"config-get sd alpha_max_travel\r\n", XLP: b"/1Q\r",
                                TELE: bytes.fromhex("60 23 00 00 00 83")}
                    handle.write.assert_called_once_with(expected[key])
                    self.assertNotIn(args["expected_port"], repr(receipt))

    async def test_psd4_firmware_guard(self):
        port, args = fixture(PSD4)
        for update in (dict(dedicated_standard_address_zero=1), dict(sequence=True), dict(sequence=8),
                       dict(sequence=-1), dict(expected_firmware="unknown")):
            with self.assertRaises(ValueError):
                await read(PSD4, port, dict(args, **update))
        port.write.assert_not_called()
        for change in (dict(status=0x40), dict(address=0x31), dict(status=0x61), dict(status=0x70),
                       dict(corrupt=True)):
            port, args = fixture(PSD4)
            psd_frame(port, args["expected_firmware"], **change)
            with self.assertRaises(ProtocolError):
                await read(PSD4, port, args)
            port.write.assert_called_once()
            port.read.assert_called_once_with(1)
        port, args = fixture(PSD4)
        # read_until must stop at ETX even if the two fields together would parse.
        port.read_until.return_value += port.read.return_value
        with self.assertRaises(ProtocolError):
            await read(PSD4, port, args)
        port.read.assert_not_called()
        for checksum in (b"", b"12", None):
            port, args = fixture(PSD4)
            port.read.return_value = checksum
            with self.assertRaises(ProtocolError):
                await read(PSD4, port, args)
            port.write.assert_called_once()

    async def test_tower_model_gate_and_single_query(self):
        port, args = fixture(TOWER)
        for change in (dict(pss_id="50113542"), dict(pss_id=None), dict(tower=True), dict(tower=3),
                       dict(expected_display=1.5), dict(expected_display=True), dict(expected_display=-1)):
            with self.assertRaises(ValueError):
                await read(TOWER, port, dict(args, **change))
        port.write.assert_not_called()
        self.assertTrue((await read(TOWER, port, dict(args, tower=2)))["parameter_match"])
        port.write.assert_called_once_with(b"ch:pb 21\r")
        for bad in (b"pb 00123\r", b"pb 123\r\n", b"ok 00\r", b"pb 123x\r", b"pb +123\r"):
            port, args = fixture(TOWER)
            port.read_until.return_value = bad
            with self.assertRaises(ProtocolError):
                await read(TOWER, port, args)
            port.write.assert_called_once()
            port.read_until.assert_called_once_with(b"\r", 9)

    async def test_corrupted_response(self):
        for key in MODELS:
            for malformed in (None, False, 1, "unknown", b"ok", {"status": "ok"}):
                handle, args = fixture(key, fault=True)
                if malformed is not None:
                    method(handle, key).return_value = malformed
                with self.assertRaises(ProtocolError):
                    await read(key, handle, args)
                method(handle, key).assert_called_once()

    async def test_wrong_model_or_unavailable(self):
        for key in MODELS:
            handle, args = fixture(key)
            with self.assertRaises(ValueError):
                await read(key, handle, dict(args, host_confirmed_hall_id="other"))
            if key == C1000:
                handle._ctx.handle = None
            elif key == LC:
                handle._running = False
            elif key == F200:
                handle.connected = False
            elif key == FLEX:
                handle._connected = False
            else:
                handle.is_open = False
            with self.assertRaises(ValueError):
                await read(key, handle, args)
            method(handle, key).assert_not_called()
            if hasattr(handle, "write"):
                handle.write.assert_not_called()

    async def test_serial_guard(self):
        for key in (OT, XLP, TELE, BLUE, HIP, CYT, C10, TOWER, PSD4, CRANE, SF10):
            for attr, value in (("port", "OTHER"), ("in_waiting", 1), ("out_waiting", 1),
                                ("timeout", 0), ("write_timeout", None), ("baudrate", 0)):
                handle, args = fixture(key)
                setattr(handle, attr, value)
                with self.assertRaises(ValueError):
                    await read(key, handle, args)
                handle.write.assert_not_called()
            handle, args = fixture(key)
            handle.write.side_effect = lambda _data: 1
            with self.assertRaises(ProtocolError):
                await read(key, handle, args)
            method(handle, key).assert_not_called()

    async def test_interruption(self):
        for key in MODELS:
            for failure, exc in ((TimeoutError, TransportTimeout), (RuntimeError, ProtocolError)):
                handle, args = fixture(key)
                method(handle, key).side_effect = failure("private host")
                with self.assertRaises(exc) as ctx:
                    await read(key, handle, args)
                self.assertNotIn("private host", str(ctx.exception))
                method(handle, key).assert_called_once()

    async def test_change_during_query(self):
        for key in MODELS:
            handle, args = fixture(key)
            call = method(handle, key)

            def changed(*a, **kw):
                if key == C1000:
                    handle._ctx.handle = object()
                elif key == LC:
                    handle.info.firmware_version = "1.2.3.5"
                elif key == F200:
                    handle.backend.io.dev = object()
                elif key == FLEX:
                    handle.io.device = object()
                else:
                    handle.port = "changed"
                return call.return_value

            call.side_effect = changed
            with self.assertRaises(ProtocolError):
                await read(key, handle, args)
            call.assert_called_once()

    async def test_unsupported_session_variants(self):
        for key, field, wrong in (
            (XLP, "confirmed_dt_address", "2"), (TELE, "expected_serial", "00.00"),
            (SF10, "remote_already_enabled", False), (HIP, "controller", "Pico"),
            (BLUE, "automation_mode", False), (CRANE, "expected_position", (0, 0, True, 0)),
            (C1000, "expected_bus", True), (LC, "expected_host", "untrusted"),
            (FLEX, "expected_serial", "unknown"), (F200, "expected_filter_codes", (1234,)),
        ):
            h, args = fixture(key)
            args[field] = wrong
            with self.assertRaises(ValueError):
                await read(key, h, args)
            method(h, key).assert_not_called()
            if hasattr(h, "write"):
                h.write.assert_not_called()

    async def test_overview_all_bytes(self):
        for key in (CYT, C10):
            port, args = fixture(key)
            for value in range(256):
                port.read_until.return_value = ("bs %02x\r" % value).encode()
                if value & 12:
                    with self.assertRaises(ProtocolError):
                        await read(key, port, args)
                else:
                    receipt = await read(key, port, args)
                    self.assertIs(receipt["device_busy"], value % 2 == 1)
                    self.assertIs(receipt["ready_bit_set"], value % 4 >= 2)
                    self.assertIs(receipt["transfer_station_occupied"], value >= 128)
                    self.assertNotIn("ready", receipt)
            self.assertEqual(port.write.call_count, 256)
            self.assertEqual(port.read_until.call_count, 256)

    async def test_c10_requires_explicit_dialect(self):
        port, args = fixture(C10)
        for name in (None, 50132654, "50132654", "50132654-D", "50113635-A"):
            with self.assertRaises(ValueError):
                await read(C10, port, dict(args, pss_document=name))
        port.write.assert_not_called()
        for frame in (b"bs 2\r", b"ok 02\r", b"bs 02", b"bs 002\r", b"bs 02\r\n"):
            port.read_until.return_value = frame
            with self.assertRaises(ProtocolError):
                await read(C10, port, args)

    async def test_busy_readbacks_remain_busy(self):
        h, args = fixture(CYT)
        method(h, CYT).return_value = b"bs 03\r"
        reply = await read(CYT, h, args)
        self.assertTrue(reply["command_in_process"] and reply["device_busy"])
        h, args = fixture(XLP)
        method(h, XLP).return_value = b"/0@\x03\r\n"
        self.assertTrue((await read(XLP, h, args))["controller_busy"])

    async def test_tecan_no_usb_reclaim_or_implicit_recovery(self):
        h, args = fixture(F200)
        h.backend.io.dev._ctx._claimed_intf.clear()
        with self.assertRaises(ValueError):
            await read(F200, h, args)
        h.backend.io.write.assert_not_called()
        h, args = fixture(F200)
        h.backend._send_command = AsyncMock()
        h.backend.io.read.side_effect = TimeoutError
        with self.assertRaises(TransportTimeout):
            await read(F200, h, args)
        h.backend._send_command.assert_not_called()
        h.backend.io.write.assert_awaited_once()
        h.backend.io.read.assert_awaited_once()

    async def test_concurrent_controller_access(self):
        for key in (FLEX, F200):
            h, args = fixture(key)
            async with (h._operations if key == FLEX else h._lock):
                with self.assertRaises(ValueError):
                    await read(key, h, args)
                method(h, key).assert_not_called()
