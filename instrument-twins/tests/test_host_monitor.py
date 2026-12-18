"""Synthetic, host-pinned metadata responses. No transport libraries or equipment."""
import json
from types import SimpleNamespace as Box
import unittest
from unittest.mock import Mock
from core import ProtocolError, TransportTimeout
from drivers.readbacks import host_monitor as m

MODELS = tuple(m.ROUTES)
ROOT = "https://gateway.invalid/"


def fixture(key, fault=False):
    args = dict(host_confirmed_hall_id=key)
    handle = Mock()
    if key == m.SQUID:
        args.update(expected_firmware="1.5")
        handle.is_simulated = False
        handle.firmware_version = (0, 0) if fault else (1, 5)
    elif key in (m.PIO, m.BIOMEK):
        args.update(origin=ROOT)
        handle.base_url = ROOT
        if key == m.PIO:
            args.update(expected_version="1.5")
            path = "unit_api/model"
            data = dict(model_name="other" if fault else "pioreactor_20ml", model_version="1.5")
        else:
            args.update(instrument_name="I5")
            path = "instruments/I5"
            data = {"other" if fault else "I5": dict(state="busy", errors=[])}
        handle.get.return_value = Box(status_code=200, content=json.dumps(data).encode(), url=ROOT+path)
    elif key == m.BIOLECTOR:
        args.update(empty=Box(DESCRIPTOR=Box(full_name="google.protobuf.Empty")))
        handle.GetCoverState.return_value = Box(cover_state=0 if fault else 3,
            DESCRIPTOR=Box(full_name="biolectorxt.api.GetCoverStateResponse"))
    elif key in (m.LC, m.CDS, m.KAHUNA, m.MM):
        args.update(expected="SimState")
        token = "Other" if fault else args["expected"]
        if key == m.MM:
            args.update(label="SimCamera")
            handle.get_device_name.return_value = token
        elif key == m.KAHUNA:
            handle.GetStatus.return_value = Box(ReturnValue=json.dumps(
                dict(Status="Success", Content=token, Error="", StatusCode=0)))
        else:
            handle.status.return_value = token
    elif key == m.WATERS:
        args.update(node="SimNode", system="SimUnit", field="SimField", expected="SimValue")
        handle.GetStatus.return_value = {"SimField": "Other" if fault else "SimValue"}
    else:
        package = {m.LBR: "lbr_fri_idl.msg._lbr_state", m.TX: "industrial_msgs.msg._RobotStatus",
                   m.LD: "om_aiv_msg.msg._status"}[key]
        cls = type(m._TOPICS[key][1], (), {"__module__": package})
        args.update(message_type=cls)
        result = cls()
        if key == m.TX:
            result.error_code = False if fault else 123
            handle.wait_for_message.return_value = result
        else:
            args.update(node=object())
            if key == m.LBR:
                result.connection_quality = 256 if fault else 2
            else:
                result.status = "SimStatus"
            result.extended_status = "SimExtended"
            result.state_of_charge = float("nan") if fault else 55.0
            handle.wait_for_message.return_value = True, result
    return handle, args


def method(handle, key):
    return getattr(handle, {m.PIO:"get", m.BIOMEK:"get", m.LC:"status", m.CDS:"status",
                            m.MM:"get_device_name", m.KAHUNA:"GetStatus", m.BIOLECTOR:"GetCoverState",
                            m.WATERS:"GetStatus"}.get(key, "wait_for_message"))


class HostSessions(unittest.TestCase):
    def test_correct_and_faulty(self):
        for key in MODELS:
            with self.subTest(key=key):
                op = m.ROUTES[key].operation
                handle, args = fixture(key)
                result = op(handle, hall_id=key, **args)
                self.assertEqual(result["hall_id"], key)
                self.assertFalse(result["hardware_verified"])
                handle, args = fixture(key, True)
                with self.assertRaises(ProtocolError):
                    op(handle, hall_id=key, **args)

    def test_host_mismatch_before_io_and_timeout_without_retry(self):
        for key in MODELS:
            with self.subTest(key=key):
                op = m.ROUTES[key].operation
                handle, args = fixture(key)
                with self.assertRaises(ValueError):
                    op(handle, hall_id=key, **dict(args, host_confirmed_hall_id="other"))
                self.assertEqual(handle.mock_calls, [])
                if key != m.SQUID:
                    method(handle, key).side_effect = TimeoutError()
                    with self.assertRaises(TransportTimeout):
                        op(handle, hall_id=key, **args)
                    method(handle, key).assert_called_once()

    def test_wrong_shape_origin_redirect_and_duplicate(self):
        for key in (m.PIO, m.BIOMEK):
            op = m.ROUTES[key].operation
            for field, val in (("url", "https://other.invalid/"), ("status_code", 302),
                               ("content", b'{"id":1,"id":1}'), ("content", b'[]')):
                h, args = fixture(key)
                setattr(h.get.return_value, field, val)
                with self.assertRaises(ProtocolError):
                    op(h, hall_id=key, **args)
                h.get.assert_called_once_with("/unit_api/model" if key == m.PIO else "/instruments/I5",
                                               follow_redirects=False, timeout=5.0)
            h, args = fixture(key)
            h.base_url = "https://unmatched.invalid/"
            with self.assertRaises(ValueError):
                op(h, hall_id=key, **args)
            h.get.assert_not_called()

    def test_no_echo_of_errors_and_no_simulated_controller(self):
        h, args = fixture(m.BIOMEK)
        h.get.return_value.content = b'{"I5":{"state":"error","errors":["private"]}}'
        result = m.read_biomek(h, hall_id=m.BIOMEK, **args)
        self.assertNotIn("private", str(result))
        self.assertEqual(result["error_count"], 1)
        h, args = fixture(m.SQUID)
        h.is_simulated = True
        with self.assertRaises(ProtocolError):
            m.read_squid(h, hall_id=m.SQUID, **args)

    def test_reject_swapped_ros_type_and_topic(self):
        for key in (m.TX, m.LD, m.LBR):
            h, args = fixture(key)
            m.read_telemetry(h, hall_id=key, **args)
            if key == m.TX:
                h.wait_for_message.assert_called_once_with("robot_status", args["message_type"], timeout=5.0)
            else:
                h.wait_for_message.assert_called_once_with(args["message_type"], args["node"],
                    "ldarcl_status" if key == m.LD else "lbr_state", time_to_wait=5.0)
            args["message_type"] = type("Other", (), {})
            with self.assertRaises(ValueError):
                m.read_telemetry(h, hall_id=key, **args)

    def test_no_default_ros_message_or_wrong_package(self):
        h, args = fixture(m.LD)
        msg = h.wait_for_message.return_value[1]
        msg.status = msg.extended_status = ""
        msg.state_of_charge = 0.0
        with self.assertRaises(ProtocolError):
            m.read_telemetry(h, hall_id=m.LD, **args)
        args["message_type"] = type("Status", (), {})
        with self.assertRaises(ValueError):
            m.read_telemetry(h, hall_id=m.LD, **args)

    def test_unknown_tokens_are_not_evidence(self):
        for key in (m.MM, m.LC, m.CDS, m.KAHUNA, m.WATERS):
            h, args = fixture(key)
            args["expected"] = "unknown"
            with self.assertRaises(ValueError):
                m.ROUTES[key].operation(h, hall_id=key, **args)
            self.assertFalse(h.mock_calls)
