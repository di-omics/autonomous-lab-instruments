"""SiLA 1 identification only. Use a preselected, independently validated ASMX projection."""

import re
from urllib.parse import urlsplit

from core import ProtocolError, TransportTimeout
from ._identifiers import identified
from .device_metadata import Route


_CATALOG = "https://sila-standard.com/sila_device/"
_NS = "http://sila-standard.org"
_OP = "GetDeviceIdentification"
_MODELS = {
    "analytik-jena-cybio-felix": ("Analytik Jena", "CyBio FeliX", "cybio-felix", ("1.2", "1.3")),
    "promega-glomax-discover": ("Promega", "GloMax Discover", "glomax-discover", ("1.0", "1.1", "1.2", "1.3")),
    "hamilton-clean-air-protection-cap-fan-hood": (
        "Hamilton", "MICROLAB STAR HEPA Filter Hood", "hepa-filter-hood", ("1.0", "1.1", "1.2", "1.3")),
}


def _class(obj):
    return type(obj).__module__ + "." + type(obj).__name__


def _approved_address(s):
    if type(s) is not str or not s.isascii() or not s.isprintable() or len(s) > 512:
        return False
    try:
        u = urlsplit(s)
        return (s == "https://" + u.netloc + u.path and u.hostname and u.port != 0
                and re.fullmatch(r"[a-zA-Z0-9.-]+(?::[0-9]{1,5})?", u.netloc)
                and re.fullmatch(r"/(?:[a-zA-Z0-9_-]+/)*[a-zA-Z0-9_-]+\.asmx", u.path))
    except ValueError:
        return False


def _binding(service, address):
    """Require one synchronous, document-style SOAP 1.1 operation with a pinned action."""
    try:
        binding = service._binding
        op = binding.get(_OP)
        proxy = service[_OP]
        client = service._client
        transport = client.transport
        settings = client.settings
        timeout = transport.operation_timeout
        session = transport.session
        if not (_class(service) == "zeep.proxy.ServiceProxy"
                and _class(binding) == "zeep.wsdl.bindings.soap.Soap11Binding"
                and _class(proxy) == "zeep.proxy.OperationProxy"
                and proxy._proxy is service and proxy._op_name == _OP
                and service._binding_options == {"address": address}
                and op.style == "document" and op.soapaction == _NS + "/" + _OP
                and str(op.input.body.qname) == "{" + _NS + "}" + _OP
                and str(op.output.body.qname) == "{" + _NS + "}" + _OP + "Response"
                and type(timeout) in (int, float) and 0 < timeout <= 5
                and session.verify is True and session.max_redirects == 0
                and settings.strict is True and settings.xml_huge_tree is False
                and settings.forbid_dtd is True and settings.forbid_entities is True
                and settings.forbid_external is True and settings.raw_response is False):
            raise ValueError
        return (proxy, binding, op, client, settings, transport, session)
    except Exception:
        raise ValueError("require the verified SiLA 1 SOAP client and operation binding") from None


def _label(value):
    return type(value) is str and identified(value) and bool(value.strip("0.- "))


def read_identity(service, *, hall_id, host_confirmed_hall_id, address, request_id, lock_id,
                  device_class, class_version, interface_version, expected_serial, expected_firmware):
    """Read a single identification under the host's existing reservation. No lock or discovery."""
    if (type(hall_id) is not str or hall_id not in _MODELS or type(host_confirmed_hall_id) is not str
            or hall_id != host_confirmed_hall_id or not _approved_address(address)
            or type(request_id) is not int or not 1 <= request_id < 2**31 or not _label(lock_id)
            or type(device_class) is not int or not 0 <= device_class < 1000
            or type(class_version) is not str or not re.fullmatch(r"[1-9][0-9]*\.[0-9]+", class_version)
            or len(class_version) > 16 or type(interface_version) is not str
            or interface_version not in _MODELS[hall_id][3] or not _label(expected_serial)
            or not _label(expected_firmware) or not any(c.isdigit() for c in expected_firmware)):
        raise ValueError("confirm a supported SiLA interface, model, reservation and independent identity")
    manufacturer, name, *_ = _MODELS[hall_id]
    refs = _binding(service, address)
    try:
        response = refs[0](requestId=request_id, lockId=lock_id)
        result = response.GetDeviceIdentificationResult
        description = response.deviceDescription
        expected = ((description.DeviceName, name), (description.DeviceManufacturer, manufacturer),
                    (description.DeviceSerialNumber, expected_serial),
                    (description.DeviceFirmwareVersion, expected_firmware),
                    (description.SiLAInterfaceVersion, interface_version),
                    (description.SiLADeviceClassVersion, class_version))
        if (type(result.returnCode) is not int or result.returnCode != 1
                or any(type(v) is not str or v != e for v, e in expected)
                or type(result.deviceClass) is not int or result.deviceClass != device_class
                or type(description.SiLADeviceClass) is not int or description.SiLADeviceClass != device_class
                or getattr(description, "SiLASubDeviceClass", None) is not None
                or any(a is not b for a, b in zip(refs, _binding(service, address)))):
            raise ValueError
    except (TimeoutError, TransportTimeout):
        raise TransportTimeout("SiLA identification timeout") from None
    except Exception:
        raise ProtocolError("SiLA identification failed or disagreed with its reference") from None
    return dict(hall_id=hall_id, hardware_verified=False, identity_source="service_reply",
                serial_match=True, firmware=expected_firmware, api_version=interface_version)


ROUTES = {
    key: Route("sdk_readback", read_identity,
               f"{label}. Host-confirmed SiLA 1 ASMX service only. Compare reported identity and revision.",
               _CATALOG + page + "/", "Verify the installed WSDL, driver, service type, class and version. "
               "Check literal labels, serial and firmware against the physical unit.")
    for key, (_, label, page, _) in _MODELS.items()
}
