"""Host-attested OPC DA session doubles. No OPC installation or network access."""

from datetime import datetime, timezone, timedelta
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock, patch

from core import ProtocolError, TransportTimeout
from drivers.readbacks.opc_status import ROUTES


MODELS = tuple(ROUTES)
_AKTA = "cytiva-akta-pure"
_AMBR = "sartorius-ambr-250-high-throughput"
_NODE = "opc1.example.invalid"
_GROUP = "lab-status"
_GEN = "win32com.gen_py.28E68F91-8D75-11D1-8DC3-3C302A000000x0x1x0"
_CLS = "{28E68F99-8D75-11D1-8DC3-3C302A000000}"


def fixture(key, fault=False):
    gateway = key.startswith("sartorius-")
    name = "Kepware.KEPServerEX.V6" if gateway else "UNICORN_DAServer20.System1.1"
    build = (6, 1, 123) if gateway else (2, 1, 17)
    server = NS(ServerNode=_NODE, ServerName=name, MajorVersion=build[0], MinorVersion=build[1],
                BuildNumber=build[2], ServerState=1)
    group = NS(Parent=server, Name=_GROUP, IsActive=True, ServerHandle=42)
    args = dict(host_confirmed_hall_id=key, read_only_session=True, expected_node=_NODE,
                expected_group=_GROUP, server_version=build, max_age_s=15)
    observed = datetime.now(timezone.utc)

    def new(tag, value, number, rights=1):
        item = type("OPCItem", (), {"CLSID": _CLS, "__module__": _GEN + ".OPCItem"})()
        vars(item).update(Parent=group, AccessRights=rights, IsActive=True, ServerHandle=number, ItemID=tag,
                          CanonicalDataType=11 if gateway else 2, RequestedDataType=0, AccessPath="",
                          Read=Mock(return_value=(value, 192, observed)))
        return item

    if gateway:
        args.update(channel="testChannel", device="testDevice")
        prefix = "testChannel.testDevice._System."
        return (new(prefix + "_Enabled", True, 1, 3), new(prefix + "_Simulated", False, 2, 3),
                new(prefix + "_Error", fault, 3)), args
    return new(r"\STATE\InstrumentStatusConnection", 1 if fault else 0, 1), args


def read(key, handle, args):
    return ROUTES[key].operation(handle, hall_id=key, **args)


