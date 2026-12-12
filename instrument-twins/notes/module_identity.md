# Inventory readbacks for Inheco and QInstruments

These 20 Hall entries have one read-only SDK query apiece. They include a grouped MP / DWP entry that overlaps two individual entries. None has been qualified on hardware here. Simulated replies exercise the adapter boundary and cannot establish physical accuracy.

The [adapter](../drivers/readbacks/module_identity.py) requires an existing idle handle and an independently confirmed Hall ID. The caller retains the session and controls its transport timeout. The adapter does no discovery, connection setup, reset, actuation, retry or cleanup. Confirm model and firmware on site. SDK class names guard against accidental mismatches and cannot authenticate hardware.

## Inheco

PyLabRobot revision [7570815](https://github.com/PyLabRobot/pylabrobot/tree/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot) was checked by importing classes and inspecting method signatures, without constructing them.

- **CPAC Microplate, CPAC Ultraflat and ThermoShake** use [request_device_info](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/inheco/temperature_controller.py#L48) to compare an independent serial at the selected slot. The host supplies the slot and serial. [Microplate](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/inheco/cpac.py#L9) requires a host-confirmed generic CPAC handle, whose model label may be absent. Ultraflat and [ThermoShake](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/inheco/thermoshake.py#L107) require exact factory labels. AC and RM are excluded because their factories raise NotImplementedError. The control boxes and TeleShake 95 have no independent readback in this batch.
- **Five single-plate incubator entries** use [request_incubator_type](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/legacy/storage/inheco/incubator_shaker_backend.py#L539) with a host-confirmed stack index. The reply must match the requested MP, DWP or corresponding shaker type. The grouped entry accepts either non-shaker type and returns which one the SDK reported. This identifies a type, leaving unit identity to the host.
- **ODTC 96, ODTC 384 and SCILA** return a status string from [ODTC](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/inheco/odtc/odtc.py#L218) or [SCILA](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/inheco/scila/scila.py#L140). The adapter checks the configured ODTC variant. Unknown replies fail. A recognized error state remains an error state and a successful read grants no permission to operate.

## QInstruments

Nine [QInstruments article numbers](https://www.qinstruments.com/fileadmin/Article/MANUALS/Integration-manual-en.pdf#page=20) are mapped from the Integration Manual 010.8, pages 2, 6, 8 and 20. The reviewed PDF digest is `b4b7c76fc078d1a67cb766cb79f877546951caa3cc53ece8f8145884d23f6fb8`.

The host confirms the article and serial from a separate record. The adapter compares the SDK serial response as text, preserving leading zeros. The pinned control-lab-ly source defines [QInstrumentsDevice.getSerial](https://github.com/kylejeanlewis/control-lab-ly/blob/9832c1aa19140e2d3e46cdd2682ee21be48d3612/controllably/Make/Mixture/QInstruments/qinstruments_api/qinstruments_api.py#L323-L331) in the nested `qinstruments_api.qinstruments_api` module. The [package initializer](https://github.com/kylejeanlewis/control-lab-ly/blob/9832c1aa19140e2d3e46cdd2682ee21be48d3612/controllably/Make/Mixture/QInstruments/qinstruments_api/__init__.py#L3) re-exports that class, so the class check uses its defining module. Verification covers source inspection and synthetic handles only.

The synchronous method runs in a worker thread and requires exclusive use of a handle that supports this. Cancelling the awaiting task cannot interrupt that worker. The adapter returns only a match flag and never exports the serial. The caller is responsible for private SDK logging.

## Offline checks

Run `python3 -B -m unittest tests.test_module_identity`. The [synthetic harness](../tests/test_module_identity.py) checks one successful reply, an invalid or mismatched reply, a pre-query model rejection and a timeout per entry. It also tests slot, article and variant mismatches and rejects placeholder serials. It imports no device SDK.
