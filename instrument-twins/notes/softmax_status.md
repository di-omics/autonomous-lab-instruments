# SoftMax Pro reader status

The [readback](../drivers/readbacks/softmax_status.py) issues a single `GetInstrumentStatus()` on a host-supplied SoftMax Pro Automation client. The SDK returns a command ID first and the status later. The driver returns the matched status, command ID, host UTC timestamp and host-attested Hall ID. The status supplies no model or serial. A successful reply leaves `hardware_verified` false.

## Scope

The [reader list in the SoftMax Pro Automation API Reference Guide 7.0, 5049094 A, page 80](https://github.com/GormleyLab/Spectramax/blob/7940d4064663d576cbe8b1200e529f3acc1ef924/spectramax_API.md?plain=1#L4272-L4342) supplies the case-sensitive identifiers. The adapter never selects a reader. Confirm both the active reader and the physical nameplate independently before supplying the following pair.

| Hall ID | Host reader token |
| --- | --- |
| `molecular-devices-filtermax-f5` | `FilterMax F5` |
| `molecular-devices-flexstation-3` | `Flexstation III` |
| `molecular-devices-spectramax-gemini-em` | `GEMINI EM` |
| `molecular-devices-spectramax-plus-384` | `PLUS384` |
| `molecular-devices-spectramax-i3x` | `SpectraMax i3x` |
| `molecular-devices-spectramax-m5e` | `SPECTRAmax M5e` |
| `molecular-devices-spectramax-paradigm` | `SpectraMax Paradigm` |

The [7.1.2 release notes, page 18](https://www.moleculardevices.com/sites/default/files/en/assets/user-guide/br/softmax-pro-release-notes-7-1-2.pdf#page=18) mention updated documentation for ABS Plus and iD3. Both are absent from the reviewed 7.0 token list. A [separate reader](optics_status.md) covers both under guide 5049094 E only, with independent host confirmation.

## Host contract

Use a dedicated, already-open, operator-approved `SoftMaxPro.AutomationClient.SMPAutomationClient` from a licensed host installation. The [pinned Python wrapper](https://github.com/GormleyLab/Spectramax/blob/7940d4064663d576cbe8b1200e529f3acc1ef924/spectramax.py#L19-L30) identifies the .NET namespace and assemblies. This adapter checks the CLR class and assembly name, subscribes to the two event streams for the duration of the query, and removes its own handlers. It never initializes or disposes the client. The host must keep the instrument selection fixed and the event dispatcher running on a separate thread. Calls are synchronous and require exclusive use of a drained client queue.

```python
from drivers.readbacks.softmax_status import read_status

record = read_status(handle, hall_id=selected_id, host_confirmed_hall_id=operator_id,
                     reader_token=observed_reader_token, timeout_s=5)
```

The [status method on page 59](https://github.com/GormleyLab/Spectramax/blob/7940d4064663d576cbe8b1200e529f3acc1ef924/spectramax_API.md?plain=1#L2978-L2991) and [event tables on pages 87 to 89](https://github.com/GormleyLab/Spectramax/blob/7940d4064663d576cbe8b1200e529f3acc1ef924/spectramax_API.md?plain=1#L4794-L4877) define the contract. A matching error takes precedence over its subsequent completion. A status of `TIMEOUT` is distinct from a missing callback. An actual SDK error may clear queued work, hence the dedicated client requirement.

The local checks accept a nonnegative Int32 ID, exact uppercase states and callbacks from the supplied client. The guide uses `QueueId` in a table and [`QueueID` in a code example](https://github.com/GormleyLab/Spectramax/blob/7940d4064663d576cbe8b1200e529f3acc1ef924/spectramax_API.md?plain=1#L703-L710). Conflicting values fail. The 32-event limit and maximum 60-second callback timeout are local limits. The timeout cannot interrupt a blocking native invocation. An operator must confirm the installed SDK's binding, callback sender and event representation before relying on the adapter.

## Offline verification

Run `python3 -B -m unittest tests.test_softmax_status -v`. Synthetic handles exercise all seven model bindings, normal, mismatched and failed replies, event timing, stale IDs, wrong senders, cancellation by timeout, response validation and cleanup. The SDK and physical instruments were unavailable. For qualification, compare the status with a contemporaneous host display and record the reader identity, software version and outcome privately.
