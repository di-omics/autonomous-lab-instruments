# Gen5 reader identity through UniteLabs

[Adapter](../drivers/readbacks/gen5_connector.py) · [Offline tests](../tests/test_gen5_connector.py) · [Manufacturer and model register](../fleet/results/adapter_coverage.tsv)

This adapter compares the selected reader's reported model and serial with an independently confirmed inventory entry. It does not open or close a session, change the selected reader, start a run or report readiness. The host supplies an already authorized service and manages access, exclusivity and timeout policy.

The [UniteLabs Gen5 API reference](https://docs.unitelabs.io/devices/biotek-gen5/) lists these models and documents a connector tested against Gen5 3.14. Its asynchronous `get_device_connected()` returns false in simulation mode. The adapter accepts only a literal true before requesting `get_device_info()` once. That method returns a JSON string. The checks use the documented `eInstrumentName` and `eSerialNumber` fields. The [Thermo Fisher integration guide](https://apps.thermofisher.com/apps/lahr/LA_Online_Help_Resource/en-us/Content/Topics/Drivers/Readers/DRVR%20Gen5.htm) also identifies the Cytation 7 and C10 as Gen5 devices.

| Hall ID | Accepted model text |
| --- | --- |
| `agilent-cytation-c10` | Cytation C10 |
| `agilent-biotek-cytation-7` | Cytation7 or Cytation 7 |
| `agilent-biotek-epoch` | Epoch |
| `agilent-lionheart-fx` | Lionheart FX |
| `agilent-biotek-synergy-htx` | Synergy HTX |
| `agilent-biotek-synergy-lx` | Synergy LX |
| `agilent-biotek-synergy-neo2` | Synergy Neo2 |

The accepted labels are local assumptions based on connector model names. Actual label spelling, connector behavior and equipment compatibility still need independent validation. A discrepancy stops the check. Serial numbers are compared as text including leading zeros. The receipt omits the unit serial, private SDK payload and exception contents.

The seven models share one implementation. Fourteen positive and negative synthetic cases contribute to the coverage register. The unit suite also checks mismatched models, placeholders, disconnection, malformed replies and timeouts. No live unit was queried. These checks do not establish measurement accuracy or instrument control.
