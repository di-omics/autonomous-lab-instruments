# OpenRSI Autolab robotics · work in progress

These Python backends translate an approved segment into SDK calls and check the resulting joint and tool position. All examples and tests use synthetic data. No physical robot, gripper, instrument or safety function has been qualified. There is no connection, power-on, enabling, homing, firmware update or automatic fault recovery in this package.

## Try an offline move

Run from the repository root with Python 3.9 or newer. These commands use the standard library and synthetic endpoints. They accept no connection settings.

```sh
python3 -B -m robotics --sender yam --arm xarm7
python3 -B -m robotics --sender yam --arm xarm7 --case seat_missing
python3 -B -m robotics --arm yam --task weigh
python3 -B -m robotics --sender yam_7dof_left --sender-tool linear3507 --arm yam_7dof_right
python3 -B -m robotics --arm fr3 --tool 2f_140 --task inlet
python3 -B -m robotics --arm lite6 --task joint
python3 -B -m robotics --help
```

The first command stages a plate at a nest and transfers it to a mock inlet. The second withholds support confirmation. The receiver holds before opening its jaws, after five commands. Each leg reports the last confirmed custody and cumulative virtual time. Exit code 0 means the expected outcome occurred, including any requested fault. Code 2 includes unsupported mounts and unexpected results.

For a single segment, give the simulated host the same single-use ticket that the arm receives.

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

The 20 profiles use six shared arm adapters. All 20 have joint checks. The transfer matrix covers 18 profiles. Lite6 and UFACTORY 850 are limited to joint motion and feedback. The transfer count includes UR5e and six more YAM variants alongside the 11 configurations in the arm viewer. It overlaps the instrument inventory. Do not add it to a count of unique devices.

