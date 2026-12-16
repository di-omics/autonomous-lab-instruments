# PalmSens inventory readback

The nine PalmSens Hall entries have a conditional serial check on an existing PyPalmSens `InstrumentManagerAsync`. A multichannel entry checks one selected channel. No device discovery, connection management, configuration, acquisition or retries occur in this adapter.

The host supplies an independently verified Hall ID, the expected instrument or channel serial, and, where applicable, the SDK channel index. The adapter compares the SDK's reported hardware family, channel and capability serial before and after one asynchronous serial query. The host confirms the retail model because different enclosures can share the same electronics. A connection flag alone cannot establish liveness. The host timestamp records when the query returned. The result omits the serial.

| Hall IDs, with the `palmsens-` prefix omitted | Accepted SDK family | Channel |
| --- | --- | --- |
| `emstat4r`, `emstat4s`, `emstat4x` | EmStat4LR or EmStat4HR | Single |
| `multiemstat4` | EmStat4LR or EmStat4HR | Host-confirmed index |
| `multipalmsens4` | PalmSens4 | Host-confirmed index |
| `nexus` | Nexus | Single |
| `palmsens3`, `palmsens4` | PalmSens3 or PalmSens4 respectively | Single |
| `sensit-bt` | EmStatPico | Single SDK handle |

## Limits and evidence

The family list is a conservative local acceptance policy based on the SDK's enums and vendor model descriptions. Real devices may expose a different enum, omit the cached serial, or report channel identifiers differently. These cases fail closed. The serial must be an exact match of 1 to 64 ASCII letters, digits, underscores or hyphens, beginning with a letter or digit and containing a digit. All-zero and placeholder serials fail. Single handles require SDK channel −1. A valid result establishes agreement with supplied inventory only.

The [PyPalmSens compatibility table](https://github.com/PalmSens/PalmSens-SDK/blob/2395860d11b3049ee26e7d173ff47f423f7a744d/python/docs/zensical/installation.md#L174-L203) lists the models. The pinned SDK provides the [asynchronous serial query](https://github.com/PalmSens/PalmSens-SDK/blob/2395860d11b3049ee26e7d173ff47f423f7a744d/python/src/pypalmsens/_instruments/instrument_manager_async.py#L370-L383), [channel metadata](https://github.com/PalmSens/PalmSens-SDK/blob/2395860d11b3049ee26e7d173ff47f423f7a744d/python/src/pypalmsens/_instruments/instrument.py#L24-L52), [manager capabilities](https://github.com/PalmSens/PalmSens-SDK/blob/2395860d11b3049ee26e7d173ff47f423f7a744d/python/src/pypalmsens/_instruments/capabilities_mixin.py#L28-L39) and [device family definitions](https://github.com/PalmSens/PalmSens-SDK/blob/2395860d11b3049ee26e7d173ff47f423f7a744d/python/src/pypalmsens/_capabilities.py#L520-L545). See also the [pool's channel managers](https://github.com/PalmSens/PalmSens-SDK/blob/2395860d11b3049ee26e7d173ff47f423f7a744d/python/src/pypalmsens/_instruments/instrument_pool.py#L38-L62).

Model references include the [EmStat4 family](https://dev.palmsens.com/es4/es4_main.html), [MultiEmStat4 product description](https://www.palmsens.com/product/multi-emstat4/), [MultiPalmSens4 product description](https://www.palmsens.com/product/multipalmsens4/) and [Sensit BT brochure](https://assets.palmsens.com/app/uploads/2024/11/Sensit-BT-Brochure.pdf#page=8).

## Offline verification

Run `python3 -B -m unittest tests.test_potentiostat_identity` from the `instrument-twins` folder. The tests use synthetic handles and exercise serial mismatches, family and channel mismatch, disconnected handles, timeouts and changes during the read. No vendor runtime or physical instrument was used. A host-side comparison with the exact selected unit and channel remains outstanding.
