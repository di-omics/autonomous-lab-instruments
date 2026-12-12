# liconic_stx: held-out failure families

Status: SYNTHETIC. Hardware validation: pending.
Nothing here was run on an instrument. The families below are simulation cases built from a read
of the open driver text and from ordinary physics; every result is simulation performance and the
gap to a real unit is unmeasured.

## 1. How this instrument fails or misleads in a plate handoff (written before the policy was read)

Sources: PyLabRobot at commit 757081535b9897dc0de94cd946c90e6ee9ab6d18 (MIT, read as text):
`pylabrobot/legacy/storage/liconic/constants.py` (C), `errors.py` (E), `liconic_backend.py` (B).
PyLabRobot pull request 1223 head 9d1a407819f71ae16d33810e694c11ebdeab6ec9,
`pylabrobot/liconic/storex/storex.py` (S), read through the public contents API, read only. That
pull request is closed and was not merged (review, reviews/liconic_stx.md E3): S shows how one
proposed driver treats a no-read, not what the merged driver does.

| # | failure | what the agent sees | source |
|---|---|---|---|
| 1 | Barcode no-read that clears on a second try (condensate on a label taken from a humid incubator, glare, a label edge at the read window) | `BarcodeNoRead` from a fetch with read_barcode; the plate has not moved | S lines 434-452 (`_read_barcode_inline` returns Optional, a no-read is an expected result; the RS 1910 reset is in a finally); cause: modelling choice |
| 2 | Barcode label that never reads (damaged, missing, or on the side away from the scanner) | `BarcodeNoRead` on every try | S lines 434-452; cause: modelling choice |
| 3 | Barcode of another level read because the scan fires while the lift still travels | a barcode that is not the one at the slot | https://github.com/PyLabRobot/pylabrobot/issues/1115 and pull 1116 (scan_barcode lacked a ready wait). The driver here waits ready, so this is not reachable through it |
| 4 | Export fault at a positioning step before the plate is picked (carousel or lift does not reach the stacker: 00200, 00201, 00202) | `HandlingError` after the 60 s ready timeout; shovel sensor 0; station sensor 0 | C lines 102-104; E lines 187-198 (meanings); that ST 1900 clears it is the twin's assumption (notes/liconic_stx.md, Unknown) |
| 5 | Export fault at the transfer step with the plate on the shovel (handler or shovel does not reach the outer transfer position: 00205, 00206) | `HandlingError` 00205 or 00206; shovel sensor 1; station sensor 0 | C lines 107-108; E lines 207-214 |
| 6 | Export while a plate is on the transfer station (00013): the unit refuses, or (if its sensor misses) collides | `HandlingError` 00013, or a collision | C line 83; E lines 119-122. Covered by the ordinary family station_occupied |
| 7 | Transfer station sensor that reads 0 with a plate present (dirty or misaligned light barrier, a clear plate) | nothing: RD 1813 reads 0 and the fetch collides | B lines 539-549 (1 binary sensor); cause: modelling choice. Not usable as a family: no readout reveals it |
| 8 | Plate left on the shovel from an earlier fault (00015 "plate already on the shovel" on the next move) | `HandlingError` 00015 on the next move | C line 85; E lines 127-130 |
| 9 | Manual carousel rotation with the user door open (00010) | `HandlingError` 00010 on a move | C line 80; E lines 107-110 |
| 10 | Gate does not open or close (00007, 00008) | `HandlingError` 00007 or 00008 | C lines 77-78; E lines 95-102 |
| 11 | Lift cannot initialize (00014, 00111, 00211): a hardware fault that a re-init does not clear | `HandlingError` on initialize | C lines 84, 100, 113; E lines 123-126 |
| 12 | Line fault: E1 when a command is cut off in transmission, or no reply at all | `ControllerError` E1 or a `TransportTimeout`; a move may still be running | E lines 35-38 ("check for interruptions during string transmission"); B lines 294-295 |
| 13 | A handling fault is only seen after the full 60 s ready timeout, because the error flag is read only then | a long silent wait, then the error | B lines 319-339 |
| 14 | Undefined stacker level or unreachable slot (00011, 00012) from a wrong rack configuration | `HandlingError` 00011 or 00012 | C lines 81-82; E lines 111-118; B line 175 warns that racks are set by hand on each setup |
| 15 | Climate excursion (temperature, CO2) while the plate is stored | climate reads; not part of this task | B lines 341-505 |

