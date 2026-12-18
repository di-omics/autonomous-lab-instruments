# Monitoring existing host sessions

Each selector performs one metadata comparison or read. The host must independently
verify the deployment, product variant, active unit, library version, time bounds
and session isolation before use. No session setup or physical operations are
implemented. A well-formed status can describe a fault. A match cannot establish
freshness, readiness, safety, or successful execution. All tests use software doubles.

| Selector | Scope | Evidence still needed | Contract |
| --- | --- | --- | --- |
| `LC` | OpenLab shim state token on a preconfigured 1290 II session. No module identity. | Verify the installed shim assembly and an independent state token for this LC. | [Source](https://github.com/ombayley/ChromTroller/blob/1247d08af6f0204a08de552fd65cd26377c34004/docs/openlab_integration/shim/python/openlab_device.py#L168-L180) |
| `CDS` | OpenLab Acquisition shim session only. Shares the LC route. | Match the installed SDK and its current state independently. | [Source](https://github.com/ombayley/ChromTroller/blob/1247d08af6f0204a08de552fd65cd26377c34004/docs/openlab_integration/shim/OpenLabShim/Program.cs#L164) |
| `SQUID` | Squid controller cached firmware tuple only. No freshness claim. | Verify the board revision and version against a fresh connection record. | [Source](https://github.com/Cephla-Lab/Squid/blob/4347e56af04695be48dc21d5b96cf911e91437c9/software/control/microcontroller.py#L2171) |
| `PIO` | Configured Pioreactor 20ml model revision only. No firmware or serial check. | Match the gateway to the labeled unit and its assigned revision. | [Source](https://github.com/Pioreactor/pioreactor/blob/9bcebe2174b33d79c82ed860c88b2e0ecb9ece71/core/pioreactor/web/unit_api.py#L197-L209) |
| `BIOMEK` | Biomek software status and error count on a host-mapped i5 only. | Verify i5 mapping on a protected gateway with Web API service 6.0.5 or later. | [Source](https://github.com/becls/biomek-software-web-api/blob/1997c858d2fdf54d8e8f64af93fb27cff0265ad0/docs/openapi.json) |
| `BIOLECTOR` | BioLector XT reported cover code only. No interlock assertion. | Confirm the host service schema and verify an independent status record. | [Source](https://github.com/Constellab/gws_plate_reader/blob/8ebea7954fb13d8c99855eec5e84edc80a7f9385/src/gws_plate_reader/biolector_xt/grpc/biolectorxtremotecontrol.proto#L313-L325) |
| `MM` | Java-backed Micro-Manager Core adapter name only. No equipment identity. | Confirm an existing scope session, exact device label and adapter name. | [Source](https://github.com/micro-manager/pycro-manager/blob/c9c8acd1969fb5e55619d8284b6c1fd96fc236b4/docs/source/core.rst) |
| `KAHUNA` | Automation Studio status token on a host-confirmed Big Kahuna session. | Check the dedicated ESS session and independent status text. | [Source](https://github.com/AD-SDL/big_kahuna_module/blob/6299bdb7c445bd1c4399b4ffa85a17c80b75e955/big_kahuna_interface/automation_studio.py#L257-L268) |
| `WATERS` | Empower system status comparison only on a host-mapped I-Class PLUS. | Confirm node, system, exact field and independent status on the installed release. | [Source](https://github.com/novonordisk-research/OptiHPLCHandler/blob/8fe201fba2e71dea42d42ea88089bc8f95e5505b/src/OptiHPLCHandler/empower_handler.py#L533-L539) |
| `LBR` | KMR iiwa arm component only. ROS 2 FRI connection quality code. | Confirm LBR component, dedicated namespace, publisher and message revision. | [Source](https://github.com/lbr-stack/lbr_fri_ros2_stack/blob/d37b75142d5390132a6092305e6753f569e21f6a/lbr_ros2_control/src/controllers/lbr_state_broadcaster.cpp) |
| `LD` | ROS 2 LD base reported charge only. No TM5 or navigation status. | Confirm the LD-250 base, dedicated publisher and charge representation. | [Source](https://github.com/OmronAPAC/Omron_AMR_ROS2/blob/bdcb1c3fbc7c88b27afc5ad824b67eb0b454fd9d/src/om_aiv_util/om_aiv_util/ld_states_publisher.py) |
| `TX` | ROS 1 VAL3 error code only on a confirmed TX2-60 and CS9 pair. | Confirm the CS9 driver exposes the RobotStatus topic in an isolated namespace. | [Source](https://github.com/ros-industrial/staubli_val3_driver/blob/6bff9410c0ac103a4df77c86eb790f1639e53ba4/staubli_val3_driver/launch/robot_state.launch) |

## What a host confirms

- The two OpenLab entries share one integration example. It includes [assembly assumptions](https://github.com/ombayley/ChromTroller/blob/1247d08af6f0204a08de552fd65cd26377c34004/docs/openlab_integration/shim/OpenLabShim/Program.cs#L13-L14).
  Only an existing, working vendor session with a known status string qualifies.
  A shim example does not prove compatibility with an installed SDK.
- The Squid API field is updated when its controller sends packets. An old value
  can persist. The Pioreactor API reports a configuration entry, as shown in
  the [model tests](https://github.com/Pioreactor/pioreactor/blob/9bcebe2174b33d79c82ed860c88b2e0ecb9ece71/core/tests/web/test_unit_model.py#L112-L114). Neither result identifies a particular physical unit.
- HTTP clients require a host-provided, verified HTTPS root. The upstream
  [Biomek service](https://github.com/becls/biomek-software-web-api/blob/1997c858d2fdf54d8e8f64af93fb27cff0265ad0/README.md) documents plain HTTP. Use only an existing trusted gateway.
  The published name example does not certify i5 compatibility or any ALP accessory.
- The BioLector client uses the Empty message on its typed stub. Only the cover
  state enumeration is read. The Big Kahuna path uses ESS directly to avoid the
  wrapper's extra calls. The Empower library collapses status keys to a dictionary,
  so the host must first confirm a unique field in its installation.
- The Micro-Manager Java bridge maps [getDeviceName](https://github.com/micro-manager/mmCoreAndDevices/blob/84c7b5d79ff450e778e7601bac0e17f3516c23b5/MMCore/MMCore.h#L232) to snake case.
  This checks a loaded logical device even if no physical unit is connected.
- ROS paths require an exclusive host-confirmed topic, message type and publisher.
  Use the [ROS 2 wait API](https://github.com/ros2/rclpy/blob/ae540e9830dde0b3353af4ad0b9fe7af0c326ac2/rclpy/rclpy/wait_for_message.py) or [ROS 1 wait API](https://github.com/ros/ros_comm/blob/30483a9f218f1545eec16d3934bf3cb042e2cb5b/clients/rospy/src/rospy/client.py) on the specified generation.
  For the [KMR iiwa](https://www.kuka.com/en-gb/products/amr-autonomous-mobile-robotics/mobile-robot-systems/kmr-iiwa)
  the report concerns only its LBR component. The [TX2-60](https://www.staubli.com/us/en/robotics/products/industrial-robots/6-axis/tx2-60.html)
  path depends on the [ROS status relay](https://github.com/ros-industrial/industrial_core/blob/2b7ef6505d3a4742a35a33345a30b92d5c5e9080/industrial_robot_client/src/robot_status_relay_handler.cpp#L49) and [message contract](https://github.com/ros-industrial/industrial_core/blob/2b7ef6505d3a4742a35a33345a30b92d5c5e9080/industrial_msgs/msg/RobotStatus.msg).
  A received message may be cached or come from simulation. No motion or safety assessment is made.

See [synthetic fixtures](../tests/test_host_monitor.py) for the exact arguments.
