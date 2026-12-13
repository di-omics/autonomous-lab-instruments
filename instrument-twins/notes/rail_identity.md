# UFACTORY linear motor cache check

`ufactory-xarm-linear-track-linear-motor` has a conditional, cache-only adapter. The [manufacturer's Linear Motor description](https://docs.accessories.ufactory.cc/Linear_Motor/1.Introduction.html) covers two variants. The host must identify the accessory and supply a previously recorded successful status reply from the same unit. The cached status cannot identify a variant, serial number or physical device.

The host supplies an existing [xarm.x3.XArm instance](https://github.com/xArm-Developer/xArm-Python-SDK/blob/8f4cc843c4e2c17e7926fdf22c17530f37126d8f/xarm/x3/xarm.py#L43) consistent with the pinned xArm Python SDK. This is version-specific because [the SDK warns that the internal object can change](https://github.com/xArm-Developer/xArm-Python-SDK/blob/8f4cc843c4e2c17e7926fdf22c17530f37126d8f/xarm/wrapper/xarm_api.py#L141-L146). The adapter reads only two local properties.

- [connected](https://github.com/xArm-Developer/xArm-Python-SDK/blob/8f4cc843c4e2c17e7926fdf22c17530f37126d8f/xarm/x3/base.py#L548-L550) reflects a [cached stream flag](https://github.com/xArm-Developer/xArm-Python-SDK/blob/8f4cc843c4e2c17e7926fdf22c17530f37126d8f/xarm/core/comm/base.py#L52-L54).
- [linear_motor_status](https://github.com/xArm-Developer/xArm-Python-SDK/blob/8f4cc843c4e2c17e7926fdf22c17530f37126d8f/xarm/x3/linear_motor.py#L14-L30) exposes a local dictionary. Its [status word](https://github.com/xArm-Developer/xArm-Python-SDK/blob/8f4cc843c4e2c17e7926fdf22c17530f37126d8f/xarm/x3/linear_motor.py#L55-L61) must match the unsigned 16-bit value in the host's [previous reply](https://github.com/xArm-Developer/xArm-Python-SDK/blob/8f4cc843c4e2c17e7926fdf22c17530f37126d8f/xarm/wrapper/xarm_api.py#L3660-L3673), supplied as `prior_status_reply=(0, status)`.

The cache starts at zero and can become stale. Matching values only establish agreement between two supplied records. Both `freshness_verified` and `hardware_verified` remain false. No readiness claims follow from this check.

The adapter never connects or calls an SDK method. The [active getter path](https://github.com/xArm-Developer/xArm-Python-SDK/blob/8f4cc843c4e2c17e7926fdf22c17530f37126d8f/xarm/x3/linear_motor.py#L40-L56) includes a [controller configuration check](https://github.com/xArm-Developer/xArm-Python-SDK/blob/8f4cc843c4e2c17e7926fdf22c17530f37126d8f/xarm/x3/base.py#L2575-L2595) that can change settings. It is excluded.

Run `python3 -B -m unittest tests.test_rail_identity` from the instrument-twins directory. The tests use synthetic records and a mock SDK object only.
