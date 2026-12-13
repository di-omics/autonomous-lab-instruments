# Optical reader status and identity

[Four conditional bindings](../drivers/readbacks/optics_status.py) · [Offline tests](../tests/test_optics_status.py)

These readers require an existing, isolated host handle and independent confirmation of the exact catalog ID. None creates, opens, selects, initializes, moves or closes a device. Keep the session lifecycle and native timeouts under host control. A successful receipt always has `hardware_verified=false`. It cannot establish measurement accuracy, device readiness or permission for further operations.

## SpectraMax ABS Plus and iD3

Molecular Devices' [SoftMax Pro Automation API guide 5049094 E, page 101](https://www.moleculardevices.com/sites/default/files/en/assets/user-guide/br/softmax-pro-api-reference-guide-5049094e.pdf#page=101) lists case-sensitive tokens. The [earlier revision D, page 91](https://manualzz.com/doc/77195552/molecular-devices-softmax-pro-software-reference-guide) spells the ABS Plus token differently. This binding accepts only the revision E profile. It requires a host-confirmed applicable guide (`5049094 E`) and the exact selected reader token. The software version alone is insufficient.

| Hall ID | Host token |
| --- | --- |
| `molecular-devices-spectramax-abs-plus` | `AbsPlus` |
| `molecular-devices-spectramax-id3` | `SpectraMax iD3` |

The only query on the already selected reader is [GetInstrumentStatus, page 71](https://www.moleculardevices.com/sites/default/files/en/assets/user-guide/br/softmax-pro-api-reference-guide-5049094e.pdf#page=71). The [status enumeration, page 116](https://www.moleculardevices.com/sites/default/files/en/assets/user-guide/br/softmax-pro-api-reference-guide-5049094e.pdf#page=116) and [event contract](https://www.moleculardevices.com/sites/default/files/en/assets/user-guide/br/softmax-pro-api-reference-guide-5049094e.pdf#page=111) support reuse of the [existing queue correlation and callback checks](softmax_status.md). The same isolated .NET client, drained queue, callback dispatch and native deadline conditions apply. The status carries no reader identity. A valid error or offline state remains an error or offline state in the receipt.

## Manual Byonoy Absorbance 96

The manufacturer's [manual-only interface and serial query](https://github.com/byonoy-dne/abs96serial/blob/52524a52bcf64679b15f14f7bf8f8394acc2e1cd/Readme.md#L4-L41) and [sample framing](https://github.com/byonoy-dne/abs96serial/blob/52524a52bcf64679b15f14f7bf8f8394acc2e1cd/abs96serial.py#L5-L22) support one `!SN()` request on a caller-supplied line for `byonoy-absorbance-96`. The Automate model uses a different interface.

**Conditional reply shape.** The source does not establish a universal serial payload format. The local profile requires a prior host-confirmed example with an exact echo, one bare serial and the corresponding end marker, all CRLF terminated. Without that independent evidence, leave this route unqualified. The serial must match an independent unit label. The receipt omits its value. The local profile restricts identifiers to 3 through 40 ASCII letters, digits, underscores and hyphens, starting with an alphanumeric character and containing at least one nonzero digit.

The host must supply an already synchronized exclusive line with bounded read and write timeouts of at most five seconds each. The code checks for pending data before and after a bounded read. Those checks cannot rule out a delayed stale reply. The code does not retry, clear buffers or change serial settings.

## Standard Byonoy Luminescence 96

The pinned PyLabRobot [standard and Automate factories](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/byonoy/luminescence_96.py#L331-L373) use the same class. This check accepts only the standard reader resource with its unmodified factory geometry and absent pickup preference. These are software hints. The host must confirm the physical variant independently. The asynchronous binding for `byonoy-luminescence-96` reads the [unsigned API version](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/byonoy/driver.py#L308-L314) once. Local policy rejects zero and the all-ones sentinel. This readback carries neither model nor serial.

## Verification

`python3 -B -m unittest tests.test_optics_status` runs synthetic matching and mismatched replies, wrong model and version guards, stale events, error handling and timeout checks. No licensed client, real serial transcript or physical reader was tested.
