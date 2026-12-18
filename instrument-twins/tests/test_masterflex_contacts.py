"""Synthetic motor contact observations. No GPIO library is required."""

from enum import Enum
from itertools import product
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock

from core import ProtocolError, TransportTimeout
from drivers.readbacks.masterflex_contacts import DRIVE, ROUTES, read_contacts

MODELS = tuple(ROUTES)
Value = Enum("Value", ["ACTIVE", "INACTIVE"], module="gpiod.line")
Direction = Enum("Direction", ["INPUT", "OUTPUT"], module="gpiod.line")


def fixture(key, fault=False):
    levels = [Value.ACTIVE, Value.ACTIVE if fault else Value.INACTIVE]
    request = type("LineRequest", (), {"__module__": "gpiod.line_request"})()
    vars(request).update(chip_name="gpiochip99", fd=222, offsets=[12, 8], num_lines=2,
                         get_values=Mock(return_value=levels))
    chip = type("Chip", (), {"__module__": "gpiod.chip"})()
    lines = {n: NS(offset=n, consumer="simulation", used=True, direction=Direction.INPUT, active_low=False)
             for n in (12, 8)}
    vars(chip).update(fd=221, lines=lines, get_info=Mock(return_value=NS(name="gpiochip99")),
                      get_line_info=Mock(side_effect=lines.__getitem__))
    return request, dict(host_confirmed_hall_id=key, chip=chip, chip_name="gpiochip99", consumer="simulation",
                         offsets=(12, 8), active_low=(False, False), isolated_input_mirror=True,
                         confirmed_running_pattern=(True, False))


def check(handle, args):
    return read_contacts(handle, hall_id=DRIVE, **args)


class MotorContactTests(unittest.TestCase):
    def test_complementary_observations(self):
        for first, second, positive in product(Value, Value, (True, False)):
            request, args = fixture(DRIVE)
            args["confirmed_running_pattern"] = (positive, not positive)
            request.get_values.return_value = [first, second]
            if first == second:
                with self.assertRaises(ProtocolError):
                    check(request, args)
            else:
                result = check(request, args)
                self.assertIs(result["running_pattern_observed"], (first == Value.ACTIVE) == positive)
                self.assertIs(result["hardware_verified"], False)
                self.assertNotIn("ready", result)
                self.assertNotIn("flow", result)
                self.assertNotIn("gpiochip", str(result))
            request.get_values.assert_called_once_with([12, 8])

    def test_refuse_another_drive_or_unpinned_pair(self):
        request, args = fixture(DRIVE)
        for change in (dict(host_confirmed_hall_id="cole-parmer-masterflex-l-s-07551-20"),
                       dict(isolated_input_mirror=1), dict(chip_name="gpiochip1"), dict(consumer="other"),
                       dict(offsets=(8, 12)), dict(offsets=(12, 12)), dict(offsets=(True, 1)),
                       dict(confirmed_running_pattern=(True, True)), dict(confirmed_running_pattern=(1, 0)),
                       dict(active_low=(True, False)), dict(active_low=(False,))):
            with self.assertRaises(ValueError):
                check(request, dict(args, **change))
        request.get_values.assert_not_called()

    def test_preflight_must_find_only_the_expected_inputs(self):
        for field, value in (("used", False), ("direction", Direction.OUTPUT), ("active_low", True),
                             ("consumer", "other"), ("offset", 1)):
            request, args = fixture(DRIVE)
            setattr(args["chip"].lines[8], field, value)
            with self.assertRaises(ValueError):
                check(request, args)
            request.get_values.assert_not_called()

    def test_malformed_or_rebound_observation(self):
        for response in ([True, False], [Value.ACTIVE], ["ACTIVE", "INACTIVE"], None, TimeoutError(), OSError()):
            request, args = fixture(DRIVE)
            if isinstance(response, Exception):
                request.get_values.side_effect = response
            else:
                request.get_values.return_value = response
            with self.assertRaises(TransportTimeout if isinstance(response, TimeoutError) else ProtocolError):
                check(request, args)
            request.get_values.assert_called_once()
        request, args = fixture(DRIVE)

        def changed(_):
            request.fd += 1
            return [Value.ACTIVE, Value.INACTIVE]

        request.get_values.side_effect = changed
        with self.assertRaises(ProtocolError):
            check(request, args)
