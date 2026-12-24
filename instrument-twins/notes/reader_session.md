# Plate reader sessions

[Adapters](../drivers/readbacks/reader_session.py) · [Offline tests](../tests/test_reader_session.py)

Each read requires an existing, exclusively held PyLabRobot session and independent confirmation of the Hall ID. The wrapper makes one SDK call. It never runs setup, moves the carrier or starts a measurement. The host owns unit identification, deadlines and session recovery. Neither reply identifies a unique physical unit. The tests use synthetic replies only.

## Tecan Infinite M1000 Pro

For `tecan-infinite-m1000-pro`, [request_instrument_status](https://github.com/PyLabRobot/pylabrobot/blob/dbf70055a7d06a64bcdcd80de0601653336c50c2/pylabrobot/tecan/infinite_m1000_pro.py#L999-L1016) reports `standby` or `busy`. Neither state authorizes a new operation. The wrapper checks the pinned [session flags, USB handle, lock and buffer](https://github.com/PyLabRobot/pylabrobot/blob/dbf70055a7d06a64bcdcd80de0601653336c50c2/pylabrobot/tecan/infinite_m1000_pro.py#L770-L823) before and after the call. It refuses a locked session or pending SDK bytes. The SDK can discard trailing data during the call, so these checks cannot exclude extra data on the wire.

## Agilent BioTek PowerWave X

For `agilent-powerwave-x`, [request_model](https://github.com/PyLabRobot/pylabrobot/blob/7e186f41df3130f42e2e370d71b3954ba5ee062e/pylabrobot/agilent/biotek/powerwave/powerwave.py#L674-L685) must match the [cached model](https://github.com/PyLabRobot/pylabrobot/blob/7e186f41df3130f42e2e370d71b3954ba5ee062e/pylabrobot/agilent/biotek/powerwave/powerwave.py#L266-L281) and report exactly [PowerWaveX, configuration 0x0032](https://github.com/PyLabRobot/pylabrobot/blob/7e186f41df3130f42e2e370d71b3954ba5ee062e/pylabrobot/agilent/biotek/powerwave/_protocol.py#L139-L159). Other configurations, including Select and incubator variants, are excluded. Supply the independently confirmed serial port as `expected_port`. The wrapper rejects a port in use or reserved for a halt. The [SDK port owner](https://github.com/PyLabRobot/pylabrobot/blob/7e186f41df3130f42e2e370d71b3954ba5ee062e/pylabrobot/agilent/biotek/powerwave/powerwave.py#L491-L548) may drain input after an error or cancellation.
