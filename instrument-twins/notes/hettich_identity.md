# Hettich cached model and firmware

The [reader](../drivers/readbacks/hettich_identity.py) inspects the existing metadata of a host-confirmed PyLabRobot handle. It makes no device or network requests. The timestamp describes when the cache was checked. The operator must confirm the actual unit and exclusive session separately. No serial number, live state, readiness or independent hardware result is established.

## Supported subset

The [manufacturer's robotic catalog](https://www.hettichlab.com/downloadcenter/Products/Catalogs_Brochures/Hettich_Robotic-Brochure_EN.pdf) distinguishes the models and cooling variants. The exact mappings below come from [PyLabRobot PR 1217](https://github.com/PyLabRobot/pylabrobot/pull/1217), a separate review snapshot, outside the usual PyLabRobot pin. The implementation requires the [concrete classes](https://github.com/PyLabRobot/pylabrobot/blob/f489493bcc3c43d7f7d036e2e55ac9b737036a90/pylabrobot/hettich/centrifuge.py#L1165-L1198), [device types](https://github.com/PyLabRobot/pylabrobot/blob/f489493bcc3c43d7f7d036e2e55ac9b737036a90/pylabrobot/hettich/centrifuge.py#L137-L163) and [cached metadata](https://github.com/PyLabRobot/pylabrobot/blob/f489493bcc3c43d7f7d036e2e55ac9b737036a90/pylabrobot/hettich/centrifuge.py#L339-L356) at commit `f489493bcc3c43d7f7d036e2e55ac9b737036a90`. The SHA-256 of the defining file must be `aa1f594d92b4906ccde3af2aaa8215218d3221448d5959ef6393e950e724f4f5`. This gate checks source compatibility only.

| Hall ID | Required class | Cached model | Accepted type codes |
| --- | --- | --- | --- |
| `hettich-mikro-220-robotic` | `HettichMikro220RoboticCentrifuge` | MIKRO 220 POS | 0xE800 or 0xE801 |
| `hettich-rotanta-460-robotic` | `HettichRotanta460RoboticCentrifuge` | ROTANTA 460 R POS | 0xC901 |
| `hettich-rotina-380-robotic` | `HettichRotina380RoboticCentrifuge` | ROTINA 380 POS | 0x8800 |

The [ROTANTA manual AH5680-01EN, page 39](https://www.hettweb.com/wp-content/uploads/2019/09/OM-ROBOTIC-CENTRIFUGE-COMMUNICATION-PARAMETERS-AH5680-01EN.pdf#page=39) describes the generation 2 version format. The reviewed subset accepts only `01.xx` with two decimal digits after the point. This conservative filter can reject other versions. The cached [SDK session](https://github.com/PyLabRobot/pylabrobot/blob/f489493bcc3c43d7f7d036e2e55ac9b737036a90/pylabrobot/hettich/_state.py#L28-L39) must report connected and idle with no recovery pending. A stale session can still contain plausible values.

The [SBS 300 R Robotic datasheet](https://www.hettichlab.com/downloadcenter/Products/Datasheets/SBS300-300R-Robotic_EN.pdf#page=1) documents a serial interface. This review found no corresponding class or model code in PR 1217. A [separate SiLA service check](sila_service.md) covers the connector only. The refrigerated ROTINA 380 variant is excluded.

Use `python3 -B -I run.py test test_hettich_identity` to exercise synthetic handles and failure controls. The fixtures simulate the source check and never load the SDK. No hardware was contacted.
