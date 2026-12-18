"""Only for isolated simulators and test doubles."""

from robotics.core import Step
from robotics.twins import Monitor


def exercise(port, end, *, key="test", seconds=1.0):
    host = Monitor(port.profile)
    arm = host.drive(port)
    arm.poll()
    start = arm.poll()
    host.ticket = Step(key, start, end, host.clock.now() + 10, seconds)
    return arm.execute(host.ticket)
