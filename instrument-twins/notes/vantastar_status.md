# VANTAstar status flags

The [readback](../drivers/readbacks/vantastar_status.py) supports `bmg-labtech-vantastar`. Supply a host-selected PyLabRobot `VANTAstarDriver` or explicitly choose the distinct `VANTAstarSimulationDriver` with `simulation=True`. The readback rejects a model or mode mismatch before requesting status. The operator owns the connection and must verify the physical unit separately.

```python
from drivers.readbacks.vantastar_status import read_status

record = await read_status(handle, hall_id="bmg-labtech-vantastar",
                           host_confirmed_hall_id=operator_id, simulation=True)
```

This example expects a simulator with no transport. The adapter checks the exact driver class path and requires the upstream status type. It uses [one exchange attempt](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/bmg_labtech/vantastar/driver/master.py#L405-L429) with `request_status(retries=1)`. It never initializes, polls, moves, measures, configures or shuts down a device.

The [SDK status object](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/bmg_labtech/vantastar/driver/master.py#L133-L153) supplies six selected Boolean fields. They describe busy, plate detection, drawer open, motors enabled, cover open and device stopped. Missing or non-Boolean values fail validation. **The SDK can parse flags from a refused request**, including quit code 201 on an uninitialized reader. The [upstream method](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/bmg_labtech/vantastar/driver/master.py#L504-L518) raises on a device-error bit. A snapshot establishes neither command acceptance, readiness, serial identity nor measurement accuracy. Hardware verification stays false.

## Offline checks

```sh
python3 -B -m unittest tests.test_vantastar_status -v
python3 -B -I tests/test_vantastar_status.py --pylabrobot /path/to/pylabrobot
```

The first command uses simulated SDK handles. The second requires a Python environment with PyLabRobot dependencies and the clean source tree at commit `757081535b9897dc0de94cd946c90e6ee9ab6d18`. It checks the two request signatures and passes the [pinned configuration file](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/bmg_labtech/vantastar/driver/recordings/vantastar_1_12_temperature_controller.json) only as a constructor argument. The [upstream simulator](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/bmg_labtech/vantastar/driver/simulator.py#L422-L473) derives status from its own initial state. All six flags were false in the uninitialized simulator, with no transport attached. The recording provides no new physical evidence. Physical qualification requires operator confirmation of the installed driver revision, unit and contemporaneous state.
