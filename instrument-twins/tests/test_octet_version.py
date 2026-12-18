"""Invented Octet version reports over single-use in-memory streams."""
from unittest import TestCase
from unittest.mock import Mock, patch

from core import ProtocolError, TransportTimeout
from drivers.readbacks import octet_version as octet
from fleet.backends import BackendRegistry

MODELS = octet.MODELS
ORIGINAL = ("13.0.0.1", "1.0")
CANDIDATE = ("13.0.0.2", "1.1")
PEER = ("192.0.2.1", 1234)
PLATFORM = "ExampleAlias"


def fixture(key, fault=False, observed=ORIGINAL, pinned=ORIGINAL):
    kind = "ChangedAlias" if fault else PLATFORM
    line = f"{observed[0]} {kind} {observed[1]}\r\n".encode("ascii")
    sock = Mock(spec_set=["gettimeout", "getpeername", "recv", "sendall"])
    sock.gettimeout.return_value = 1.0
    sock.getpeername.return_value = PEER
    sock.recv.side_effect = [line[:3], line[3:-1], line[-1:]]
    return (octet.VersionSession(sock, host_confirmed_hall_id=key, fresh_exclusive_stream=True),
            dict(host_confirmed_hall_id=key, expected_peer=PEER, expected_platform=PLATFORM,
                 expected_software=pinned[0], expected_api=pinned[1]))


class Version(TestCase):
    def setUp(self):
        self.registry = BackendRegistry()

    def test_selection_and_one_exchange(self):
        for key in MODELS:
            reader = self.registry.readback(key)
            self.assertEqual(reader.kind, "tcp_readback")
            self.assertEqual(self.registry.export(key).kind, "export_identity")
            session, args = fixture(key)
            sock = session._sock
            result = reader.operation(session, **args)
            self.assertEqual(result, dict(hall_id=key, identity_source="host", platform_match=True,
                                          hardware_verified=False, software_version=ORIGINAL[0], api_version="1.0"))
            self.assertNotIn(PLATFORM, str(result))
            with self.assertRaises(ProtocolError):
                reader.operation(session, **args)
            sock.sendall.assert_called_once_with(b"Version\r\n")
            self.assertEqual(sock.recv.call_count, 3)
        self.assertEqual(self.registry.readback("sartorius-octet-r8e").kind, "export_identity")

    def test_binding_and_timeout_controls(self):
        for override in (dict(host_confirmed_hall_id=MODELS[1]), dict(expected_api="1.2"),
                         dict(expected_software="13"), dict(expected_platform="Unknown"),
                         dict(expected_platform="demo\r\n"), dict(expected_peer=("local", True))):
            session, args = fixture(MODELS[0])
            with self.assertRaises(ValueError):
                octet.read_version(session, hall_id=MODELS[0], **dict(args, **override))
            session._sock.sendall.assert_not_called()
        for deadline, peer in ((None, PEER), (0, PEER), (0.5, ("192.0.2.3", PEER[1]))):
            session, args = fixture(MODELS[0])
            sock = session._sock
            sock.gettimeout.return_value = deadline
            sock.getpeername.return_value = peer
            with self.assertRaises(ProtocolError):
                octet.read_version(session, hall_id=MODELS[0], **args)
            sock.sendall.assert_not_called()
        with self.assertRaises(ValueError):
            octet.VersionSession(None, host_confirmed_hall_id=MODELS[0], fresh_exclusive_stream=1)

    def test_partial_delayed_stale_and_malformed_replies(self):
        good = b"13.0.0.1 ExampleAlias 1.0\r\n"
        for raw in (b"", good[:-1], good + good, good.rstrip() + b"\n", good.replace(b"1.0\r", b"1.1\r"),
                    good.replace(b"13.", b"14."), good.replace(b"Alias", b"alias"), b"x" * 129,
                    b"\x00" + good, good.replace(b"ExampleAlias ", b""), good + b"old",
                    b"Error: " + good, good.replace(b"13", b"\xff"), b"OK\r\n"):
            session, args = fixture(MODELS[1])
            sock = session._sock
            sock.recv.side_effect = [raw, b""]
            with self.assertRaises(ProtocolError) as caught:
                octet.read_version(session, hall_id=MODELS[1], **args)
            self.assertNotIn(PLATFORM, str(caught.exception))
            sock.sendall.assert_called_once_with(b"Version\r\n")
        session, args = fixture(MODELS[0])
        session._sock.getpeername.side_effect = [PEER, ("192.0.2.2", PEER[1])]
        with self.assertRaises(ProtocolError):
            octet.read_version(session, hall_id=MODELS[0], **args)

    def test_deadline_and_socket_failure_consume_stream(self):
        for fault in ("deadline", "receive", "send"):
            session, args = fixture(MODELS[1])
            sock = session._sock
            if fault == "deadline":
                times = [0, 0, 2]
            else:
                times = [0] * 8
                getattr(sock, "recv" if fault == "receive" else "sendall").side_effect = TimeoutError("private")
            with patch.object(octet.time, "monotonic", side_effect=times):
                with self.assertRaises(TransportTimeout):
                    octet.read_version(session, hall_id=MODELS[1], **args)
            with self.assertRaises(ProtocolError):
                octet.read_version(session, hall_id=MODELS[1], **args)
            sock.sendall.assert_called_once_with(b"Version\r\n")

    def test_wrong_profile_cannot_reuse_approved_peer(self):
        session, args = fixture(MODELS[0])
        with self.assertRaises(ValueError):
            self.registry.readback(MODELS[1]).operation(session, **dict(args, host_confirmed_hall_id=MODELS[1]))
        session._sock.sendall.assert_not_called()
