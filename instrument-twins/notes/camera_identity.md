# Camera identity readbacks

Both operations read identity and firmware metadata from a host-supplied SDK handle. They perform no discovery, acquisition, configuration or device writes. The timestamp is when the host finished reading the SDK fields. SDK values can be cached, so this timestamp cannot establish device liveness or image freshness.

| Hall ID | Adapter in `drivers.readbacks.camera_identity` | Accepted binding |
| --- | --- | --- |
| `basler-ace-2` | `read_basler_ace2(camera, expected_model=sku, expected_serial=label)` | Host-opened pypylon InstantCamera. Vendor Basler, exact matching serial and SKU among a2A1920-160umBAS, a2A1920-160umPRO, a2A1920-160ucBAS and a2A1920-160ucPRO. |
| `intel-realsense-d435i` | `read_realsense_d435i(device, camera_info=rs.camera_info, expected_serial=label)` | Host-selected pyrealsense2 device and its own SDK enum. RealSense D435I (with or without legacy Intel prefix), product ID 0B3A, matching optical serial. A D435IF can share the ID and fails the name check. |

The caller obtains the expected serial from an independent inventory or unit label before the SDK read. The local acceptance policy allows 1 to 32 ASCII digits, preserving leading zeros, and a printable ASCII firmware string containing a digit. Unrecognized identifiers require review. Missing fields, an SDK exception, or mismatched identity fail the read. Serial numbers are private host data.

## Sources

- Basler [device information parameters](https://docs.baslerweb.com/device-information-parameters) covers the four SKUs and the vendor, model, serial and firmware nodes. [ace 2 R example](https://docs.baslerweb.com/a2a1920-160umpro) and [pypylon parameter reads at the hall pin](https://github.com/basler/pypylon/blob/d58e305697281e4a5590cd0e5424c3da5280fade/context/common_style.md#L75-L89). The [InstantCamera reference](https://docs.baslerweb.com/pylonapi/cpp/class_pylon_1_1_c_instant_camera) describes the limits of device removal detection.
- RealSense [model and PID table](https://github.com/realsenseai/librealsense/blob/50d06ec64d2c9b3d857ba0a1cb9cd04a38ef2160/src/ds/d400/d400-private.h#L33), [device metadata](https://github.com/realsenseai/librealsense/blob/50d06ec64d2c9b3d857ba0a1cb9cd04a38ef2160/src/ds/d400/d400-device.cpp#L1062-L1071), [Python methods](https://github.com/realsenseai/librealsense/blob/50d06ec64d2c9b3d857ba0a1cb9cd04a38ef2160/wrappers/python/pyrs_device.cpp#L32-L34), and [legacy enumeration example](https://github.com/realsenseai/librealsense/issues/14070).

## Verification

Run `python3 -m unittest discover -s tests -p test_camera_identity.py -v` from the checkout. These are offline contract tests with synthetic SDK responses. No vendor runtime or physical camera was tested. Hardware qualification requires a supervised side-by-side comparison against the selected unit label and vendor viewer, recording the software version and check time. Include a negative check with an intentionally mismatched expected serial. Imaging quality and camera control remain untested.
