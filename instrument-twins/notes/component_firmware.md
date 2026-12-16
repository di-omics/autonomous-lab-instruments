# Component firmware

[Adapters](../drivers/readbacks/component_firmware.py) · [Synthetic checks](../tests/test_component_firmware.py)

Both async reads require an already open, exclusively held PyLabRobot session, the matching Hall ID and a separate host confirmation of the model. The class path and connection flags check the SDK contract. Only the host can establish the physical unit. Neither adapter opens a connection, starts a device, or confirms readiness. All tests use synthetic replies.

## PAA KX2

For `paa-kx2`, [request_drive_version](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/paa/kx2/kx2.py#L2204-L2208) reads one drive. The selected node must agree with the host's independent confirmation and occur once in the [four standard drive nodes](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/paa/kx2/kx2.py#L239-L249). The reply has no node identifier. This scope excludes the optional barcode reader.

The SDK returns ASCII text. We accept only two to four numeric parts separated by dots, up to eight digits each, with an optional V or v prefix. This conservative local rule needs comparison with real firmware strings. The wrapper makes one call. The [CANopen transport](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/io/canopen.py#L231-L240) may use multiple frames and delegates retries to its underlying library.

## Revvity Celigo

For `revvity-celigo`, [request_controller_info](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/revvity/celigo/celigo.py#L736-L754) returns board metadata. The expected nonnegative controller index must match the cached and returned [ControllerInfo](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/revvity/celigo/celigo.py#L153-L159). We retain the index and three firmware bytes as a dotted version. The index is local to the controller and cannot identify a unique instrument.

The adapter checks the pinned SDK's private `_connected` flag. Review that assumption before changing SDK versions. One wrapper call can cause up to three SDK attempts on retryable acknowledgements. The [SDK may purge both transport buffers after a failure](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/revvity/celigo/celigo.py#L644-L690), including cancellation. The host owns deadlines and session recovery.
