"""Synthetic overhead camera, exclusively for testing the pre-insertion gate."""

import json
import math
import unittest
from types import SimpleNamespace

import numpy as np

from robotics.bench import Cell, evidence
from robotics.core import Hold
from robotics.transfer import PLATE, Capture

SHAPE = (460, 640)
PITCH = 0.00025


def render(dx=0.0, dy=0.0, yaw=0.0, *, covered=False, wrong=False):
    """A top-down silhouette with a left-hand identity mark in an ideal calibrated frame."""
    y, x = np.indices(SHAPE)
    x = (x - SHAPE[1] / 2) * PITCH - dx
    y = (y - SHAPE[0] / 2) * PITCH - dy
    a, b = math.cos(yaw), math.sin(yaw)
    u, v = a * x + b * y, -b * x + a * y
    mask = (abs(u) <= PLATE[0] / 2) & (abs(v) <= PLATE[1] / 2)
    raster = np.zeros(SHAPE, dtype=np.uint8)
    raster[mask] = 90
    raster[mask & (u < -0.045) & (u > -0.055) & (abs(v) < 0.005)] = 180 if wrong else 255
    if covered:
        raster[:160] = 0
    return raster.tobytes()


def segment(data, digest):
    """A deterministic detector for this silhouette only. No learned model or network."""
    raster = np.frombuffer(data, dtype=np.uint8).reshape(SHAPE)
    y, x = np.nonzero(raster)
    dx = (x.mean() - SHAPE[1] / 2) * PITCH
    dy = (y.mean() - SHAPE[0] / 2) * PITCH
    _, axes = np.linalg.eigh(np.cov(x, y))
    direction = axes[:, 1]
    if direction[0] < 0:
        direction = -direction
    yaw = math.atan2(direction[1], direction[0])
    _, mark = np.nonzero(raster == 255)
    recognized = mark.size > 1200 and mark.mean() < x.mean()
    area = x.size * PITCH**2
    return json.dumps(
        dict(
            sha256=digest,
            item="mock-1" if recognized else "unknown",
            at="tool",
            visible=abs(area - math.prod(PLATE)) < 0.0001,
            dx_m=dx,
            dy_m=dy,
            yaw_rad=yaw,
            uncertainty_m=PITCH,
            confidence=0.99,
        )
    )


class Camera(unittest.TestCase):
    def test_preinsert(self):
        for kw, expected in (
            ({}, None),
            ({"dx": 0.00025}, None),
            ({"dy": -0.00025}, None),
            ({"dx": 0.001}, "alignment"),
            ({"yaw": 0.014}, "alignment"),
            ({"yaw": math.pi}, "vision-identity"),
            ({"covered": True}, "vision-identity"),
            ({"wrong": True}, "vision-identity"),
        ):
            with self.subTest(settings=kw):
                cell = Cell("yam", "inlet")
                for _ in range(4):
                    cell.advance()
                _, sensor = evidence(cell.transfer, cell.clock, 5)
                capture = Capture(
                    cell.transfer.ticket, "sim-frame-1", 5, cell.clock.now(), render(**kw)
                )
                detector = SimpleNamespace(
                    identity=lambda: ("fixture", "fixture-v1"), detect=segment
                )
                actual = None
                try:
                    cell.transfer.advance_image(capture, sensor, detector)
                except Hold as exc:
                    actual = str(exc)
                self.assertEqual(actual, expected)
                self.assertEqual(cell.port.writes, 4 if expected else 5)


if __name__ == "__main__":
    unittest.main()
