"""Synthetic XML fixtures for the passive SevenExcellence capture decoder."""

import hashlib
import unittest
from datetime import datetime, timezone

from core import ProtocolError
from drivers.readbacks import binding_for, export_for
from drivers.readbacks.sevenexcellence import HALL_ID, read_result


_CLOCK = datetime(2026, 12, 12, 8, 10, 4)
_XML = b"""<Packet><ResultMessage>
<groupid>MeasType1:A</groupid>
<result><ResultPh>
<timeStamp>2026-12-12 08:10:04</timeStamp>
<rawTemperature>21.400</rawTemperature>
<rawValue>-0.043</rawValue>
<resultValue>7.0500</resultValue>
</ResultPh></result></ResultMessage></Packet>"""


def read(payload=_XML, **kwargs):
    args = dict(hall_id=HALL_ID, host_confirmed_hall_id=HALL_ID,
                expected_local_time=_CLOCK, expected_group="MeasType1:A")
    args.update(kwargs)
    return read_result(payload, **args)


class SevenExcellenceTests(unittest.TestCase):
    def test_registry_binds_the_model_but_requires_host_confirmation(self):
        device = binding_for(HALL_ID)
        self.assertEqual(device.kind, "sdk_readback")
        binding = export_for(HALL_ID)
        self.assertIsNot(binding, device)
        self.assertIs(binding.source_function, read_result)
        with self.assertRaises(TypeError):
            device.operation(_XML, host_confirmed_hall_id=HALL_ID,
                             expected_local_time=_CLOCK, expected_group="MeasType1:A")
        self.assertEqual(binding.kind, "captured_result")
        args = dict(expected_local_time=_CLOCK, expected_group="MeasType1:A")
        self.assertEqual(binding.operation(_XML, host_confirmed_hall_id=HALL_ID, **args), read())
        with self.assertRaises(ValueError):
            binding.operation(_XML, host_confirmed_hall_id="different", **args)

    def test_exact_capture_preserves_decimal_text_and_host_identity(self):
        record = read()
        self.assertEqual(record["quantity"], "ph")
        self.assertEqual(record["result_value"], "7.0500")
        self.assertEqual(record["raw_value"], "-0.043")
        self.assertEqual(record["raw_temperature"], "21.400")
        self.assertEqual(record["captured_sha256"], hashlib.sha256(_XML).hexdigest())
        self.assertEqual(record["identity_source"], "host")
        self.assertFalse(record["hardware_verified"])

    def test_group_selects_result_element(self):
        for group, tag, quantity in (("MeasType2:1", b"ResultPh", "orp"),
                                     ("MeasType3", b"ResultCnd", "conductivity")):
            data = _XML.replace(b"MeasType1:A", group.encode()).replace(b"ResultPh", tag)
            self.assertEqual(read(data, expected_group=group)["quantity"], quantity)
        with self.assertRaises(ProtocolError):
            read(_XML.replace(b"ResultPh", b"ResultCnd"))

    def test_host_binding_is_mandatory(self):
        for overrides in ({"hall_id": "S470"}, {"host_confirmed_hall_id": None},
                          {"expected_group": "TIMESTAMPS"}, {"expected_group": "MeasType4"},
                          {"expected_local_time": _CLOCK.replace(microsecond=1)},
                          {"expected_local_time": _CLOCK.replace(tzinfo=timezone.utc)}):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                read(**overrides)
        for overrides in ({"expected_group": "MeasType1:B"}, {"expected_group": "MeasType1"},
                          {"expected_local_time": _CLOCK.replace(second=5)}):
            with self.subTest(overrides=overrides), self.assertRaises(ProtocolError):
                read(**overrides)

    def test_rejects_ambiguous_or_incomplete_telegrams(self):
        for old, replacement in (
            (b"</Packet>", b"<EndOfMethod/></Packet>"),
            (b"</Packet>", b"<ResultMessage/></Packet>"),
            (b"MeasType1:A", b"TIMESTAMPS"),
            (b"</result>", b"<ResultPh/></result>"),
            (b"</ResultPh>", b"<resultValue>8</resultValue></ResultPh>"),
            (b"21.400", b"NaN"), (b"-0.043", b"1e9999"), (b"7.0500", b"<v>7</v>"),
            (b"7.0500", b""), (b"08:10:04", b"08:10:04.0"),
        ):
            with self.subTest(replacement=replacement), self.assertRaises(ProtocolError):
                read(_XML.replace(old, replacement))

    def test_rejects_unsafe_or_malformed_inputs(self):
        for bad in (None, b"", b" " * 65537, _XML[:-2], _XML + b"\xff",
                    _XML.decode().encode("utf-16"), b"<!DOCTYPE Packet>" + _XML,
                    b'<!DOCTYPE Packet [<!ENTITY a "x">]>' + _XML):
            with self.assertRaises(ProtocolError):
                read(bad)
