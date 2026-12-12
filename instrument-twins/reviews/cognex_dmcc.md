# Review: cognex_dmcc (Cognex DataMan 370 over DMCC)

Status: SYNTHETIC. Hardware validation: pending.
Adversarial review of 10 Dec 2026. Nothing in this slice was run on a reader; this review read the
maker pages and the code, and ran the unit tests against the twin only.

Severity: critical = a claim or number is wrong or unsupported; major = misleading; minor.

## Pages opened (all DMCC Reference revision 6.2.5.179, 2021-09-08, unless noted)
- dmcc-main.html (overview: syntax, header, footer, arguments, response formats, status list, examples)
- Comms_Prog_Manual .../CommandSyntax.htm (Programming Guide, revision 6.2.5.3, 2021-08-23)
- idp10157596208.htm DEVICE.TYPE, idp10157617392.htm DEVICE.NAME, idp10157606640.htm DEVICE.FIRMWARE-VER,
  idp10153321456.htm TRIGGER (bool), idp10153326640.htm TRIGGER (GET int), idp10156534528.htm
  COM.DMCC-RESPONSE, idp10155728080.htm SYMBOL.DATAMATRIX
- Action.overview.htm, System.overview.htm, Communication.overview.htm, Symbology.overview.htm

## A. Evidence, example by example
Checked 31. Supported as stated 15. Downgraded (claim reduced to what the page shows) 9. Removed 7.
Added 2 that the pages print. The file now holds 26.

| id | verdict |
|---|---|
| header_default, header_command_id, header_checksum | supported: Header examples table rows 1 to 3 |
| footer_example | supported: "||>trigger on\CR\LF" in Command Syntax |
| trigger_on_command, trigger_extended_exchange | supported: Examples table, TRIGGER row (placeholder data) |
| get_datamatrix_extended, get_datamatrix_silent, set_datamatrix_extended | supported: Examples table |
| get_datamatrix_extended_guide | supported: Programming Guide Examples table |
| status_0 | supported: "||[0]\r\n" is printed (SET row, extended); its "where" said assembled, corrected |
| string_escapes | supported: Arguments, String |
| platforms_370, platforms_device, platforms_com | supported: overview platform columns |
| trigger_silent_reply | downgraded: meaning said "the document does not show a terminator"; both pages say silent responses are sent "without a header or footer". Meaning corrected |
| get_device_type, get_firmware_version, get_device_name, set_device_name, set_response_extended, get_response_mode, get_trigger_state, trigger_off_command | downgraded: status "document" with a full command line, but no command page prints a syntax line or a reply. Now command null, `page_shows` (what the page prints) and `assembled_command` (built from the printed rules, not shown) |
| status_100 to status_105 | removed: no page prints an error reply line; "||[101]\r\n" etc. were assembled |
| reply_with_command_id | removed: no page prints a reply with a command id |
| response_header_rule (added) | the printed header format, command-id rule, checksum rule and status list; the tests assemble error lines from it and say so |
| platforms_symbology (added) | SYMBOL.DATAMATRIX row: "ALL except for DM150QL, DM260QL, DM300L, DM503L, and DM503QL" |

No example could be moved to "open_driver": no open driver for this reader was read (PyLabRobot
names only a DM60 in Hamilton Nimbus error tables), so "assembled" lines had no truthful status
and were removed or reduced.

## Findings

### Critical
1. Silent replies: the twin ended silent data with CR LF, and the driver docstring, the evidence and
   the notes said the reference "does not show" a terminator. Both maker pages say: "Command
   responses are sent in space delimited ASCII text without a header or footer." FIXED: the twin
   now sends bare silent data (GET values and the TRIGGER read-string); driver docstring, evidence
   and notes quote the rule; the slice test now expects TransportTimeout for a silent GET (it
   expected DmccSilentReply, which only happened because of the invented CR LF).
2. 7 evidence examples labelled "document" (status_100 to 105, reply_with_command_id) showed reply
   lines that no maker page prints. FIXED: removed; replaced by response_header_rule, which holds
   only printed text; tests that used them now assemble the lines and say so.

### Major
3. 8 command examples labelled "document" gave full command lines the command pages do not print.
   FIXED: reduced to page facts plus a labelled assembled_command.
4. set_response_extended said "1 = extended per the overview"; the overview and the
   COM.DMCC-RESPONSE page give no number for extended; the Programming Guide does ("Extended: (1)").
   FIXED in the evidence meaning.
