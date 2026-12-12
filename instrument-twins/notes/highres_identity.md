# HighRes store identity and firmware

The [adapter](../drivers/readbacks/highres_identity.py) uses one asynchronous [PyLabRobot version query](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/high_res/sample_storage/driver/driver.py#L491-L499) on an already selected host handle. It performs no discovery, setup, transfer, environment control or retry. A transport error may cause [the upstream driver to close its own connection](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/high_res/sample_storage/driver/driver.py#L444-L467).

| Hall ID | Required SDK class and reported product |
| --- | --- |
| `highres-biosolutions-ambistore` | [AmbiStore](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/high_res/sample_storage/ambi_store.py#L4-L15) |
| `highres-biosolutions-steristore` | [SteriStore](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/high_res/sample_storage/steri_store.py#L4-L7) |
| `highres-biosolutions-tundrastore` | [TundraStore](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/high_res/sample_storage/tundra_store.py#L4-L11) |

The pinned SDK explicitly marks AmbiStore and TundraStore hardware support as unverified. The upstream [SteriStore test](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/high_res/sample_storage/tests/driver_tests.py#L324-L329) shows the supported metadata shape. A class match is insufficient because [the configured model can be overridden](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/high_res/sample_storage/driver/driver.py#L153-L167).

```python
from drivers.readbacks.highres_identity import read_version

receipt = await read_version(handle, hall_id=selected_id,
                             host_confirmed_hall_id=operator_id,
                             expected_serial=private_label_serial)
```

The caller must supply an independent serial from the store's physical label. The local policy accepts up to 64 ASCII letters, digits, periods, underscores and hyphens, with an alphanumeric first character and at least one nonzero digit. The product and serial must match exactly. Firmware must contain two to four decimal components and a nonzero digit. The SDK [permits missing fields](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/high_res/sample_storage/driver/types.py#L19-L27), which this check rejects for the three required values. It compares those fields with the same SDK [parsed dictionary](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/high_res/sample_storage/driver/protocol.py#L16-L23). Only the parsed values are visible to the adapter, so duplicate keys in original text cannot be detected. The returned receipt omits serial numbers, build codes and raw replies.

## Verification

Run `python3 -B -m unittest -v tests.test_highres_identity` from the checkout. The simulated SDK cases cover all three IDs, including sibling classes, mismatched inventory and unit labels, parser inconsistencies, missing data, exceptions and timeout. An additional offline check used the pinned SDK's real classes and version parser with a synthetic command response for each model, testing matching and wrong serials. Physical compatibility and independent firmware confirmation are pending on all three models.
