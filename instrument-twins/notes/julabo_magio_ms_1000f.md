# JULABO MAGIO MS-1000F

The hall ID is `julabo-magio-ms-1000f`. The driver reads the configured temperature
unit and the actual temperature over a dedicated RS232 connection. It preserves the
observed numeric value and always identifies whether it is in degrees Celsius or
Fahrenheit. The manual identifies the exact model on printed page 23. Section
8.12.2 describes RS232, and §§12.1 to 12.1.1 give the query framing, actual-temperature
variable, and temperature-unit codes. The unit-code and numeric frames in the test
are synthetic fixtures. The model and firmware of a physical unit remain unverified.
[JULABO manual 30001639.J, June 1, 2026](https://julabo.us/wp-content/uploads/2026/08/30001639.j-us-magio-ms-06012026.pdf#page=141) ·
[Pinned public JulaboMS implementation](https://github.com/tiagocoutinho/julabo/blob/650da2138459d93e3bfdb8db17ce0bd161c6a9a7/julabo/device.py#L119-L150)

```sh
python3 -I run.py test test_julabo_magio_ms_1000f
python3 -I run.py demo julabo_magio_ms_1000f --family ambient_f
python3 -I run.py demo julabo_magio_ms_1000f --family late_temp
python3 -I run.py baseline --env julabo_magio_ms_1000f --n 32
```

The scripted policy resolved 224 of 224 ordinary synthetic episodes. It reported 64
valid readings and correctly held on 160 fault cases. Each control policy resolved
0 of 224. Held-out outcomes remain unknown. [Synthetic scorecard](../scorecard/julabo_magio_ms_1000f.md)

For a physical run, have an authorized operator confirm the exact model, firmware,
serial settings, and selected source of the actual-temperature value. The existing
`expansion.circulators.driver.VirtualComTransport` accepts the operator's open
pySerial port with a finite write timeout. Keep the connection dedicated and the
configuration unchanged during both queries. After a malformed or incomplete reply,
reestablish a known synchronized connection before querying again. Compare the
recorded value and unit with the matching displayed reading. For a sensor-accuracy
claim, also record a calibrated independent reference and its uncertainty against
an agreed tolerance.
