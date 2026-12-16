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

## Open question
- Whether hall entries agilent-microplate-centrifuge and agilent-vspin are 1 instrument. A type plate
  and user guide G5405-90001 would settle it.
