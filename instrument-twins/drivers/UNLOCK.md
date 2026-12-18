# Driver unlock ledger

Status: a ledger of evidence read from public sources and local text copies of open drivers. No result is shown here, SYNTHETIC or real. Nothing was run on an instrument. Hardware validation: pending.

For 12 hall instruments with no documented driver, each section says what is known and where, what is not known, the exact evidence that would unlock a driver in the order to collect it, and what must not be done. Command strings come from the open sibling drivers, read as text at a pinned commit; no source says any of these models speaks a sibling's protocol unless the section says so. The same content, for tools: unlock.json, which also carries the full links. Here, a file and line range such as liconic_backend.py L80-L122 refers to the commits listed under Sources at the end.

| Route | Instruments | First evidence to get |
|---|---|---|
| Read-only session with a sibling's open serial text driver | liconic-licotel-lpx, liconic-stx88, thermo-fisher-scientific-cytomat-10-c-series, thermo-fisher-scientific-cytomat-24-c-series | Interface manual from the maker; else capture |
| Read-only session with a sibling's open USB driver | agilent-biotek-synergy-lx, agilent-biotek-cytation-7, hamilton-microlab-vantage-2-0 | Capture with the vendor software |
| Capture first: reading needs a reset, or no source ties the model to the sibling | agilent-microplate-centrifuge, bio-rad-c1000 | Identity document (G5405-90001; C1000 manual) |
| Read-only session against the maker's own remote server | ziath-datapaq-cube, dispendix-i-dot | Remote Control User Guide v3.18; server version |
| Sub-device: a third-party controller with a published manual | agilent-bravo-vacuum-filtration-station | Controller label and CVC 3000 manual 20901228 |

Rungs, from the driver bench: D0 access with the owner's written yes; D1 listen (2 captures of the vendor software driving the unit); D2 decode; D3 rehearse against a stand-in; D4 ask (read-only queries checked against the display); D5 act (1 operation at a time, with a stop person); D6 drive. A sibling's command map stands in for the D2 map only after the read-only session passes; if it fails, the capture is the route.

## 1. liconic-licotel-lpx

Sibling: PyLabRobot ExperimentalLiconicBackend (LiCONiC STX plate stores). File: pylabrobot/legacy/storage/liconic/liconic_backend.py at commit 757081535b98, licence: MIT. Claims this model: no. Its model list holds STX44, STX110, STX220, STX280, STX500 and STX1000 in climate variants, including NC (no climate); no LPX or other LiCoteL hotel (pylabrobot/legacy/storage/liconic/constants.py L4-L63).

