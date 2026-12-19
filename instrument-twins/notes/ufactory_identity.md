# UFACTORY arm identity check

The [adapter](../drivers/readbacks/ufactory_identity.py) calls `get_robot_sn()` once on an already connected, operator-selected UFACTORY `XArmAPI` handle. It checks connection, axis count and SDK device type before and after reading. The receipt records the comparison, model ID, variant and host time. It omits the serial. It cannot establish firmware, operating readiness, motion accuracy or hardware validation.

| Hall ID | Axes | SDK type | Arm serial prefix |
| --- | ---: | ---: | --- |
| `ufactory-lite-6` | 6 | 9 | LI |
| `ufactory-ufactory-850` | 6 | 12 | FX |
| `ufactory-xarm-5` | 5 | 5 | XF |
| `ufactory-xarm-6` | 6 | 6 | XI |
| `ufactory-xarm-7` | 7 | 7 | XS |

The host must confirm the Hall ID and the physical arm label independently. Use a handle with a current rich socket report. Cached identity fields alone cannot prove freshness. The local policy requires 14 uppercase alphanumeric characters, the table prefix, at least one nonzero digit and a nonconstant suffix. Unrecognized formats and variants, including the xArm7T, require separate review.

```python
from drivers.readbacks.ufactory_identity import read_identity

receipt = read_identity(handle, hall_id=selected_id,
                        host_confirmed_hall_id=host_inventory_id,
                        expected_serial=private_label_serial)
```

The SDK's [serial contract](https://github.com/xArm-Developer/xArm-Python-SDK/blob/8f4cc843c4e2c17e7926fdf22c17530f37126d8f/xarm/wrapper/xarm_api.py#L1187-L1194) returns a status and an arm serial. Its [implementation](https://github.com/xArm-Developer/xArm-Python-SDK/blob/8f4cc843c4e2c17e7926fdf22c17530f37126d8f/xarm/x3/base.py#L2195-L2207) may return cached data alongside an error. The adapter accepts only an integer zero status and an exact serial match. The SDK [normalizes some statuses](https://github.com/xArm-Developer/xArm-Python-SDK/blob/8f4cc843c4e2c17e7926fdf22c17530f37126d8f/xarm/x3/base.py#L2160-L2174), so a successful comparison cannot establish controller health.

The Hall-pinned SDK documents [the report prerequisites](https://github.com/xArm-Developer/xArm-Python-SDK/blob/8f4cc843c4e2c17e7926fdf22c17530f37126d8f/xarm/wrapper/xarm_api.py#L582-L594) and [axis and type constants](https://github.com/xArm-Developer/xArm-Python-SDK/blob/8f4cc843c4e2c17e7926fdf22c17530f37126d8f/xarm/core/config/x_config.py#L28-L49). Its source distinguishes [Lite 6 and UFACTORY 850](https://github.com/xArm-Developer/xArm-Python-SDK/blob/8f4cc843c4e2c17e7926fdf22c17530f37126d8f/xarm/x3/base.py#L576-L582) and checks [serial length and prefixes](https://github.com/xArm-Developer/xArm-Python-SDK/blob/8f4cc843c4e2c17e7926fdf22c17530f37126d8f/xarm/x3/xarm.py#L1831-L1840). The adapter uses those format checks only. The linear track has a different identity. Its SDK [register reads](https://github.com/xArm-Developer/xArm-Python-SDK/blob/8f4cc843c4e2c17e7926fdf22c17530f37126d8f/xarm/x3/linear_motor.py#L40-L46) and [serial read](https://github.com/xArm-Developer/xArm-Python-SDK/blob/8f4cc843c4e2c17e7926fdf22c17530f37126d8f/xarm/x3/linear_motor.py#L299-L313) can adjust bus settings, so the passive adapter excludes it.

## Offline verification

Run `python3 -B -m unittest -v tests.test_ufactory_identity` from the `instrument-twins` folder. Synthetic responses exercise all 5 models, including mismatched labels, sibling types, error statuses with cached serials, disconnects and timeouts. The tests require no vendor runtime or physical arm. Hardware review still needs an independent comparison with the arm label and the active SDK report on each supported variant.
