"""Synthetic SiLA 1 projection. The optional Zeep test routes the request to a memory buffer."""

from io import BytesIO
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock

from core import ProtocolError, TransportTimeout
from drivers.readbacks.sila_identity import ROUTES, read_identity


_LABELS = {
    "analytik-jena-cybio-felix": ("Analytik Jena", "CyBio FeliX"),
    "promega-glomax-discover": ("Promega", "GloMax Discover"),
    "hamilton-clean-air-protection-cap-fan-hood": ("Hamilton", "MICROLAB STAR HEPA Filter Hood"),
}
MODELS = tuple(_LABELS)
_KEY = MODELS[0]
_NS = "http://sila-standard.org"
_OP = "GetDeviceIdentification"
_ENDPOINT = "https://example.invalid/Service.asmx"
_SN = "TEST-serial-012"
_LOCK = "test-lock-999"


def _args(key):
    return dict(host_confirmed_hall_id=key, address=_ENDPOINT, request_id=101, lock_id=_LOCK,
                device_class=22, class_version="1.0", interface_version="1.2",
                expected_serial=_SN, expected_firmware="1.2.03")


def _reply(key, fault):
    manufacturer, name = _LABELS[key]
    record = NS(DeviceManufacturer=manufacturer, DeviceName=name, DeviceSerialNumber="other" if fault else _SN,
                SiLADeviceClass=22, SiLADeviceClassVersion="1.0", SiLAInterfaceVersion="1.2",
                DeviceFirmwareVersion="1.2.03")
    return NS(GetDeviceIdentificationResult=NS(returnCode=1, deviceClass=22), deviceDescription=record)


def fixture(key, fault=False):
    def typed(name, module, **attrs):
        obj = type(name, (), {"__module__": module})()
        vars(obj).update(attrs)
        return obj

    def msg(name):
        return NS(body=NS(qname="{" + _NS + "}" + name))
    request = Mock(return_value=_reply(key, fault))
    service = typed("ServiceProxy", "zeep.proxy", request=request)
    proxy = typed("OperationProxy", "zeep.proxy", _op_name=_OP, _proxy=service)
    type(proxy).__call__ = lambda self, **kwargs: request(**kwargs)
    type(service).__getitem__ = lambda self, name: proxy if name == _OP else None
    service._binding_options = dict(address=_ENDPOINT)
    op = NS(style="document", soapaction=_NS + "/" + _OP, input=msg(_OP), output=msg(_OP + "Response"))
    service._binding = typed("Soap11Binding", "zeep.wsdl.bindings.soap", get=lambda name: op if name == _OP else None)
    settings = NS(strict=True, forbid_dtd=True, forbid_entities=True, forbid_external=True,
                  xml_huge_tree=False, raw_response=False)
    transport = NS(session=NS(max_redirects=0, verify=True), operation_timeout=2)
    service._client = NS(transport=transport, settings=settings)
    return service, _args(key)


def read(service, args):
    return read_identity(service, hall_id=_KEY, **args)


