# OpenRSI Autolab robotics · work in progress

These Python backends translate an approved segment into SDK calls and check the resulting joint and tool position. All examples and tests use synthetic data. No physical robot, gripper, instrument or safety function has been qualified. There is no connection, power-on, enabling, homing, firmware update or automatic fault recovery in this package.

## Try an offline move

Run from the repository root with Python 3.9 or newer. The basic tests and this example need only the standard library.

```sh
python3 -B -m unittest discover -s robotics/tests -t .
python3 -B - <<'PY'
from dataclasses import replace
from robotics.core import Step
from robotics.twins import Monitor, Twin

twin = Twin("yam")
clock = Monitor(twin.profile)
arm = clock.drive(twin)
arm.poll()
start = arm.poll()
goal = replace(start, q=(0.02, *start.q[1:]))
clock.ticket = Step("one", start, goal, clock.clock.now()+5)
print(arm.execute(clock.ticket))
PY
```

[Core](core.py) · [SDK adapters](ports.py) · [offline checks](tests) · [CI and software versions](../.github/workflows/robotics.yml)

## Scope of the evidence

The 12 profiles use six families of SDK calls. A profile is a configuration of a shared adapter. This count includes UR5e alongside the 11 configurations in the arm viewer. It overlaps the instrument inventory. Do not add it to a count of unique devices.

| Profiles | Command and feedback | What the optional tests exercise |
| --- | --- | --- |
| I2RT YAM | Six joint positions and one normalized linear gripper channel. The host must supply a checked mapping between the two endpoints in metres. | [I2RT SimRobot](https://github.com/i2rt-robotics/i2rt/blob/efd1e43186abfc5a9659d8d50823dbc900198447/i2rt/robots/sim_robot.py) with MuJoCo, position commands and frozen feedback. Its position command directly sets simulated state. |
| UFACTORY xArm 5, 6, 7 | Stationary state, zero errors and warnings, joint group in radians, optional BIO G2 jaws and separate track in whole mm | [Python SDK](https://github.com/xArm-Developer/xArm-Python-SDK/blob/2b49c2180b885971badeed6f0f24675033eeac7c/xarm/wrapper/xarm_api.py) 1.18.4, 1.18.12 and 1.18.16. Real Python joint translation with a fake controller, simulated synchronization and completion. Accessory doubles beneath the public wrapper. |
| PF400 extended and standard | Named lift, shoulder, elbow and wrist, calibrated jaw width and optional rail | [PyLabRobot simulator](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/brooks/precise_flex/driver/simulator.py) for the 400 mm extended configuration. Standard reach and rail use a double. |
| Franka FR3 | Idle and error checks, JointMotion and optional Hand width | [franky-control](https://github.com/TimSchneider42/franky/tree/b999fd036f83060475b5758384860224060fe0c7) 2.1.0. Separate Linux [franky-sim](https://github.com/TimSchneider42/franky-sim) joint test. Hand uses a double. Check the Linux job before counting that simulation. |
| ABB GoFa | Peer and sequence checks on EGM feedback, motors and program state, joint targets in degrees | [abb-robot-client](https://abb-robot-client.readthedocs.io/en/latest/abb_robot_client/api/egm.html) 0.4.0 decodes and encodes messages in memory. Synthetic feedback follows targets. No RobotStudio, RAPID program or controller timing test. |
| UR3e, UR5e, UR7e, UR12e | Paired receive/control sessions, stationary sample, controller limits and blocking moveJ | [ur_rtde](https://sdurobotics.gitlab.io/ur_rtde/pages/examples/basic_motion/basic_move.html) 1.6.6 checks native method availability. Only doubles exercise control flow. No URSim session or confirmed model compatibility. |

For each installed optional package, run `python3 -B -m robotics.tests.sdk_checks NAME` with `yam`, `pf400`, `xarm`, `abb`, `fr3` or `ur`. Missing dependencies fail these checks explicitly. The workflow shows the required source revisions and isolated paths. The PyPI release of PyLabRobot used elsewhere in this repository does not supply this PF400 simulator. The FR3 test connects exclusively to a simulation server on loopback. No user-supplied host is accepted.

## Integration contract

1. The commissioning host owns the SDK handles and exclusively binds each to a verified controller, arm, tool, software revision and calibration. Use the independent identity readers in the instrument inventory where applicable. Bind the UR receive and control channels to the same unit. The profile uses opaque labels. Never put serials, addresses or private calibration files here.
2. Supply an immutable `Profile` with reviewed limits, a matching adapter and three host callbacks to `Drive`. The host must independently verify every version, status and source. `observe()` returns a `Witness` with the identity, strictly increasing acquisition sequence, monotonic capture time and a health decision. Restamping a cached sample is invalid. Python objects cannot authenticate a physical source. A new revision requires independent review and a newly pinned session.
3. `approve(profile, step, witness)` must check the exact start and end, a collision-checked path, tool and payload limits, interlocks, exclusive ownership and a single-use lease that survives a restart. Deny on any missing check. `stop()` requests a separate supervised stop. The host must enforce watchdogs and stop on link loss, including while a blocking SDK call is outstanding. An elapsed-time check after return cannot interrupt a blocked call. The test Monitor, fixtures and bounds are exclusively for simulation.
4. Two fresh matching readings allow a new check. The drive checks again before dispatch and twice after. Only one channel can change per segment. Poses use radians and metres. The PF lift is linear. `Step.seconds` determines interpolation for YAM and GoFa only. Other ports use the SDK's local trajectory generator. Software step limits and tolerances are conservative test assumptions, never rated hardware limits.
5. A missing acknowledgement, endpoint disagreement, permission loss during a write or uncertain stop closes the session. Keep custody unresolved and independently reconcile actual position, tool state and load before commissioning a replacement. Never replay the interrupted command. No SDK success code or jaw position proves a grasp or seated object.

YAM and EGM require a host that continuously maintains the real-time stream and safe hold between segments. The finite Python streams are experimental. The host must reject missed deadlines and incompatible control modes. xArm accessories require a prepared link with automatic baud changes disabled. The xArm adapter checks SDK internals for synchronization, device type and G2 mode. Those checks are deliberately version sensitive. Neither the SDK nor these tests can exclude synthesized or cached values in every controller response.

Keep physical use on hold pending site-specific risk assessment, guarding, independent stop validation, source freshness, tool and frame calibration, and supervised testing. See [OSHA guidance on industrial robot systems](https://www.osha.gov/otm/section-4-safety-hazards/chapter-4). These checks are application logic, never a safety controller.
