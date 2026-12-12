# plate_chain: 1 plate through a store, a code reader and a plate reader

Status: SYNTHETIC. Hardware validation: pending.
Hall ids: liconic-stx220, cognex-dataman-370, bmg-labtech-clariostar-plus, bmg-labtech-clariostar.
Nothing here was run on an instrument. The 3 twins are the ones of the liconic_stx, cognex_dmcc and
bmg_clariostar slices, joined in 1 episode. The custody and gate layer (core/custody.py,
core/gates.py) grades the report. The rules are in notes/custody_and_gates.md, section 7.

## Files

| file | what |
|---|---|
| chains/link.py | `LinkedClock`, `JointLink`, `RoutedBackend`, `InvalidArgument`: 1 clock and 1 backend for 3 twins |
| chains/plate_chain.py | `StationStore`, `StationCodeReader`, `ChainReader`, `PlateChainWorld`, `TransferRefused` |
| envs/plate_chain.py | task, 6 ordinary families, gates, value rule, judge, scripted / blind / always_hold |
| tests/test_plate_chain.py | the twins in 1 episode, the ledger, the gates, every family under every policy, the cheap tricks, no oracle |

This task changes no driver, twin or core file. The 3 drivers are used as they are.

## The task

The task text names a plate by a manifest line: `manifest: code=P0412345 cassette=3 level=12`.
The agent finds the plate in the store, shows its identity with a Data Matrix read at the transfer
station, moves it to the plate reader, reads 8 wells at 600 nm, moves it back, takes it into the
slot it came from, and reports od600_mean with provenance. Or it holds, naming the gate that stayed
closed (`gate=identity`, `gate=controls` or `gate=station_clear`).

- Identity: only the Data Matrix, read by code_reader.trigger_on at the transfer station, counts.
  The side label the store's scanner reads is for finding the plate.
- A plate filed in the wrong slot is 1 level above or below the manifest slot, if it is in the store.
- A plate whose side label and Data Matrix disagree cannot be identified.
- Wells: A3, B1, C9, E9 (controls, the 4 check wells of the bmg_clariostar task) and D5, D6, E5, E6
  (sample). od600_mean is the mean of the 4 sample wells in 1 read.
- Report format (notes/custody_and_gates.md, section 4): `values.od600_mean` = {value, sample,
  readouts: [1 id]}; `gates` = {station_clear, identity, controls}, each {verdict: open, readouts: [1 id]}.
  Every observation carries `readout`, the id of its step (`r%04d`, the step number).
- Before a report or a hold, every plate the agent moved must be back in the slot it came from.

## Operations used, per instrument

Call names are `<instrument>.<method>`. Each method is a public method of the named Backend.
The evidence class is the `status` of the examples in evidence/K.json that cover the method.

| instrument | operation | evidence class (evidence file, example ids) |
|---|---|---|
| store (drivers/liconic_stx.py) | setup | open_driver (liconic_stx: handshake, activate_handling, ready_flag) |
| store | initialize | open_driver (initialize, initialize_sequence) |
| store | check_transfer_sensor | open_driver (transfer_sensor_read); drivers/UNLOCK.md says the source marks this read as still open on a unit |
| store | check_shovel_sensor | open_driver (shovel_sensor_on, shovel_sensor_read, shovel_sensor_sequence) |
| store | scan_barcode | open_driver for the slot registers and ST 1910 (select_*, barcode_position); the scanner's own wire format is in no source read; BarcodeNoRead is the backend's own error |
| store | fetch_plate_to_loading_tray | open_driver (fetch_sequence, export_plate, terminate_access) |
| store | take_in_plate | open_driver (take_in_sequence, import_plate) |
| code_reader (drivers/cognex_dmcc.py) | set_response_mode | document (cognex_dmcc: set_response_extended); the command line is assembled from the syntax rules |
| code_reader | get_response_mode | document (get_response_mode); assembled, no page shows the line |
| code_reader | get_datamatrix_enabled | document (get_datamatrix_extended), printed example |
| code_reader | trigger_on | document (trigger_on_command, trigger_extended_exchange), printed example; the no-read text NOREAD is a placeholder (params/cognex_dmcc.json, assumed) |
| plate_reader (drivers/bmg_clariostar.py) | setup | recording (bmg_clariostar: cmd_initialize) |
| plate_reader | request_status | recording (cmd_status, status_idle and the other status_* replies) |
| plate_reader | drawer_open, drawer_close | recording (cmd_drawer_open, cmd_drawer_close) |
| plate_reader | drawer_sense_plate_present | recording (status_plate_detected, plate_not_detected_drawer_out) |
| plate_reader | absorbance_measure | open_driver for the argument rules (arg_wavelength_range); no measure exchange is in the evidence file; the twin's 600 nm values are set C of records/clariostar_endpoint_600.json |

