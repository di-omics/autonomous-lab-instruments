"""CFX status examples are wholly synthetic. No CLR, service or hardware."""
import unittest
from unittest.mock import Mock
from xml.etree import ElementTree as ET

from core import ProtocolError, TransportTimeout
from drivers.readbacks import cfx_status as cfx

MODELS = ("bio-rad-cfx-opus-384", "bio-rad-cfx384-touch")
NS = "http://schemas.bio-rad.com/LSG/GXD/CfxComSchema.xsd"
SOFTWARE = "2.2.0.14"
PINS = ("1.01", "2.02", "3.03", "4.04")
REPLY = f"""<Blocks xmlns="{NS}">
<CFXManagerVersion>{SOFTWARE}</CFXManagerVersion><User>example</User><RegistrationID>DEMO-43</RegistrationID>
<BlockArray><SerialNumber>B-71</SerialNumber><Status>Idle</Status><Rows>16</Rows><Columns>24</Columns>
<Dual>false</Dual><RealTime>true</RealTime><Simulated>false</Simulated>
<SerialNumbers><Base>B-71</Base><Block>C-72</Block></SerialNumbers>
<FirmwareVersions><PXA270>1.01</PXA270><FX2>2.02</FX2><HC12>3.03</HC12><LID>4.04</LID></FirmwareVersions>
</BlockArray></Blocks>"""


def fixture(key, fault=False):
    raw = REPLY.replace("C-72", "C-73") if fault else REPLY
    client = type("CFXManagerClient", (), dict(__module__="BioRad.Example_Client",
                                              IsConnected=Mock(return_value=True),
                                              SendServiceRequest=Mock(return_value=raw)))
    return client, dict(host_confirmed_hall_id=key, registration_id="DEMO-43", exclusive_session=True,
                        expected_base="B-71", expected_block="C-72", expected_software=SOFTWARE,
                        expected_firmware=PINS)


class Status(unittest.TestCase):
    def test_fixed_query_and_no_private_fields(self):
        for key in MODELS:
            client, args = fixture(key)
            report = cfx.read_status(client, hall_id=key, **args)
            self.assertEqual(report["status"], "Idle")
            self.assertEqual(report["firmware"], "1.01|2.02|3.03|4.04")
            self.assertEqual(report["software_version"], SOFTWARE)
            self.assertIs(report["hardware_verified"], False)
            for private in ("B-71", "C-72", "example", "DEMO-43"):
                self.assertNotIn(private, str(report))
            client.SendServiceRequest.assert_called_once()
            req = ET.fromstring(client.SendServiceRequest.call_args.args[0])
            self.assertEqual(req.tag, "{%s}Message" % NS)
            self.assertEqual([(v.tag, v.text, len(v), v.attrib) for v in req],
                             [("{%s}RegistrationID" % NS, "DEMO-43", 0, {}),
                              ("{%s}QueryBlocks" % NS, None, 0, {})])

    def test_no_io_for_wrong_identity_or_unsupported_profile(self):
        for change in [dict(expected_firmware=PINS[:2]), dict(expected_firmware=PINS[:3] + ("unknown",)),
                       dict(expected_software="unknown"), dict(exclusive_session=1),
                       dict(host_confirmed_hall_id=MODELS[1]), dict(expected_base="C-72"),
                       dict(expected_block="unknown"), dict(registration_id="x<y"), dict(registration_id="n/a"),
                       dict(registration_id='X"'), dict(registration_id="x\r\n")]:
            client, args = fixture(MODELS[0])
            with self.assertRaises(ValueError):
                cfx.read_status(client, hall_id=MODELS[0], **{**args, **change})
            client.SendServiceRequest.assert_not_called()

    def test_single_binding_and_faults(self):
        for old, new in [(NS, "wrong"), ("B-71", "x"), ("C-72", "x"), ("DEMO-43", "x"),
                         ("<Base>B-71", "<Base>B-72"), ("<Rows>16", "<Rows>8"), ("24", "12"),
                         ("Idle", "Error"), ("Idle", "Quiescent"), ("Idle", "<x>Idle</x>"),
                         ("true", "false"), ("Simulated>false", "Simulated>true"), ("Dual>false", "Dual>true"),
                         ("4.04", "5.04"), ("1.01", "1.02"), ("2.02", "2.03"), ("3.03", "3.04"),
                         ("<LID>4.04</LID>", ""), ("</Status>", "</Status><Status>Idle</Status>"),
                         ("</Blocks>", "<BlockArray/></Blocks>"), ("</Blocks>", "<ErrorArray/></Blocks>"),
                         ("</BlockArray>", "<ErrorArray/></BlockArray>"), (SOFTWARE, "2.2.1.14"),
                         ("<Blocks ", "<!DOCTYPE Blocks><Blocks ")]:
            client, args = fixture(MODELS[0])
            client.SendServiceRequest.return_value = REPLY.replace(old, new)
            with self.subTest(old=old, new=new), self.assertRaises(ProtocolError):
                cfx.read_status(client, hall_id=MODELS[0], **args)
            client.SendServiceRequest.assert_called_once()

    def test_timeout_and_invalid_xml_never_retried(self):
        for raw in (None, b"abc", "<x/>", "x" * 65537, REPLY[:200], TimeoutError(), RuntimeError("DEMO-43")):
            client, args = fixture(MODELS[1])
            client.SendServiceRequest.side_effect = [raw]
            with self.assertRaises(TransportTimeout if isinstance(raw, TimeoutError) else ProtocolError) as exc:
                cfx.read_status(client, hall_id=MODELS[1], **args)
            self.assertNotIn("DEMO-43", str(exc.exception))
            client.SendServiceRequest.assert_called_once()

    def test_no_reconnect_and_no_implicit_start(self):
        for state in ("Running", "Paused", "Lid Open", "Waiting Manual Start"):
            client, args = fixture(MODELS[0])
            client.SendServiceRequest.return_value = REPLY.replace("Idle", state)
            r = cfx.read_status(client, hall_id=MODELS[0], **args)
            self.assertEqual(r["status"], state)
            self.assertNotIn("ready", r)
            client.SendServiceRequest.assert_called_once()
        for connected in ([False], [True, False]):
            client, args = fixture(MODELS[1])
            client.IsConnected.side_effect = connected
            with self.assertRaises(ValueError if not connected[0] else ProtocolError):
                cfx.read_status(client, hall_id=MODELS[1], **args)
            self.assertEqual(client.SendServiceRequest.call_count, int(connected[0]))
