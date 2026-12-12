# Inventory queries on existing SDK handles

These 22 Hall entries have one narrow read-only operation each. The operator confirms the exact Hall entry and supplies an already connected object of the reviewed class. SDK class checks constrain routing. A matching identifier cannot establish physical performance. A nonzero status is data, never permission to continue. No serial is returned.

The [adapter](../drivers/readbacks/fleet_identity.py) and [synthetic tests](../tests/test_fleet_identity.py) cover the following methods from [PyLabRobot at 7570815](https://github.com/PyLabRobot/pylabrobot/tree/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot). Paths below are relative to that source tree.

| Model or family | Readback | Evidence and limits |
| --- | --- | --- |
| Access2 | Controller firmware | agilent/vspin/access2.py line 313 |
| Big Bear shaker | Serial match | big_bear/orbital_shaker.py line 244. Only a single unit. |
| XPeel | Three status codes | azenta/xpeel.py line 145. No interpretation. |
| Luminescence 96 Automate | API version | byonoy/driver.py line 308. No claim for the separate base model. |
| Mantis v3, v4 and LC3 | Board firmware | formulatrix/mantis/driver/master.py line 498. LC3 uses the carousel selector. The default board is shared across generations. |
| Hamilton PREP | Firmware | hamilton/prep/driver/master.py line 1038. Missing data is rejected. |
| STAR, STARlet, STARPlus | Master firmware and SDK date | hamilton/star/driver/master.py line 825. The host identifies the frame. The SDK may infer date components. |
| AmbiStore, SteriStore, TundraStore | Firmware with model and serial checks | high_res/sample_storage/driver/driver.py line 491. Only exact product labels are accepted. |
| MicroSpin | Version with serial match | legacy/centrifuge/highres/microspin_backend.py line 745. Firmware report fields may vary. |
| SpectraMax Plus 384 | Firmware tokens | molecular_devices/spectramax/base.py line 277. Excludes M5e. |
| Spark 20M | Configured serial match | legacy/plate_reading/tecan/spark20m/controls/config_control.py line 26. Requires an exact string from the legacy config handle. |
| Ultraseal PRO and XT PRO | Status mask | kbiosystems/sealer.py line 164. The model-specific enum must match. |
| OT-2 Magnetic Module, GEN1 and GEN2 | Attached model by serial | opentrons/ot2/ot2.py line 120. The generic entry accepts either documented generation. The specific entries require an exact match. |

Tests use synthetic SDK replies. These include malformed or mismatched data and timeouts. SDK signature inspection is separate. Device communication, licensing, host configuration and physical behavior remain unverified.