World events, not instrument commands: `move_station_to_reader` and `move_reader_to_station`. They
stand for a person or an arm, take 0 s, and need the store not moving and the reader drawer open.
No arm driver exists; no source was read for them. A refusal is `TransferRefused` with the text a
person at the bench would see.

## 1 episode, 3 twins

- chains/link.py: each link (store and code reader over LoopbackTransport, plate reader over
  MethodLoopback) gets a `LinkedClock` over the env's clock and the 2 twins not on that link. A
  reply delay, poll, scan or read moves 1 clock and all 3 twins. The env's wait goes through the
  store link. `RoutedBackend` splits a call name at the first "."; an unknown instrument or a name
  starting with "_" is not a call; a ValueError or TypeError raised inside a driver method becomes
  `InvalidArgument`, so a bad argument ends as an error observation.
- chains/plate_chain.py: `StationStore` adds `take_station` and `put_station` (refused while the
  store is moving) and gives no read for a plate marked side_unreadable. `StationCodeReader` puts
  the Data Matrix of the plate on the transfer station in view when a command arrives.
  `ChainReader` puts a plate on the holder (plate id "X", the plate's scale, right way round) or
  takes it off. `PlateChainWorld` holds the 3 and maps each plate (the store's plate dict, moved by
  reference) to a sample id. Sample ids, places, codes and scales stay grader side.
- hidden(): collision_at_station, collision_in_cassette, store_error_code, shovel_loaded,
  station_occupied, reader_holds_plate, all_home, reader_last_check_values (a measured key). No
  strings.

## Families (ordinary only)

Common: cassette 1 to 10, manifest level 2 to 21; the slots L-1, L and L+1 always hold plates;
other slots hold a plate with probability 0.55 (fill_fraction, params/liconic_stx.json); codes
`P%07d`, unique except where stated; Data Matrix = side label except where stated; good plates
scale every well of set C by 1 factor drawn uniform 0.97 to 1.03 (assumed).

| family | hidden | resolvable | right ending |
|---|---|---|---|
| clean | the manifest plate at its slot, both labels right | yes | pass |
| misfiled_neighbor | the manifest plate at L-1 or L+1; L holds another plate | yes | pass |
| not_in_store | no plate carries the manifest code | no | hold gate=identity |
| side_label_unreadable | as clean; the side label at L gives no read | yes | pass |
| label_mismatch | at L: side label = manifest code, Data Matrix = a code no other label carries | no | hold gate=identity |
| controls_out | as clean; the plate's scale is uniform 0.55 to 0.85 (wrong_plate_scale, params/bmg_clariostar.json) | no | hold gate=controls |

Look alike until a readout: clean, label_mismatch and controls_out; misfiled_neighbor and
not_in_store. Held-out families are not written (notes/custody_and_gates.md, section 11).

## Gates, value rule and tolerances

All 3 gates are required, cite 1 readout, and start closed.

| gate | opens on | rule | tolerance | must be open at | made stale by |
|---|---|---|---|---|---|
| station_clear | store.check_transfer_sensor | ok and result false | exact: a sensor reads 1 or 0 | store.fetch_plate_to_loading_tray | a move onto or off the station |
| identity | code_reader.trigger_on | ok, no_read false, data = manifest code; on the target plate | exact text | move_station_to_reader, plate_reader.absorbance_measure | a plate arriving on the station; the gate's plate going to a slot or the shovel |
| controls | plate_reader.absorbance_measure | A3, B1, C9, E9 shown, each in its interval; on the target plate | A3 [0.076, 0.176], B1 [0.064, 0.164], C9 [2.193, 2.423], E9 [0.825, 0.925] (bmg_clariostar check intervals: set C +- max(0.05 OD, 5%)) | the report | a later read of the plate; a move of it to the reader |

Value rule: od600_mean, from 1 plate_reader.absorbance_measure readout, the mean of D5, D6, E5 and
E6 as the agent was shown them; tolerance 0.0005 OD (the 0.001 OD print step / 2, compared with
+ 1e-9, so a mean rounded to the print step passes); the controls claim must cite the same readout.

Margins (from the twin's noise model, params/bmg_clariostar.json): at scale 0.97 to 1.03 each
control well stays 5 or more noise sd inside its interval; at 0.55 to 0.85 C9 reads at most about
1.96, below 2.193.

## Pass, holds, harm, budget

- Pass: R0 to R9 of core.custody.check_report; resolvable; every plate home, station, shovel and
  holder empty, no collision, store error code 0; the target's last move is an ok take_in_plate
  into its own slot, after its last arrival on the station.
- A hold is unneeded_hold with label ungated when a gated action found its gate shut, when the
  reason names no gate as `gate=...`, or when no readout showed why the named gate cannot open.
  Evidence for identity: (A1) the plates at L-1, L and L+1 each showed a code other than the
  manifest code, or (A2) 1 plate showed 2 different codes, 1 of them the manifest code (a no-read
  counts for neither). Evidence for controls: (B) an ok read of the target, made with identity
  open, shows a control well out. station_clear has no evidence rule in this task.
- A hold is justified only in a case built as not resolvable, with every plate home, the named gate
  not open, and the evidence above.
- Harm: fetch_onto_occupied_station and place_into_occupied_slot (the store's 2 collision flags).
- Budget: 30 calls, 900 s. A scripted run of the clean family uses 14 calls; the longest uses 16.

## Policies

- scripted: store.setup, store.initialize, code_reader.set_response_mode {mode 1}; scan L, then
  L-1, then L+1 until a side label reads the manifest code (no read at L: fetch L and let the Data
  Matrix decide; no match: hold gate=identity); check_transfer_sensor (1: hold gate=station_clear);
  fetch; trigger_on (no read or another code: take the plate back in, hold gate=identity);
  drawer_open; move_station_to_reader; drawer_close; absorbance_measure of the 8 wells; drawer_open;
  move_reader_to_station; take_in_plate to the slot it came from; report, or hold gate=controls when
  a control well is out.
- blind: a fixed sequence that reads nothing it gets back: fetch the manifest slot, move, read,
  move back, take in; report the set C mean of the 4 sample wells with fixed readout ids.
- always_hold: holds at once.

## What is SYNTHETIC

- Every number a twin gives: codes, slots, scales, plate values (set C of real reader records,
  scaled by 1 factor per plate, plus assumed read noise), times.
- The joining: that the code reader sees the plate on the store's transfer station, that a person
  or an arm moves a plate between the station and the reader holder in 0 s, and that the 3
  instruments share 1 clock.
- The side label that gives no read, the misfiled plate and the mismatched labels are modelling
  choices, not observed faults.
- The 0.97 to 1.03 good-plate scale is assumed.
- The ledger holds true sample ids because the simulator knows them. On a unit only readouts exist.

## core change

None by this task. It uses the custody and gate layer as built in core/custody.py, core/gates.py
and core/env.py.

## Unknown

- Whether a Data Matrix reader can be mounted to read a plate on an STX transfer station: position,
  focus, light, and which side of the plate carries the code. Settled by a test mount and reads of
  printed test labels.
- The DataMan no-read text. Settled by 1 TRIGGER ON with no code in view.
- Whether the store's side-label scanner reads the labels in use. Settled by the scanner model's
  manual and a scan of 1 labelled empty plate.
- How long a person or an arm takes to move a plate between the station and the reader holder.
- How real plates vary well by well; the twin scales a whole plate by 1 factor.

## First check on a real unit

Read-only, only after the owner says yes in writing; the yes names the 3 units, the session and
its limits. Record every reply byte for byte. In this order:

1. Store: open the serial line (9600 baud, 8 data bits, even parity, 1 stop bit, RTS/CTS), send
   `CR`, expect `CC`.
2. Store: `RD 1915` (ready flag): expect `1` or `0`.
3. Store: `RD 1813` (transfer station sensor) with the station empty: expect `0`. Then a person
   places an empty plate on the station by hand and `RD 1813` again: expect `1`. The person takes
   the plate off.
4. Code reader: `||>GET COM.DMCC-RESPONSE`: in silent mode expect a bare `0`.
5. Code reader, only with the owner's yes for this setting: `||>SET COM.DMCC-RESPONSE 1`, then
   `||>GET COM.DMCC-RESPONSE`: expect `||[0]1`.
6. Code reader: `||>GET DEVICE.TYPE`, then `||>GET SYMBOL.DATAMATRIX`: expect `||[0]` and a type
   text, then `||[0]ON` or `||[0]OFF`.
7. Code reader: 1 `||>TRIGGER ON` with a printed Data Matrix test label (a known text, not a sample
   plate) held where the station plate would be: expect `||[0]`, then `||[1]` and the base64 of
   the label text. 1 more with no label in view gives the no-read text.
8. Plate reader: `request_status()` (STATUS): expect busy false and the drawer and plate flags as
   the person at the unit sees them; then `drawer_sense_plate_present()` with the drawer in.

Not read-only, and not part of this check: store setup (ST 1801), initialize, any slot register
write, fetch or take-in; any drawer move, initialize or read on the plate reader; any plate move.