Known:
- Hall: backend none_found, hardware vendor_claim_only, plr not_in_plr. Ladder start: D0, then every rung.
- The maker's LiCoteL pages say the plate hotels give full remote operation and call them software compatible; the maker's drivers page offers only StoreX downloads (hall row; https://www.liconic.com/products/licotel.php and https://www.liconic.com/drivers.html).
- The sibling speaks ASCII lines ending in a carriage return over RS-232 at 9600 baud, 8E1, RTS/CTS, opened by a break, then CR answered by CC (pylabrobot/legacy/storage/liconic/liconic_backend.py L80-L122).
- Read commands in the sibling: RD <flag> and RD DM<register>; error replies E0 to E5 (pylabrobot/legacy/storage/liconic/liconic_backend.py L286-L339).

Not known:
- Whether the LPX has the same PLC serial port and command set. No source opened says so.
- Whether the hotel is reached only through the StoreX TCP/IP server on a PC.
- The flag and register map on a hotel without climate, and its slot numbering.
- Firmware version and the StoreX version the owner runs.

To unlock, in order:
1. Document. The maker's interface or communication manual for the LiCoteL LPX (title and number not found in public). Ask the maker's support, or look in the owner's StoreX installation. The LiCoteL brochure could not be read as text in an earlier pass. Expected: A statement that the LPX uses the STX PLC command set, with its flag and register list. Source: https://www.liconic.com/licotel.pdf ; https://www.liconic.com/drivers.html
2. Read-only session (D4). Open the serial port at 9600 baud, 8 data bits, even parity, 1 stop bit, RTS/CTS. Send a line break longer than 100 ms, wait 150 ms, then send the 2 characters CR followed by a carriage return. Expected: CC followed by CR LF. Any other text: record it verbatim and stop. No reply at all: the port, the line settings or the protocol differ; stop and go to the capture step. Source: pylabrobot/legacy/storage/liconic/liconic_backend.py L80-L122
3. Read-only session (D4). Send RD 1915 (ready flag). Expected: 1 or 0, then CR LF. A reply starting with E (E0 to E5) is a controller error, for example E1 command error: the flag map differs on this model; stop. Source: pylabrobot/legacy/storage/liconic/liconic_backend.py L286-L339; error letters pylabrobot/legacy/storage/liconic/constants.py L66-L72
4. Read-only session (D4). Send RD 1814 (error flag). Only if it answers 1, send RD DM200 (handling error register). Expected: 0 or 1. RD DM200 gives a 5-digit code from the sibling's handling error list (for example 00007 gate open error); compare it with the error shown on the unit. Source: pylabrobot/legacy/storage/liconic/liconic_backend.py L331-L338; codes pylabrobot/legacy/storage/liconic/constants.py L75-L110
5. Read-only session (D4). Send RD 1813 (transfer station plate sensor) twice: once with the station empty, once after the operator has placed an empty plate on it by hand. Expected: 0 when empty, 1 with the plate. The 2 readings must follow what the operator sees. Swapped or constant readings mean the flag map differs. Source: pylabrobot/legacy/storage/liconic/liconic_backend.py L539-L547 (the source marks this read as not yet confirmed on hardware)
6. Capture (D1). If the read-only steps fail: D1 capture on the serial line between the vendor software's PC and the LPX, receive-only tap. Session 1: connect, initialize, move 1 empty plate from slot 1 to the transfer station and back. Session 2: the same with slot 3 and another rack. Log beside it: clock time of each click, slot and rack number, what the operator saw at the station. Expected: Every scripted action appears in both logs; the 2 sessions use different slots. Source: driver-bench ladder D1 (driver-bench/README.md)

Do not:
- No ST, RS or WR command before the read-only steps pass and the owner says yes to the next rung: ST 1801 (activate handling) and ST 1900 (initialize) start the handler, ST 1901 and ST 1902 move the gate, ST 1904 to ST 1909 move plates (pylabrobot/legacy/storage/liconic/liconic_backend.py L124-L268).
- Do not run the sibling's setup() as a whole: it sends ST 1801 right after the handshake (pylabrobot/legacy/storage/liconic/liconic_backend.py L124-L128).
- Do not write the stacker configuration registers DM0, DM5, DM23, DM25: the sibling uses them to set where the handler goes (pylabrobot/legacy/storage/liconic/liconic_backend.py L189-L268).
- Do not send ST 1911 to switch on the shovel sensor; RD 1812 is not read in this session.
- Nothing on the unit without the owner's written yes (D0); the yes names the unit, the session and its limits.
- No firmware writes, no licence key, password or DRM bypass, no interlock overridden or jumpered.
- The vendor software is closed while the session holds the port, and is the only thing that drives the unit if anything goes wrong.

## 2. liconic-stx88

Sibling: PyLabRobot ExperimentalLiconicBackend (LiCONiC STX plate stores). File: pylabrobot/legacy/storage/liconic/liconic_backend.py at commit 757081535b98, licence: MIT. Claims this model: no. STX88 is not in its model list (pylabrobot/legacy/storage/liconic/constants.py L4-L63). The hall also names liconic_module, an open MADSci node over the vendor's StoreX TCP/IP server (licence NOASSERTION, read only), and PyLabRobot pull request 1513 (unmerged).

Known:
- Hall: backend vendor_remote_api (StoreX TCP/IP server driver on Windows, default port 3333), hardware command_accepted. Ladder start: D0, then D4.
- Hall note: mixed plate stacks needed a custom cassette configuration file and independent shakers needed custom vendor functions.
- Same sibling serial protocol as the LPX entry; climate reads RD DM982 (temperature, tenths of a degree), RD DM983 (humidity, 0.1 percent), RD DM984 (CO2, 0.01 percent), RD DM890 (set temperature) (pylabrobot/legacy/storage/liconic/liconic_backend.py L352-L466).

Not known:
- The maker's STX page lists STX44, 56, 66, 110, 140, 220, 280, 500 and 1000 but not STX88 (hall row): the exact model on the unit is not confirmed.
- Whether the PLC serial port is reachable while the StoreX server holds it.
- The unit of the shaker speed register: the sibling cannot tell whether 25 Hz reads 00250 or 00025 (pylabrobot/legacy/storage/liconic/liconic_backend.py L372-L390).
- Shaker on and off commands for this model (the sibling's shaker_status is not implemented, pylabrobot/legacy/storage/liconic/liconic_backend.py L365-L370).

To unlock, in order:
1. Document. The type plate on the unit and the model name the owner's StoreX configuration shows; the maker's STX manual for that model, including its shaker functions. Expected: A model name and a register list that includes the climate and shaker registers. Source: https://liconic.com/products/stx.php ; https://www.liconic.com/drivers.html
2. Read-only session (D4). Open the serial port at 9600 baud, 8 data bits, even parity, 1 stop bit, RTS/CTS. Send a line break longer than 100 ms, wait 150 ms, then send the 2 characters CR followed by a carriage return. Expected: CC followed by CR LF. Any other text: record it verbatim and stop. No reply at all: the port, the line settings or the protocol differ; stop and go to the capture step. Source: pylabrobot/legacy/storage/liconic/liconic_backend.py L80-L122
3. Read-only session (D4). Send RD 1915 (ready flag). Expected: 1 or 0, then CR LF. A reply starting with E (E0 to E5) is a controller error, for example E1 command error: the flag map differs on this model; stop. Source: pylabrobot/legacy/storage/liconic/liconic_backend.py L286-L339; error letters pylabrobot/legacy/storage/liconic/constants.py L66-L72
4. Read-only session (D4). Send RD 1814 (error flag). Only if it answers 1, send RD DM200 (handling error register). Expected: 0 or 1. RD DM200 gives a 5-digit code from the sibling's handling error list (for example 00007 gate open error); compare it with the error shown on the unit. Source: pylabrobot/legacy/storage/liconic/liconic_backend.py L331-L338; codes pylabrobot/legacy/storage/liconic/constants.py L75-L110
5. Read-only session (D4). Send RD DM982, RD DM890, RD DM983, RD DM984. Expected: Integers. DM982 / 10 = actual temperature in degrees C, DM890 / 10 = set temperature; DM983 / 10 = humidity in percent; DM984 / 100 = CO2 in percent. Each must match the display, and the temperature an independent probe. E1 on a register means this model has no such register. Source: pylabrobot/legacy/storage/liconic/liconic_backend.py L352-L363; pylabrobot/legacy/storage/liconic/liconic_backend.py L400-L466
6. Read-only session (D4). Send RD DM39 while the shaker runs at a speed the owner set from the vendor software. Expected: A 5-digit number. If the display shows 25 Hz, 00250 or 00025 settles the unit question the sibling leaves open. Source: pylabrobot/legacy/storage/liconic/liconic_backend.py L372-L379
7. Capture (D1). D1 capture of both sides of the StoreX server: TCP between the client and the server, and the serial line between the server's PC and the unit. Actions: read climate, start and stop the shaker at 2 speeds, load and unload 1 empty plate. Log time, speed, slot, display values. Expected: A map from each StoreX TCP command to the PLC lines it produces, including the shaker functions that no open source names. Source: hall row (StoreX TCP/IP server, port 3333); driver-bench ladder D1

Do not:
- No ST, RS or WR command before the read-only steps pass and the owner says yes to the next rung: ST 1801 (activate handling) and ST 1900 (initialize) start the handler, ST 1901 and ST 1902 move the gate, ST 1904 to ST 1909 move plates (pylabrobot/legacy/storage/liconic/liconic_backend.py L124-L268).
- Do not run the sibling's setup() as a whole: it sends ST 1801 right after the handshake (pylabrobot/legacy/storage/liconic/liconic_backend.py L124-L128).
- Do not write the stacker configuration registers DM0, DM5, DM23, DM25: the sibling uses them to set where the handler goes (pylabrobot/legacy/storage/liconic/liconic_backend.py L189-L268).
- Do not send ST 1911 to switch on the shovel sensor; RD 1812 is not read in this session.
- No WR DM890, DM893, DM894 or DM895 (climate set points) and no ST 1913 / RS 1913 (shaker) before the read-only steps pass and the owner names the limits (pylabrobot/legacy/storage/liconic/liconic_backend.py L341-L398).
- Plates with cultures stay where they are; ask the owner before anything touches climate.
- Nothing on the unit without the owner's written yes (D0); the yes names the unit, the session and its limits.
- No firmware writes, no licence key, password or DRM bypass, no interlock overridden or jumpered.
- The vendor software is closed while the session holds the port, and is the only thing that drives the unit if anything goes wrong.

## 3. thermo-fisher-scientific-cytomat-10-c-series

Sibling: PyLabRobot CytomatBackend (Cytomat 2, 5 and 6000 PSS telegrams) and HeraeusCytomatBackend (older PLC-style Cytomats). File: pylabrobot/legacy/storage/cytomat/cytomat.py ; pylabrobot/legacy/storage/cytomat/heraeus_cytomat_backend.py at commit 757081535b98, licence: MIT. Claims this model: no. Supported models: C6000, C6002, C2C_425, C2C_450_SHAKE, C5C (pylabrobot/legacy/storage/cytomat/cytomat.py L65-L80; pylabrobot/legacy/storage/cytomat/constants.py L145-L151). No Cytomat 10.

Known:
- Hall: backend none_found, hardware vendor_claim_only. Ladder start: D0, then every rung.
- The brochure lists an interface option for integration (hall row). A public LIMS demo repository frames CytoControl PSS telegrams for a mock Cytomat 10 but never opens a port (hall row).
- The vendor's PSS software-control document 50113635 (German, for the Cytomat 2) is hosted in the open-cytomat repository; it exists, it was not opened: https://github.com/smartlab-network/open-cytomat/blob/50c4a4e38ce5e79b222f1261ea48c822dc64726d/docs/SD_Cytomat_2_Lin__50113635A__DE.pdf
- Sibling telegram form: <type>:<command> <params> ending CR LF; checks answer with the command name, actions with ok, errors with er (pylabrobot/legacy/storage/cytomat/cytomat.py L107-L124).

Not known:
- The Cytomat 10 host interface: port, line settings and command set. No public interface manual found.
- Whether CytoControl V8 (named only by the LIMS demo) is what the unit runs.
- Whether either open dialect is accepted at all.

To unlock, in order:
1. Document. The maker's interface (software control) manual for the Cytomat 10 C series, number not found in public; ask the maker's service or the owner's integrator. Read document 50113635 beside it to see how far the telegram list is shared. Expected: A telegram list with framing and line settings for the Cytomat 10. Source: hall row; open-cytomat docs (link under known)
2. Read-only session (D4). Dialect A (Cytomat 2, 5 and 6000 PSS telegrams). Serial 9600 baud, 8 data bits, no parity, 1 stop bit. Send ch:bs followed by CR LF (overview register). Expected: bs followed by a hex value. Its bits, from the sibling: transfer station occupied, device door open, automatic gate open, handler occupied, error register set, warning register set. Check each against the unit (door shut, station empty). er followed by a code is an error reply; er 03 means the telegram structure was not accepted. Source: pylabrobot/legacy/storage/cytomat/cytomat.py L84-L124; register bits pylabrobot/legacy/storage/cytomat/constants.py L5-L17; parse pylabrobot/legacy/storage/cytomat/cytomat.py L195-L206
3. Read-only session (D4). Send ch:be (error register) and ch:bw (warning register). Expected: be 00 and bw 00 on a unit with no fault shown. A non-zero code must match a fault on the unit's display, using the sibling's code lists. Source: pylabrobot/legacy/storage/cytomat/cytomat.py L210-L226; codes pylabrobot/legacy/storage/cytomat/constants.py L22-L50
4. Read-only session (D4). Send ch:it (temperature), then ch:ic (CO2) and ch:ih (humidity) if the unit has them. Expected: The command name, then 2 numbers, set value then actual value, each may carry a leading +. Both must agree with the unit's display within its display resolution, and the actual temperature with an independent probe. Source: pylabrobot/legacy/storage/cytomat/cytomat.py L385-L404
5. Read-only session (D4). Only if dialect A gives no reply at all: dialect B (the older PLC-style Cytomat backend). Serial 9600 baud, 8 data bits, even parity. Send CR and a carriage return; then RD 1813. Expected: CC, then 0 or 1 for the transfer station plate sensor. No reply to both dialects: the unit speaks neither; go to the capture. Source: pylabrobot/legacy/storage/cytomat/heraeus_cytomat_backend.py L23-L94; RD 1813 pylabrobot/legacy/storage/cytomat/heraeus_cytomat_backend.py L183-L190
6. Capture (D1). If both dialects fail: D1 capture between the vendor software (or the owner's scheduler) and the unit. Session 1: connect, read climate, move 1 empty plate from slot 1 to the transfer station and back, open and close the automatic gate. Session 2: the same with another slot. Log clock time, slot, display values, what the operator saw. Expected: Every scripted action in both logs, different slots in the 2 sessions. Source: driver-bench ladder D1

Do not:
- No ll:, mv:, se: or rs: telegram before the read-only steps pass: ll:in initializes the handler, ll:gp moves the gate, ll:sp the shovel, mv: moves plates (pylabrobot/legacy/storage/cytomat/cytomat.py L231-L336).
- Do not reuse the sibling's send_command as-is: on an er reply it sends rs:be to reset the error register on its own (pylabrobot/legacy/storage/cytomat/cytomat.py L125-L156). In this session an er reply is recorded and the session stops.
- Do not run the sibling's setup(): it sends ll:in (initialize) at once (pylabrobot/legacy/storage/cytomat/cytomat.py L95-L98).
- Ask the owner what is inside first: cultures stay undisturbed; no climate set point is written.
- Door and gate interlocks stay as they are; nobody reaches into the unit during the session.
- Nothing on the unit without the owner's written yes (D0); the yes names the unit, the session and its limits.
- No firmware writes, no licence key, password or DRM bypass, no interlock overridden or jumpered.
- The vendor software is closed while the session holds the port, and is the only thing that drives the unit if anything goes wrong.

## 4. thermo-fisher-scientific-cytomat-24-c-series

Sibling: PyLabRobot CytomatBackend and HeraeusCytomatBackend (as for the Cytomat 10). File: pylabrobot/legacy/storage/cytomat/cytomat.py ; pylabrobot/legacy/storage/cytomat/heraeus_cytomat_backend.py at commit 757081535b98, licence: MIT. Claims this model: no. No Cytomat 24 in the supported model list (pylabrobot/legacy/storage/cytomat/cytomat.py L65-L80).

Known:
- Hall: backend vendor_software_only, hardware command_accepted (driven through a scheduler in published work). Ladder start: D0, then every rung.
- Single transfer station for robots; temperature, CO2, humidity and inventory on the unit display (maker's product page and brochure, hall row: https://www.thermofisher.com/order/catalog/product/51033211).

Not known:
- The host protocol and port. Not stated in any source opened; 1 web search in this pass found no interface manual.
- Whether the maker's scheduler ships a Cytomat 24 driver.

To unlock, in order:
1. Document. The maker's interface manual for the Cytomat 24 C series (number unknown); ask the maker's service. Compare with document 50113635 (Cytomat 2). Expected: Telegram list, framing, line settings. Source: https://assets.thermofisher.com/TFS-Assets/CMD/brochures/br-90675-cytomat-24-incubators-storage-devices-br90675-en.pdf (brochure, no protocol)
2. Read-only session (D4). Dialect A (Cytomat 2, 5 and 6000 PSS telegrams). Serial 9600 baud, 8 data bits, no parity, 1 stop bit. Send ch:bs followed by CR LF (overview register). Expected: bs followed by a hex value. Its bits, from the sibling: transfer station occupied, device door open, automatic gate open, handler occupied, error register set, warning register set. Check each against the unit (door shut, station empty). er followed by a code is an error reply; er 03 means the telegram structure was not accepted. Source: pylabrobot/legacy/storage/cytomat/cytomat.py L84-L124; register bits pylabrobot/legacy/storage/cytomat/constants.py L5-L17; parse pylabrobot/legacy/storage/cytomat/cytomat.py L195-L206
3. Read-only session (D4). Send ch:be (error register) and ch:bw (warning register). Expected: be 00 and bw 00 on a unit with no fault shown. A non-zero code must match a fault on the unit's display, using the sibling's code lists. Source: pylabrobot/legacy/storage/cytomat/cytomat.py L210-L226; codes pylabrobot/legacy/storage/cytomat/constants.py L22-L50
4. Read-only session (D4). Send ch:it (temperature), then ch:ic (CO2) and ch:ih (humidity) if the unit has them. Expected: The command name, then 2 numbers, set value then actual value, each may carry a leading +. Both must agree with the unit's display within its display resolution, and the actual temperature with an independent probe. Source: pylabrobot/legacy/storage/cytomat/cytomat.py L385-L404
5. Read-only session (D4). Only if dialect A gives no reply at all: dialect B (the older PLC-style Cytomat backend). Serial 9600 baud, 8 data bits, even parity. Send CR and a carriage return; then RD 1813. Expected: CC, then 0 or 1 for the transfer station plate sensor. No reply to both dialects: the unit speaks neither; go to the capture. Source: pylabrobot/legacy/storage/cytomat/heraeus_cytomat_backend.py L23-L94; RD 1813 pylabrobot/legacy/storage/cytomat/heraeus_cytomat_backend.py L183-L190
6. Capture (D1). If both dialects fail: D1 capture between the scheduler the owner uses and the unit, as for the Cytomat 10 (2 sessions, empty plates, gate open and close, climate read). Expected: Every scripted action in both logs, different slots in the 2 sessions. Source: driver-bench ladder D1

Do not:
- No ll:, mv:, se: or rs: telegram before the read-only steps pass: ll:in initializes the handler, ll:gp moves the gate, ll:sp the shovel, mv: moves plates (pylabrobot/legacy/storage/cytomat/cytomat.py L231-L336).
- Do not reuse the sibling's send_command as-is: on an er reply it sends rs:be to reset the error register on its own (pylabrobot/legacy/storage/cytomat/cytomat.py L125-L156). In this session an er reply is recorded and the session stops.
- Do not run the sibling's setup(): it sends ll:in (initialize) at once (pylabrobot/legacy/storage/cytomat/cytomat.py L95-L98).
- Ask the owner what is inside first: cultures stay undisturbed; no climate set point is written.
- Door and gate interlocks stay as they are; nobody reaches into the unit during the session.
- Nothing on the unit without the owner's written yes (D0); the yes names the unit, the session and its limits.
- No firmware writes, no licence key, password or DRM bypass, no interlock overridden or jumpered.
- The vendor software is closed while the session holds the port, and is the only thing that drives the unit if anything goes wrong.

## 5. agilent-microplate-centrifuge

Sibling: PyLabRobot VSpin (Agilent VSpin centrifuge over a USB serial adapter, NMC servo network). File: pylabrobot/agilent/vspin/vspin.py ; pylabrobot/agilent/vspin/_nmc.py ; pylabrobot/legacy/centrifuge/vspin_backend.py at commit 757081535b98, licence: MIT. Claims this model: no. The hall's own agilent-vspin rows give the family as Microplate Centrifuge (G5405), formerly Velocity11 VSpin, and cite the maker's ActiveX guide G5405-90003; this hall entry says only G5405 part numbers per the seed list. It may be the same instrument listed twice.

Known:
- Hall: backend vendor_software_only (VWorks device driver), hardware none_found. Ladder start: D0, then every rung.
- The maker's document set for the Microplate Centrifuge exists under G5405 numbers: user guide G5405-90001, quick guide G5405-90006A, Centrifuge Diagnostics v8 quick reference G5405-90005, ActiveX v8 user guide G5405-90003, with-loader guide G5405-90002C (index page read: https://automation.help.agilent.com/AutomationSolutionsKB14/Centrifuge%20with%20%20Loader%20Guides/VSpinPDF.html). The page text does not name VSpin; only its file name does.
- Sibling frame: 0xAA, module address, (payload length << 4) | command, payload, checksum = sum of the bytes after 0xAA, modulo 256; replies are fixed length: status byte, data, checksum (pylabrobot/agilent/vspin/_nmc.py L1-L10; pylabrobot/agilent/vspin/_nmc.py L182-L227).
- The sibling expects 2 modules: a servo module at address 1 (type 0) and an IO module at address 2 (type 2), reached at 19200 baud first, then moved to 57600 (pylabrobot/agilent/vspin/vspin.py L592-L684).

Not known:
- Whether this hall entry is the VSpin under a new name. A search result shows a maker user guide saying so, but the maker's site refused the fetch; not confirmed.
- A separate part number G5582A also exists (site preparation checklist); which number the owner's unit carries.
- Whether module addresses survive between the vendor software's session and ours, so that status can be read without a network reset.

To unlock, in order:
1. Document. The type plate on the unit (G5405 or G5582) and the maker's Microplate Centrifuge User Guide G5405-90001: find the sentence that ties the product to the VSpin. Expected: A G5405 label and a written rename statement. A G5582 label means the VSpin sibling chain does not apply. Source: https://www.agilent.com/cs/library/usermanuals/public/G5405-90001_CentrifugeUG_S_EN.pdf (found, not opened)
2. Capture (D1). Capture first, because the sibling cannot read status without first resetting the controller network. D1 capture of the USB serial traffic while the maker's Centrifuge Diagnostics connects, opens the door, closes it, and runs 1 short spin at a speed the owner names with balanced empty plates. Session 2 with a different speed. Log clock time, each click, door state seen, an optical tachometer reading. Expected: If the unit is a VSpin: frames that start with 0xAA and pass the checksum; a reset burst (20 zero bytes, no-op frames to many addresses, a group hard reset AA FF 0F 0E); address assignment AA 00 21 01 FF 21 and AA 00 21 02 FF 22; module-type reads AA 01 13 20 34 and AA 02 13 20 35 answered with type 0 and type 2; a group baud change. Bytes that do not fit this frame mean a different controller. Source: pylabrobot/agilent/vspin/vspin.py L592-L684; pylabrobot/agilent/vspin/_nmc.py L376-L411 (frame bytes computed from these builders, not copied from a recording)
3. Read-only session (D4). Only if the capture shows the NMC frame and the owner agrees to what the capture shows the vendor software already sends at connect: with the rotor stopped, door closed, no plate, send the IO module a one-time status read of its inputs, AA 02 13 01 16. Expected: 4 bytes: status, 2 input bytes, checksum. Input bits from the sibling: bit 1 spinning, bit 2 imbalance, bit 6 door open, bit 7 door locked (active low). They must match the door the person sees. Then the servo status (position, velocity): velocity 0. Source: pylabrobot/agilent/vspin/_nmc.py L93-L99; pylabrobot/agilent/vspin/_nmc.py L246-L259; pylabrobot/agilent/vspin/vspin.py L900-L975

Do not:
- No set-output frames to the IO module: its outputs drive the bucket lock, door and door-lock cylinders (pylabrobot/agilent/vspin/_nmc.py L102-L105). Door lock and imbalance interlocks stay untouched.
- No load-trajectory, start-motion, homing or gain frames, no spin, before the read-only step passes and the owner sets limits; a person at the stop button for anything after that.
- Do not run the sibling's setup(): it resets the network, writes IO directions and outputs, locks the door and homes the rotor (pylabrobot/agilent/vspin/vspin.py L328-L445).
- Above 1500 rpm only if the unit is mounted as the maker's quick guide requires (search summary of G5405-90006A; check the document itself).
- Nothing on the unit without the owner's written yes (D0); the yes names the unit, the session and its limits.
- No firmware writes, no licence key, password or DRM bypass, no interlock overridden or jumpered.
- The vendor software is closed while the session holds the port, and is the only thing that drives the unit if anything goes wrong.

## 6. agilent-biotek-synergy-lx

Sibling: PyLabRobot BioTek reader code (_BioTekReader; SynergyHT for the older protocol; BioTekPlateReaderDriver for Synergy H1 and Cytation). File: pylabrobot/agilent/biotek/_reader.py ; pylabrobot/agilent/biotek/synergy_ht.py ; pylabrobot/agilent/biotek/plate_reader_base.py at commit 757081535b98, licence: MIT. Claims this model: no. The SynergyHT source reports use on basecode 7090202, firmware 2.24 (pylabrobot/agilent/biotek/synergy_ht.py L16-L28). A forum post in the hall row reports a Synergy H1 subclass opening the door of a Synergy HTX (https://discuss.pylabrobot.org/t/biotek-synergy-htx-backend/412/13). Nothing names the LX.

Known:
- Hall: backend none_found, hardware none_found. Ladder start: D0, then every rung.
- Sibling transport: USB serial adapter, 9600 baud, 8 data bits, 2 stop bits, RTS/CTS; every reply is ACK, data, a 4-digit hex status and ETX (pylabrobot/agilent/biotek/_reader.py L88-L175).
- The protocol in the sibling is reverse engineered; no maker document is cited.

Not known:
- Whether the Synergy LX speaks either sibling protocol, and on which port.
- Its basecode and firmware.
- Leads not opened: Synergy LX User Manual, document 1501000N rev A (December 2021), has a section on starting Gen5 and testing communication (search result only); a maker device guide D0003471 rev D for BioTek readers exists (search result; the maker's site refused the fetch).

To unlock, in order:
1. Document. Synergy LX User Manual 1501000N: the chapter on connecting to a PC (cable, port type). Device guide D0003471: whether the automation driver talks through Gen5 or to the reader directly. Expected: The port and cable the reader uses for PC control. Source: maker document numbers from search results, not opened
2. Read-only session (D4). Open the reader's USB serial adapter at 9600 baud, 8 data bits, 2 stop bits, no parity, RTS/CTS. Send the single character e (firmware identity). Expected: ACK (0x06), then text of the form <basecode> Version <version>, then a 4-digit hex status and ETX (0x03); status 0000 means no error. If nothing comes back, the sibling retries at 38461 baud; do the same once. No ACK at either rate: the reader does not speak this protocol on this port. Source: pylabrobot/agilent/biotek/_reader.py L88-L105; pylabrobot/agilent/biotek/_reader.py L148-L175; pylabrobot/agilent/biotek/_reader.py L263-L273; retry pylabrobot/agilent/biotek/plate_reader_base.py L81-L87
3. Read-only session (D4). Send C (serial number). Expected: ACK, the serial number in decimal digits, status, ETX. It must equal the serial number on the reader's label. Source: pylabrobot/agilent/biotek/_reader.py L252-L261
4. Read-only session (D4). Send z, wait for ACK, then send the parameter 2000 followed by ETX (capability 2000). Expected: A 17-byte field then status and ETX. First byte 1: the reader reports the newer protocol used by the sibling's Synergy H1 and Cytation code. First byte 0: the older protocol of the sibling's Synergy HT code, which also insists on basecode 7090202. This byte picks which sibling code path applies, or shows that neither does. Source: pylabrobot/agilent/biotek/_reader.py L233-L250; pylabrobot/agilent/biotek/plate_reader_base.py L130-L136; pylabrobot/agilent/biotek/synergy_ht.py L101-L120
5. Read-only session (D4). Send h (current temperature), with incubation off, then again after the owner has set a temperature from the vendor software and closed it. Expected: 3 digits; the newer sibling code reads them as tenths of a degree C (111 or 999 = no reading). The older legacy file in the same commit decodes the same command differently (divides by 100000). The value on the reader's display and an independent probe decide which decoding fits. Source: pylabrobot/agilent/biotek/_reader.py L312-L320; legacy pylabrobot/legacy/plate_reading/agilent/biotek_backend.py L234-L238
6. Capture (D1). If the read-only steps fail: D1 capture of the USB traffic while Gen5 connects (test communication), reads the temperature, moves the tray out and in, and reads 1 absorbance wavelength on a reference plate. Session 2: another wavelength. Log clock time, each click, the exported result file. Expected: Every action in both logs; the exported values beside the bytes that carried them. Source: driver-bench ladder D1

Do not:
- No J or A (tray out and in), no i x (home), no g (temperature set), no & (carrier speed), no y (plate geometry), no D, O or t (reads, which move optics and carrier), no x (abort), no n (setting change seen in the Synergy HT code), before the read-only steps pass (pylabrobot/agilent/biotek/plate_reader_base.py L138-L545; pylabrobot/agilent/biotek/synergy_ht.py L101-L120).
- Do not run the sibling's setup() unchanged: it resets the USB adapter first (pylabrobot/agilent/biotek/plate_reader_base.py L76-L79); the read-only session opens the port without that reset unless the owner agrees.
- Nothing written to the USB adapter's own memory.
- Gen5 closed while the session holds the port; no Gen5 licence workaround.
- Nothing on the unit without the owner's written yes (D0); the yes names the unit, the session and its limits.
- No firmware writes, no licence key, password or DRM bypass, no interlock overridden or jumpered.
- The vendor software is closed while the session holds the port, and is the only thing that drives the unit if anything goes wrong.

## 7. agilent-biotek-cytation-7

Sibling: PyLabRobot Cytation5 / Cytation1 over BioTekPlateReaderDriver. File: pylabrobot/agilent/biotek/cytation/cytation5.py ; pylabrobot/agilent/biotek/cytation/base.py ; pylabrobot/agilent/biotek/plate_reader_base.py ; pylabrobot/agilent/biotek/_reader.py at commit 757081535b98, licence: MIT. Claims this model: no. The Cytation 5 camera is reached through a separate camera module (pylabrobot/agilent/biotek/cytation/microscope/); nothing covers the Cytation 7's upright optics.

Known:
- Hall: backend none_found, hardware none_found. Ladder start: D0, then every rung.
- Same sibling serial protocol as the Synergy LX entry (pylabrobot/agilent/biotek/_reader.py L88-L175).

Not known:
- Whether the Cytation 7 reader part speaks the sibling protocol; its basecode and firmware.
- How its camera and upright optics are reached (port, protocol).
- Whether Gen5 offers a documented automation interface for this model.

To unlock, in order:
1. Document. The maker's Cytation 7 operator manual (number not found) for the PC connection and camera connection; device guide D0003471 as for the Synergy LX. Expected: Port types for the reader and for the camera. Source: hall row; maker document number from a search result, not opened
2. Read-only session (D4). Open the reader's USB serial adapter at 9600 baud, 8 data bits, 2 stop bits, no parity, RTS/CTS. Send the single character e (firmware identity). Expected: ACK (0x06), then text of the form <basecode> Version <version>, then a 4-digit hex status and ETX (0x03); status 0000 means no error. If nothing comes back, the sibling retries at 38461 baud; do the same once. No ACK at either rate: the reader does not speak this protocol on this port. Source: pylabrobot/agilent/biotek/_reader.py L88-L105; pylabrobot/agilent/biotek/_reader.py L148-L175; pylabrobot/agilent/biotek/_reader.py L263-L273; retry pylabrobot/agilent/biotek/plate_reader_base.py L81-L87
3. Read-only session (D4). Send C (serial number). Expected: ACK, the serial number in decimal digits, status, ETX. It must equal the serial number on the reader's label. Source: pylabrobot/agilent/biotek/_reader.py L252-L261
4. Read-only session (D4). Send z, wait for ACK, then send the parameter 2000 followed by ETX (capability 2000). Expected: A 17-byte field then status and ETX. First byte 1: the reader reports the newer protocol used by the sibling's Synergy H1 and Cytation code. First byte 0: the older protocol of the sibling's Synergy HT code, which also insists on basecode 7090202. This byte picks which sibling code path applies, or shows that neither does. Source: pylabrobot/agilent/biotek/_reader.py L233-L250; pylabrobot/agilent/biotek/plate_reader_base.py L130-L136; pylabrobot/agilent/biotek/synergy_ht.py L101-L120
5. Read-only session (D4). Send h (current temperature), with incubation off, then again after the owner has set a temperature from the vendor software and closed it. Expected: 3 digits; the newer sibling code reads them as tenths of a degree C (111 or 999 = no reading). The older legacy file in the same commit decodes the same command differently (divides by 100000). The value on the reader's display and an independent probe decide which decoding fits. Source: pylabrobot/agilent/biotek/_reader.py L312-L320; legacy pylabrobot/legacy/plate_reading/agilent/biotek_backend.py L234-L238
6. Capture (D1). If the read-only steps fail, and in any case for imaging: D1 capture while Gen5 connects, reads the temperature, moves the tray, and takes 1 brightfield image of a reference slide or plate with each objective the owner allows. Log objective, position, exposure, image file name. Expected: Reader traffic in the sibling's frame or not; the camera stream identified by port. Source: driver-bench ladder D1

Do not:
- No J or A (tray out and in), no i x (home), no g (temperature set), no & (carrier speed), no y (plate geometry), no D, O or t (reads, which move optics and carrier), no x (abort), no n (setting change seen in the Synergy HT code), before the read-only steps pass (pylabrobot/agilent/biotek/plate_reader_base.py L138-L545; pylabrobot/agilent/biotek/synergy_ht.py L101-L120).
- Do not run the sibling's setup() unchanged: it resets the USB adapter first (pylabrobot/agilent/biotek/plate_reader_base.py L76-L79); the read-only session opens the port without that reset unless the owner agrees.
- Nothing written to the USB adapter's own memory.
- Gen5 closed while the session holds the port; no Gen5 licence workaround.
- No objective, filter-cube or stage movement and no light source switched on by our commands before the read-only steps pass.
- Nothing on the unit without the owner's written yes (D0); the yes names the unit, the session and its limits.
- No firmware writes, no licence key, password or DRM bypass, no interlock overridden or jumpered.
- The vendor software is closed while the session holds the port, and is the only thing that drives the unit if anything goes wrong.

## 8. hamilton-microlab-vantage-2-0

Sibling: PyLabRobot VantageBackend (legacy). File: pylabrobot/legacy/liquid_handling/backends/hamilton/vantage_backend.py ; pylabrobot/legacy/liquid_handling/backends/hamilton/base.py at commit 757081535b98, licence: MIT. Claims this model: no. Hall plr status: mostly. Pull request 1478 (unmerged) carries values from VENUS traces of a Vantage 2.0 with 8 x 1000 uL and 2 x 5 mL channels and a CO-RE 96 head.

Known:
- Hall: backend vendor_software_only (VENUS), hardware none_found. Ladder start: D0, then every rung.
- Sibling transport: USB, vendor id 0x08AF, product id 0x8003 (pylabrobot/legacy/liquid_handling/backends/hamilton/base.py L83-L84; pylabrobot/legacy/liquid_handling/backends/hamilton/vantage_backend.py L376-L376).
- Sibling command form: 4-character module (A1AM arm, A1PM pipetting channels, A1HM 96 head, A1RM gripper, I1AM loading cover), 2-letter command, id followed by 4 digits, then 2-letter parameters (pylabrobot/legacy/liquid_handling/backends/hamilton/base.py L156-L208).
- Error replies carry er with a non-zero code and an error text, for example I1AMRQid0000er4et"Slave not available" (pylabrobot/legacy/liquid_handling/backends/hamilton/vantage_tests.py L164-L172; check at pylabrobot/legacy/liquid_handling/backends/hamilton/vantage_backend.py L395-L400).

Not known:
- Whether a Vantage 2.0 enumerates with the same USB ids and answers the same module names.
- Firmware differences on 2.0; no deck definition merged.
- Which optional modules the owner's unit has (loading cover, 96 head, gripper).

To unlock, in order:
1. Read-only session (D4). With VENUS closed, read the USB device descriptor only (the operating system's device list). Expected: Vendor 0x08AF, product 0x8003. Another product id is not a failure by itself; record it and ask the owner before opening the device. Source: pylabrobot/legacy/liquid_handling/backends/hamilton/base.py L83-L84; pylabrobot/legacy/liquid_handling/backends/hamilton/vantage_backend.py L376-L376
2. Read-only session (D4). Send, 1 at a time: A1AMQW (arm initialized?), A1PMQW (channels initialized?), A1PMQA (tip presence per channel), I1AMQW (loading cover), A1HMQW (96 head), A1RMQW (gripper), A1RMRG (gripper parked?), each with an id parameter. Expected: A reply starting with the same module and command and the same id, with qw 1 or 0, rt a list with 1 value per channel (the count must equal the channels the owner names), rg 1 or 0. A module the unit lacks should answer with an er code such as er4 Slave not available. The exact reply text is inferred from the sibling's parser, not from a recorded Vantage 2.0 reply. Tip presence must match the tips the person sees on the channels. Source: pylabrobot/legacy/liquid_handling/backends/hamilton/vantage_backend.py L1502-L1502; pylabrobot/legacy/liquid_handling/backends/hamilton/vantage_backend.py L1525-L1525; pylabrobot/legacy/liquid_handling/backends/hamilton/vantage_backend.py L1543-L1543; pylabrobot/legacy/liquid_handling/backends/hamilton/vantage_backend.py L3884-L3884; pylabrobot/legacy/liquid_handling/backends/hamilton/vantage_backend.py L3923-L3923; pylabrobot/legacy/liquid_handling/backends/hamilton/vantage_backend.py L4733-L4733; pylabrobot/legacy/liquid_handling/backends/hamilton/vantage_backend.py L5008-L5008; parser pylabrobot/legacy/liquid_handling/backends/hamilton/vantage_backend.py L54-L84
3. Capture (D1). D1 capture of the USB traffic while VENUS initializes the instrument and runs a water-only method: pick up 8 tips, aspirate and dispense water, drop tips. Session 2 with other volumes. Log clock time, step, volume, a balance reading of the plate. Expected: Command strings in the sibling's form for the same steps, which pull request 1478 says were traced from VENUS on a Vantage 2.0. Source: https://github.com/PyLabRobot/pylabrobot/pull/1478 (hall row)

Do not:
- Do not run the sibling's setup(): when a module reports not initialized it initializes the arm, the channels, the loading cover, the 96 head and the gripper, all motion (pylabrobot/legacy/liquid_handling/backends/hamilton/vantage_backend.py L406-L455).
- No MI, DI or other motion commands; the arm, channels and gripper do not move before the read-only steps pass, and after that only with a person at the stop button.
- Loading cover and front cover interlocks stay as they are.
- Nothing on the unit without the owner's written yes (D0); the yes names the unit, the session and its limits.
- No firmware writes, no licence key, password or DRM bypass, no interlock overridden or jumpered.
- The vendor software is closed while the session holds the port, and is the only thing that drives the unit if anything goes wrong.

## 9. bio-rad-c1000

Sibling: No open driver for this model. Nearest: a published recording-derived description of the C1000 Touch (with a CFX96 head) USB protocol in zpcrweb docs/usb.md. File: docs/usb.md at commit f66662ed5b62, licence: none stated in the file; read for facts only. Claims this model: no. The document says other Bio-Rad product ids, the C1000 non-touch among them, were not captured (zpcrweb docs/usb.md L62-L66).

Known:
- Hall: backend none_found, twin visual_model_only, hardware none_found. Ladder start: D0, then every rung.
- On the C1000 Touch: USB vendor 0x0614, product 0x057B, 1 vendor-specific interface, bulk OUT 2 and IN 6 (zpcrweb docs/usb.md L51-L95).
- Each message: 5-byte header (handle and channel; timeouts; flags; big-endian length) then the payload; ASCII commands on channel 1 ending CR LF, for example 01 7f 0c 00 07 then *IDN? CR LF (zpcrweb docs/usb.md L97-L130).
- Query replies are value;code with code 0000 for success; *IDN? on the Touch answered BIO-RAD LABORATORIES,C1000,<serial>,<firmware>;0000 (zpcrweb docs/usb.md L164-L228).

Not known:
- Whether the non-touch C1000 has the same USB command channel, and its product id.
- Which status fields exist without an optical head (RTSTATUS? belongs to the CFX optical head).
- Lead not opened: a search summary says the non-touch C1000 is run by C1000 Manager Software (maker catalog number 1844000) over a USB B port, up to 8 units per PC; the maker's page refused the fetch.

To unlock, in order:
1. Document. The maker's C1000 (non-touch) instruction manual and the C1000 Manager Software manual (catalog 1844000): the PC connection chapter. Expected: The port and software that drive the unit from a PC. Source: maker catalog number from a search result, not opened
2. Capture (D1). Capture first: nothing says the non-touch unit shares the Touch protocol. D1 capture of the USB traffic while C1000 Manager connects, idles for 2 minutes, and runs a 2-step protocol at temperatures the owner names on a sealed water plate. Session 2 with other temperatures. Log clock time, each click, block and lid temperature on the display, a probe in a well. Expected: If the unit shares the family: messages with the 5-byte header, ASCII on channel 1, *IDN? at connect, a ~1 per second STATUS? poll. Anything else: a different protocol to decode. Source: zpcrweb docs/usb.md L97-L238
3. Read-only session (D4). Only if the capture shows the same framing: with C1000 Manager closed, read the USB descriptor, then send *IDN?, SOFTWARE?, BASESN?, BLOCKCOUNT?, ERRORS?, STATUS? (framed as in the capture). Expected: *IDN? shaped as BIO-RAD LABORATORIES,<model>,<serial>,<firmware>;0000 with the serial on the label; discard a first reply that is not shaped like this (the document reports a stale reply from an earlier connection). STATUS?: field 0 block temperature and field 1 lid temperature agree with the display and the probe; a unit with 2 blocks repeats the record per block. Source: zpcrweb docs/usb.md L164-L238; fields zpcrweb docs/usb.md L368-L403

Do not:
- No LID OPEN or LID CLOSE, BLOCKID, TESTMODE, FRONTENDLOCKED, SETAPILOGLEVEL, SetDateTime, PROTOCOL, METHOD, RemoteRun, PROCEED, CANCEL, DELFILE or file upload commands: all change state (zpcrweb docs/usb.md L186-L196).
- The heated lid stays under the vendor software's control; nobody opens the lid while the block is hot.
- Nothing on the unit without the owner's written yes (D0); the yes names the unit, the session and its limits.
- No firmware writes, no licence key, password or DRM bypass, no interlock overridden or jumpered.
- The vendor software is closed while the session holds the port, and is the only thing that drives the unit if anything goes wrong.

## 10. ziath-datapaq-cube

Sibling: ZiathDataPaq client for the DataPaq remote-control server (PyLabRobot pull request 1705, unmerged). File: pylabrobot/ziath/datapaq.py at commit e56afb861afd, licence: MIT project, no header in the file. Claims this model: yes. Its docstring names the Cube among supported scanners (datapaq.py (PR 1705) L1-L4), and its setup warns that it was never run against a live scanner (datapaq.py (PR 1705) L256-L262).

Known:
- Hall: backend vendor_remote_api, twin same_commands, hardware none_found. Ladder start: D0, then D4.
- The client talks to the maker's Server.exe over TCP (default port 8888), not to the scanner; the Cube is on USB to that PC (datapaq.py (PR 1705) L1-L24; hall row).
- Lines end CR LF; success is data lines then OK; failure is ERR<n> and a description; codes listed (datapaq.py (PR 1705) L10-L80).
- In trial (unlicensed) mode the software replaces codes at random positions with TRIAL (datapaq.py (PR 1705) L22-L23).

Not known:
- The cited DataPaq Remote Control User Guide v3.18 was not found in public.
- Whether remote control needs a licence option on the owner's install.
- How a Cube reports itself in the connected-scanner list.

To unlock, in order:
1. Document. DataPaq Remote Control User Guide v3.18 (named in the client's docstring); ask the maker's support or look in the owner's DataPaq installation. Expected: The command list with reply formats, to check the client line by line. Source: datapaq.py (PR 1705) L10-L17
2. Read-only session (D4). With the owner's DataPaq server running, connect to its port and send VERSION, STATUS, GET_CONNECTED_SCANNERS, GET_UIDS, then IS_SCANNER_CONNECTED_FOR_UID <uid> for the Cube's rack, then GET_LICENCE_DETAILS (read only). Expected: Each answer ends with OK. STATUS: IDLE, BUSY or ERROR. GET_UIDS: lines uid|scanner|name. IS_SCANNER_CONNECTED_FOR_UID: TRUE. The version must match the GUI's About box. ERR6 (unknown command) means this server version lacks the command; ERR23 means another client holds the server. Source: datapaq.py (PR 1705) L305-L351; datapaq.py (PR 1705) L359-L370
3. Read-only session (D4). First action, at D5 with the owner's yes: SCAN <uid> text on a reference rack whose tube codes are known. Expected: OK, then CSV lines, then OK; every position matches the known code. Any TRIAL position means the install is unlicensed: stop. Source: datapaq.py (PR 1705) L386-L400

Do not:
- No SHUTDOWN or FORCE_SHUTDOWN, no calibrate, no enable or disable of the linear barcode reader, no change to rack groups (UIDs) in the GUI (datapaq.py (PR 1705) L430-L446).
- Never work around trial mode or the licence: TRIAL results are recorded as unlicensed, not decoded.
- Nothing on the unit without the owner's written yes (D0); the yes names the unit, the session and its limits.
- No firmware writes, no licence key, password or DRM bypass, no interlock overridden or jumpered.
- The vendor software is closed while the session holds the port, and is the only thing that drives the unit if anything goes wrong.

## 11. dispendix-i-dot

Sibling: Maker-published SiLA 2 feature definitions and C# client sample (dx-idot-sila2-samples). File: csharp/Features/*.sila.xml at commit 90529fa61ca1, licence: MIT-0. Claims this model: yes. This is the maker's own interface definition for the I.DOT, not a sibling; whether the I.DOT One and I.DOT HT expose the same features is open (hall row).

Known:
- Hall: backend vendor_remote_api, twin same_commands, hardware none_found. Ladder start: D0, then D4.
- A SiLA 2 server on the instrument PC (gRPC over HTTP/2, discovery by mDNS _sila._tcp) (hall row).
- Features in the repository: AbortProcessController, BarcodeReaderService, DispensingService, ErrorRecoveryService, InitializationController, InstrumentStatusProvider, LockController, PlateTrayController, ShutdownController, SiLAService.
- InstrumentStatus is one of NotInitialized, Standby, InError, Idle, Dispensing, DispensingPauseRequested; DeviceInputPressure in bar, at least 2.6 bar needed to dispense (InstrumentStatusProvider.sila.xml L16-L43).

Not known:
- Which server version the owner's I.DOT runs and whether it implements every feature in the repository.
- What the vendor's simulation mode models (Reset takes a SimulationMode parameter, InitializationController.sila.xml L15-L37).

To unlock, in order:
1. Document. The feature definitions at the pinned commit (public), plus the maker's release notes for the server version on the owner's PC. Expected: The same feature identifiers and versions as the running server reports. Source: https://github.com/Dispendix/dx-idot-sila2-samples/tree/90529fa61ca120b86f6fff7b445177f5bc891273/csharp/Features
2. Read-only session (D4). Read the SiLAService properties ServerName, ServerType, ServerUUID, ServerVersion, ImplementedFeatures; call GetFeatureDefinition for each implemented feature. Expected: A server type naming the I.DOT and a feature list; each returned definition identical to the repository file. A missing or different feature means another server version: record it, do not guess. Source: SiLAService.sila.xml L16-L224
3. Read-only session (D4). Read InstrumentStatus, DeviceInputPressure (subscribe for 1 minute) and LockController IsLocked. Expected: A status string from the list, the same state the I.DOT software shows; a pressure that agrees with the supply gauge; IsLocked false unless another client holds the server. Source: InstrumentStatusProvider.sila.xml L16-L43; LockController-v2_0.sila.xml L91-L101

Do not:
- No Reset, Initialize, EjectTray, RetractTrays, DispenseProtocol, TransferLiquid or SetServerName before the read-only steps pass and the owner says yes (InitializationController.sila.xml L15-L43; PlateTrayController.sila.xml L17-L40).
- Do not lock the server (LockServer) while the owner's software uses it.
- Connect only with the encryption and certificate the server is set up with.
- Nothing on the unit without the owner's written yes (D0); the yes names the unit, the session and its limits.
- No firmware writes, no licence key, password or DRM bypass, no interlock overridden or jumpered.
- The vendor software is closed while the session holds the port, and is the only thing that drives the unit if anything goes wrong.

## 12. agilent-bravo-vacuum-filtration-station

Sibling: PyLabware CVC3000 driver (Vacuubrand CVC 3000 vacuum controller). File: PyLabware/devices/vacuubrand_cvc_3000.py at commit fbf287c7866a, licence: MIT. Claims this model: no. Covers only the vacuum controller, if the station's pump uses a CVC 3000. The collar, base and plate stacking is done by the Bravo gripper under VWorks and is not covered.

Known:
- Hall: backend vendor_software_only, twin vendor_simulator, hardware vendor_claim_only. Ladder start: D0, then every rung.
- The maker's Bravo user guide names an ME4C VARIO vacuum pump option on a COM port set in Bravo Diagnostics: https://automation.help.agilent.com/AutomationSolutionsKB14/Bravo%20User%20Guide/QuickRef.11.17.html (hall row).
- Sibling serial settings: 19200 baud, 8 data bits, no parity, RTS/CTS, CR LF, parameters after a space; it cites the controller manual 20901228 (vacuubrand_cvc_3000.py L196-L219).
- Sibling read commands: IN_VER, IN_CFG, IN_STAT, IN_ERR, IN_PV_1 (pressure), IN_SP_1 (set point) (vacuubrand_cvc_3000.py L124-L150).

Not known:
- Which controller the installed station carries. The [Bravo catalog](../notes/bravo_monitor.md#vacuum-filtration-confirmed-pump-kit-only) names a CVC 3000 on one pump option. Its passive comparison requires confirmation of that exact kit.
- Whether IN_ reads answer before the controller is switched to remote and CVC 3000 command mode, which the sibling does at start (vacuubrand_cvc_3000.py L251-L276).
- Which command mode Bravo Diagnostics expects.

To unlock, in order:
1. Document. The controller's own label on the owner's pump, and the Vacuubrand CVC 3000 instructions (manual 20901228; interface chapter). Expected: A CVC 3000 label, and the read-command table with reply formats. Source: https://shop.vacuubrand.com/media/import/vac/documents/984/3991/48979/2AN_10000079561_000_01.pdf (found, not opened)
2. Read-only session (D4). With Bravo Diagnostics closed and the pump off, at 19200 8N1 RTS/CTS send IN_VER, IN_CFG, IN_STAT, IN_ERR, IN_PV_1, IN_SP_1, each followed by CR LF. Expected: IN_VER names CVC 3000 and a firmware version (the sibling treats the unit as connected only then). IN_CFG includes a VARIO pump connected field and a remote field. IN_PV_1 is a pressure with leading zeros and a unit, near atmospheric with the pump off, matching the controller display. No reply: the controller is not in CVC 3000 mode or is another model; stop and ask the owner. Source: vacuubrand_cvc_3000.py L124-L141; status fields vacuubrand_cvc_3000.py L60-L123; vacuubrand_cvc_3000.py L279-L288
3. Capture (D1). D1 capture on the serial line between the Bravo PC's COM port and the controller while Bravo Diagnostics connects, reads pressure, sets a set point within the owner's limit, starts, stops and vents, with no filter plate. Session 2 with another set point. Log clock time, set point, display pressure, an independent gauge. Expected: The commands Bravo Diagnostics really sends, and in which command mode. Source: hall row; driver-bench ladder D1

Do not:
- No START 1, STOP 1, OUT_SP_*, OUT_VENT, OUT_MODE, REMOTE, ECHO or the CVC 3000 mode switch before the read-only step passes and the owner agrees: the mode switch is a configuration write that may change how Bravo Diagnostics drives the pump (vacuubrand_cvc_3000.py L131-L167; vacuubrand_cvc_3000.py L251-L276).
- Vacuum near a filter plate is a pressure hazard: only inside the owner's limits, with a person at the pump switch.
- No permanent change to the COM port settings in Bravo Diagnostics.
- Nothing on the unit without the owner's written yes (D0); the yes names the unit, the session and its limits.
- No firmware writes, no licence key, password or DRM bypass, no interlock overridden or jumpered.
- The vendor software is closed while the session holds the port, and is the only thing that drives the unit if anything goes wrong.

## Sources and what they allow

- PyLabRobot, commit 757081535b9897dc0de94cd946c90e6ee9ab6d18, MIT: read as text for facts and call names; no code copied.
- PyLabRobot pull request 1705 file pylabrobot/ziath/datapaq.py at commit e56afb861afd88729874ac8e70492083e8224555: unmerged, read as text.
- Dispendix dx-idot-sila2-samples at commit 90529fa61ca120b86f6fff7b445177f5bc891273, MIT-0: the maker's own feature definitions.
- PyLabware vacuubrand_cvc_3000.py at commit fbf287c7866ad3ac1e1a3bc44845035b8ae4a7b9, MIT: read as text.
- zpcrweb docs/usb.md at commit f66662ed5b6223fabb9598fcb5ac009e27ccffbb: no licence in the file, project code recorded as GPL-3.0; facts only.
- Maker documents named by number were found by title; those marked not opened were not read.