| Profiles | Command and feedback | What the optional tests exercise |
| --- | --- | --- |
| I2RT YAM, Pro, Ultra v1 and v2, Big YAM, seven-axis left and right | Six or seven joint positions and one normalized linear gripper channel. The host must supply a checked mapping between the two endpoints in metres. | [I2RT SimRobot](https://github.com/i2rt-robotics/i2rt/blob/efd1e43186abfc5a9659d8d50823dbc900198447/i2rt/robots/sim_robot.py) with MuJoCo, position commands and frozen feedback. Its position command directly sets simulated state. The tests load each arm with both Linear 4310 and Linear 3507 and check model and tool mismatches. |
| UFACTORY xArm 5, 6, 7 | Stationary state, zero errors and warnings, joint group in radians, optional BIO G2 jaws and separate track in whole mm | [Python SDK](https://github.com/xArm-Developer/xArm-Python-SDK/blob/2b49c2180b885971badeed6f0f24675033eeac7c/xarm/wrapper/xarm_api.py) 1.18.4, 1.18.12 and 1.18.16. Real Python joint translation with a fake controller, simulated synchronization and completion. Accessory doubles beneath the public wrapper. |
| UFACTORY Lite6 and 850 | Six joints with distinct device type checks on the same SDK. No rail or gripper. | All three SDK versions above with the offline controller. Tests exercise the SDK’s [model flags](https://github.com/xArm-Developer/xArm-Python-SDK/blob/2b49c2180b885971badeed6f0f24675033eeac7c/xarm/x3/base.py), reject substitution of another six-axis controller and verify one joint command. |
| PF400 extended and standard | Named lift, shoulder, elbow and wrist, calibrated jaw width and optional rail | [PyLabRobot simulator](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/brooks/precise_flex/driver/simulator.py) for the 400 mm extended configuration. Standard reach and rail use a double. |
| Franka FR3 | Idle and error checks, JointMotion and optional Hand width | [franky-control](https://github.com/TimSchneider42/franky/tree/b999fd036f83060475b5758384860224060fe0c7) 2.1.0. A separate Linux [franky-sim](https://github.com/TimSchneider42/franky-sim) 1.0.4 test moves a joint and the simulated Hand. The width may still be settling after the first acknowledgement. Check progress and two matching samples without repeating the command. |
| ABB GoFa | Peer and sequence checks on EGM feedback, motors and program state, joint targets in degrees | [abb-robot-client](https://abb-robot-client.readthedocs.io/en/latest/abb_robot_client/api/egm.html) 0.4.0 decodes and encodes messages in memory. Synthetic feedback follows targets. No RobotStudio, RAPID program or controller timing test. |
| UR3e, UR5e, UR7e, UR12e | Paired receive/control sessions, stationary sample, controller limits and blocking moveJ | [ur_rtde](https://sdurobotics.gitlab.io/ur_rtde/pages/examples/basic_motion/basic_move.html) 1.6.6 verifies native method availability and compiles joint paths in memory. A double exercises control flow. No URSim session or confirmed model compatibility. |

For each installed optional package, run `python3 -B -m robotics.tests.sdk_checks NAME` with `yam`, `pf400`, `xarm`, `abb`, `fr3`, `ur`, `robotiq` or `paired`. The last check combines the ABB and UR fixtures with a 2F-140 SDK fake and runs each transfer. Missing dependencies fail these checks explicitly. The workflow shows the required source revisions and isolated paths. The PyPI release of PyLabRobot used elsewhere in this repository does not supply this PF400 simulator. The FR3 test connects exclusively to a simulation server on loopback. No user-supplied host is accepted.

## Integration contract

The host supplies a verified, already commissioned session. Constructing the wrapper does not connect to a device or send a target. Substitute `XArm` for `Yam` with the matching UFACTORY profile and SDK session.

```python
from robotics.core import Drive
from robotics.ports import Yam


def bind_yam(profile, session, cell):
    return Drive(Yam(profile, session), observe=cell.observe, approve=cell.approve, stop=cell.stop)
```

1. The commissioning host owns the SDK handles and exclusively binds each to a verified controller, arm, tool, software revision and calibration. Use the independent identity readers in the instrument inventory where applicable. Bind the UR receive and control channels to the same unit. The profile uses opaque labels. Never put serials, addresses or private calibration files here.
2. Supply an immutable `Profile` with reviewed limits, a matching adapter and three host callbacks to `Drive`. The host must independently verify every version, status and source. `observe()` returns a `Witness` with the identity, strictly increasing acquisition sequence, monotonic capture time and a health decision. Restamping a cached sample is invalid. Python objects cannot authenticate a physical source. A new revision requires independent review and a newly pinned session.
3. `approve(profile, step, witness)` must check the exact start and end, a collision-checked path, tool and payload limits, interlocks, exclusive ownership and a single-use lease that survives a restart. Deny on any missing check. `stop()` requests a separate supervised stop. Only a literal `True` acknowledges receipt of that request. Anything else leaves the session closed with `stop-unconfirmed`. The host must enforce watchdogs and stop on link loss, including while a blocking SDK call is outstanding. An elapsed-time check after return cannot interrupt a blocked call. The test Monitor, fixtures and bounds are exclusively for simulation.
4. Two fresh matching readings allow a new check. The drive checks again before dispatch and twice after. Only one channel can change per segment. Poses use radians and metres. The PF lift is linear. `Step.seconds` determines interpolation for YAM and GoFa only. Other ports use the SDK's local trajectory generator. Software step limits and tolerances are conservative test assumptions, never rated hardware limits.
5. A missing acknowledgement, endpoint disagreement, permission loss during a write or uncertain stop closes the session. Keep custody unresolved and independently reconcile actual position, tool state and load before commissioning a replacement. Never replay the interrupted command. No SDK success code or jaw position proves a grasp or seated object.

YAM requires the pinned position-control interface, a positive effort limit, a checked mapping for the full gripper stroke and a host envelope inside the native joint limits. The simulator uses the pinned factory XML name as a cross-check because SimRobot omits model and tool in its metadata. That name is never sufficient evidence of physical identity. Teaching handles and operational-space control are excluded.

YAM and EGM require a host that continuously maintains the real-time stream and safe hold between segments. The finite Python streams are experimental. The host must reject missed deadlines and incompatible control modes. xArm accessories require a prepared link with automatic baud changes disabled. The xArm adapter checks SDK internals for synchronization, device type and G2 mode. Those checks are deliberately version sensitive. Neither the SDK nor these tests can exclude synthesized or cached values in every controller response.

Keep physical use on hold pending site-specific risk assessment, guarding, independent stop validation, source freshness, tool and frame calibration, and supervised testing. See [OSHA guidance on industrial robot systems](https://www.osha.gov/otm/section-4-safety-hazards/chapter-4). These checks are application logic, never a safety controller.

## Transfer tests

Run `python3 -B -m robotics.bench` for a reproducible summary. [The matrix](bench.py) has 18 configurations × 3 jobs × 11 conditions. It checks that each normal job completes and each fault stops at the expected phase. A separate test covers all 324 ordered pairs with a fresh second arm and the same intermediate nest. These are synthetic state transitions, separate from the viewer’s 324 physical-model trials. They test neither reach nor collisions. The optional I2RT, PyLabRobot and xArm checks additionally run the three normal jobs through the corresponding command translations, with synthetic sensor evidence.

| Job | What the workflow requires |
| --- | --- |
| Handoff | A confirmed grasp, an empty receiver, then support before release. A second arm can claim a completed placement once, after withdrawal, and must inspect the nest again. There is no simultaneous grip exchange. |
| Mock mass-spec inlet | A free and interlocked receiver, identity, bounded contact and a clearance test on the rotated plate footprint including view uncertainty. Software thresholds describe an invented aperture. No model of a particular autosampler or instrument control is included. |
| Dry weighing | Grip a sealed reference carrier, verify the tare, then verify three distinct stable readings against a fictional reference mass. This exercises pickup and release. It provides no evidence about powder properties or dispensing accuracy. |

[Transfer](transfer.py) takes a job with independently taught joint waypoints. It checks every segment before the first move. The eight phases are approach, grip, lift, carry, insert, release, withdraw and confirm. A held transfer has no resume command. A lost acknowledgement makes custody unresolved. The host must enforce persistent, exclusive item and nest ownership across processes. The in-memory claim prevents reuse of that placement in one session.

### Vision integration

For a host integration, provide an immutable `Job`, a supervised `Drive` and a common monotonic clock. Pin the detector provider, revision and camera frame in the job. The host supplies a detector with `identity()` returning the actual `(provider, revision)` and `detect(image_bytes, sha256_hex)` returning JSON text. Use only a host-approved detector and authorized images.

```python
from robotics.transfer import Capture


def next_phase(transfer, camera, sensors, detector):
    capture = Capture(
        transfer.ticket, camera.calibration, camera.sequence, camera.captured, camera.image
    )
    transfer.advance_image(capture, sensors, detector)
```

The transfer checks independent sensors before invoking the detector. It checks the provider revision before and after inference. An expired frame, repeated image, changed model or unavailable detector ends that transfer. The 200 ms freshness window includes detection and pre-action checks. A slow provider requires a separate observation strategy. Never restamp a result or switch detectors to clear a hold. Hosts that already verify detector identity can supply their own fresh `Frame` and independent `Sensors` to `advance`.

The detector receives image bytes and the digest. It must return only the following JSON fields.

```json
{"sha256":"<64 lower-case hexadecimal digits>","item":"mock-1","at":"rack","visible":true,"confidence":0.99,"dx_m":0.0,"dy_m":0.0,"yaw_rad":0.0,"uncertainty_m":0.0001}
```

The caller owns the camera and transforms. Offsets refer to the target reference for the current phase. A missing, stale, reused or conflicting observation blocks advancement. A digest binds bytes to a response but does not establish that the detector observed them. Astra, Fable and Dream are supported as provenance labels on this interface. The test detector is synthetic. No external model runs, receives a frame or chooses a motion.

Run `python3 -B -m robotics.tests.camera` with NumPy to check the image path. A local detector measures a marked silhouette in eight synthetic views, including a reversed plate, an incorrect mark, an obstruction and excessive offset or rotation. This covers only a calibrated, ideal top view.

### Actuators

[WithRobotiq](actuator.py) wraps an arm that has no integrated tool. The [provisional SDK](https://github.com/robotiq/robotiq-sdk/tree/8e0edd391dec555b1902d925b002f6053a0680bc/grippers/sdk_python) supplies five profiles. The optional `robotiq` check uses the SDK's in-process fake, including an inactive device, commanded widths, readback and independent arm movement. The composite requires the host to identify the attached unit and pin the SDK revision. Never activate or attempt to recover a real device as part of identification. Stops on unexpected objects, timeouts and faults require reconciliation.

The 2F-140 is a hypothetical mounting for the UR and GoFa tests and for FR3 plate jobs. The stock Franka Hand and 2F-85 cannot clear the 85.48 mm edge with the required margin. Hand-E C10 is a three-finger model and excluded from the parallel-jaw tasks. No mounting, TCP, grip force or payload is physically verified. The PF400 path requires the host to have disallowed out-of-range recovery and independently constrained the existing profile speed. It rejects jaw targets the pinned driver would silently move inward.

## YAM to xArm 7 with one free plate

[The coupled test](tests/relay.py) solves joint waypoints from the I2RT YAM grasp frame and a [pinned xArm 7 kinematic model](https://github.com/google-deepmind/mujoco_menagerie/blob/c78175e250ba36b0c131b8886bdce64eb77bb22a/ufactory_xarm7/xarm7.xml). It checks the XML digest before parsing. Use the optional dependencies including xarm-python-sdk 1.18.16 and the I2RT source revision from the [CI workflow](../.github/workflows/robotics.yml), then run the command with that original XML.

```sh
python3 -B -m robotics.tests.relay /path/to/xarm7.xml
```

The YAM places one free box at a shared nest and returns to the rack. The xArm 7 approaches the nest only after the YAM withdraws, picks the same object up by the other two faces and places it at a mock inlet. The object has no weld, scripted position reset or attachment switch. The next phase uses simulated plate pose, contact on both pads, support, movement and rim contact. The identity is synthetic. A report counts a transit between stations as one additional command on each arm.

| Perturbation | Required outcome |
| --- | --- |
| Nominal or 0.25 mm inlet offset | Both placements supported after release and withdrawal |
| Weak grip on either arm | Loss of the plate prevents carrying it. A sender failure leaves the receiver unused. |
| Missing nest or inlet floor | No release command while the plate is unsupported |
| Unobserved 2 mm inlet offset | Rim contact detected and release withheld |

Six more runs exercise weighing with the same joint solvers. The YAM grips a 40 mm carrier and the xArm 7 grips a 100 mm carrier. The virtual balance samples the vertical contact force on its platform three times, independently of the expected mass. On each arm a 10 g sealed reference must pass, a 0.1 g tare bias must block the first command, and a 9.8 g carrier must fail confirmation even when supported. This idealized load sensor does not model a commercial balance.

The test samples the actual I2RT simulation commands. It interpolates between xArm SDK endpoints because the controller is a double. The upstream xArm hand is removed and a hypothetical 172 mm tool transform is used. Both tools have simplified, force-limited pads that follow the computed wrist poses. Only the plate, pads and fixtures share the contact calculation. The test omits arm-link collisions, cables, gripping surface tolerances, real controller timing and camera errors. The spacing, gains and tiny simulated placement residuals are specific to this fixture. They cannot establish hardware accuracy or signal that a cell is ready for operation.

## Independent contact checks

Run `python3 -B -m robotics.contact` with NumPy 2.2.6 and MuJoCo 3.4.0. [These tests](contact.py) are separate from the synthetic pose sequences. They use an ideal carriage and wrist, so they do not establish reach or dexterity for a particular arm.

- Sixteen loose-plate simulations exercise side and end grips. Opposing force-limited finger slides hold a free box by friction. A 0.25 mm registration error is inside the mock nest's margin. Larger offsets, yaw, a missing floor, reduced grip force and a stuck release must be detected. The test checks contact before release and stability after withdrawal.
- Five dry-material simulations use an open scoop, six inert spheres and a receiving cup on a damped spring. Count the lifted bodies before tipping. Compare the stable net spring load with the target and independently count the bodies inside the cup. Tests include partial pickup, missed pickup, an off-centre pour and a biased scale. No powders, chemistry, dosing instructions or hardware are involved.

The plate model omits compliance and the beads omit cohesion, adhesion, electrostatics and particle-size distributions. The spring measures simulated load. None of these exercises validates an inlet, gripper or balance on a real system.

## Comparing a prediction with a future observation

[The local comparison](evidence.py) accepts a completed prediction and a separate, ordered observation of the same plan. This example only computes a digest in memory.

```python
from robotics.bench import Cell
from robotics.evidence import digest, prediction

run = Cell("yam", "inlet")
run.run()
record = prediction(run.transfer, elapsed_tolerance_us=100_000)
print(digest(record))
```

The example window is illustrative. Set it before observing. Retain the prediction and independently pin its SHA-256 before the comparison. The plan digest covers the job, model, identity, tool, calibration, limits and waypoints. Predictions must be generated for the same plan and revision as the observation. Fixture timing does not predict a controller's performance.

The observer supplies version 1 JSON with the same model, plan digest, time window and event schema, `source` set to `external_observer`, a later `created_ns` and an extra `original_sha256` field. Each of the eight phases needs its cumulative elapsed microseconds, readback pose, retention and support before the action, and resulting custody. Keep the independent original capture and its separate digest. Do not upload raw records, local identifiers, camera frames or calibration data to the repository.

```sh
python3 -B -m robotics.evidence prediction.json observed.json \
  --pin "$PREDICTION_SHA256" --original observer.bin --original-sha256 "$OBSERVER_SHA256"
```

The result contains only agreement categories. Status 0 means the recorded fields agree within the pinned time window and pose tolerances. Status 1 names differences in timing, joints, lift, jaw, rail or custody. Status 2 means the evidence is inconclusive, for example from an incomplete sequence, mismatched hashes or different plans. The comparator checks file integrity. It cannot establish source independence, validate the transformation from raw data, verify physical identity or grant permission to move.
