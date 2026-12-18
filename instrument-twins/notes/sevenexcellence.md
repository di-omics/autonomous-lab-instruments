# SevenExcellence captured XML results

The [pinned community reader](https://github.com/JeroenvO/mt-sevenexcellence-python/blob/75684d2cf82beec66f4e71cdbad3628114f2c201/db_mt7.py#L28-L39) maps three group prefixes to pH, ORP and conductivity. Its [result parser](https://github.com/JeroenvO/mt-sevenexcellence-python/blob/75684d2cf82beec66f4e71cdbad3628114f2c201/db_mt7.py#L83-L116) identifies the local timestamp and three numeric fields. The author names the SevenExcellence family. The instrument model, firmware and reporting units for that example are unknown.

[Device metadata](meter_descriptor.md) uses a separate comparison. Select saved XML explicitly with `BackendRegistry.export`.

Use this compatibility check only for an existing, host-confirmed S470 capture. Compare the nameplate and firmware with the host log first. Supply the full group ID with any suffix and the unambiguous instrument-local time from a separate record. The input is a single complete UTF-8 XML document, up to 64 KiB, with one direct `ResultMessage` under its wrapper. The parser rejects multiple results, status frames, end-of-method records, DTDs and namespaces.

```python
from drivers.readbacks.sevenexcellence import read_result

record = read_result(
    saved_xml, hall_id="mettler-toledo-sevenexcellence-s470",
    host_confirmed_hall_id=host_model_id, expected_group=host_group,
    expected_local_time=local_datetime_to_the_second,
)
```

The reader returns the digest, local time, group-derived quantity and 3 decimal strings. Preserve the host's unit declarations separately. The XML subset establishes neither the unit's identity nor the measurement units. Exact S470 compatibility and accuracy require a real capture and independent check. The offline tests use manufactured XML only. Run `python3 -B -m unittest tests.test_sevenexcellence` from the `instrument-twins` folder.
