import json
import unittest

from expansion.biophysics import CHANNELS, PROFILES, SCENARIOS, decide, simulate


class BiophysicsReadbackTests(unittest.TestCase):
    def test_manifest_identity_and_evidence(self):
        self.assertEqual(len(PROFILES), len({p["id"] for p in PROFILES}))
        for p in PROFILES:
            with self.subTest(model=p["id"]):
                self.assertTrue(p["source_url"].startswith("https://"))
                self.assertGreaterEqual(p["read_positions"], 1)
                self.assertEqual(p["api_status"] == "documented", bool(p["api_url"]))
                if p["api_kind"] == "data_export":
                    self.assertIn("export", p["api_scope"])

    def test_all_profile_scenarios_and_serialization(self):
        for p in PROFILES:
            for scenario, expected in SCENARIOS[p["family"]].items():
                with self.subTest(model=p["id"], scenario=scenario):
                    for seed in [0, 37, 294, 7001]:
                        data = simulate(p, scenario, seed)
                        recovered = json.loads(json.dumps(data, allow_nan=False))
                        self.assertEqual(decide(p, recovered), expected)
                        self.assertEqual(set(data), {"model_id", "position", "samples"})

    def test_seed_replay_and_variation(self):
        for p in PROFILES:
            with self.subTest(model=p["id"]):
                read = simulate(p, "reference_control", 27)
                self.assertEqual(read, simulate(p, "reference_control", 27))
                self.assertNotEqual(read["samples"], simulate(p, "reference_control", 28)["samples"])

    def test_invalid_address_or_data_is_held(self):
        for p in PROFILES:
            channel = CHANNELS[p["family"]][0]
            good = simulate(p, "reference_control", 9)
            for patch in [{"position": 0}, {"position": True}, {"model_id": "mismatched"},
                          {"position": p["read_positions"] + 1}, {"samples": {channel: None}}]:
                self.assertEqual(decide(p, {**good, **patch}), "hold")
            for value in [float("inf"), float("nan"), None, True, 10**900]:
                good["samples"][channel][30] = value
                self.assertEqual(decide(p, good), "hold")

    def test_binding_blank_subtraction_and_dsf_common_scale(self):
        for p in PROFILES:
            good = simulate(p, "reference_control", 42)
            samples = good["samples"]
            if p["family"] in ("spr", "bli"):
                for channel in ("response", "blank"):
                    samples[channel] = [v + 1.0 for v in samples[channel]]
            elif p["family"] == "nanodsf":
                for channel in ("f330", "f350"):
                    samples[channel] = [2.0 * v for v in samples[channel]]
            else:
                continue
            self.assertEqual(decide(p, good), "accept")

    def test_unknown_scenarios_are_rejected(self):
        with self.assertRaises(ValueError):
            simulate(PROFILES[0], "missing", 10)


class InsightExportTests(unittest.TestCase):
    def test_documented_read_request_and_raw_response(self):
        from unittest.mock import patch
        from expansion.biophysics.insight import read_run_response

        with patch("expansion.biophysics.insight.http.client.HTTPSConnection") as constructor:
            connection = constructor.return_value
            response = connection.getresponse.return_value
            response.status = 200
            # The fixture keys belong to the caller's DTO. The adapter
            # preserves the envelope without inventing vendor field names.
            dto = {"fixture_lookup": ["Root", "folder", "example"]}
            response.read.return_value = b'{"fixture_status":"in_band_error"}'
            self.assertEqual(read_run_response("https://server.test:50000/api/", "eA==", dto),
                             {"fixture_status": "in_band_error"})
            constructor.assert_called_once_with("server.test", port=50000, timeout=30)
            args, kwargs = connection.request.call_args
            self.assertEqual(args, ("POST", "/api/v1/Results/Run"))
            self.assertEqual(json.loads(kwargs["body"]), dto)
            self.assertEqual(kwargs["headers"]["Authorization"], "Basic eA==")
            connection.close.assert_called_once()

    def test_rejects_redirect_and_malformed_response(self):
        from unittest.mock import patch
        from expansion.biophysics.insight import read_run_response

        for status, body, error in ((302, b"", RuntimeError), (403, b"", RuntimeError),
                                    (200, b"[]", ValueError), (200, b"", ValueError)):
            with self.subTest(status=status, body=body):
                with patch("expansion.biophysics.insight.http.client.HTTPSConnection") as constructor:
                    connection = constructor.return_value
                    response = connection.getresponse.return_value
                    response.status, response.read.return_value = status, body
                    with self.assertRaises(error):
                        read_run_response("https://server.test/api", "eA==", {"fixture": 1})
                    connection.close.assert_called_once()

    def test_invalid_url_token_or_dto_rejected_locally(self):
        from unittest.mock import patch
        from expansion.biophysics.insight import read_run_response

        with patch("expansion.biophysics.insight.http.client.HTTPSConnection") as constructor:
            for url, token, dto in [
                ("http://server.test", "eA==", {"fixture": 1}),
                ("https://user:secret@server.test", "eA==", {"fixture": 1}),
                ("https://server.test", "line\nbreak", {"fixture": 1}),
                ("https://server.test", "eA==", {}),
            ]:
                with self.assertRaises(ValueError):
                    read_run_response(url, token, dto)
            constructor.assert_not_called()
