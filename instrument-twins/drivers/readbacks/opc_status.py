"""Narrow OPC DA connection checks on a host's existing, read-only automation items.

No COM creation, browsing, activation, configuration, refresh or write. Neither a
successful OPC exchange nor a gateway status proves that a physical unit is ready.
"""

from datetime import datetime, timezone
import re

from core import ProtocolError, TransportTimeout
from ._identifiers import identified
from .device_metadata import Route

AKTA = frozenset({"cytiva-akta-avant", "cytiva-akta-go", "cytiva-akta-pure"})
AMBR = frozenset({"sartorius-ambr-15-cell-culture", "sartorius-ambr-250-high-throughput"})
_DA_LIB = "win32com.gen_py.28E68F91-8D75-11D1-8DC3-3C302A000000x0x1x0"
_DA_ITEM = "28E68F99-8D75-11D1-8DC3-3C302A000000"
_UNICORN = "UNICORN_DAServer20.System1.1"
_KEP = "Kepware.KEPServerEX.V6"
_CONNECTION = r"\STATE\InstrumentStatusConnection"
_GATEWAY = {"_Enabled": True, "_Simulated": False, "_Error": False}
_URI_U = "https://cdn.cytivalifesciences.com/api/public/content/digi-37039-pdf#page=70"
_URI_K = "https://support.ptc.com/help/kepware/kepware_server/en/kepware/server/system-tags.html"


def _label(s):
    return type(s) is str and identified(s) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9 _-]{0,62}", s)


def _version(version):
    return (type(version) is tuple and len(version) == 3
            and all(type(x) is int and 0 <= x <= 32767 for x in version) and version[0] > 0)


def _pinned(item, item_id, progid, host, version, group_name, datatype, readonly):
    """Check a pre-existing group, node, server build, type and exact tag. No tag lookup."""
    cls = type(item)
    mod = cls.__module__
    if (type(mod) is not str or not (mod == _DA_LIB or mod.startswith(_DA_LIB + "."))
            or str(cls.CLSID).upper() not in (_DA_ITEM, "{" + _DA_ITEM + "}")):
        raise ValueError
    group = item.Parent
    server = group.Parent
    build = (server.MajorVersion, server.MinorVersion, server.BuildNumber)
    state = server.ServerState
    rights = item.AccessRights
    canonical = item.CanonicalDataType
    request = item.RequestedDataType
    if (not _version(build) or build != version or type(state) is not int or state != 1
            or server.ServerName != progid or server.ServerNode != host or group.Name != group_name
            or group.IsActive is not True or item.IsActive is not True
            or item.ItemID != item_id or item.AccessPath != ""
            or type(canonical) is not int or canonical != datatype
            or type(request) is not int or request not in (0, datatype)
            or type(rights) is not int or rights not in ((1,) if readonly else (1, 3))):
        raise ValueError
    handles = (group.ServerHandle, item.ServerHandle)
    if any(type(x) is not int or x == 0 for x in handles):
        raise ValueError
    return handles


def _now():
    return datetime.now(timezone.utc)


def _check(items, names, *, progid, host, group, version, max_age_s):
    if (type(host) is not str or not identified(host) or not all(_label(x) for x in host.split("."))
            or " " in host or not _label(group) or not _version(version)
            or type(max_age_s) is not int or not 1 <= max_age_s <= 60
            or type(items) is not tuple or len(items) != len(names)):
        raise ValueError("confirm the OPC host, group, software build, existing items and evidence age limit")

    def bindings():
        # VT_I2 (2), VT_BOOL (11). The KEPware parameter tags may advertise
        # write support. The host must enforce a read-only principal.
        values = tuple(_pinned(item, name, progid, host, version, group, 2 if progid == _UNICORN else 11,
                               progid == _UNICORN or name.endswith("._Error"))
                       for item, name in zip(items, names))
        if len({h[0] for h in values}) != 1 or len({h[1] for h in values}) != len(values):
            raise ValueError
        return values

    try:
        before = bindings()
    except Exception:
        raise ValueError("unconfirmed OPC item, group, version or server") from None
    try:
        times = []
        for index, item in enumerate(items):
            # OPCDevice = 2. Require all three out parameters from the same call.
            response = item.Read(2)
            if type(response) is not tuple or len(response) != 3:
                raise ValueError
            value, quality, timestamp = response
            if (type(quality) is not int or quality != 0xC0 or not isinstance(timestamp, datetime)
                    or timestamp.utcoffset() is None):
                raise ValueError
            times.append(timestamp.astimezone(timezone.utc))
            if progid == _UNICORN:
                if type(value) is not int or value != 0:
                    raise ValueError
            elif value is not _GATEWAY[names[index].rsplit(".", 1)[1]]:
                raise ValueError
            if before != bindings():
                raise ValueError
        now = _now()
        if any(not 0 <= (now - t).total_seconds() <= max_age_s for t in times):
            raise ValueError
    except (TimeoutError, TransportTimeout):
        raise TransportTimeout("OPC status deadline expired") from None
    except Exception:
        raise ProtocolError("OPC status, binding, time or quality unverified") from None
    return min(times).isoformat()


def _scope(key, host_key, allowed, read_only):
    if (type(key) is not str or key not in allowed or type(host_key) is not str or key != host_key
            or read_only is not True):
        raise ValueError("require an independently mapped system and a host-enforced read-only session")


def read_unicorn(item, *, hall_id, host_confirmed_hall_id, read_only_session, expected_node,
                 expected_group, server_version, max_age_s):
    """Read the UNICORN DA 2.05A System1 connection state only."""
    _scope(hall_id, host_confirmed_hall_id, AKTA, read_only_session)
    sample = _check((item,), (_CONNECTION,), progid=_UNICORN, host=expected_node, group=expected_group,
                    version=server_version, max_age_s=max_age_s)
    return dict(hall_id=hall_id, identity_source="host", hardware_verified=False,
                server_build=".".join(map(str, server_version)),
                status_source="UNICORN OPC DA", reported_connected=True, sample_utc=sample)


def read_gateway(items, *, hall_id, host_confirmed_hall_id, read_only_session, expected_node,
                 expected_group, server_version, channel, device, max_age_s):
    """Read existing enabled, simulated and error flags for one dedicated KEPServerEX device."""
    _scope(hall_id, host_confirmed_hall_id, AMBR, read_only_session)
    if not _label(channel) or not _label(device) or not _version(server_version) or server_version[0] != 6:
        raise ValueError("confirm a dedicated KEPServerEX v6 device mapping")
    names = tuple(f"{channel}.{device}._System.{suffix}" for suffix in _GATEWAY)
    oldest = _check(items, names, progid=_KEP, host=expected_node, group=expected_group,
                    version=server_version, max_age_s=max_age_s)
    return dict(hall_id=hall_id, identity_source="host", hardware_verified=False,
                server_build=".".join(map(str, server_version)),
                status_source="KEPServerEX OPC DA", gateway_error=False, gateway_simulated=False,
                gateway_enabled=True, oldest_sample_utc=oldest)


ROUTES = {
    **{k: Route("sdk_readback", read_unicorn,
                "UNICORN DA 2.05A System1 only. Recent server connection flag for a host-mapped system.",
                _URI_U, "Confirm the UNICORN installation, dedicated System1 mapping and connection tag against independent logs.")
       for k in sorted(AKTA)},
    **{k: Route("sdk_readback", read_gateway,
                "KEPServerEX v6 OPC DA gateway flags only. Requires an existing dedicated host mapping.",
                _URI_K, "Verify exclusive mapping, status quality and freshness against the installed device. No native telemetry.")
       for k in sorted(AMBR)},
}
