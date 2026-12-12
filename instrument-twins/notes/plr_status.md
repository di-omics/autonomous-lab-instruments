# Read-only PyLabRobot status checks

The source is the [pinned PyLabRobot checkout](https://github.com/PyLabRobot/pylabrobot/tree/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot). Each [binding](../drivers/readbacks/plr_status.py) names the concrete module, class, request and result. Each method was checked at this revision without instantiating the driver. Installed versions, licensed dependencies, host authorization, firmware behavior and physical results still require separate confirmation.

The host supplies an idle, previously connected handle and confirms its Hall model. The readback makes one SDK request. It never initializes a device, starts a run or retries a failure. SDK internals and host session state still matter. Unit identification is operator-supplied unless the method can match an independent serial. The timestamp is a host observation. These checks carry no hardware benchmark score.

```python
from drivers.readbacks import binding_for

check = binding_for("opentrons-flex")
print(check.describe())  # software lookup only
```

Call the selected async operation with the approved handle and an independently confirmed `host_confirmed_hall_id`. For a serial check also pass `expected_serial`. Unrecognized responses raise an error. No solver can override the selected ID. Keep any local serials private.

| Models | Readback at the source revision |
| --- | --- |
| [Agilent BenchCel 4R](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/agilent/benchcel/benchcel.py#L460-L477) | Raw gripper position cross-checked against its payload. No inference about pose accuracy. |
| [Agilent VSpin Access2 loader](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/agilent/vspin/access2.py#L313-L316) | Loader firmware identifier. |
| [Azenta XPeel](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/azenta/xpeel.py#L145-L150) | Three error codes, including nonzero values. |
| [Byonoy Luminescence 96 Automate](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/byonoy/luminescence_96.py#L26-L29) | [API version](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/byonoy/driver.py#L308-L314) on the Automate handle. |
| [KBiosystems Ultraseal PRO and XTPro](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/kbiosystems/sealer.py#L270-L277) | Integer temperature reported by the shared base class. |
| [LI-COR Odyssey Classic](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/li_cor/odyssey/odyssey.py#L334-L350) | Scanner state only, with the current user omitted. |
| Opentrons Flex and OT-2 | Robot health. Verify serial plus OT-3 Standard or OT-2 Standard before reporting software version. |
| BioTek EL406, BTX Gemini X2, industrial MT-SICS family | Serial match. An MT-SICS unit must support I4. |
| Agilent PlateLoc and VSpin | The reader's cycle flag or signed RPM. A cycle flag alone cannot verify a seal. |
| Azenta a4S and FluidX IntelliXcap 96 | Current temperature or the three reported firmware identifiers. |
| Byonoy Absorbance 96 Automate | List available wavelengths, without reading a plate. |
| HighRes LidValet, KBioscience KUBE, KBiosystems Ultraseal ePRO | Firmware identification. Both K-series bindings depend on upstream implementations marked work in progress. |
| Thermo Scientific ALPS 300, 3000, 5000 | Reported heater temperature via their shared sealer base class. |
| Cytomat 2 C425, 2 C450 Shake, 5C, 6000 and 6002 | Temperature, contingent on the selected backend's exact configured Cytomat model. Other labels are excluded. |

The optional verification script `python3 -B -I tools/check_readback_sdk.py /path/to/pylabrobot` checks 54 catalog signatures and 40 additional signatures for the SDK inventory methods at the pin. IDs and methods can repeat between these checks. The 54 checks include the 28 entries above, four [BioTek](gen5_identity.md), 13 [INHECO](inheco_status.md), three [HighRes](highres_identity.md), one [VANTAstar](vantastar_status.md) and five [OT-2 module](ot2_modules.md) entries. Multiple entries can share a method. The three HID descriptor reads are outside the method check. The script also exercises the OT-2 parser with synthetic in-memory responses. Use an isolated Python environment with compatible dependencies and the trusted SDK checkout. No credentials or devices are needed.