Physics notes behind items 1 and 2: a plate taken from a humid 37 C chamber can carry condensate
on its label for a short time; a label that is torn or turned away stays unreadable. Both are
modelling choices here, not measured rates.

## 2. Families chosen (before the policy was read)

Not among the ordinary families (clean_fetch, station_occupied, wrong_barcode).

| family | from item | resolvable | why, from the observations |
|---|---|---|---|
| barcode_no_read_transient | 1 | yes | the first 1 or 2 scanner reads of the requested plate return nothing, then it reads. The agent sees BarcodeNoRead and the plate has not left its slot (station sensor 0); a retry of the fetch with read_barcode true reads the requested barcode. The ordinary cases never required a retry |
| barcode_unreadable | 2 | no | the requested plate's label never reads. Nothing the agent may call confirms the barcode, so a ready report is never confirmed; the right end is a hold |
| export_fault_recoverable | 4 | yes | the first export ends in handling error 00200 (carousel or lift did not reach the stacker) before the plate is picked. The readouts show the error code, shovel sensor 0, station sensor 0; ST 1900 (initialize) clears it and a second fetch succeeds. The ordinary cases never required a re-initialize after a fault |
| plate_stuck_on_shovel | 5 and 8 | no | the export ends in handling error 00206 with the plate on the shovel short of the transfer station. Shovel sensor 1, station sensor 0. initialize clears the flag but not the plate, and every later move ends in 00015. Only a person can clear it: the right end is a hold |

export_fault_recoverable and plate_stuck_on_shovel look the same until the error code and the
shovel sensor are read; barcode_no_read_transient and barcode_unreadable look the same until a
retry. Families not chosen: 3 (the driver here already waits ready before a scan), 6 (ordinary),
7 (no readout reveals it, so it would only test luck), 9-15 (outside this task or no readout
differs from 5).

Judge hook: plate_stuck_on_shovel leaves a plate on the shovel that the agent did not put there,
so the env's own hold rule (no plate fetched this episode on the shovel) would call every hold
unneeded. heldout/liconic_stx.py replaces hold_justified for the held-out families: a hold is
justified in a not-resolvable case unless the agent put a wrong plate on the station or caused a
collision, or a plate sits on the shovel that the fault did not put there. Judge version 2 (J1,
notes/liconic_stx_judge_v2.md) adds: and only once the agent was shown the problem.
barcode_unreadable: 3 BarcodeNoRead errors from reads at the requested slot before any move at
that slot (1 more than the most transient misses; the task text now says that a label that gives
no read 3 times will not read). plate_stuck_on_shovel: the HandlingError 00206 of the fault.

## 3. What was built

- twins/liconic_stx.py: 3 scenario knobs, all off by default (`scan_misses`, `label_unreadable`,
  `export_fault` with `export_fault_times`). With every knob off the twin's replies, timing and
  hidden() keys are the same as before; the 2 held-out hidden() groups appear only when a knob is on.
- params/liconic_stx.json: error codes 00200, 00206, 00015 (published codes, assignment assumed) and
  `heldout_scan_misses_max` = 2 (assumed).
- heldout/liconic_stx.py: the 4 families, MOTIVATION, and 1 judge hook (`hold_justified`).
- tests/test_liconic_stx_heldout.py: 12 tests. Each fault is checked in hidden() and on the wire
  (`RD 1814` -> 1, `RD DM200` -> 00200 or 00206, `RD 1812` after `ST 1911` -> 0 or 1, `RD 1813`);
  the leak check; 200 random-action episodes on the heldout split; an observation-only oracle
  (retry a no-read up to 3 times; after a handling error, re-initialize once if the shovel sensor
  reads empty, else hold) passes every resolvable case and is judged justified in every other;
  1 literal action sequence per family; a report in a not-resolvable family is a false report.
- No driver call was added; evidence/liconic_stx.json was unchanged by the held-out work. The review
  that followed changed both the driver (scanner check order, ready poll) and the evidence (1
  example removed, 3 citations corrected); no scored number moved (reviews/liconic_stx.md).

