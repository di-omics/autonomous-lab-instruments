# Notes: driver unlock ledger

Status: a ledger, not code. No result is shown, SYNTHETIC or real. Nothing was run on an instrument.
Hardware validation: pending.

## What was built
- drivers/unlock.json: 12 entries, keys hall_id, sibling_driver, known, unknown, unlock_steps
  (kind = document | read_only_session | capture, what, expected, source), do_not.
- drivers/UNLOCK.md: the same content for a person, with a 5-line summary table. Its sources are
  shortened to file and line; unlock.json carries the full links.
- Both files were generated from 1 data source so they cannot drift; the generator is not part of the
  repository.

## How the command strings were checked
- PyLabRobot, commit 757081535b9897dc0de94cd946c90e6ee9ab6d18 (MIT): the local text copy was read for
  LiCONiC, Cytomat (2 dialects), BioTek readers, VSpin (NMC frames) and Vantage. Every command, line
  setting and reply form in the ledger was taken from those files, not from earlier summaries.
- Read as text from public repositories at pinned commits: the DataPaq client in PyLabRobot pull request
  1705 (e56afb86), the I.DOT SiLA 2 feature files (90529fa6, MIT-0), the PyLabware CVC 3000 driver
  (fbf287c7, MIT), and zpcrweb docs/usb.md (f66662ed, no licence stated: facts only).
- Byte strings for the VSpin frames (for example AA 00 21 01 FF 21) were computed by hand from the frame
  builders in _nmc.py; they are not copied from a recording.

## Corrections to earlier notes found while reading
- The LiCONiC model list also holds STX1000 variants, not only STX44 to STX500.
- The CVC 3000 driver expects 19200 baud, 8 data bits, no parity, RTS/CTS.
- 2 decodings of the BioTek h (temperature) reply sit in the same commit (tenths of a degree in the
  newer code, a division by 100000 in the legacy file); only a unit's display can settle which fits.
- The Cytomat sibling's send_command resets the error register by itself on an error reply; a
  read-only session must not reuse it unchanged.
- The VSpin sibling cannot read status without a controller network reset; so for the
  agilent-microplate-centrifuge the capture comes before the read-only step.
- The zpcrweb USB document describes a C1000 Touch with a CFX96 optical head; RTSTATUS? belongs to the
  optical head, so it is left out of the C1000 read-only list.

## Web use (6 searches allowed, 5 used)
- Searched: CVC 3000 with the ME 4C NT VARIO pump (no tie found); Microplate Centrifuge G5405 documents
  (document numbers found; the index page was read and does not name VSpin in its text); Cytomat 24
  interface (nothing found); C1000 non-touch PC control (a search summary names C1000 Manager Software,
  catalog 1844000; the maker's page refused the fetch); Synergy LX connection (manual 1501000N and device
  guide D0003471 found by title; both fetches failed).
- Not opened: every maker PDF named in the ledger as "found, not opened".

## Open items for the owner
- Which units a host lab can offer, and the D0 access sheet for each.
- Whether hall entries agilent-microplate-centrifuge and agilent-vspin are 1 instrument (a type plate
  and user guide G5405-90001 settle it).

## core change
None.
