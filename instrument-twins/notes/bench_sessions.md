# Reads on sessions the host has already opened

[This module](../drivers/readbacks/bench_sessions.py) makes one read on a client session that an authorized host opened. It never connects, sets up, retries or closes. Connecting has its own effects, and for two of these clients it changes the instrument. Read the second column before opening a session.

| Hall ID | What connecting does in the reviewed client | The single read |
| --- | --- | --- |
| `agilent-405-ts` | [`setup()`](https://github.com/PyLabRobot/pylabrobot/blob/9f78688ee04e7d65602408f9bc19046e3d04ee2d/pylabrobot/agilent/biotek/lhc/devices/washer_405ts.py#L145-L160) opens the link, pings, reads the firmware record and reads the fitted options. Its code requests no motion. | [`get_serial_number()`](https://github.com/PyLabRobot/pylabrobot/blob/9f78688ee04e7d65602408f9bc19046e3d04ee2d/pylabrobot/agilent/biotek/lhc/devices/washer_405ts.py#L345-L355), compared with the serial on the label. |
| `thermo-fisher-scientific-proflex-pcr-system` | **Not passive.** [`setup()`](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/legacy/thermocycling/thermo_fisher/thermo_fisher_thermocycler.py#L893-L907) takes Controller access, powers on, then sets the block to idle at 25 °C and the heated cover to idle at 105 °C. `stop()` does not undo this unless the client started a run. Call `deactivate_lid(block_id)` and `deactivate_block(block_id)` for each block first. `setup(blocks_to_setup=[])` skips the idle temperatures but still takes Controller access and powers on. | [`get_block_current_temperature(block_id)`](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/legacy/thermocycling/thermo_fisher/thermo_fisher_thermocycler.py#L475-L477) on block 0, 1 or 2. |
| `thermo-fisher-scientific-quantstudio-5-real-time-pcr-system` | `qslib.Machine` signs in with an access password set by the instrument's owner. Set `max_access_level="Observer"`, the read-only level, in the constructor and connect before reading. Lowering it later does not give up access already held. The adapter refuses a session that is closed or holds more. | [`run_status()`](https://github.com/cgevans/qslib/blob/323721d4b5b1f09aa9304dfbc67fb206888ef897/python/qslib/machine.py#L1415-L1439). Only the state is returned. Run names are dropped. |
| `tecan-fluent` | **Not passive. Do not call PyFluent's `setup()` to get this object.** If FluentControl is running but its runtime is unavailable, `setup()` [force-stops the program](https://github.com/SLKS99/PyFluent/blob/b8e4f345f989c2cb8b19fb83827c64c0355511d1/pyfluent/backends/fluent_visionx.py#L1099-L1106). It can also answer recovery prompts and prepare a method. Use only a runtime object that the operator's own session already holds. | [`GetFluentStatus()`](https://github.com/SLKS99/PyFluent/blob/b8e4f345f989c2cb8b19fb83827c64c0355511d1/pyfluent/backends/fluent_visionx.py#L691-L693) on the vendor's `RuntimeController`. |

## Limits

- The 405 TS client is an open, unmerged PyLabRobot pull request. Its author reports testing on a 405 TS. This repository has not run it on hardware.
- The qslib authors wrote their client for the 96-well QuantStudio 5. Support for a 384-well block is unconfirmed. They also warn that these instruments should stay off public networks.
- FluentControl needs the licensed VisionX API. The runtime type name is taken from the client source and was not checked against the vendor assembly.
- Only the washer read verifies a unit. For the others the host supplies the identity.

```python
from drivers.readbacks import binding_for

check = binding_for("agilent-405-ts")
receipt = await check.operation(washer, host_confirmed_hall_id="agilent-405-ts", expected_serial=label_serial)
```

Run `python3 -B -m unittest tests.test_bench_sessions` from `instrument-twins`. The tests use in-memory stand-ins and no client library.
