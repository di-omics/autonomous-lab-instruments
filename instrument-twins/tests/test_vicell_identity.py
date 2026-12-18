"""Identity-only OPC UA service doubles. No client setup or network."""
from types import SimpleNamespace as Obj
import unittest
from unittest.mock import AsyncMock

from core import ProtocolError, TransportTimeout
from drivers.readbacks.vicell_identity import KEY, read_identifier

MODELS = (KEY,)
NODE = "ns=4;s=Test.Identity"
LABEL = "Private-Instrument-444"


def _value(kind, data):
    return Obj(StatusCode=Obj(value=0), Value=Obj(VariantType=Obj(name=kind), is_array=False,
                                               Dimensions=None, Value=data))


def fixture(key, fault=False):
    node = type("Node", (), {"__module__": "asyncua.common.node"})()
    session = type("UaSession", (), {"__module__": "asyncua.client.ua_session"})()
    session.state = Obj(name="ACTIVATED")
    session.session_id = object()
    node.nodeid = Obj(to_string=lambda: NODE)
    node.session = session
    node.read_attributes = AsyncMock(return_value=[
        _value("NodeId", Obj(to_string=lambda: NODE)),
        _value("QualifiedName", Obj(Name="ViCellIdentifier", NamespaceIndex=3)),
        _value("NodeId", Obj(to_string=lambda: "i=12")),
        _value("String", "Wrong" if fault else LABEL)])
    return node, dict(host_confirmed_hall_id=key, expected_node=NODE, name_namespace=3,
                      expected_identifier=LABEL, host_confirmed_session=True)


class ViCellIdentity(unittest.IsolatedAsyncioTestCase):
    async def test_scoped_receipt_and_no_identifiers(self):
        node, args = fixture(KEY)
        result = await read_identifier(node, hall_id=KEY, **args)
        self.assertEqual(result, dict(hall_id=KEY, hardware_verified=False, identity_source="host",
                                      identifier_match=True, freshness_verified=False))
        node.read_attributes.assert_awaited_once_with((1, 3, 14, 13))

    async def test_invalid_pins_do_not_touch_node(self):
        for change in (dict(host_confirmed_hall_id="beckman-coulter-vi-cell-xr"), dict(expected_node="i=12"),
                       dict(expected_node="ns=4;i=17"), dict(host_confirmed_session=1),
                       dict(expected_identifier="Not available."), dict(expected_identifier="0"),
                       dict(expected_identifier=""), dict(name_namespace=True)):
            node, args = fixture(KEY)
            with self.assertRaises(ValueError):
                await read_identifier(node, hall_id=KEY, **dict(args, **change))
            node.read_attributes.assert_not_awaited()
        node, args = fixture(KEY)
        node.session.state.name = "CLOSED"
        with self.assertRaises(ValueError):
            await read_identifier(node, hall_id=KEY, **args)
        node.read_attributes.assert_not_awaited()

    async def test_quality_shape_and_semantics(self):
        for i in range(4):
            for field in ("bad", "uncertain", "array", "type", "missing"):
                with self.subTest(i=i, field=field):
                    node, args = fixture(KEY)
                    rows = node.read_attributes.return_value
                    if field == "missing":
                        del rows[i]
                    elif field == "type":
                        rows[i].Value.VariantType.name = "Int32"
                    elif field == "array":
                        rows[i].Value.is_array = True
                    else:
                        rows[i].StatusCode.value = 0x40000000 if field == "uncertain" else 0x80000000
                    with self.assertRaises(ProtocolError):
                        await read_identifier(node, hall_id=KEY, **args)
        for i, value in [(0, Obj(to_string=lambda: "ns=4;i=19")),
                         (1, Obj(Name="ViCellIdentifier", NamespaceIndex=2)),
                         (1, Obj(Name="CurrentStatus", NamespaceIndex=3)),
                         (2, Obj(to_string=lambda: "i=6")), (3, LABEL + " "), (3, LABEL.encode())]:
            node, args = fixture(KEY)
            node.read_attributes.return_value[i].Value.Value = value
            with self.assertRaises(ProtocolError):
                await read_identifier(node, hall_id=KEY, **args)

    async def test_session_replaced_and_timeout(self):
        node, args = fixture(KEY)

        async def switched(_):
            node.session.session_id = object()
            return node.read_attributes.return_value

        node.read_attributes.side_effect = switched
        with self.assertRaises(ProtocolError):
            await read_identifier(node, hall_id=KEY, **args)
        for exc, expected in ((TimeoutError, TransportTimeout), (RuntimeError, ProtocolError)):
            node, args = fixture(KEY)
            node.read_attributes.side_effect = exc(LABEL)
            with self.assertRaises(expected) as error:
                await read_identifier(node, hall_id=KEY, **args)
            self.assertNotIn(LABEL, str(error.exception))
            node.read_attributes.assert_awaited_once()

    async def test_real_asyncua_node_with_in_memory_session(self):
        try:
            import asyncua
        except ImportError:
            self.skipTest("optional asyncua 2.2.0")
        if asyncua.__version__ != "2.2.0":
            self.skipTest("fixture pinned to asyncua 2.2.0")
        from asyncua import ua, Node
        from asyncua.client.ua_session import SessionState, UaSession
        from asyncua.common.utils import Buffer
        from asyncua.ua import ua_binary
        # No server or real client. The SDK builds an attribute request. Its
        # response bytes cross the same binary parser as the installed library.
        session = UaSession(None)
        session._state = SessionState.ACTIVATED
        session.session_id = ua.NodeId(83, 4)
        node = Node(session, NODE)
        _, args = fixture(KEY)
        for label in (LABEL, "Swapped"):
            fields = [node.nodeid, ua.QualifiedName("ViCellIdentifier", 3), ua.NodeId(12, 0), label]
            response = ua.ReadResponse()
            response.Results = [ua.DataValue(ua.Variant(field)) for field in fields]
            session._send_request = AsyncMock(return_value=Buffer(ua_binary.struct_to_binary(response)))
            if label != LABEL:
                with self.assertRaises(ProtocolError):
                    await read_identifier(node, hall_id=KEY, **args)
            else:
                result = await read_identifier(node, hall_id=KEY, **args)
                self.assertTrue(result["identifier_match"])
            session._send_request.assert_awaited_once()
            request, = session._send_request.await_args.args
            self.assertIsInstance(request, ua.ReadRequest)
            wire = ua_binary.struct_to_binary(request)
            attrs = ua_binary.struct_from_binary(ua.ReadRequest, Buffer(wire)).Parameters.NodesToRead
            self.assertEqual([item.AttributeId for item in attrs], [1, 3, 14, 13])
            self.assertTrue(all(item.NodeId == node.nodeid for item in attrs))