class Identification(unittest.TestCase):
    def test_single_read_and_no_private_fields(self):
        self.assertEqual(set(ROUTES), set(_LABELS))
        for key in MODELS:
            service, args = fixture(key)
            result = read_identity(service, hall_id=key, **args)
            service.request.assert_called_once_with(requestId=101, lockId=_LOCK)
            self.assertEqual(result, dict(hall_id=key, hardware_verified=False, identity_source="service_reply",
                                          serial_match=True, firmware="1.2.03", api_version="1.2"))

    def test_invalid_scope_never_calls_the_service(self):
        service, args = fixture(_KEY)
        for change in (dict(host_confirmed_hall_id=MODELS[1]), dict(lock_id=""), dict(request_id=True),
                       dict(request_id=2**31), dict(device_class=True), dict(expected_serial="unknown"),
                       dict(interface_version="1.1"), dict(class_version=""), dict(expected_firmware="pending"),
                       dict(address="https://other.invalid/Service.asmx")):
            with self.assertRaises(ValueError):
                read(service, dict(args, **change))
        for addr in ("https://user@host/service.asmx", "https://host/a.asmx?secret", "http://host/a.asmx",
                     "https://host/a.asmx#data", "https://host/../x.asmx"):
            service._binding_options["address"] = addr
            with self.assertRaises(ValueError):
                read(service, dict(args, address=addr))
        service.request.assert_not_called()

    def test_untrusted_service_or_schema(self):
        for corrupt in (lambda s: setattr(s._binding.get(_OP), "soapaction", "Unexpected"),
                        lambda s: setattr(s._binding.get(_OP).output.body, "qname", "Other"),
                        lambda s: setattr(s._client.transport, "operation_timeout", None),
                        lambda s: setattr(s._client.transport.session, "verify", False),
                        lambda s: setattr(s._client.transport.session, "max_redirects", 5),
                        lambda s: setattr(s._client.settings, "forbid_dtd", False)):
            service, args = fixture(_KEY)
            corrupt(service)
            with self.assertRaises(ValueError):
                read(service, args)
            service.request.assert_not_called()

    def test_recognition_cannot_mask_a_failed_request(self):
        for field, value in (("returnCode", 2), ("returnCode", True), ("deviceClass", "22"),
                             ("DeviceName", "CyBio Well vario"), ("DeviceManufacturer", "other"),
                             ("DeviceFirmwareVersion", "1.2.3"), ("SiLAInterfaceVersion", "1.3"),
                             ("SiLADeviceClass", 21), ("SiLADeviceClassVersion", "1.1"),
                             ("SiLASubDeviceClass", [22])):
            service, args = fixture(_KEY)
            reply = service.request.return_value
            target = reply.GetDeviceIdentificationResult if field[0].islower() else reply.deviceDescription
            setattr(target, field, value)
            with self.assertRaises(ProtocolError):
                read(service, args)

    def test_no_retry_or_exception_leak(self):
        for exc, expected in ((TimeoutError, TransportTimeout), (Exception, ProtocolError)):
            service, args = fixture(_KEY)
            service.request.side_effect = exc(_LOCK)
            with self.assertRaises(expected) as caught:
                read(service, args)
            self.assertNotIn(_LOCK, str(caught.exception))
            self.assertEqual(service.request.call_count, 1)

    def test_zeep_in_memory(self):
        try:
            import zeep
        except ImportError:
            self.skipTest("optional zeep package")
        if zeep.__version__ != "4.3.1":
            self.skipTest("the optional check uses Zeep 4.3.1")
        from requests import Response, Session

        with Session() as session:
            transport = zeep.transports.Transport(operation_timeout=2, session=session)
            transport.session.max_redirects = 0
            transport.post = Mock()
            client = zeep.Client(BytesIO(wsdl()), transport=transport, settings=zeep.Settings(forbid_dtd=True))
            for key in MODELS:
                response = Response()
                response.status_code = 200
                response.headers["Content-Type"] = "text/xml"
                response._content = response_xml(key)
                transport.post.return_value = response
                result = read_identity(client.service, hall_id=key, **_args(key))
                self.assertTrue(result["serial_match"])
                url, body, headers = transport.post.call_args.args
                self.assertEqual(url, _ENDPOINT)
                self.assertIn(b"GetDeviceIdentification", body)
                self.assertEqual(headers["SOAPAction"], '"' + _NS + '/' + _OP + '"')
                response._content = response_xml(key).replace(b"1.2.03", b"1.2.04")
                with self.assertRaises(ProtocolError):
                    read_identity(client.service, hall_id=key, **_args(key))
            self.assertEqual(transport.post.call_count, 2 * len(MODELS))


def response_xml(key):
    reply = _reply(key, False)
    def fields(obj):
        return "".join(f"<{k}>{v}</{k}>" for k, v in vars(obj).items())
    return f"""<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"><s:Body>
    <GetDeviceIdentificationResponse xmlns="{_NS}">
    <GetDeviceIdentificationResult>{fields(reply.GetDeviceIdentificationResult)}</GetDeviceIdentificationResult>
    <deviceDescription>{fields(reply.deviceDescription)}</deviceDescription>
    </GetDeviceIdentificationResponse></s:Body></s:Envelope>""".encode()


def wsdl():
    def fields(obj):
        return "".join(f'<x:element name="{k}" type="x:{"int" if type(v) is int else "string"}"/>'
                       for k, v in vars(obj).items())
    reply = _reply(_KEY, False)
    return f"""<definitions xmlns="http://schemas.xmlsoap.org/wsdl/" xmlns:t="{_NS}"
    xmlns:x="http://www.w3.org/2001/XMLSchema" xmlns:s="http://schemas.xmlsoap.org/wsdl/soap/" targetNamespace="{_NS}">
    <types><x:schema targetNamespace="{_NS}" elementFormDefault="qualified">
    <x:element name="{_OP}"><x:complexType><x:sequence>{fields(NS(requestId=1, lockId=""))}</x:sequence>
    </x:complexType></x:element>
    <x:element name="{_OP}Response"><x:complexType><x:sequence>
    <x:element name="{_OP}Result"><x:complexType><x:sequence>{fields(reply.GetDeviceIdentificationResult)}
    </x:sequence></x:complexType></x:element>
    <x:element name="deviceDescription"><x:complexType><x:sequence>{fields(reply.deviceDescription)}
    </x:sequence></x:complexType></x:element>
    </x:sequence></x:complexType></x:element></x:schema></types>
    <message name="In"><part name="parameters" element="t:{_OP}"/></message>
    <message name="Out"><part name="parameters" element="t:{_OP}Response"/></message>
    <portType name="Test"><operation name="{_OP}"><input message="t:In"/><output message="t:Out"/></operation></portType>
    <binding name="Port" type="t:Test"><s:binding style="document" transport="http://schemas.xmlsoap.org/soap/http"/>
    <operation name="{_OP}"><s:operation soapAction="{_NS}/{_OP}"/>
    <input><s:body use="literal"/></input><output><s:body use="literal"/></output></operation></binding>
    <service name="Demo"><port name="Test" binding="t:Port"><s:address location="{_ENDPOINT}"/></port></service>
    </definitions>""".encode()
