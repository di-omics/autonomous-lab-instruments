"""Test ticket binding, independent support and every pre-release condition."""

import unittest
from dataclasses import replace
from unittest.mock import Mock

from robotics.bench import TRANSFER_MODELS, Cell, edit, evidence, matrix
from robotics.core import JOINT_ONLY, YAM_DOF, Hold
from robotics.transfer import PHASES, Capture, Transfer


class TransferTests(unittest.TestCase):
    def at(self, phase, task="inlet"):
        cell = Cell("yam", task)
        while cell.transfer.phase != phase:
            cell.advance()
        return cell

    def test_matrix(self):
        rows = list(matrix())
        self.assertEqual(len(rows), 594)
        self.assertEqual(sum(r["status"] == "complete" for r in rows), 54)
        for r in rows:
            self.assertEqual(r["writes"], min(len(r["trace"]), 7))
            if r["case"] == "seat_missing":
                self.assertEqual(r["writes"], 5)
                self.assertNotEqual(r["custody"], "nest")

    def test_all_relay_pairs(self):
        for first in TRANSFER_MODELS:
            for second in TRANSFER_MODELS:
                with self.subTest(first=first, second=second):

                    def tool(model):
                        return (
                            None
                            if model in YAM_DOF or model.startswith(("pf", "xarm"))
                            else "2f_140"
                        )

                    a = Cell(first, tool=tool(first))
                    self.assertEqual(a.run(), "nest")
                    b = Cell(second, "inlet", tool=tool(second), preceding=a)
                    self.assertEqual(b.run(), "mock-inlet")
                    with self.assertRaisesRegex(Hold, "handoff-unproven"):
                        Cell("yam", "inlet", preceding=a)

    def test_never_start_second_arm_on_partial_handoff(self):
        for phase in PHASES:
            cell = self.at(phase, "handoff")
            with self.assertRaisesRegex(Hold, "handoff-unproven"):
                Cell("xarm7", "inlet", preceding=cell)

    def test_joint_only_never_counts_as_transfer(self):
        self.assertEqual(len(TRANSFER_MODELS), 18)
        for arm in JOINT_ONLY:
            for tool in (None, "2f_140"):
                with self.assertRaisesRegex(Hold, "joint-only"):
                    Cell(arm, tool=tool)

    def test_invalid_or_impossible_tool_fits(self):
        for model, tool in (
            ("ur5e", None),
            ("fr3", None),
            ("ur12e", "2f_85"),
            ("gofa", "hand_e_c10"),
            ("ur3e", "hand_e"),
        ):
            with self.assertRaises(Hold):
                Cell(model, "inlet", tool=tool)
        self.assertEqual(Cell("fr3", "weigh").run(), "balance")

    def test_sensor_proof_before_release(self):
        for key, val in (
            ("source_empty", False),
            ("target_empty", True),
            ("supported", False),
            ("retained", False),
            ("clear", False),
            ("clear", 1),
            ("item", "other"),
            ("contact_n", float("nan")),
            ("contact_n", 1.01),
        ):
            cell = self.at("release")
            with self.assertRaises(Hold):
                cell.advance(lambda f, s, key=key, val=val: (f, replace(s, **{key: val})))
            self.assertEqual(cell.port.writes, 5)
            self.assertLess(cell.port.pose.gap, 0.096)
            with self.assertRaisesRegex(Hold, "closed"):
                cell.advance()

    def test_prediction_has_no_command_channel(self):
        for bad in (
            {"confidence": True},
            {"yaw_rad": float("nan")},
            {"command": "go"},
            {"visible": 1},
            {"confidence": 0.949},
            {"at": "target"},
            {"sha256": "0" * 64},
            {"yaw_rad": 0.014},
            {"dx_m": 0.0007},
            {"uncertainty_m": -0.1},
        ):
            cell = self.at("insert")
            with self.assertRaises(Hold):
                cell.advance(lambda f, s, bad=bad: (edit(f, **bad), s))
            self.assertEqual(cell.port.writes, 4)
        cell = self.at("insert")
        cell.advance(lambda f, s: (edit(f, yaw_rad=0.005), s))
        self.assertEqual(cell.transfer.phase, "release")

    def test_provider_contract_is_the_same_for_all_fixtures(self):
        for provider in ("astra", "fable", "dream", "fixture"):
            cell = Cell("xarm6", provider=provider)
            cell.advance()
            with self.assertRaisesRegex(Hold, "vision-pin"):
                cell.advance(lambda f, s: (replace(f, revision="unapproved"), s))

    def camera(self, provider="astra"):
        cell = Cell("xarm7", "inlet", provider=provider)
        frame, sensors = evidence(cell.transfer, cell.clock, 1)
        capture = Capture(
            frame.ticket, frame.calibration, frame.sequence, frame.captured, frame.ticket.encode()
        )
        detector = Mock()
        detector.identity.return_value = (frame.provider, frame.revision)
        detector.detect.return_value = frame.prediction
        return cell, capture, sensors, detector

    def test_vision_checks_revision_on_both_sides_of_inference(self):
        for provider in ("astra", "fable", "dream"):
            cell, capture, sensors, detector = self.camera(provider)
            cell.transfer.advance_image(capture, sensors, detector)
            self.assertEqual(detector.identity.call_count, 2)
            self.assertEqual(cell.port.writes, 1)
            self.assertEqual(detector.detect.call_count, 1)
            self.assertEqual(len(detector.detect.call_args.args), 2)
            self.assertIs(detector.detect.call_args.args[0], capture.image)
            cell, capture, sensors, detector = self.camera(provider)
            detector.identity.side_effect = [(provider, "fixture-v1"), (provider, "v2")]
            with self.assertRaisesRegex(Hold, "vision-pin"):
                cell.transfer.advance_image(capture, sensors, detector)
            self.assertEqual(cell.port.writes, 0)
            with self.assertRaisesRegex(Hold, "closed"):
                cell.advance()

    def test_invalid_request_never_invokes_detector(self):
        for bad in ("identity", "calibration", "stale", "ticket", "interlock", "payload"):
            cell, capture, sensors, detector = self.camera()
            if bad == "identity":
                detector.identity.return_value = ("fable", "fixture-v1")
            elif bad == "calibration":
                capture = replace(capture, calibration="wrong-camera")
            elif bad == "stale":
                cell.clock.sleep(0.21)
            elif bad == "ticket":
                capture = replace(capture, ticket="other")
            elif bad == "interlock":
                sensors = replace(sensors, clear=False)
            else:
                capture = replace(capture, image=b"")
            with self.assertRaises(Hold):
                cell.transfer.advance_image(capture, sensors, detector)
            detector.detect.assert_not_called()
            self.assertEqual(cell.port.writes, 0)

    def test_detector_delay_failure_and_repeat(self):
        cell, capture, sensors, detector = self.camera()
        detector.detect.side_effect = TimeoutError("private detail")
        with self.assertRaisesRegex(Hold, "^vision-unavailable$") as caught:
            cell.transfer.advance_image(capture, sensors, detector)
        self.assertIsNone(caught.exception.__context__)
        self.assertEqual(cell.port.writes, 0)
        cell, capture, sensors, detector = self.camera()

        def slow(*args):
            cell.clock.sleep(0.21)
            return detector.detect.return_value

        detector.detect.side_effect = slow
        with self.assertRaisesRegex(Hold, "stale-evidence"):
            cell.transfer.advance_image(capture, sensors, detector)
        self.assertEqual(cell.port.writes, 0)
        cell, capture, sensors, detector = self.camera()
        cell.transfer.advance_image(capture, sensors, detector)
        frame, sensors = evidence(cell.transfer, cell.clock, 2)
        repeat = replace(capture, ticket=frame.ticket, sequence=2, captured=frame.captured)
        with self.assertRaisesRegex(Hold, "reused-frame"):
            cell.transfer.advance_image(repeat, sensors, detector)
        self.assertEqual(cell.port.writes, 1)
        self.assertEqual(detector.detect.call_count, 1)

    def test_wrong_ticket_reused_frame_and_json(self):
        for mutation in (
            lambda f, s: (replace(f, ticket="other"), s),
            lambda f, s: (f, replace(s, ticket="other")),
            lambda f, s: (replace(f, prediction="no"), s),
            lambda f, s: (replace(f, prediction='{"item":"x","item":"y"}'), s),
            lambda f, s: (replace(f, calibration="old"), s),
            lambda f, s: (replace(f, captured=f.captured - 0.09), s),
            lambda f, s: (replace(f, captured=f.captured + 0.1), s),
            lambda f, s: (f, replace(s, sequence=0)),
        ):
            with self.assertRaises(Hold):
                self.at("insert").advance(mutation)
        cell = Cell("yam")
        f, s = evidence(cell.transfer, cell.clock, 1)
        cell.transfer.advance(f, s)
        with self.assertRaisesRegex(Hold, "reused-frame"):
            cell.advance(
                lambda new, s: (
                    replace(edit(new, sha256=f.digest), digest=f.digest, sequence=2),
                    replace(s, sequence=2),
                )
            )

    def test_prediction_expires_inside_permission_callback(self):
        cell = self.at("release")

        def delayed(*args):
            cell.clock.sleep(0.16)
            return True

        cell.arm._approve = delayed
        with self.assertRaisesRegex(Hold, "evidence-expired"):
            cell.advance(lambda f, s: (replace(f, captured=f.captured - 0.048), s))
        self.assertEqual(cell.port.writes, 5)

    def test_ambiguous_outcome(self):
        cell = self.at("release")
        cell.port.fault = "lost"
        with self.assertRaises(Hold):
            cell.advance()
        self.assertEqual(cell.transfer.custody, "unresolved")
        self.assertEqual(cell.host.stops, 1)

    def test_invalid_late_segment_rejected_before_first_motion(self):
        cell = Cell("yam")
        job = cell.transfer.job
        bad = replace(job, route=replace(job.route, clear=(9.0,) * 6))
        with self.assertRaises(Hold):
            Transfer(bad, cell.arm, clock=cell.clock.now)
        self.assertEqual(cell.port.writes, 0)

    def test_balance_tare_stability_and_amount(self):
        for phase, values in (
            ("approach", (0.1,) * 3),
            ("confirm", (0,) * 3),
            ("confirm", (10, 10, 10.018)),
            ("confirm", (10, float("nan"), 10)),
        ):
            cell = self.at(phase, "weigh")

            def corrupt(f, s, values=values):
                weights = tuple((a[0], v) for a, v in zip(s.balance_g, values))
                return f, replace(s, balance_g=weights)

            with self.assertRaises(Hold):
                cell.advance(corrupt)
        cell = self.at("confirm", "weigh")
        with self.assertRaises(Hold):
            cell.advance(lambda f, s: (f, replace(s, balance_g=s.balance_g[:1] * 3)))
