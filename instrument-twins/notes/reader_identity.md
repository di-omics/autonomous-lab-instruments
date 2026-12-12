# Host-confirmed inventory checks

Three passive SDK checks use a handle already selected and authorized by the host. No device setup, motion, measurement, retries or control calls. Each returns one narrow observation. The host remains responsible for unit identity. The synthetic fixtures exercise the adapter, with no hardware validation.

- [Agilent BenchCel 4R](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/agilent/benchcel/benchcel.py#L472). The [general status](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/agilent/benchcel/benchcel.py#L1160) observation reports only the length of the supported 66-byte payload. It makes no claim about payload content, position or readiness.
- [Molecular Devices ImageXpress Pico](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/molecular_devices/imageXpress/pico/pico.py#L502). Count distinct compatible filter IDs. The query does not enumerate installed filters. Empty lists are ambiguous because the SDK defaults to an empty list when the expected fields are absent.
- [Tecan Infinite 200 PRO](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/legacy/plate_reading/tecan/infinite_backend.py#L791). This experimental backend returns a busy flag. A false value can include power states, so it gives no permission to run anything.

The [tests](../tests/test_reader_identity.py) use synthetic success, invalid input, malformed reply and timeout cases.
