# Three read-only metadata checks

[Implementation](../drivers/readbacks/device_metadata.py) · [Offline tests](../tests/test_device_metadata.py)

Each binding reads a version from a host-selected interface. Only the OptiMelt reply also contains a serial number. Every receipt sets `hardware_verified` to false. None of these checks measures performance, starts a run, or changes an instrument setting.

| Hall entry | Accepted evidence | Remaining uncertainty |
| --- | --- | --- |
| `stanford-research-systems-mpa100-optimelt` | A matching MPA100 identification string and an independent five-digit serial. The three-digit firmware field retains leading zeros. | The widths follow the manual's example. Other revisions need their own evidence. The historical interface census predates this source review. |
| `ismatec-reglo-icc` | A four-digit version on a dedicated USB session, retained as reported. | Identity comes from the host. This reply contains no unit number. Other transports are outside scope. |
| `yolink-smart-power-strip` | The current firmware field from a host-confirmed YS6801-UC SDK handle. | The cloud reply may be cached. A successful call cannot establish the hardware identity or the state of any outlet. |

## Serial evidence

The [OptiMelt manual, Appendix D](https://www.thinksrs.com/downloads/pdfs/manuals/MPA100m.pdf#page=114) defines line termination and the [identification response](https://www.thinksrs.com/downloads/pdfs/manuals/MPA100m.pdf#page=116). The [Reglo ICC manual, revision C, section 14.4](https://lab-eu.com/ws/media-library/631669bb23034f5db21c4b4ec31587ff/14-036-e-ismatec-reglo-icc-english-revc.pdf#page=18) describes point-to-point USB. [Section 18.6.1](https://lab-eu.com/ws/media-library/631669bb23034f5db21c4b4ec31587ff/14-036-e-ismatec-reglo-icc-english-revc.pdf#page=31) gives a firmware example.

The binding expects a single-use `USBSession` over an existing exclusive pySerial-style port with finite read and write timeouts. It rejects queued bytes, short writes, missing terminators and ambiguous frames. The host must establish synchronization independently. An empty receive buffer cannot exclude a stale response in flight. The MPA100 also requires `expected_serial` from a separate label record. The receipt omits that serial.

## YoLink evidence

The [manufacturer's product guide](https://www.yosmart.com/help/docs/products/YS6801-UC/YS6801-UC_instruction.pdf) and [pinned SDK class](https://github.com/YoSmart-Inc/yolink-api/blob/022ccecfac53053b3e9af62ac54042459c6142ab/yolink/devices/multi_outlet.py#L9-L20) identify the supported variant. The [MultiOutlet API, section 6](https://doc.yosmart.com/docs/yolinkapi/MultiOutlet/) distinguishes the installed version from an available upgrade. The backend ignores upgrade details.

The host supplies an already authenticated `YoLinkMultiOutlet`, a matching Hall ID and an independent 16-digit hexadecimal device ID. The adapter makes one [SDK call](https://github.com/YoSmart-Inc/yolink-api/blob/022ccecfac53053b3e9af62ac54042459c6142ab/yolink/device.py#L100-L132) using the two [request fields](https://github.com/YoSmart-Inc/yolink-api/blob/022ccecfac53053b3e9af62ac54042459c6142ab/yolink/client_request.py#L6-L20). The [HTTP client](https://github.com/YoSmart-Inc/yolink-api/blob/022ccecfac53053b3e9af62ac54042459c6142ab/yolink/http_client.py#L121-L155) can retry internally. The [typed response](https://github.com/YoSmart-Inc/yolink-api/blob/022ccecfac53053b3e9af62ac54042459c6142ab/yolink/model.py#L24-L35) lacks a message ID. Correlation depends on the SDK. The binding checks the handle again after the call, validates the method and success code, and checks any echoed identity in the payload. It accepts only short version strings with a digit. The pinned SDK needs Python 3.10 or newer. Offline tests use doubles on Python 3.9+.

## Offline verification

From `instrument-twins` run `python3 -B -m unittest tests.test_device_metadata tests.test_device_bindings`. The coverage table counts two synthetic cases per entry. The focused tests add edge cases without increasing those published counts. No port, vendor account, external service or device is needed for the tests.