class ConnectionChecks(unittest.TestCase):
    def test_call_count_and_evidence_boundary(self):
        for key in MODELS:
            handle, args = fixture(key)
            report = read(key, handle, args)
            self.assertIs(report["hardware_verified"], False)
            self.assertEqual(report["identity_source"], "host")
            self.assertNotIn("ready", report)
            for term in (_GROUP, _NODE, "testChannel", "testDevice"):
                self.assertNotIn(term, str(report))
            for item in handle if type(handle) is tuple else (handle,):
                item.Read.assert_called_once_with(2)

    def test_unrecognized_scope_is_rejected_before_item_io(self):
        for key in MODELS:
            handle, args = fixture(key)
            for change in (dict(host_confirmed_hall_id="unknown"), dict(read_only_session=1),
                           dict(expected_group="different"), dict(expected_node="*"), dict(expected_node="other-host"),
                           dict(server_version=(6, 1, 321)), dict(server_version=(6, True, 123)),
                           dict(max_age_s=0), dict(max_age_s=True), dict(max_age_s=3600)):
                with self.assertRaises(ValueError):
                    read(key, handle, dict(args, **change))
            for item in handle if type(handle) is tuple else (handle,):
                item.Read.assert_not_called()

    def test_wrong_tag_wrong_interface_or_changed_build(self):
        for field, value in (("ItemID", "unrecognized"), ("IsActive", False), ("RequestedDataType", 8),
                             ("AccessPath", "other"), ("AccessRights", 3), ("CanonicalDataType", 3),
                             ("ServerHandle", True), ("Parent", None)):
            item, args = fixture(_AKTA)
            setattr(item, field, value)
            with self.assertRaises(ValueError):
                read(_AKTA, item, args)
            item.Read.assert_not_called()
        for field, value in (("ServerName", "UNICORN_HDAserver12.1"), ("ServerState", 2),
                             ("ServerState", True), ("MinorVersion", 99), ("BuildNumber", 42)):
            item, args = fixture(_AKTA)
            setattr(item.Parent.Parent, field, value)
            with self.assertRaises(ValueError):
                read(_AKTA, item, args)
            item.Read.assert_not_called()
        for field, value in (("CLSID", "other"), ("__module__", _GEN + "2")):
            item, args = fixture(_AKTA)
            setattr(type(item), field, value)
            with self.assertRaises(ValueError):
                read(_AKTA, item, args)
            item.Read.assert_not_called()

    def test_connection_is_not_a_truthiness_test(self):
        for state in (1, 2, -1, False, None, "0", 0.0):
            item, args = fixture(_AKTA)
            item.Read.return_value = (state, 192, datetime.now(timezone.utc))
            with self.assertRaises(ProtocolError):
                read(_AKTA, item, args)
            item.Read.assert_called_once_with(2)

    def test_value_quality_time_are_indivisible(self):
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        with patch("drivers.readbacks.opc_status._now", return_value=now):
            item, args = fixture(_AKTA)
            for response in (None, 0, (0,), (0, 192), (0, 192, now, now), (0, 64, now), (0, 192.0, now),
                             (0, 193, now), (0, 192, None), (0, 192, now.replace(tzinfo=None)),
                             (0, 192, now - timedelta(seconds=16)), (0, 192, now + timedelta(seconds=1))):
                item.Read.return_value = response
                with self.assertRaises(ProtocolError):
                    read(_AKTA, item, args)
            item.Read.return_value = (0, 192, now - timedelta(seconds=15))
            self.assertTrue(read(_AKTA, item, args)["reported_connected"])

    def test_stop_on_wrong_or_simulated_gateway(self):
        for index, value in ((0, False), (1, True), (2, True), (0, 1), (1, 0), (2, None)):
            items, args = fixture(_AMBR)
            items[index].Read.return_value = (value, 192, datetime.now(timezone.utc))
            with self.assertRaises(ProtocolError):
                read(_AMBR, items, args)
            self.assertEqual(sum(i.Read.call_count for i in items), index + 1)

    def test_pin_order_and_check_all_items_before_read(self):
        for error in ("path", "order", "alias", "missing", "version", "handle", "model"):
            items, args = fixture(_AMBR)
            if error == "path":
                args["channel"] = "bad._System"
            elif error == "order":
                items = items[::-1]
            elif error == "alias":
                items[-1].ItemID = "alias._System._Error"
            elif error == "missing":
                items = items[:2]
            elif error == "version":
                args["server_version"] = (5, 1, 123)
            elif error == "handle":
                items[-1].ServerHandle = items[0].ServerHandle
            else:
                args["host_confirmed_hall_id"] = _AKTA
            with self.assertRaises(ValueError):
                read(_AMBR, items, args)
            self.assertFalse(any(i.Read.called for i in items))

    def test_no_read_after_rebinding(self):
        items, args = fixture(_AMBR)

        def swap(source):
            items[2].ServerHandle = 64
            return True, 192, datetime.now(timezone.utc)

        items[0].Read.side_effect = swap
        with self.assertRaises(ProtocolError):
            read(_AMBR, items, args)
        items[1].Read.assert_not_called()

    def test_no_retry_after_timeout_or_bad_server(self):
        for error, expected in ((TimeoutError(), TransportTimeout), (OSError(), ProtocolError)):
            item, args = fixture(_AKTA)
            item.Read.side_effect = error
            with self.assertRaises(expected):
                read(_AKTA, item, args)
            item.Read.assert_called_once_with(2)
