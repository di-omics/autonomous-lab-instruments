"""Test the cloud request and simulated stale, wrong-device and offline reports."""

import json
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from core import DeviceError, ProtocolError, make_scenario, play_episode
from drivers.yolink_ys8003 import Backend, Cloud, METHOD, URL
from envs.yolink_ys8003 import ENV
from twins.yolink_ys8003 import CLOCK_EPOCH, SENSOR_ID, TWIN


class YoLinkTests(unittest.TestCase):
    def test_host_cloud_request_uses_the_documented_read_and_does_not_follow_redirects(self):
        twin = TWIN()
        twin.reset({}, 0)
        _, packet = twin.call(METHOD, targetDevice=SENSOR_ID)
        with patch("drivers.yolink_ys8003.build_opener") as build:
            opener = build.return_value
            response = opener.open.return_value.__enter__.return_value
            response.read.return_value = json.dumps(packet).encode()
            http = Cloud("test-access", "test-device")
            result = Backend(http, device_id=SENSOR_ID, now=lambda: CLOCK_EPOCH).read()
            self.assertEqual(result["temperature_c"], 21.5)
            self.assertEqual(result["relative_humidity_pct"], 43.0)
            self.assertTrue(result["reported_at"].endswith("+00:00"))
            request = opener.open.call_args.args[0]
            self.assertEqual(request.get_method(), "POST")
            self.assertEqual(request.full_url, URL)
            self.assertEqual(request.get_header("Authorization"), "Bearer test-access")
            self.assertEqual(json.loads(request.data), {
                "method": METHOD, "targetDevice": SENSOR_ID, "token": "test-device",
            })
            redirect = build.call_args.args[0]
            self.assertIsNone(redirect.redirect_request(None, None, 307, "", {}, "https://example.com"))
            with self.assertRaises(ProtocolError):
                http.call("THSensor.setState", targetDevice=SENSOR_ID)
            opener.open.assert_called_once()

    def test_http_refusal_returns_status_without_credentials(self):
        with patch("drivers.yolink_ys8003.build_opener") as build:
            build.return_value.open.side_effect = HTTPError(
                URL, 403, "secret text", {}, None,
            )
            with self.assertRaises(DeviceError) as err:
                Cloud("test-access", "test-device").call(METHOD, targetDevice=SENSOR_ID)
            self.assertEqual(err.exception.code, 403)
            self.assertNotIn("secret text", str(err.exception))

    def test_report_fields_and_ranges(self):
        for key, value in (("temperature", True), ("humidity", -1),
                           ("humidity", float("nan")), ("temperature", "21.5")):
            with self.subTest(key=key, value=value):
                twin = TWIN()
                twin.reset({}, 0)
                _, packet = twin.call(METHOD, targetDevice=SENSOR_ID)
                packet["data"]["state"][key] = value
                transport = Mock()
                transport.call.return_value = packet
                with self.assertRaises(ProtocolError):
                    Backend(transport, device_id=SENSOR_ID, now=lambda: CLOCK_EPOCH).read()

    def test_rejects_tzless_timestamp(self):
        twin = TWIN()
        twin.reset({}, 0)
        _, packet = twin.call(METHOD, targetDevice=SENSOR_ID)
        packet["data"]["reportAt"] = "2026-12-12T16:00:00"
        transport = Mock()
        transport.call.return_value = packet
        with self.assertRaises(ProtocolError):
            Backend(transport, device_id=SENSOR_ID, now=lambda: CLOCK_EPOCH).read()

    def test_ordinary_and_withheld_cases_grade_against_the_report(self):
        env = ENV()
        policies = env.make_policies()
        for split, families in env.families.items():
            for family in families:
                with self.subTest(split=split, family=family):
                    scenario = make_scenario(env, split, family, 0)
                    expected = "pass" if scenario.resolvable else "justified_hold"
                    self.assertEqual(play_episode(env, policies["scripted"], scenario)["outcome"], expected)
                    self.assertFalse(play_episode(env, policies["always_hold"], scenario)["resolved_correctly"])
