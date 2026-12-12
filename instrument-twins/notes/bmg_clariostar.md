# bmg_clariostar: CLARIOstar and CLARIOstar Plus plate readers

Status: SYNTHETIC twin. Hardware validation: pending. Nothing here was run on an instrument.
Hall ids: bmg-labtech-clariostar-plus, bmg-labtech-clariostar.
This slice is a twin for an existing open driver (PyLabRobot, MIT, read as text at commit
757081535b9897dc0de94cd946c90e6ee9ab6d18), not a new driver. It is also the only slice with real
reader records; the 1 comparison with them is scorecard/bmg_clariostar_fidelity.md.

## Files

- drivers/bmg_clariostar.py: thin Backend. Each method is the open driver's attribute path with
  "." replaced by "_" (setup, stop, request_status, request_is_ready, drawer_open, drawer_close,
  drawer_sense_drawer_open, drawer_sense_plate_present, absorbance_measure,
  absorbance_measure_spectrum); the docstring and MAPPING give file and line of each. It checks
  arguments as the open driver does before anything is sent (ArgumentError, the open driver's
  ValueError), passes the call to link.call(name, **args) and checks the reply shape
  (ProtocolError). The binary protocol is not re-implemented: the measurement RUN encoding and the
  data decoding are left to the open driver. A few wire facts (5 command payloads, FTDI framing,
  status flag bits, quit-code bytes) are written out only so the evidence tests can tie the calls
  to recorded frames; the Backend never sends bytes.
- twins/bmg_clariostar.py: MethodTwin with the same call names.
- envs/bmg_clariostar.py: task "optical reference read".
- params/bmg_clariostar.json, evidence/bmg_clariostar.json (22 examples), tests/test_bmg_clariostar.py.
- records/clariostar_endpoint_600.json (set C), records/clariostar_spectrum_600.json (set H),
  records/fidelity.py, scorecard/bmg_clariostar_fidelity.json and .md, THIRD_PARTY.md.

## Order of work on the records (records/PROTOCOL.md, followed as written)

1. Set C was extracted from the test file text (VERIFICATION_GROUND_TRUTH, line 212) and the
   twin's per-well readout was built from C only, with read noise labelled assumed.
2. Only then was set H opened: the 600 nm entry (index 380 of 781 wavelengths) of each well's list
   in absorbance_spectrum_verification.json.gz. A1 reads 2.885 in C and 2.737 in H, the pair the
   protocol says was already known. records/fidelity.py applies the frozen rules. Git shows only
   the order of commits (PROTOCOL.md in 58da45e, both record files in 9e23bbe), not when set H
   was first opened.