5. Notes line "Every format below was read in the reference" overstated: most command lines, all
   error lines and the id echo are assembled. FIXED: the notes now say which lines are printed.
6. Twin error format for checksum-on commands: the reference says "The response uses the same
   checksum format as the command sent to the reader"; the twin answers "||[103]" with no checksum.
   NOT FIXED (the checksum byte rule is not settled); now listed as a known deviation in the twin
   docstring and the notes.

### Minor
7. Driver `_check_id` accepted a reply with no command id when one was sent, though the reference
   says the id "is returned in the response header". FIXED: ProtocolError; regression test added.
8. GET TRIGGER: the driver said "0 off, 1 on"; the page defines only "0: Off". FIXED in the docstring;
   the twin's "1 during a read cycle" is listed as assumed.
9. params device_name note said the page "describes the default for MX devices only"; the page says
   neither "default" nor "only". FIXED.
10. SYMBOL.DATAMATRIX page and platform row were "not opened". Now opened: SET/GET, bool, no default
    stated, DM370 not excluded. Evidence and notes updated.
11. Notes said TRIGGER ON "lights the reader"; the page says "Scanning process is initiated". FIXED.
12. The twin's choice of 101 / 102 / 104 for each bad case is assumed (the reference lists codes, not
    which command gets which). The twin docstring said so; the notes now say it too.
13. With command ids on, an error reply for a stale command id (for example "||0:3[104]") raises the
    typed error before the id is compared. NOT FIXED (reset_input before each command makes it rare);
    listed here.
14. The prescribed command `python3 -I run.py test .` fails with "No module named 'tests.'" (run.py
    treats "." as a module name). The full suite was run as `python3 -I run.py test`. run.py is
    outside this slice; proposed patch: in run.py's test branch, treat an argument of "." like no
    argument.

## B. Driver
- build_header, build_command, format_arg, escape_string: match the printed header examples, footer,
  bool ON/OFF, integer and the 6 string escapes. Checksum mode 1 is refused, as the reference gives
  no worked example. Body restricted to printable ASCII, as the syntax says.
- parse_reply: matches the printed "||checksum:command-id[status]" form; statuses 100 to 105 become
  typed DeviceError subclasses with code = status; 104 and 105 are CommandRejected; other statuses a
  plain DeviceError; a reply with no "||" a DmccSilentReply (ProtocolError); a checksum-on reply a
  ProtocolError. parse_read_string decodes base64, as the TRIGGER example says.
- No command in the notes lacks a source: every name sent is on a maker page opened above.

## C. Twin
- State changes with actions: response mode, device name, Data Matrix on or off, code in view
  (world events), read cycle; readouts depend on them (tests and cheats below).
- params: the 3 values marked published (default_response_mode 0, tcp_port 23, status_codes) are on
  the pages cited. Everything else is assumed and says so.
- Error wire format: extended errors follow the printed header form; silent errors give no reply, as
  printed; checksum-on errors deviate (finding 6).

## D. Words
- No file says or implies a run on an instrument. "Hardware validation: pending" and SYNTHETIC are
  in every slice file. The test docstring's "Twin tests run the driver" now reads "drive the
  backend against the wire twin".
- Unknowns are listed with the evidence that would settle each. The notes say no command is tied to
  the 370 by name; the 370-specific commands the reference names are listed and not built.

## Cheats (tests/test_cognex_dmcc_review.py)
6 tried, 0 passed: twin ignores show_code; twin ignores SET SYMBOL.DATAMATRIX; twin never reports a
busy trigger; driver maps 104 to a plain DeviceError; driver ignores the status field; twin restores
the CR LF on silent replies. Each makes at least 1 slice test fail.

## Test runs after the fixes
- `python3 -I run.py test test_cognex_dmcc`: 31 tests, OK. `test_cognex_dmcc_review`: 11 tests, OK.
- `taskpolicy -b nice -n 19 python3 -I run.py test`: 216 tests, 5 failures, none in this slice: the
  "held-out split is empty" checks of bmg_clariostar, ika_rct_digital, liconic_stx, mettler_mtsics and
  vacuubrand_cvc3000, which fail because heldout/ files for those envs now exist in the working tree
  (added outside this review).
- This slice has no env, so no scorecard number moved. The only changed result is the slice test for
  a silent GET (now TransportTimeout, before DmccSilentReply).
- `git diff 9e23bbe --stat -- envs/` is empty.
