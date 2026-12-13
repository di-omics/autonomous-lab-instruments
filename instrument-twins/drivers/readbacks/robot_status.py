"""Read three narrow SDK records. No transport, configuration, refresh or control."""

import math

from core import ProtocolError
from ._identifiers import identified

FR3 = "franka-robotics-franka-research-3"
HAND_E = "robotiq-hand-e"
RAIL = "brooks-automation-preciseflex-linear-rail"

MODELS = {
    FR3: "Host-confirmed FR3. Prior pylibfranka RobotState mode and time consistency only.",
    HAND_E: "Host-confirmed Hand-E. Local Robotiq SDK link status only. No device identification.",
    RAIL: "Host-confirmed PreciseFlex rail. Cached configuration and controller serial match only.",
}

_FRANKA = "pylibfranka._pylibfranka"
_ROBOTIQ = "robotiq_grippers._core"
_BROOKS = "pylabrobot.brooks.precise_flex.driver."
_LINK = {"Disconnected": 0, "Connecting": 1, "Operational": 2, "Faulted": 3}
_MODES = {"Other", "Idle", "Move", "Guiding", "Reflex", "UserStopped", "AutomaticErrorRecovery"}


def _sdk(record, module, *names):
    # Shape/version guard only. Python class names do not authenticate the source.
    if type(record).__module__ != module or type(record).__qualname__ not in names:
        raise ProtocolError("unexpected SDK record")


def _prior_mode(state, expected):
    _sdk(state, _FRANKA, "RobotState")
    mode, duration = state.robot_mode, state.time
    _sdk(mode, _FRANKA, "RobotMode")
    _sdk(duration, _FRANKA, "Duration")
    name = mode.name
    if type(name) is not str or name not in _MODES:
        raise ProtocolError("unrecognized robot mode")
    seconds = duration.to_sec()
    if type(seconds) is not float or seconds != expected:
        raise ProtocolError("state timestamp mismatch")
    return {"source": "sdk_snapshot", "robot_mode": name, "state_time_match": True}


def _link(gripper):
    _sdk(gripper, _ROBOTIQ, "Gripper")
    link = gripper.connection_state()
    _sdk(link, _ROBOTIQ, "ConnectionState")
    name, code = link.name, link.value
    if type(name) is not str or type(code) is not int or _LINK.get(name) != code:
        raise ProtocolError("unrecognized connection state")
    return {"source": "sdk_link", "connection_state": name}


def _rail(driver, expected):
    _sdk(driver, _BROOKS + "master", "PreciseFlexDriver", "PreciseFlex")
    config = driver.configuration
    _sdk(config, _BROOKS + "configuration", "PreciseFlexConfiguration")
    serial = config.controller_serial
    if type(serial) is not str or serial != expected:
        raise ProtocolError("controller serial mismatch")
    rail, feature = config.rail, driver.rail
    _sdk(rail, _BROOKS + "features.rail", "PreciseFlexRailConfiguration")
    _sdk(feature, _BROOKS + "features.rail", "PreciseFlexRail")
    if config.has_rail is not True or feature.configuration is not rail:
        raise ProtocolError("rail configuration absent or inconsistent")
    return {"source": "sdk_cache", "controller_serial_match": True, "rail_configured": True}


def read_status(handle, *, hall_id, host_confirmed_hall_id, expected_controller_serial=None,
                expected_state_time_s=None):
    """Read host-supplied SDK state. Identity and provenance remain host assertions."""
    if (type(hall_id) is not str or hall_id not in MODELS
            or type(host_confirmed_hall_id) is not str or host_confirmed_hall_id != hall_id):
        raise ValueError("host must confirm the exact model")
    if hall_id == RAIL:
        if (type(expected_controller_serial) is not str or not identified(expected_controller_serial)
                or not any(c.isalnum() and c != "0" for c in expected_controller_serial)):
            raise ValueError("supply the independently known controller serial")
    elif expected_controller_serial is not None:
        raise ValueError("controller serial only applies to the rail")
    if hall_id == FR3:
        if (type(expected_state_time_s) is not float or not math.isfinite(expected_state_time_s)
                or expected_state_time_s < 0):
            raise ValueError("supply the prior SDK state timestamp in seconds")
    elif expected_state_time_s is not None:
        raise ValueError("state timestamp only applies to the FR3 snapshot")

    try:
        if hall_id == RAIL:
            result = _rail(handle, expected_controller_serial)
        elif hall_id == HAND_E:
            result = _link(handle)
        else:
            result = _prior_mode(handle, expected_state_time_s)
    except Exception:
        # A vendor exception can include private serials or host paths.
        raise ProtocolError("unavailable or inconsistent robot SDK status") from None
    return dict(result, hall_id=hall_id, identity_source="host",
                freshness_verified=False, hardware_verified=False)
