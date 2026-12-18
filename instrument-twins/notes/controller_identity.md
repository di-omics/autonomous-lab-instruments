# Controller identity and status checks

All evidence here is synthetic. An independent host identifies the model and endpoint, grants exclusive use of an idle session and confirms the exact controller variant. These checks do not open a device, run setup or update firmware. A timeout, error or mismatch ends the attempt. Have the host reestablish a synchronized session after any ambiguity. The serial records require an existing 8N1 connection with bounded read and write timeouts and no pending bytes.

## C1000 Touch

Compare the [captured device descriptor](https://github.com/RByers/zpcrweb/blob/f66662ed5b6223fabb9598fcb5ac009e27ccffbb/docs/usb.md#L51-L65) to the host's bus and address plus one standard [PyUSB device descriptor read](https://github.com/pyusb/pyusb/blob/3241c0e6a7debafd7597925e8403d9d3ea02ed93/usb/core.py#L1057-L1107). This requires an already open handle under its resource lock. No vendor request, bulk transfer, device discovery or interface claim. The descriptor identifies the captured controller family only. The attached head, unit serial and installed firmware remain unknown.

## OT-One

Read one [Smoothieware SD configuration field](https://github.com/di-omics/opentrons-drivers/blob/59ce1689c4e1aeccd29130a51a35d8be91564c50/ot_driver.py#L383-L392) with the [serial framing](https://github.com/di-omics/opentrons-drivers/blob/59ce1689c4e1aeccd29130a51a35d8be91564c50/ot_driver.py#L262-L267). Only the label, decimal value and exact acknowledgement are accepted. The synthetic fixture uses CRLF. A real controller may use another line ending or have no such field. The setting does not establish measured travel, limits or safe operation. No board initialization or buffer reset.

## LightCycler 480 II

The [startup handshake](https://github.com/Koeng101/lightcycler-demo/blob/d38c0cc726b614c26c3834ca0732ccb0d1365932/lightcycler.py#L569-L591) supplies the [cached revision](https://github.com/Koeng101/lightcycler-demo/blob/d38c0cc726b614c26c3834ca0732ccb0d1365932/lightcycler.py#L44-L54). Require the five expected connection slots, the 8/HTC controller field, an independent host revision and the current keepalive peer. The check does not send network data or refresh the cache. A stale handshake cannot establish live firmware compatibility.

## Cavro XLP 6000

Request the [DT status byte](https://github.com/K-Dense-AI/lab-instrument-mcps/blob/46545ea7eb818249a524c3340dc80657f448430f/servers/biology/tecan-cavro-pump/src/labmcp_cavro/driver.py#L141-L164) on a dedicated controller already communicating in [DT mode](https://github.com/K-Dense-AI/lab-instrument-mcps/blob/46545ea7eb818249a524c3340dc80657f448430f/servers/biology/tecan-cavro-pump/src/labmcp_cavro/server.py#L68-L75) at address 1. Accept only a complete status frame with no error or additional data. Busy is reported explicitly. The upstream project labels this [simulated](https://github.com/K-Dense-AI/lab-instrument-mcps/blob/46545ea7eb818249a524c3340dc80657f448430f/servers/biology/tecan-cavro-pump/README.md#L10-L13). The status alone cannot identify the pump or establish suitability for use.

## Teleshake 1536

Compare the [GetSerial field](https://github.com/OSLA-project/Teleshake-1536/blob/1bb4914478386c760d3cddc06fe8d514bbac2ca1/src/sila2_driver/thermoscientific/teleshake1536/api/teleshake.py#L153-L158) in a single [six-byte reply](https://github.com/OSLA-project/Teleshake-1536/blob/1bb4914478386c760d3cddc06fe8d514bbac2ca1/src/sila2_driver/thermoscientific/teleshake1536/api/frame.py#L33-L114). Require address zero, matching command, checksum, idle drive and no error. A mismatch cannot trigger a second command. Confirm the identifier's meaning separately before treating it as a unit serial.

## BlueWasher

Read the [RACKOUT sensor](https://github.com/pharmbio/robotlab/blob/d2aa090c6fed9ab2bca6b90d1c2792c34b151fb4/labrobots/labrobots/bluewash.py#L224-L239) in an existing automation session. The fixture accepts a single bit followed by a complete success line. No mode switch or initialization on error. Compare the sensor with an independent observation before drawing any conclusion about the carrier or plate.

## HiPeristaltic

Only the ATmega Arduino build with the [timebase getter](https://github.com/gunakkoc/HiPeristaltic/blob/db9a43589ec3b8e9f0624caa9871cc5c3a12e66a/firmware/ATMega_Arduino/HiPeristaltic/HiPeristaltic.ino#L600-L607) in [slot 68](https://github.com/gunakkoc/HiPeristaltic/blob/db9a43589ec3b8e9f0624caa9871cc5c3a12e66a/firmware/ATMega_Arduino/HiPeristaltic/HiPeristaltic.ino#L659-L700) is in scope. Require the complete constant response including its checksum. This clock divider does not identify a unique firmware release.

## PlateCrane EX

Compare the [GETPOS tuple](https://github.com/AD-SDL/hudson_platecrane_module/blob/13f6101b3eadd441fd626fb33bc018467d211eeb/src/platecrane_driver/platecrane_driver.py#L153-L174) to an independently supplied display record. Only four signed integers on one line are accepted. No command echo, expression evaluation, automatic retry, initialization or motion. Agreement cannot prove physical placement.

## Infinite F200 PRO

The filter-based [F200 PRO connector](https://github.com/kaisei0316/tecan-infinite-connector/blob/30ab72f27503a47809c2f1e8c38f0131d54c7d8c/README.md#L10-L11) documents an [excitation filter query](https://github.com/kaisei0316/tecan-infinite-connector/blob/30ab72f27503a47809c2f1e8c38f0131d54c7d8c/src/tecan_infinite_connector/driver.py#L251-L265) and supplies [observed codes](https://github.com/kaisei0316/tecan-infinite-connector/blob/30ab72f27503a47809c2f1e8c38f0131d54c7d8c/tests/test_driver.py#L21-L29). Use the already claimed [PyLabRobot 0.2.2](https://github.com/kaisei0316/tecan-infinite-connector/blob/30ab72f27503a47809c2f1e8c38f0131d54c7d8c/pyproject.toml#L11) USB transport directly. The backend command helper can restart the reader following a timeout. Accept only the bare ASCII form for four populated slots and compare it to the host inventory. Verify USB framing separately. The USB family ID alone cannot select this model.

## Cytomat 2 C-LiN and Cytomat 10

A host must confirm the [Cytomat 2 LiN interface](https://github.com/smartlab-network/open-cytomat/blob/50c4a4e38ce5e79b222f1261ea48c822dc64726d/docs/SD_Cytomat_2_Lin__50113635A__DE.pdf). Read the [overview byte](https://github.com/smartlab-network/open-cytomat/blob/50c4a4e38ce5e79b222f1261ea48c822dc64726d/src/cytomat/serial_port.py#L185-L211) once. For the Cytomat 10 the host must separately confirm the [PSS 50132654 rev. E dialect](https://github.com/PyLabRobot/pylabrobot/blob/24d8901c4f880613667ff86ad947837ad90a4ccf/pylabrobot/legacy/storage/cytomat/cytomat.py#L81-L138). The manual number identifies the command set, not the installed firmware revision. The C2C_50 type appears in the family enumeration but is absent from that implementation’s supported models. No 24 C or C2C_50 support follows from this route.

The [register definition](https://github.com/PyLabRobot/pylabrobot/blob/24d8901c4f880613667ff86ad947837ad90a4ccf/pylabrobot/legacy/storage/cytomat/constants.py#L1-L29), [decoding](https://github.com/PyLabRobot/pylabrobot/blob/24d8901c4f880613667ff86ad947837ad90a4ccf/pylabrobot/legacy/storage/cytomat/schemas.py#L15-L31) and [simulated C10 replies](https://github.com/PyLabRobot/pylabrobot/blob/24d8901c4f880613667ff86ad947837ad90a4ccf/pylabrobot/legacy/storage/cytomat/cytomat_tests.py#L133-L145) distinguish busy (bit 0), ready (bit 1) and transfer station occupancy (bit 7). Previously the LiN reader interpreted bit 1 as another busy flag. Both flags are now reported independently. For example, 0x82 sets the ready and occupied bits and clears busy. A warning or error rejects the reply. A single status snapshot does not authorize a transfer. [Tests](../tests/test_controller_identity.py) cover every byte for both variants.

## KingFisher Flex

Compare a single [VER reply](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/thermo_fisher/kingfisher/flex/flex.py#L290-L302) with the idle SDK session and independent serial and revision records. The [existing connection](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/thermo_fisher/kingfisher/flex/connection.py#L270-L291) can mark itself failed after an interrupted command. Stop there. No setup, recovery or motion.

## Vapourtec SF-10

Check the [GV response](https://github.com/emgardner/vapourtec-sf10/blob/e35a54b888194648fcccdcd3aeeb2ea1dc4681f3/src/sf10.rs#L35-L50) against an independent revision on an existing remote session. Only the [upstream test format](https://github.com/emgardner/vapourtec-sf10/blob/e35a54b888194648fcccdcd3aeeb2ea1dc4681f3/tests/sf10.rs#L132-L139) is in scope. The upstream constructor changes mode. This route never calls it.

## Cytomat Tower Shaker

The host must confirm the attached tower, the exact status interface and the
PSS software ID 50122578. The [software guide, section 2.1.1](https://github.com/smartlab-network/open-cytomat/blob/7b67fc4b6bb7f779a13a578c40ba4ada3b18512f/docs/SD_Cytomat_2_Lin__50113635A__DE.pdf)
distinguishes that variant from the one without a tower. The
[shaker controller](https://github.com/smartlab-network/open-cytomat/blob/7b67fc4b6bb7f779a13a578c40ba4ada3b18512f/src/cytomat/shaker_controller.py#L11-L25)
defines the parameter read. Use only a synchronized, dedicated session. The
[serial reference](https://github.com/smartlab-network/open-cytomat/blob/7b67fc4b6bb7f779a13a578c40ba4ada3b18512f/src/cytomat/serial_port.py#L185-L225)
accepts a wider range of replies and can retry. Here only one tightly framed
integer matching an independent display value qualifies. The prefix does not
echo the tower. A parameter match does not measure rotation or identify the
attached hardware. No fault reset, start, stop or configuration change occurs.

## Hamilton PSD/4

One firmware check for a dedicated, already synchronized standard-protocol
session at switch position zero. The host owns the sequence and must supply
an independent revision. The [firmware inquiry](https://github.com/fuzikt/psd_mvp_control/blob/ff6af95ebaaea6fe250eaa23eb97f156fdf78731/hw_classes/psd_pump.py#L437-L438)
and [reference framing](https://github.com/fuzikt/psd_mvp_control/blob/ff6af95ebaaea6fe250eaa23eb97f156fdf78731/hw_classes/serial_com.py#L37-L84)
use the standard format. Only the single-device variant without a sync prefix
is in scope. The response carries the controller address, so a shared channel
would not establish which unit replied.

The manufacturer's [MICROLAB PSD/4 manual, 8892-01b](https://groups.google.com/g/honolulu-makerspace/c/HNdJCgVvfgo)
describes the status byte in chapter 6 and addressing, framing and checksum
in chapter 7. The comparison rejects faults, a busy reply, truncation, an
unexpected address or checksum, and changed firmware. It does not retry,
reset anything or install a version. Fixtures use fictional revision strings.
Confirm the exact dialect, frame and label on an authorized host.
