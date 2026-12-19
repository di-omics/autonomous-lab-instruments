# Heracell VIOS 160i and 250i temperature readback

The instrument hall lists these 2 sizes together under one previously unmapped control interface. Thermo Scientific's July 2015 user manual 50144132 A documents a virtual COM port, a read query at address 2010 and the 3 returned values. The driver returns setpoint, actual temperature and the instrument's reference temperature in degrees Celsius. All 3 originate in the incubator. [Thermo Scientific manual, sections 12-4 to 12-6](https://www.ous-research.no/regenerative/docs/Heracell-VIOS-CO2-Incubator-User-Manual-50144132-A-EN.pdf#page=170).

This implementation supports the inverted-XOR telegrams documented in the 2015 edition. A later Thermo Scientific manual describes both CRC-8 and inverted XOR and gives an XOR code example. A host should match its instrument and protocol revision and retain the first raw request and response when testing that unit. The adapter validates one checksum dialect and rejects other frames. [Manufacturer-hosted edition, sections 12-4 and 12-16](https://www.thermofisher.com/TFS-Assets/LED/manuals/Heracell-VIOS-CO2-Incubator-User-Manual-50144132-A-EN.pdf#page=180).

An operator selects the unit and configures its virtual COM port with the matching baud rate, finite read and write timeouts, and sole ownership. Supply that already opened pySerial port to the driver.

```python
from expansion.gap_readback.heracell import Backend

reader = Backend(port)
temperatures = reader.temperatures()
```

The single request reads parameter 2010. The wire format has no transaction identifier. After a partial read or another failed exchange, the driver rejects subsequent reads until the caller establishes a fresh synchronized connection and adapter. The simulated task checks whether the actual reading and the setpoint match an empty-chamber fixture target. Its tolerances are synthetic. An independent temperature reference is needed to assess a physical unit.

Run `python3 -m unittest expansion.gap_readback.test_heracell` from the `instrument-twins` folder. A POSIX test uses pySerial with a new pseudoterminal and a scripted peer. It can run with `uv run --no-project --with pyserial==3.5 python -m unittest expansion.gap_readback.test_heracell`.
