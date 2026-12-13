# Robot SDK status checks

[Readbacks](../drivers/readbacks/robot_status.py) · [Synthetic fixtures](../tests/test_robot_status.py)

These checks depend on a trusted host identifying the exact model and supplying an existing SDK object. They inspect only the indicated state. They do not set up a connection, send transport commands, request a refresh, or control equipment. An external SDK session may have its own activity. The Python type checks guard the expected interface and cannot authenticate the source.

| Entry | Host evidence | What the check establishes |
| --- | --- | --- |
| Franka Robotics Franka Research 3 | An existing Python RobotState object and an independently saved state timestamp in SDK seconds | The snapshot exposes a recognized mode and its time matches the supplied record exactly. |
| Robotiq Hand-E | An existing Robotiq SDK Gripper with a host-confirmed model | The local link enum returned by the SDK has a recognized name and numeric code. A disconnected or faulted reply remains disconnected or faulted. |
| Brooks Automation PreciseFlex linear rail | A PyLabRobot driver with cached configuration and an independent controller serial | The cached controller serial matches and the rail feature references the same configuration as the controller. This identifies a controller record only. |

Every receipt marks both hardware and freshness unverified. A prior snapshot can be stale, a gripper connection enum can come from a simulator, and a controller serial does not identify an individual rail. No serial, timestamp, pose or host exception text is included. Neither the fixtures nor a matching reply establish physical presence or operational readiness.

## Pinned sources

- [Franka interface documentation](https://frankarobotics.github.io/docs/) lists both the FR3 and older robots. At [libfranka e88d08f](https://github.com/frankarobotics/libfranka/blob/e88d08f64cbf842b8f53c0b551963684064038d6/pylibfranka/src/pylibfranka.cpp#L69-L106) the binding defines the duration conversion and recognized modes. [RobotState fields](https://github.com/frankarobotics/libfranka/blob/e88d08f64cbf842b8f53c0b551963684064038d6/pylibfranka/src/pylibfranka.cpp#L320-L322) and [Python exports](https://github.com/frankarobotics/libfranka/blob/e88d08f64cbf842b8f53c0b551963684064038d6/pylibfranka/pylibfranka/__init__.py) define the snapshot contract. The checker consumes an existing snapshot without calling the robot.
- [Robotiq SDK 8e0edd3](https://github.com/robotiq/robotiq-sdk/blob/8e0edd391dec555b1902d925b002f6053a0680bc/grippers/README.md#L6) covers the Hand-E alongside other grippers. The provisional Python API declares [connection_state](https://github.com/robotiq/robotiq-sdk/blob/8e0edd391dec555b1902d925b002f6053a0680bc/grippers/sdk_python/robotiq_grippers/_core.pyi#L260-L268) and the [connection enum](https://github.com/robotiq/robotiq-sdk/blob/8e0edd391dec555b1902d925b002f6053a0680bc/grippers/sdk_python/robotiq_grippers/_core.pyi#L24-L31). Only the local link getter is used. Model confirmation remains independent of the returned state.
- [PyLabRobot 7570815 configuration](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/brooks/precise_flex/driver/configuration.py#L46-L67) defines the controller serial and optional rail configuration. The [driver cache](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/brooks/precise_flex/driver/master.py#L1098-L1103) and [rail feature assignment](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/brooks/precise_flex/driver/master.py#L1248-L1254) justify comparing the cached configuration objects.

## Offline test

From the instrument-twins directory run `python3 -B -I run.py test test_robot_status`. The fixtures emulate the pinned record shapes. No SDK package, physical session or measured trace was exercised.
