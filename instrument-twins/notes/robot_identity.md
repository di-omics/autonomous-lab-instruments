# Read-only robot inventory

These eight bindings accept a caller-owned SDK handle. Each requires the operator's independent Hall model confirmation. Seven also check a label serial. No serial, control-box ID, credentials or connection details are returned. The adapter performs no discovery, connection, setup, movement, program loading, recovery or retries. The host owns the session and timeout settings. The UFACTORY and Dashboard reads are synchronous inside the async adapter and can block their caller.

| Model | Readback | Scope and restrictions |
| --- | --- | --- |
| UFACTORY xArm 5, 6 and 7 | Arm serial and firmware | Only the reviewed X4 pairs 5/5, 6/6 and 7/7 are accepted. |
| UFACTORY Lite 6 and 850 | Arm serial and firmware | Only the pairs 6/9 and 6/12 respectively. Axis count alone cannot distinguish these models. |
| Brooks PreciseFlex 400 | Controller serial, robot type and GPL version | Requires type 12 and the controller label. An empty controller serial is rejected, including the blank field in the upstream example recording. |
| Brooks PreciseFlex 3400 | TCS application version | Requires the legacy model-specific class and a host-confirmed model. No serial or controller firmware claim. |
| Universal Robots UR5e | Model and serial | Requires an existing binding exposing the three Dashboard methods in the cited C++ header. Python installations can lack those methods. Only the exact model text and an exact numeric serial match are accepted. |

## Evidence boundaries

The UFACTORY binding requires both successful SDK reads and agreement between the embedded arm serial, the dedicated serial response and the provided label. It accepts a conservative subset of the SDK's identity layouts, specifically a five-field version with a three-component numeric firmware revision. Firmware-only, extended, cached-on-error and unrecognized layouts fail closed. The type and model restrictions do not prove a particular hardware revision will work.

The synthetic doubles exercise successful reads, malformed identities, mismatches, unavailable methods, nonzero return codes, partial disconnection and timeout handling. No vendor software or physical robot was exercised. Run the offline suite from the `instrument-twins` folder with `python3 -B -m unittest tests.test_robot_identity`.

## Source references

- UFACTORY [public wrapper](https://github.com/xArm-Developer/xArm-Python-SDK/blob/8f4cc843c4e2c17e7926fdf22c17530f37126d8f/xarm/wrapper/xarm_api.py#L1178-L1195), [response fields](https://github.com/xArm-Developer/xArm-Python-SDK/blob/8f4cc843c4e2c17e7926fdf22c17530f37126d8f/xarm/x3/base.py#L470-L490), [Lite 6 and 850 predicates](https://github.com/xArm-Developer/xArm-Python-SDK/blob/8f4cc843c4e2c17e7926fdf22c17530f37126d8f/xarm/x3/base.py#L577-L582), [X4 type constants](https://github.com/xArm-Developer/xArm-Python-SDK/blob/8f4cc843c4e2c17e7926fdf22c17530f37126d8f/xarm/core/config/x_config.py#L28-L49) and [cached results and status codes](https://github.com/xArm-Developer/xArm-Python-SDK/blob/8f4cc843c4e2c17e7926fdf22c17530f37126d8f/xarm/x3/base.py#L2187-L2207).
- PyLabRobot [PreciseFlex identity methods](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/brooks/precise_flex/driver/master.py#L1010-L1032), [PF400 recording](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/brooks/precise_flex/driver/recordings/pf400_extended_400mm.json#L1-L10), [legacy 3400 class](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/legacy/arms/precise_flex/pf_3400.py#L4) and [inherited version readback](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/legacy/arms/precise_flex/precise_flex_backend.py#L870-L876).
- SDU Robotics [Dashboard client interface](https://gitlab.com/sdurobotics/ur_rtde/-/blob/c170932cbce6fa8cd114d3f9dc9169500dd1781d/include/ur_rtde/dashboard_client.h) lists `isConnected`, `getRobotModel` and `getSerialNumber` at lines 42, 134 and 177. Python exposure is conditional.