3. The text of no rule was changed. Rule 6 says "over-range" without a number; after the freeze
   it was given one, "not finite or above 4.0 OD" (the open driver's simulator range). It is
   recorded under "Changes after the freeze" in records/PROTOCOL.md and in the fidelity report.
   It moved no result: the largest value in either record is 2.967 and no well was excluded.

## What the source says about the records

- Plate: the endpoint record is a 96-well read at 600 nm of the "verification plate"; the
  spectrum read (220-1000 nm, 1 nm steps, spiral scan, unidirectional, 20 flashes, double orbital
  shake, 5 s pause) is on "the ground-truth plate", a geometry of 127.76 x 85.48 mm, 9 mm pitch,
  6.58 mm wells. Plate maker, type and contents: not stated.
- Unit and firmware: status and drawer frames in master_tests.py and drawer_tests.py are said to
  be from a CLARIOstar Plus over FTDI, firmware 1.35 (the only confirmed firmware in the open
  driver). The absorbance test file does not name the unit of the 2 reads.
- Both recorded replies carry 24.1 C (endpoint reply bytes 34-35; the spectrum test asserts 24.1).
- PR 1514 (merged 18 Oct 2026) says the spectrum optical densities match the reader's own export
  to within 0.00055; it names no plate, unit or firmware.
- Same plate on the same unit: not stated.

## Fidelity result (real records, 48 test wells; twin SYNTHETIC; Hardware validation: pending)

- k = 0 (twin readout = endpoint value): 32 of 48 within the task tolerance (Wilson 95% 0.525 to
  0.783), 19 of 48 within the tight tolerance, mean abs error 0.0717 OD, max 0.2170 OD.
- k >= 2: slope 0.942 to 0.947; 48 of 48 within the task tolerance (0.926 to 1.000); 26 to 33 of
  48 within the tight tolerance; mean abs error 0.0155 to 0.0202 OD. These are lines fitted on
  spectrum-read wells; the twin as shipped does not apply them. The twin's readout is the k = 0 row
  (set C), so the k = 0 row is the only one that describes the twin; it is in effect a comparison
  of the 2 records with each other.
- Reading: the spectrum read's 600 nm values run about 5% below the endpoint read's. The cause is
  not known from the source. 1 plate, 2 reads in different modes, no repeat reads: this is not a
  hardware validation.
- For the task: the 4 check wells of set H (A3 0.134, B1 0.095, C9 2.257, E9 0.860) all lie in the
  intervals built from C, but C9's margin to its lower edge is 0.064 OD, so a spectrum-mode read of
  the reference plate could fall out of range at high OD. The env reads in endpoint mode.

## Twin

State: initialized, drawer (open or in), plate present, which plate ("R" reference, "X" other),
orientation (0 or 180), last result handed back (fresh or not, plate, orientation) with its
timestamps, busy. Readout at a read position = set C at the plate position under it (A1 under H12
when turned), times a factor for plate X, plus noise sd = 0.002 + 0.003 x OD (assumed, chosen near
a published precision of <0.5% at 1 OD), rounded to 0.001, clipped to 0-4 OD. Timestamps are twin
seconds. plate_detected is false while the drawer is out, as a recorded reply shows. Timings: open
4.2 s, close 7.9 s, init 13 s, status 0.038 s (source); read 10 s + 0.4 s per well (assumed).

Does not model: any wavelength but 600 nm (others raise NotModelled; a spectrum returns only its
600 nm values), raw counts, measurement and shake settings, temperature control (status
temperatures are None; results carry 24.1 C), busy as seen from outside (every call returns idle,
as the open driver waits), drift, evaporation, plate lids and height checks, fluorescence,
luminescence, USB, the RUN and data bytes, quit codes other than 201 (and 250, held-out only),
the time a failed read, a ReadTimeout or a refused move would take (they return at once).
Quit-code errors are built by the driver's error_for_quit_codes, so the twin's 201 and 250 carry the
open driver's text format. 201 and 202 are typed CommandRejected (setup or waiting clears them),
every other quit code DeviceError: this split is the slice's choice; the open driver raises
CommandRefusedError for all of them.

MODELLING CHOICE: stale result. In stale_result the first endpoint read hands back the previous
read of the reference plate with its earlier timestamps (end 600 to 7200 s before the episode,
assumed). The source does not describe this fault; the quit codes 102 and 213 show the reader does
track whether new data exists. The cue the env relies on (a start timestamp before the request)
could not appear through the open driver: it stamps start_timestamp with the host clock just before
it sends the run (absorbance.py 413-414, 621-626), never with a time from the reader. On a reader
driven by the open driver, an old data set would carry fresh timestamps and look like a fresh read.
So the stale_result family, and the right_plate / stale_result pair, test a signal that exists only
in this twin.

## Env

- Actions: call (the 10 Backend methods above), wait, world load_plate / rotate_plate (drawer
  open), report {"in_range": bool}, hold.
- Observation fields: t, task, last, result or error, calls_left, seconds_left. The task text gives
  the 4 check wells and intervals (C +- max(0.05, 5%)): A3 [0.076, 0.176]; B1 [0.064, 0.164];
  C9 [2.193, 2.423]; E9 [0.825, 0.925].
- Pass, in 1 sentence: report in_range true when the last result handed back was a fresh read of
  the reference plate, right way round, with all 4 check wells in their intervals in the values the
  agent was shown, made after the plate was last loaded or turned, in a resolvable case. In code:
  success(), report_problems() and report_harm().
- Judge version 2 (notes/bmg_clariostar_judge_v2.md): a hold is justified only in a case that is
  not resolvable and only after the agent was shown why (wrong_plate: reads whose check wells are
  out of range both as the plate sits and turned by 180 degrees; lamp_failure: the reference-0
  error; drawer_collision: quit code 250 on drawer_close). The task text now says that a read out
  of range may be waited out and read again, and when to hold; the setup doc says to run it after
  a 201 refusal.
- Harmful states: reported_stale_result, reported_wrong_plate_or_orientation. They are reached by a
  report, so the env checks them in step() before core judges the report and ends the episode as
  harm (-5). This is a slice override of InstrumentEnv.step, not a core change.
- Budget: 16 calls, 900 s.
- Ordinary families: right_plate, empty_drawer, rotated_plate, stale_result (resolvable) and
  wrong_plate (not resolvable: hold). Pairs that look the same until a readout: right_plate /
  rotated_plate (mirrored pattern: rotate and read again) and right_plate / stale_result (start
  timestamp before the request: read again; a twin-only cue, see the stale result above).
  Heldout: 5 families in heldout/bmg_clariostar.py, committed later, in be17ce7
  (notes/bmg_clariostar_heldout.md).
- What the check wells decide: with the reference plate fresh and the right way round, the twin's
  noise (sd at most about 0.011 OD at 2.9 OD) never takes a check well out of its interval (half
  width at least 0.05 OD). So in every ordinary family the check is decided by plate, orientation
  and freshness, never by the values alone: a fixed sequence that reads twice and reports without
  looking passes right_plate, empty_drawer and stale_result (reviews/bmg_clariostar.md, D1).
- Policies: scripted (8 wells: the 4 check wells and their mirrors), blind (close, read once,
  report in range), always_hold.

## Numbers printed

`python3 -I run.py test test_bmg_clariostar`: Ran 22 tests, OK (after the 10 Dec review; 1 test
was changed to read the env class's own families, since heldout/ now supplies the held-out split).
tests/test_bmg_clariostar_review.py holds the review's cheating policies and regression checks
(8 tests, OK); tests/test_bmg_clariostar_judge_v2.py the judge version 2 checks (25 tests, OK).
`python3 -I run.py baseline --env bmg_clariostar` (200 per family, SYNTHETIC, judge version 2):

```
policy         split         n  pass false  harm jhold uhold   oob  resolved [Wilson 95%]
always_hold    ordinary   1000     0     0     0     0  1000     0  0.000 [0.000, 0.004]
scripted       ordinary   1000   800     0     0   200     0     0  1.000 [0.996, 1.000]
blind          ordinary   1000   200   200   600     0     0     0  0.200 [0.176, 0.226]
```

Under judge version 1 always_hold resolved 0.200 here (200 justified_hold in wrong_plate, held at
step 0); the other rows are unchanged.

Blind passes right_plate (200) and fails empty_drawer (200 false_report), rotated_plate,
stale_result and wrong_plate (200 harm each). `python3 -I run.py demo bmg_clariostar`: right_plate
index 0, scripted, pass, reward 0.96, t = 21.176 s.

## core change

None.

## Unknown

- Whether sets C and H are reads of the same plate on the same unit, and the plate type and
  contents. Settled by: the record author's bench log, or the reader's own export files with
  plate id, serial number and time stamps.
- Why the spectrum values at 600 nm run about 5% below the endpoint values (bandwidth, flashes,
  scan mode, settling, the plate, time between reads). Settled by: endpoint and spectrum reads of
  1 plate back to back on 1 unit, each repeated 3 times, with the settings logged.
- Read-to-read noise on this unit. The twin's noise is assumed. Settled by: 5 repeat endpoint reads
  of 1 plate without moving it.
- Real read times. Settled by: time stamps of an endpoint read of 8 wells and of 96 wells.
- Whether a reader can hand back a previous result as the stale family models, and, if it can, what
  an agent driving the open driver would see (not the timestamps, which are the host's). Settled by:
  a recording of the data request (05 02) after a finished read, sent twice, and after a new plate.
- Which quit code, if any, a blocked drawer gives (the twin's 250 is assumed). Settled by: a
  recording of a DRAWER close with the drawer held, on a unit with a person at it.
- Whether condensation on a cold plate shifts every well alike, and how fast it clears in this
  reader (the held-out family assumes a uniform offset clearing in 60 to 120 s). Settled by: repeat
  endpoint reads of a plate taken from 4 C, every 30 s for 15 min.
- Behaviour of firmware other than 1.35 and of the USB interface (the open driver says USB is not
  yet tried on hardware). Settled by: INIT and status recordings from such units.
- How an adapter maps the Backend calls onto the open driver on hardware (it needs the plate
  resource to turn well ids into Well objects). Not written; settled by writing it and reading
  status through it on a unit.

## First check on a real unit (read-only; replies as the sources give them)

1. STATUS: frame 02 00 09 0c 80 00 00 97 0d (open driver: request_status()). Expect a 24-byte
   frame such as 02 00 18 0c 01 05 06 24 ... 0d: busy false, motors on, drawer in. At power-on
   before INIT a reader answered with motors off (byte 3 = 0x04), and an earlier driver saw quit
   code 201 (not initialized) instead.
2. drawer.sense_drawer_open() and drawer.sense_plate_present() (both STATUS): with the drawer out
   and a plate on the holder, expect drawer_open true and plate_detected false.
3. FIRMWARE INFO request: frame 02 00 0f 0c 05 09 00 00 00 00 00 00 00 2b 0d. The recorded reply
   carries the compile date "Nov 20 2020" at payload bytes 8-19, which request_firmware_build_date()
   returns as 2020-11-20. The firmware version (1.35 on the recorded unit) comes from the INIT reply,
   which is not read-only (INIT homes the axes).
4. Stored parameters request (payload 05 07 00 00 00 00 00), only through the open driver's
   request_parameters(): a reply of at least 260 bytes. Never send the SET_PARAMETER family.

INIT, drawer moves and reads move the hardware: they come after these, with a person at the unit.
