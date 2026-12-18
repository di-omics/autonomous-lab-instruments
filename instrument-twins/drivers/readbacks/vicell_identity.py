"""One Vi-CELL BLU identity property on an existing OPC UA session. No discovery or methods."""
import asyncio
import re

from core import ProtocolError, TransportTimeout
from ._identifiers import identified
from .device_metadata import Route

KEY = "beckman-coulter-vi-cell-blu"
_SOURCE = "https://media.beckman.com/-/media/cell-sorters-counters-and-analyzers/media/vi-cell-blu-automation-integration-guide-rev-a.pdf?country=KR&hash=FFD1FC9B0FC01875A0D5AC4C78929FAD84763F73&la=ko#page=8"
# Numeric AttributeIds at the pinned asyncua version. Compare the node, qualified
# name and declared DataType with the typed value in a single service response.
ATTRIBUTES = (1, 3, 14, 13)
_IDENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_. -]{0,95}")


def _class(obj):
    kind = type(obj)
    return kind.__module__ + "." + kind.__qualname__


def _bound(node, session, identifier, session_id):
    return (_class(node) == "asyncua.common.node.Node" and node.session is session
            and _class(session) == "asyncua.client.ua_session.UaSession"
            and session.state.name == "ACTIVATED" and session_id is not None
            and session.session_id is session_id and node.nodeid.to_string() == identifier)


def _scalar(result, kind):
    value = result.Value
    if (type(result.StatusCode.value) is not int or result.StatusCode.value != 0
            or value.VariantType.name != kind or value.is_array is not False or value.Dimensions is not None):
        raise ProtocolError("invalid identity attribute")
    return value.Value


async def read_identifier(node, *, hall_id, host_confirmed_hall_id, expected_node, name_namespace,
                          expected_identifier, host_confirmed_session):
    """Only compare a host-approved identifier. No serial, readiness or physical claims."""
    if (type(hall_id) is not str or hall_id != KEY or type(host_confirmed_hall_id) is not str
            or host_confirmed_hall_id != KEY or host_confirmed_session is not True
            or type(expected_node) is not str or not re.fullmatch(
                r"ns=[1-9][0-9]{0,4};(?:i=[0-9]{1,10}|s=[A-Za-z0-9][A-Za-z0-9:._/-]{0,127})", expected_node)
            or type(name_namespace) is not int or not 1 <= name_namespace <= 65535
            or type(expected_identifier) is not str or not identified(expected_identifier)
            or not _IDENT.fullmatch(expected_identifier)
            or not re.sub("[^a-z0-9]", "", expected_identifier.casefold()).strip("0")
            or re.sub("[^a-z]", "", expected_identifier.casefold()) in ("unknown", "na", "notavailable", "unset")):
        raise ValueError("confirm the host, instrument label, UA node and independent identifier")
    try:
        session = node.session
        token = session.session_id
        valid = _bound(node, session, expected_node, token)
    except (AttributeError, TypeError, ValueError):
        valid = False
    if not valid:
        raise ValueError("require the preselected active Vi-CELL BLU identity node")
    try:
        values = await asyncio.wait_for(node.read_attributes(ATTRIBUTES), timeout=5.0)
        if (not _bound(node, session, expected_node, token) or type(values) is not list or len(values) != 4):
            raise ProtocolError("changed session or missing attributes")
        address = _scalar(values[0], "NodeId")
        name = _scalar(values[1], "QualifiedName")
        data_type = _scalar(values[2], "NodeId")
        label = _scalar(values[3], "String")
        if (address.to_string() != expected_node or name.Name != "ViCellIdentifier"
                or type(name.NamespaceIndex) is not int or name.NamespaceIndex != name_namespace
                or data_type.to_string() != "i=12" or type(label) is not str or label != expected_identifier):
            raise ProtocolError("identity comparison failed")
    except (asyncio.TimeoutError, TimeoutError, TransportTimeout):
        raise TransportTimeout("Vi-CELL identifier comparison timed out") from None
    except Exception:
        raise ProtocolError("unconfirmed Vi-CELL BLU identity report") from None
    return dict(hall_id=KEY, hardware_verified=False, identity_source="host",
                identifier_match=True, freshness_verified=False)


ROUTES = {
    KEY: Route("sdk_readback", read_identifier,
               "Vi-CELL BLU automation option. Compare the OPC UA ViCellIdentifier string on a host-confirmed session.",
               _SOURCE, "Confirm the exact server, namespace mapping, identifier and whether the software is offline."),
}
