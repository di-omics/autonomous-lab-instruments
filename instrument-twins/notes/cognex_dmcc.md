# cognex_dmcc: Cognex DataMan 370 over DMCC

Status: SYNTHETIC. Hardware validation: pending.
Hall id: cognex-dataman-370 (fixed-mount 1D and 2D code reader; the hall lists the maker's .NET SDK).
This slice is a new, standard-library backend for the maker's plain-text command set (DMCC),
written from the maker's command reference. Nothing here was run on a reader. The GET / SET
SYMBOL.DATAMATRIX and TRIGGER ON lines, the headers and the empty acknowledgement were read as
printed in the reference. The other command lines, the error reply lines (status 100 to 105) and
the command-id echo were not printed anywhere: they are assembled from the printed syntax and
response header rules, and evidence/cognex_dmcc.json marks them so (assembled_command,
response_header_rule). The tests show that the code matches those pages, the rules and the twin,
not that a DataMan 370 answers this way.

There is no env in this slice (by brief): driver, wire twin, params, evidence, tests and notes only.

## Files
- drivers/cognex_dmcc.py: build_* and parse_* functions, typed errors for status 100 to 105, Backend.
- twins/cognex_dmcc.py: DataManTwin (WireTwin), TWIN.
- params/cognex_dmcc.json: every number and placeholder text the twin uses, with its source.
- evidence/cognex_dmcc.json: 26 examples, each with a maker page URL, section and revision
  (review of 10 Dec: 7 assembled lines removed, 8 command examples reduced to what their page shows).
- tests/test_cognex_dmcc.py: 31 unittest cases; tests/test_cognex_dmcc_review.py: 11 review checks.

## Sources read
- DMCC Reference, "DataMan Control Commands Overview", revision 6.2.5.179, 2021 September 08:
  https://docs.cognex.com/dmst_625/web/EN/DMCC/Content/Topics/dmcc-main.html
  (command syntax, header, checksum and command-id options, footer, silent and extended replies,
  status codes 0, 1, 100 to 105, GET / SET / TRIGGER examples, TCP port 23 for Ethernet readers).
- DataMan Communications and Programming Guide, "Command Syntax", revision 6.2.5.3, 2021 August 23:
  https://docs.cognex.com/dmst_625/web/EN/Comms_Prog_Manual/Content/Topics/PDF/DMCAP/CommandSyntax.htm
  (same syntax and examples; slightly different wording for codes 102 and 105).
- Command pages in the same DMCC Reference (prefix https://docs.cognex.com/dmst_625/web/EN/DMCC/Content/Topics/):
  DEVICE.TYPE idp10157596208.htm, DEVICE.NAME idp10157617392.htm, DEVICE.FIRMWARE-VER idp10157606640.htm,
  TRIGGER (software trigger, bool) idp10153321456.htm, TRIGGER (GET state, int 0 or 1) idp10153326640.htm,
  COM.DMCC-RESPONSE idp10156534528.htm, SYMBOL.DATAMATRIX idp10155728080.htm, and the overviews
  System.overview.htm, Action.overview.htm, Communication.overview.htm, Symbology.overview.htm
  (platform columns). The command pages show name, action, arguments, platforms and version; none
  shows a syntax line or an example reply.
- Not read: the full Communications and Programming Guide PDF (its text could not be extracted), the
  maker's SDK, and the community clients listed in the hall. No open driver was read, so the Backend
  method names are made from the DMCC command names.

## Backend (what is built)
Each line: method: command sent -> reply read.
```
set_response_mode(mode): ||>SET COM.DMCC-RESPONSE <mode> -> optional ||[0]; for 1, read back with GET
get_response_mode(): ||>GET COM.DMCC-RESPONSE -> ||[0]<0 or 1>
get_device_type(): ||>GET DEVICE.TYPE -> ||[0]<text>
get_device_name() / set_device_name(name): ||>GET DEVICE.NAME / ||>SET DEVICE.NAME "<escaped>" -> ||[0]<text> / ||[0]
get_firmware_version(): ||>GET DEVICE.FIRMWARE-VER -> ||[0]<text>
get_datamatrix_enabled() / set_datamatrix_enabled(on): ||>GET SYMBOL.DATAMATRIX / ||>SET SYMBOL.DATAMATRIX ON -> ||[0]ON / ||[0]
get_trigger_state(): ||>GET TRIGGER -> ||[0]<0 or 1>
trigger_on(): ||>TRIGGER ON -> ||[0] then ||[1]<base64 of decoded data or no-read response>
trigger_off(): ||>TRIGGER OFF -> ||[0]
```

All commands end in CR LF. Optional command ids (`use_command_ids=True`) send `||0:<id>>` and
check the id echoed in `||0:<id>[status]` (a reply with no id or another id is a ProtocolError;
the read-string after TRIGGER ON is not checked, since the reference does not say it carries the id). Status codes become typed errors (all subclasses of
core DeviceError, code = the integer status): 100 DmccUnidentifiedError, 101 DmccCommandInvalid,
102 DmccParameterInvalid, 103 DmccChecksumIncorrect, 104 DmccParameterRejected (a CommandRejected:
"not now"), 105 DmccReaderUnavailable (a CommandRejected). Any other status raises a plain
DeviceError. A reply with no `||` header raises DmccSilentReply (a ProtocolError).

Not built, on purpose:
- Checksum mode 1. The reference says only that the last byte before the footer is the XOR of the
  bytes; it gives no worked example, so it does not say which bytes are covered or whether the
  byte is sent raw or as text. build_header(1) gives `||1>` (a shown example), build_command refuses.
  Settled by: a worked checksum example in a maker document, or a recording of a reader answering
  a checksum-on command.
- Silent-mode reads. Both maker pages say silent command responses are sent "without a header or
  footer", so a silent reply cannot be framed by a terminator. Settled for a client only by
  switching to extended mode; a recording of a silent GET would confirm the bare bytes.
- Classifying a no-read. The reference names a "no-read response" but not its text. The Backend
  returns no_read=None unless it is given `noread_string`. Settled by: the maker page for the
  no-read output setting, or a recording of TRIGGER ON with nothing in view.

## DataMan 370: what the reference ties to it and what is generic
Every command this Backend sends is listed for platform "ALL" in the reference overviews:
DEVICE.TYPE, DEVICE.NAME, DEVICE.FIRMWARE-VER (System Commands), TRIGGER, both pages (Action
Commands), COM.DMCC-RESPONSE (Communication Commands). SYMBOL.DATAMATRIX is listed for "ALL except
for DM150QL, DM260QL, DM300L, DM503L, and DM503QL" (Symbology Commands), so the 370 is not excluded.
The syntax pages speak of "a DataMan reader" and never name the 370. So every command here is
generic DMCC; none is tied to the 370 by name.

The reference does name DM370 for other commands that this slice does not build: DEVICE.LOG,
HPIT.* (autofocus, range detection, indicator), MOTION-DETECTION.ACTIVE / ENABLE / SENSITIVITY,
OUTPUT.USER1 / USER2, TRAIN.FOCUS, TUNE.START / TUNE.CANCEL, WEBHMI.*. (Action Commands overview,
revision 6.2.5.179.) The overview also lists INPUT.STATE, TRAIN.CODE and TUNE.STATUS for fixed-mount
readers, which would include the 370.

What would confirm them for the 370: the read-only checks in "First check on a real unit" below,
on a 370 with a known firmware version, recorded byte for byte; and the DMCC Reference matching
that firmware version (the 6.2.5 reference was read; later revisions exist).

## Twin
DataManTwin answers the same bytes. State: response mode (starts silent, as the reference says),
device name, Data Matrix on or off, whether a code is in view (world events `show_code` with
`data` and `symbology` = datamatrix or other, and `remove_code`), and a read cycle in progress.
TRIGGER ON gives `||[0]`, then after decode_s (code readable) the base64 of the code text, or after
noread_timeout_s the base64 of the placeholder no-read text. Bad commands get the documented codes:
unknown action 101, unknown or read-only parameter or bad argument 102, checksum-on header 103,
TRIGGER ON during a read cycle 104 (the choice of 101, 102 and 104 for these cases is assumed;
the reference lists the codes but not which command gets which). In silent mode, SET and invalid
commands get no reply, and GET and TRIGGER data come back bare with no header and no CR LF (the
reference says so for all 3). Known deviation: to a checksum-on command the twin answers
`||[103]` with no checksum, though the reference says the response uses the command's checksum
format. GET TRIGGER answers 1 during a read cycle; the page defines only "0: Off". Timings and
texts are in params/cognex_dmcc.json; all timings are assumed.

What the twin does not model:
- optics, focus, lighting, distance, code quality, damaged codes, partial reads, multiple codes;
- trigger types (single, presentation, continuous, burst), trigger timeouts set by the user, the
  hardware trigger input, a code that enters view during a read cycle (the outcome is fixed when
  TRIGGER ON arrives), and what TRIGGER OFF does mid-cycle (it only acknowledges);
- symbologies other than "Data Matrix or not", result formatting, match strings, outputs, images;
- checksums (it answers every checksum-on header with 103), status 100 and 105;
- saving settings (DMCC.SAVE, CONFIG.SAVE), reboot, Telnet option negotiation, login prompts,
  serial settings, more than 1 client.

## core change
None.

## Unknown
- How a silent-mode reply ends on the wire. The reference says "without a header or footer"; the twin sends bare bytes. Evidence: a byte recording of `||>GET DEVICE.TYPE` in silent mode.
- Whether the reply to `SET COM.DMCC-RESPONSE 1` sent in silent mode comes back silent, extended or not at all. Evidence: a recording of that exchange.
- The no-read response text and whether it is configurable by DMCC. Evidence: the maker page for the no-read output string, or a recording of TRIGGER ON with no code in view.
- How long a read cycle lasts with no code, and with a code. Evidence: timed recordings on a 370 with its trigger settings noted.
- The exact checksum rule (byte range, raw or text byte). Evidence: a maker worked example or a recording with checksum 1.
- Whether a string reply (DEVICE.NAME, DEVICE.TYPE) is quoted. Evidence: a recording of GET DEVICE.NAME.
- What TRIGGER OFF does in each trigger type. Evidence: the maker page for TRIGGER.TYPE and a recording during a read cycle.
- Whether the read-string can arrive before the `||[0]` acknowledgement; the Backend accepts either order. Evidence: recordings of several TRIGGER ON exchanges.
- Which status a reader gives for an unknown parameter or a read-only SET (101 or 102; the twin uses 102). Evidence: recordings of `||>GET NO.SUCH-PARAM` and `||>SET DEVICE.TYPE "X"`.
- Whether a Telnet session on port 23 starts with a login prompt or banner. Evidence: a recording of the first bytes after connecting.
- The DataMan 370 firmware version on the unit and whether the 6.2.5 reference matches it. Evidence: GET DEVICE.FIRMWARE-VER on the unit and the reference for that version.

## First check on a real unit
Read-only, 1 at a time, each line ending in CR LF, on TCP port 23 (Ethernet) or the serial port.
Record every byte that comes back. The 1st command changes the reply format only (COM.DMCC-RESPONSE);
it is a setting, not a read, so do it only with the owner's yes. Without it, use silent mode and
expect the bare value.
1. `||>GET COM.DMCC-RESPONSE` -> silent mode: `0` (default per the COM.DMCC-RESPONSE page; no header and no footer per the reference).
2. (with the owner's yes) `||>SET COM.DMCC-RESPONSE 1` -> reply unknown (none, if the silent rule applies to it).
3. `||>GET COM.DMCC-RESPONSE` -> `||[0]1` + CR LF.
4. `||>GET DEVICE.TYPE` -> `||[0]` + a device type text (format not shown in the reference).
5. `||>GET DEVICE.FIRMWARE-VER` -> `||[0]` + a firmware version text (format not shown).
6. `||>GET DEVICE.NAME` -> `||[0]` + the device name (the page describes the MX default only).
7. `||>GET SYMBOL.DATAMATRIX` -> `||[0]ON` or `||[0]OFF`.
8. `||>GET TRIGGER` -> `||[0]0` when idle.
9. `||0:123>GET DEVICE.TYPE` -> `||0:123[0]` + the device type (command id echoed in the header).
10. `||>FROB` -> `||[101]` (command invalid) in extended mode.
Lines 3 to 10 give expected replies assembled from the reference rules; no page prints them.
A TRIGGER ON (`||>TRIGGER ON` -> `||[0]`, then `||[1]` + base64 data) starts the scanning process
(TRIGGER page: "Scanning process is initiated"); it is the next step after these reads, not part of
the read-only check.