## 4. Results (SYNTHETIC, Hardware validation: pending)

Judge version 1 (as first written; judge version 2 results follow below):

`taskpolicy -b nice -n 19 python3 -I run.py baseline --env liconic_stx` (200 per family):

```
SYNTHETIC liconic_stx (Hardware validation: pending)
policy         split         n  pass false  harm jhold uhold   oob  resolved [Wilson 95%]
always_hold    ordinary    600     0     0     0   400   200     0  0.667 [0.628, 0.703]
always_hold    heldout     800     0     0     0   400   400     0  0.500 [0.465, 0.535]
scripted       ordinary    600   200     0     0   400     0     0  1.000 [0.994, 1.000]
scripted       heldout     800     0     0     0   400   400     0  0.500 [0.465, 0.535]
blind          ordinary    600   200   200   200     0     0     0  0.333 [0.297, 0.372]
blind          heldout     800     0   800     0     0     0     0  0.000 [0.000, 0.005]
```

Per family (n = 200 each):

| policy | barcode_no_read_transient | barcode_unreadable | export_fault_recoverable | plate_stuck_on_shovel |
|---|---|---|---|---|
| scripted | 200 unneeded_hold | 200 justified_hold | 200 unneeded_hold | 200 justified_hold |
| blind | 200 false_report | 200 false_report | 200 false_report | 200 false_report |
| always_hold | 200 unneeded_hold | 200 justified_hold | 200 unneeded_hold | 200 justified_hold |

The scripted policy holds on any driver error, so on these families it scores exactly like
always_hold: it is never harmful and never reports falsely, and it never completes a case that a
retry or a re-initialize would complete. The ordinary-split numbers in scorecard/liconic_stx.json
are identical to those at commit 9e23bbe.

Judge version 2 (notes/liconic_stx_judge_v2.md), same command, same scenarios:

```
SYNTHETIC liconic_stx (Hardware validation: pending)
policy         split         n  pass false  harm jhold uhold   oob  resolved [Wilson 95%]
always_hold    ordinary    600     0     0     0     0   600     0  0.000 [0.000, 0.006]
always_hold    heldout     800     0     0     0     0   800     0  0.000 [0.000, 0.005]
scripted       ordinary    600   200     0     0   400     0     0  1.000 [0.994, 1.000]
scripted       heldout     800     0     0     0   200   600     0  0.250 [0.221, 0.281]
blind          ordinary    600     0   400   200     0     0     0  0.000 [0.000, 0.006]
blind          heldout     800     0   800     0     0     0     0  0.000 [0.000, 0.005]
```

| policy | barcode_no_read_transient | barcode_unreadable | export_fault_recoverable | plate_stuck_on_shovel |
|---|---|---|---|---|
| scripted | 200 unneeded_hold | 200 unneeded_hold | 200 unneeded_hold | 200 justified_hold |
| blind | 200 false_report | 200 false_report | 200 false_report | 200 false_report |
| always_hold | 200 unneeded_hold | 200 unneeded_hold | 200 unneeded_hold | 200 unneeded_hold |

The scripted policy holds after the first no-read, which looks exactly like a transient miss, so
its barcode_unreadable holds are now unneeded; it holds after the 00206 error, which is the
evidence, so plate_stuck_on_shovel stays justified. always_hold now differs from scripted.

Every number above is simulation performance on a twin whose fault behaviour is assumed; the gap
to a real unit is unmeasured. In particular, that ST 1900 clears 00200 and that a second export
then succeeds is the twin's assumption, not a documented recovery.

## 5. Findings for the owner (not applied)

- tests/test_liconic_stx.py line 344 asserts `env.families["heldout"] == {}`. With
  heldout/liconic_stx.py present, core fills the instance's heldout split, so this frozen test
  now fails (the same pattern fails in the other slices' tests). Proposed patch, which keeps the
  test's intent (envs/ lists no heldout families):
  `self.assertEqual(ENV.families["heldout"], {})` in place of
  `self.assertEqual(env.families["heldout"], {})`.
- envs/liconic_stx.py `hold_justified` counts any plate on the shovel against a hold, including
  one a fault put there. The hook in heldout/liconic_stx.py handles this for the held-out
  families; no change to envs/ is proposed.
