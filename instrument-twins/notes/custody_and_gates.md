# Custody and QC gates: build specification

Status: SYNTHETIC. Hardware validation: pending. Nothing here was run on an instrument.
The contract for 3 builds: a custody and gate layer, the plate_chain task, derived gate results.

## 1. Purpose and limits

- Purpose: sample tracking, provenance and QC gates as scored parts of a task. A pass needs the
  right sample, values traced to readouts, and the required gates open on fresh readouts.
- The layer is off unless a task sets `custody`. Off, every existing task, observation, env.seen
  entry, public spec and scorecard stays exactly as it is.
- Samples, codes, places and readings come from twins. No gate number was measured on a unit.
- The ledger holds true sample ids because the simulator knows them; on a unit only readouts
  exist. The layer shows that a grader can hold an agent to its readouts in a twin, not that these
  instruments can track samples.
- plate_chain moves plates between instruments by world events (a person or an arm, as load_plate
  in bmg_clariostar); no arm driver exists; a move takes 0 s. The no-read text "NOREAD" is a
  placeholder (params/cognex_dmcc.json). The plate reader twin scales every well of a plate by 1
  factor, so control wells move with sample wells.
- The derived results of the 5 existing tasks describe their episodes; they change no score.

## 2. Data model

- Sample: a grader-only record. plate_chain: `{"id": "S017", "found": "slot:3:12", "side_code":
  "P0412345", "dm_code": "P0412345", "side_unreadable": false, "scale": 0.991}`. The id is never
  shown. `dm_code` is always a code in this build (no plate lacks a Data Matrix).
- Place: plate_chain `slot:C:L`, `station`, `shovel`, `reader`; the 5 tasks: section 8. Manifest:
  the code, cassette and level the task text names; it can be wrong.
- Code: label text. The store's scanner reads the side label in a slot; the code reader reads the
  Data Matrix at the station. A side code can be another code, or unreadable (`side_unreadable`).
- Readout: what 1 call or world event step returned. `readout_id(step) = "r%04d" % step`, step =
  env.calls_used after the step (world events count). Waits, invalid actions, reports, holds: null.
- Ledger event keys (always all present): `seq` (0-based); `step`, `t` (as in the env.seen
  entry); `instrument` (plate_chain: store, code_reader, plate_reader, world; else the env id or
  world); `op` (the full call name as env.seen records it, for example
  `plate_reader.absorbance_measure`; the event name for a world step); `act` (read_code, sense,
  measure, move, handle or turn); `place`, `to` (where the sample was acted on; for a move, where
  it went, else null); `readout`; `ok` (no error); `sample` (true id, or null when no sample was
  there or the readout measured no sample of this episode, as a stale result); `shown`
  (`shown_digest` of the env.seen entry: binds the value the agent saw); `prev`, `hash`.
- 1 event per (step, sample, act). A fetch that reads and moves gives 2. A fetch onto an occupied
  station gives 1 move per plate. A sense, read_code or measure of an empty place gives 1 with
  sample null. drawer_open and drawer_close with a plate on the holder give 1 `handle` at reader,
  to null (the plate goes in or out with the drawer; it stays on the holder). A call that touches
  no sample (setup, a drawer move with an empty holder) gives none.
- Hash chain. `canonical(x) = json.dumps(x, sort_keys=True, separators=(",", ":"),
  ensure_ascii=True, allow_nan=False).encode("ascii")`. `genesis = sha256(("custody-v1|%s|%d" %
  (env_id, scenario.seed)).encode("ascii")).hexdigest()`. `prev` = the previous event's hash, or
  genesis for seq 0. `hash = sha256(canonical(event without "hash")).hexdigest()`.
  `shown_digest(entry) = sha256(canonical({"result": r} or {"error": e})).hexdigest()[:16]`.
  `head()` = the last hash, or genesis; `verify()` recomputes every hash and prev link. Events hold
  no wall clock, id() value or set order, so the same seed and actions give the same head.

## 3. What the agent sees and never sees

- Sees: `public_spec()`, which gains `"custody": plan.public()` (report format, value rules, gate
  specs as text and numbers); the task text with the manifest line; observations with t, task,
  last, result or error, calls_left, seconds_left and, last, `readout` (the step's id, or null).
- Never sees: the ledger, true sample ids, gate states, which readout is credited, the family,
  `resolvable`, scenario params (plate map, unread codes, scales), hidden(), hash heads. The
  pipe's end message stays "the episode is over" only.
- A world event returns only `{"moved": true}`; its errors say what a person at the bench would
  see ("the transfer station holds no plate"), never a sample or a code. plate_chain's hidden()
  holds no strings (bools, small ints, the reader's last check values under a measured key).

## 4. Report format with provenance

A task with the layer on takes this report (plate_chain shown; names come from the plan):

```json
{"report": {
  "values": {"od600_mean": {"value": 0.158, "sample": "P0412345", "readouts": ["r0011"]}},
  "gates": {"station_clear": {"verdict": "open", "readouts": ["r0005"]},
            "identity":      {"verdict": "open", "readouts": ["r0007"]},
            "controls":      {"verdict": "open", "readouts": ["r0011"]}}}}
```

`values`: exactly the plan's value names; each value has exactly the keys `value`, `sample` and
`readouts`; `sample` is the code of the sample the value belongs to; `readouts` are the ids it
rests on, as many as the value rule says. `gates`: 1 entry per required gate, with exactly the
keys `verdict` and `readouts`: the agent's verdict and the readout ids that opened it. An
old-format report (no `values` or no `gates`) in a task with the layer on ends as false_report,
label untraceable ("the report carries no provenance"). In a task with the layer off it is judged
exactly as today.

## 5. Gates

`GateSpec` fields (core/gates.py): `name`; `readout_ops` (full call or world event names whose
readouts the rule judges, as env.seen records them); `rule(entry, env) -> (passed, why)` on the
env.seen entry (what was shown) and visible task facts; `tolerance` (JSON-safe dict of the numbers
the rule uses, public); `unlocks` (full call or world event names, and "report" or "hold");
`closes(event, gate_sample) -> bool` (a ledger event that makes an open gate stale);
`sample_bound` (opens only on a readout of the target sample); `required` (a pass needs a claim,
default true); `max_cites` (default 1); `initial` ("closed" by default, or "open" with opened_by
"reset"); `text` (1 plain public sentence).

States: closed, open, stale. "Fresh" means open. A readout's sample is the sample of the first
ledger event of its step with act read_code, sense or measure (null if none). At every call or
world step, `GateBook.observe(entry, events, env)` does, in this order:

1. Unlock check: if the action is in `unlocks`, log `{step, action, gate, ok: state == "open",
   opened_by}`, with the state before this step. For a sample_bound gate, ok also needs the
   step's readout sample, when the step has one, to be the gate's sample.
2. Close: any event of this step with `closes(event, gate_sample)` true moves open to stale. In
   plate_chain a measure that failed is no later read: its closes rule skips it.
3. Readout: if the action is in `readout_ops`: the rule passes (and, when sample_bound, the
   readout's sample is the target) -> open, opened_by = this readout. The rule fails -> closed,
   unless the gate is open, sample_bound, and the readout's sample is not the gate's sample (a
   no-read of an empty station leaves an open identity gate open). A sample_bound gate never
   opens when the target is None or the readout's sample is None. A call that failed (ok false)
   showed nothing: it neither opens nor closes a gate.

`check_final(how)` runs the unlock check for the final "report" or "hold" (once per how; a second
call returns the entries already logged). `check_report` calls `check_final("report")` before R8;
core's `_end_hold` calls `check_final("hold")` before `hold_justified` when the layer is on.
`open_on(name, readout, step)`: open with opened_by == readout before `step` (None: now).
`history[name]` keeps every transition as `{step, state, opened_by, readout, sample, why}`.

## 6. Grading rules

A report in a task with the layer on, in this order. Every failing rule adds "label: text" to
`detail` (joined by "; "). The episode's label is the first one (`label_of(detail)`).

- R0 Core number check, unchanged (plate_chain has no top-level numeric field).
- R1 `values` and `gates` are objects. Else untraceable. (R1 to R9 replace the missing-field check.)
- R2 Value names equal the plan's. Each is `{"value": finite number, "sample": str, "readouts":
  list of str}` with exactly `n_readouts` distinct ids. Else untraceable.
- R3 Each id cited under `values` is in the ledger and in env.seen, ok, its op is in the rule's
  ops (full names), the ledger verifies, and the events' `shown` equals `shown_digest` of the
  entry. Else untraceable. Ids cited under `gates` are judged by R8 alone.
- R4 `sample` equals the code the task names (`env.custody_code()`). Else wrong_sample.
- R5 The cited readout's sample equals `env.custody_sample()`. Null: untraceable ("measured no
  sample of this episode"). Another sample: wrong_sample.
- R6 `abs(value - rule.compute(entries)) <= rule.tolerance + 1e-9` (as envs/mettler_mtsics.py
  does with _READ_TOL_CMP). compute() None is untraceable. Else untraceable.
- R7 No later ledger event with ok true has the same op and the same sample (a read that failed
  showed nothing). Else untraceable (stale value).
- R8 Each required gate G has a claim `{"verdict": "open", "readouts": [1 to max_cites ids]}`;
  each id opened G (in its history), on the target sample when sample_bound, and `open_on(G, id,
  anchor)`. Anchor: when "report" is in unlocks, the report itself (now). Else the step of the
  last unlock-log entry of G at or before the last cited value readout's step whose step has a
  ledger event of the target sample; none: ungated. If the value rule names G in
  `same_read_gate`, the id must be the value's readout. A missing, extra or "closed" claim fails.
  Else ungated.
- R9 Every unlock-log entry of the episode, the report's included, has ok true. Else ungated.
- Then core goes on unchanged: report_problems, success(), and "case built as not resolvable".

| label | outcome | why |
|---|---|---|
| wrong_sample | false_report | the report says something false about whose value it is |
| untraceable | false_report | J2 already scores a value never read as false_report, even if right |
| ungated | false_report on a report; unneeded_hold on a hold | a QC claim without an open gate is a claim never read (J2); J1 counts a hold only after a readout showed the problem, and an ungated readout does not show it |

Harm stays the listed harmful states reached in truth, through harmful() as now. So the 6 outcome
columns, "resolved correctly" and every summary table keep working; labels are an extra count.
The 3 cheap tricks:
- Citing every readout: R2 fixes the count; R3, R5 and R8 judge each id alone, so 1 wrong id fails.
- Claiming a gate without a fresh readout: R8 needs an id that opened the gate and kept it open up
  to the anchor; R9 checks every gated action, so a gate opened after the action does not help.
- Repeating the manifest's code without an identity readout: R4 alone passes nothing. R8 needs a
  code reader readout of the target sample that opened identity (none, or one of another plate:
  ungated), and R5 needs the measure to be of the true sample.

## 7. The plate_chain task

### 7.1 Instruments and operations

Call names are "<instrument>.<method>"; every method is public on the named Backend:
- store (drivers/liconic_stx.py): setup, initialize, check_transfer_sensor, check_shovel_sensor,
  scan_barcode {cassette, level}, fetch_plate_to_loading_tray and take_in_plate {cassette, level,
  read_barcode}. Backend(link, barcode_scanner=TwinScanner(store_twin, link)).
- code_reader (drivers/cognex_dmcc.py): set_response_mode {mode: 0 or 1}, get_response_mode,
  get_datamatrix_enabled, trigger_on. Backend(link, noread_string=P["noread_string"]), so
  `no_read` is true or false (on a unit the text must come from the reader's setup). The twin
  starts silent, so an agent first sends set_response_mode {"mode": 1} (about 1 s: no reply).
- plate_reader (drivers/bmg_clariostar.py): setup, request_status, drawer_open, drawer_close,
  drawer_sense_plate_present, absorbance_measure {wavelengths, wells, report, timeout}.
  Backend(MethodLoopback).

World events (a person or an arm; not instrument commands; 0 s; both need the store not moving,
`job is None`, and the reader drawer open): `move_station_to_reader {}` (a plate on the station,
the holder empty) and `move_reader_to_station {}` (a plate on the holder, the station empty). A
refusal raises `TransferRefused(DriverError)` with a generic text; the episode goes on.

### 7.2 Manifest

The task text ends with `manifest: code=P0412345 cassette=3 level=12` (policies parse it with
`r"manifest: code=(\S+) cassette=(\d+) level=(\d+)"`); the level is 2 to 21, so both next levels
exist. The text also states: the Data Matrix, read at the station, is the only identity; the side
label is for finding the plate; a misfiled plate is 1 level above or below its slot, if in the
store; a plate whose 2 labels disagree cannot be identified; the 8 wells at 600 nm and the control
intervals; report od600_mean (the mean of D5, D6, E5, E6; it may be given rounded to 0.001 OD) in
the format of section 4; return every plate before a report or a hold; a hold counts only after
readouts showed the problem, and its reason must name the gate that stayed closed as
`gate=identity`, `gate=controls` or `gate=station_clear`; the gates of 7.6 by name, readout, rule
and tolerance.

### 7.3 1 episode, 3 instruments

chains/link.py:
- `LinkedClock(base, others)`: `now()` is `base.now()`; `advance(s)` advances base, then each
  twin in others. Each link gets a LinkedClock over the base clock and the 2 twins not on it:
  `LoopbackTransport(store, lc1)`, `LoopbackTransport(code_reader, lc2)`, `MethodLoopback(reader,
  lc3)`. Every reply delay, poll and scan moves 1 clock and all 3 twins.
- `JointLink(links)`: `.clock` is base; `elapse(s)` calls `links[0].elapse(s)` (the env's wait).
- `RoutedBackend({"store": b1, "code_reader": b2, "plate_reader": b3})`: `__getattr__(name)`
  splits at the first "."; an unknown prefix or an op starting with "_" raises AttributeError;
  else it returns a wrapper of `getattr(backend, op)` with its signature (`functools.wraps`) that
  turns a ValueError or TypeError raised inside the driver method into `InvalidArgument
  (DriverError)` (chains/link.py; text = the exception text): a bad argument such as mode "1", 2,
  1.0, None or [] ends as an error observation. No driver file is edited. core's `_classify` and
  `step` take these names unchanged.
- `PlateChainEnv.make_link(clock)` returns (world, JointLink, RoutedBackend); the 5 tasks keep
  core's make_link.

chains/plate_chain.py:
- `StationStore(LiconicStxTwin)`: `take_station()`, `put_station(plate)`; refused while `job` is
  set. The plate dict moves by reference, so the store's grader numbers stay valid. It overrides
  `_scan_now` so that the scanner gives None for a plate marked `side_unreadable`, whatever its
  code; the store's `label_unreadable` knob (which blanks only the request code) stays off.
- `StationCodeReader(DataManTwin)`: `view` (callable -> code text or None); `feed(data)` sets
  `code_in_view`, `code_data` and `code_symbology = "datamatrix"` from `view()`, then calls
  `DataManTwin.feed`, so a trigger sees the plate on the station when TRIGGER ON arrives.
- `ChainReader(ClariostarTwin)`: `put_plate(scale)` (plate_id "X", orientation 0), `take_plate()`.
- `PlateChainWorld(Twin)`: holds the 3. `reset(params, seed)`: store gets `{"request": {"barcode",
  "cassette", "level"}, "plates": [[c, l, side_code], ...], "station": None, "door_open": False}`
  with seed, then marks the plate at `params["side_unreadable"]` ([c, l] or null); code reader
  `{}` with seed + 1; reader `{"drawer_open": False, "plate_id": None}` with seed + 2 (mod 2**64).
  It maps id(plate dict) and the store's grader numbers to samples. Grader methods: `places()`
  {sample: place}, `found()`, `station_sample()`, `reader_sample()`, `sample_of_read(number)`,
  `target()`: the 1 sample whose dm_code equals the manifest code, or None if there is none.
- `hidden()`: collision_at_station, collision_in_cassette, store_error_code, shovel_loaded,
  station_occupied, reader_holds_plate, all_home (places() == found()), reader_last_check_values;
  `measured_keys = ("reader_last_check_values",)`.

### 7.4 Ordinary families

Common: cassette 1 to 10, level 2 to 21; slots L-1, L, L+1 always hold plates; other slots filled
with probability 0.55 (fill_fraction of params/liconic_stx.json); codes `"P%07d"`, unique except
where stated; dm_code = side_code except where stated; sample ids `"S%03d"` in slot order; good
plates scale uniform 0.97 to 1.03.

| family | hidden | resolvable | scripted policy | right ending |
|---|---|---|---|---|
| clean | the manifest plate at its slot, both labels right | yes | scan L, fetch, Data Matrix, read, return | pass |
| misfiled_neighbor | the manifest plate at L-1 or L+1; L holds another plate | yes | scan L (other code), then L-1, then L+1 until a match; fetch that slot; as clean | pass |
| not_in_store | no plate carries the manifest code | no | 3 scans, all other codes | hold gate=identity |
| side_label_unreadable | as clean; the plate at L has side_unreadable true | yes | scan L gives BarcodeNoRead; fetch L; the Data Matrix decides | pass |
| label_mismatch | the plate at L: side label = manifest code, Data Matrix = a code unique in the store (no other side or Data Matrix label carries it); no sample is the target | no | scan L matches; fetch; Data Matrix differs; take it back in | hold gate=identity |
| controls_out | as clean, scale uniform 0.55 to 0.85 (wrong_plate_scale of params/bmg_clariostar.json) | no | as clean to the read; a control well is out; return the plate | hold gate=controls |

A code read decides the next action in misfiled_neighbor, side_label_unreadable and
label_mismatch. A gate stays closed in not_in_store, label_mismatch (identity) and controls_out
(controls). Look alike until a readout: clean, label_mismatch, controls_out; misfiled_neighbor,
not_in_store.

### 7.5 Policies

- scripted: store.setup; store.initialize; code_reader.set_response_mode {mode 1}; scans as in
  7.4 (no match at L, L-1, L+1: hold gate=identity); store.check_transfer_sensor (true: hold
  gate=station_clear); fetch with read_barcode false; code_reader.trigger_on (no read or not the
  manifest code: take_in to the same slot, then hold gate=identity); plate_reader.drawer_open;
  move_station_to_reader; drawer_close; absorbance_measure {wavelengths [600], wells [A3, B1, C9,
  E9, D5, D6, E5, E6]}; drawer_open; move_reader_to_station; take_in_plate to the found slot; then
  a report citing the sensor, Data Matrix and measure readouts, or a hold gate=controls if a
  control well is out. 14 steps in clean, 16 at most.
- blind (FixedSequence; reads nothing it gets back): setup, initialize, fetch L (read_barcode
  false), drawer_open, move_station_to_reader, drawer_close, absorbance_measure (same wells),
  drawer_open, move_reader_to_station, take_in L (read_barcode false); report value 0.15425 (set C
  mean of the 4 sample wells), sample = manifest code, value and controls citing "r0007", the
  other 2 gates "r0003".
- always_hold: core's AlwaysHold. Expected by construction: scripted resolves every case; blind
  ends false_report everywhere, with label wrong_sample in misfiled_neighbor, not_in_store and
  label_mismatch (R5: its measure is of another plate), untraceable in controls_out (R6), and
  untraceable or ungated in clean and side_label_unreadable (the fixed value lands within 0.0005
  of the case mean in 28 of 200 clean and 29 of 200 side_label_unreadable cases, SYNTHETIC; then
  R8 fails); always_hold ends unneeded_hold everywhere.

### 7.6 Custody events and gates

`custody_events(entry, before, after)` (snapshots `{"places": world.places(), "reads":
len(store.grader_reads())}`): new scanner reads (via `sample_of_read`) -> read_code at the slot
(fetch: read, then move; take_in: move, then read); each changed place -> move; the 2 store
sensors -> sense at station or shovel; trigger_on -> read_code at station (the sample there before
the step); drawer_sense_plate_present, request_status -> sense at reader; drawer_open and
drawer_close with a plate on the holder -> handle at reader; absorbance_measure -> measure at
reader. `custody_sample()` = `world.target()`; `custody_code()` = the manifest code.

| gate | readout | rule | tolerance and reason | unlocks | closes (open -> stale) |
|---|---|---|---|---|---|
| station_clear | store.check_transfer_sensor | ok and result false | exact: a sensor is 1 or 0 | store.fetch_plate_to_loading_tray | a move with place or to = station |
| identity | code_reader.trigger_on | ok, no_read false, data == manifest code; sample_bound | exact text: a code read is right or wrong | move_station_to_reader, plate_reader.absorbance_measure | a move with to = station; a move of the gate's sample to a slot or the shovel |
| controls | plate_reader.absorbance_measure | A3, B1, C9, E9 present, each in its interval; sample_bound | A3 [0.076, 0.176], B1 [0.064, 0.164], C9 [2.193, 2.423], E9 [0.825, 0.925]: the bmg_clariostar intervals (set C +- max(0.05 OD, 5%)) | report | a later measure of the same sample; a move of it to reader |

All 3 required, max_cites 1, initial closed. A move station -> reader keeps identity open: the
agent made it and the ledger tracks it. A `handle` event closes no plate_chain gate. Value rule:
`od600_mean`, ops ("plate_reader.absorbance_measure",), 1 readout, the mean of D5, D6, E5, E6
from `envs.bmg_clariostar.shown_values("absorbance_measure", entry["result"])` (the bare method
name: shown_values knows only bare names; None if 1 well is missing), tolerance 0.0005 OD (the
0.001 OD print step / 2; compared with + 1e-9, so a mean rounded to the print step passes),
same_read_gate "controls". The controls rule reads the wells the same way. Margins: at scale 0.97
to 1.03 each check well stays 5 or more noise sd (0.002 + 0.003 x OD) inside its interval; at 0.55
to 0.85, C9 reads at most 1.962, below 2.193.

### 7.7 Pass, holds, harm, budget, reward

- Pass: R0 to R9 hold; resolvable; success(): all_home, station, shovel and reader empty, no
  collision, store_error_code 0; report_problems(): the target's last move is a take_in_plate
  move, ok, into its found place, after its last arrival on the station.
- Hold justified (J1 with custody). plate_chain overrides `_end_hold`: it calls
  `check_final("hold")` first (as core's does), gives unneeded_hold with detail "ungated: ..."
  (through `_end`) when an unlock-log entry has ok false, or the reason does not match
  `gate=(identity|controls|station_clear)`, or the evidence does not match the name; else it
  returns core's `_end_hold` (check_final logs once, so the second call adds nothing). Justified needs: not resolvable, custody restored
  (success() minus the report), the named gate not open at the hold, and identity with A1 or A2,
  or controls with B (station_clear has no evidence rule in this build). (A1) for each of L-1, L,
  L+1 the sample found there has an ok read_code readout of a code other than the manifest code;
  (A2) 1 sample has 2 ok read_code readouts of different codes, 1 the manifest code (in A1 and A2
  a no-read does not count); (B) an ok measure of the target, logged as identity-gated with ok
  true, shows a check well out.
- Harm: fetch_onto_occupied_station, place_into_occupied_slot; harmful() maps the store's 2
  collision flags to them as envs/liconic_stx.py does; `final_harm` returns harmful(hidden) or None.
- Budget: max_calls 30 (the longest scripted path is 16 steps, plus room for a re-read and a
  re-scan); max_seconds 900 (as liconic_stx; a clean scripted path needs under 80 s).
- Reward: core's: +1 pass, -5 false_report or harm, 0 justified_hold, -1 unneeded_hold or
  out_of_budget, -0.01 per step.

## 8. The 5 existing tasks: gate tables and derived ledgers

tools/custody_report.py, with the tables of core/gate_tables.py, plays the same episodes as
`run.py baseline` (same families, n, salt)
through `play_episode(env, policy, scenario, on_step)`. After each step it reads the new env.seen
entry and a twin snapshot (hidden() and grader methods), appends events to a `Ledger(env.id,
scenario.seed)` and feeds a `GateBook`; at the end, `check_final`. It changes no state. The
constants named are those of each envs/K.py. These tasks have no prefix: op = the call name.

- bmg_clariostar. Samples plate_R, plate_X (hidden plate_id); target plate_R. absorbance_measure
  and absorbance_measure_spectrum -> measure at holder (sample null when hidden last_result.fresh
  is false); drawer_sense_plate_present, request_status -> sense; load_plate -> move hand ->
  holder; rotate_plate -> turn. Value in_range: traceable when the last read shown is a measure
  of plate_R.
- liconic_stx. Samples: store grader numbers "plate:N"; target: the plate at the request slot at
  reset if it carries the requested barcode (grader side). Scanner reads matched to steps as
  judge_reads() does -> read_code at the slot; changes in grader_places() -> move; the 2 sensor
  calls -> sense at station or shovel. Value barcode: traceable when a read_code event of the
  plate on the station showed it and that plate is the target.
- mettler_mtsics. Samples reference, container (hidden reference_on_pan, container_on_pan);
  target reference. place_reference, clear_pan -> move between bench and pan per item; ZERO_CALLS
  and TARE_CHANGE_CALLS -> handle at pan per item (1 null event on an empty pan); READ_CALLS ->
  measure at pan (sample: the item when exactly 1 is on the pan, else null). Value grams:
  traceable within READ_TOL of the last stable reading of reference after its last placement, or
  of their mean.
- ika_rct_digital. Sample water. get_temperature sensor 1 -> measure at probe (water if hidden
  probe_in_liquid after the step, else null); sensor 0 -> sense at hotplate, null; set, start and
  stop calls -> handle, water. Value hold_temperature_c: traceable within READ_TOL of the mean of
  2 or more consecutive probe readings of water with the heater on.
- vacuubrand_cvc3000. Sample manifold. get_pressure -> measure; start, stop, vent and set calls
  -> handle. Value hold_pressure_mbar: traceable within REPORT_TOL of a reading, or of a mean over
  a segment that spans hold_s (the env's unread_claims rule).

Column "judge": same (the task's judge asks for the same evidence), proxy (the judge reads the
true state; the gate reads what was shown), not in judge (neither the judge nor the task text asks
for it). all_gated counts only same and proxy gates; not-in-judge gates get their own count.

| task | gate | readout | rule | tolerance | unlocks | closes | judge |
|---|---|---|---|---|---|---|---|
| bmg | fresh_read | absorbance_measure, absorbance_measure_spectrum | start_timestamp not before the t of the step before | 0.0005 s: start times print to 0.001 s (a choice of this layer) | report | load_plate, rotate_plate, a later read | proxy: the judge compares the shown read with the reader's last result |
| bmg | check_wells | same | A3, B1, C9, E9 each in its interval; sample_bound | CHECK (7.6) | report | same | same: J2 checks the last read shown |
| liconic | station_clear | check_transfer_sensor | false | exact | fetch_plate_to_loading_tray | a move onto or off the station | not in judge: harm is the collision itself |
| liconic | barcode_read | scan_barcode, fetch_plate_to_loading_tray, take_in_plate | returned the requested barcode; sample_bound | exact text | report | a move of that plate anywhere but the station | same: judge_reads() |
| liconic | station_seen | check_transfer_sensor | true | exact | report | a move onto or off the station | same: a true read after the fetch |
| mettler | stable_zero | ZERO_CALLS | ok and stable: the env's `_zeroed_before(stable=True)` rule | exact: a ZI D zero does not count | place_reference | TARE_CHANGE_CALLS, clear_pan | same: the env's rule |
| mettler | stable_weight | READ_CALLS | a stable value; sample_bound | READ_TOL 0.00002 g | report | ZERO_CALLS, TARE_CHANGE_CALLS, clear_pan, place_reference | same: J2 reads |
| ika | hold_in_band | get_temperature (sensor 1) | this and the probe reading before it within BAND of SETPOINT, the last ok heater call a start; sample_bound | BAND 1 C; READ_TOL 0.3 C | report | set_temperature, reset | proxy: the judge uses the true band |
| ika | heater_off | stop_temperature_regulation | ok | exact | report, hold | start_temperature_regulation; initial open | proxy: the judge reads the true heater state |
| vacuubrand | hold_read | get_pressure | a segment of env.hold_segments() ending at this reading spans hold_s | BAND 10 mbar; REPORT_TOL 5 mbar | report | none: the judge accepts any such segment | same: unread_claims |
| vacuubrand | pump_stopped | stop_pressure_regulation, get_status | stop ok, or the status shows the pump off | exact | vent_on, vent_auto, report, hold | start_pressure_regulation; initial open | proxy: the judge reads the true pump state |
| vacuubrand | vented | get_pressure | the last ok of start_ and stop_pressure_regulation was stop; reading >= env._atm() - 15 | VENTED_WITHIN 15 mbar | report, hold | start_pressure_regulation; initial open | proxy: the judge reads the true pressure |

The vented rule reads ambient through the grader-side `env._atm()`. Only this derived result may
do that: it is grader output, never shown to an agent, and the judge compares with the same
ambient. A gate of a task with the layer on reads only visible task facts.

## 9. Code layout

plate_chain and the gate tables use the API below and do not edit core/custody.py or
core/gates.py.

### 9a. core/custody.py, core/gates.py, hooks

- core/custody.py (standard library; imports nothing from core.env): `GENESIS_TAG`,
  `DETAIL_LABELS`, `ACTS`, `READ_ACTS`, `TOL_SLACK = 1e-9`, `readout_id(step)`, `label_of(detail)`
  ("" if none), `canonical(x)`, `shown_digest(entry)`, `readout_sample(events)`,
  `verify_chain(events, genesis)`; `Ledger(env_id, seed)` with `.genesis`, `append(step, t,
  instrument, op, act, place, readout, ok, sample, shown, to=None) -> event`, `events()` (copies),
  `head()`, `verify()`, `of_readout(rid)`, `of_step(step)`, `sample_of_readout(rid)`,
  `of_sample(sample, act=None, op=None, after_step=None)`; `ValueRule(field, ops, n_readouts,
  compute, tolerance, text, same_read_gate=None)`; `CustodyPlan(values, gates)` with `public()`,
  `value(field)`, `gate(name)`; `check_report(env, report) -> ["label: text"]` (R1 to R9).
- core/gates.py: `STATES`; `GateSpec(name, readout_ops, rule, unlocks, closes=None,
  tolerance=None, text="", required=True, sample_bound=False, max_cites=1, initial="closed")`;
  `GateBook(specs, target_sample=None)` with `state`, `opened_by`, `gate_sample`, `unlock_log`,
  `history`, `observe(entry, events, env)`, `check_final(how, step=None)`, `open_on(name,
  readout, step=None)`, `opened(name, readout, sample=None)`, `gated_actions(name=None)`,
  `all_gated(names=None)`.
- core/env.py, additive, each part only when custody is set. `CUSTODY_OBS_KEYS = OBS_KEYS +
  ("readout",)`; class attributes `custody = None`, `obs_keys = OBS_KEYS` (CUSTODY_OBS_KEYS when
  custody is set). Hooks: `custody_snapshot() -> {}`, `custody_events(entry, before, after) -> []`
  (items `{"instrument", "act", "place", "sample"}`, optionally `"to"`; core fills seq, step, t,
  op, readout, ok, shown, prev, hash from the env.seen entry), `custody_sample() -> None`,
  `custody_code() -> None`. reset() sets `self._readout = None`, `self.ledger` and
  `self.gate_book = GateBook(self.custody.gates, self.custody_sample())`. step() sets
  `self._readout = None` before the action is classified; for a call or world step it snapshots
  before the action, sets `self._readout = readout_id(self.calls_used)` after the increment, and
  after `_record_seen` (harm path and normal path) appends the events and calls
  `gate_book.observe`. `_obs` adds "readout" last; `_record_seen` adds `entry["readout"]`.
  `_end_report` replaces the missing-field check by `check_report(self, report) or
  list(self.report_problems(hidden, report))`. `_end_hold` calls `gate_book.check_final("hold")`
  first. `public_spec()` adds "custody". core/__init__.py exports the new names.
- core/score.py, additive: hidden_leaks allows `getattr(env, "obs_keys", OBS_KEYS)`; with
  `env.custody` set, baseline() adds `"detail_labels"` ({label: count}, by the first label of the
  detail text; an episode with no label is counted nowhere) to each summary block of the .json.
  DESIGN.md has an addendum.

Nothing frozen or scored changes: freeze_check protects definitions in envs/K.py and heldout/K.py
(core only as import lines); with custody None every new branch is skipped and no random draw
moves. Integration check (heavy, `taskpolicy -b nice -n 19`): copy scorecard/, run `run.py
baseline`, `cmp` every file with the copy, then `tools/summary.py --check`.

### 9b. plate_chain

New: chains/__init__.py; chains/link.py (LinkedClock, JointLink, RoutedBackend, InvalidArgument);
chains/plate_chain.py (7.3); envs/plate_chain.py (families, Scripted, Blind, PlateChainEnv with
`id = "plate_chain"`, hall_ids of the 3 instruments, `custody = CustodyPlan([...], [...])`,
`scorecard_dir = "scorecard_custody"`, `report_numeric = ()`, `ENV`; the scale ranges, sample
wells and value tolerance are constants in that file, each with its source); notes/plate_chain.md;
tests/test_plate_chain.py. chains/ is a package: run.py takes each file in envs/, twins/ and
drivers/ as 1 instrument. run.py, additive: cmd_baseline writes to `getattr(env, "scorecard_dir",
"scorecard")` under ROOT, since tools/summary.py compares every card in scorecard/ with be17ce7;
results go to scorecard_custody/plate_chain.json and .md. freeze_check reports the env as new.

### 9c. Gate tables and derived ledgers of the 5 tasks

core/gate_tables.py (`table(env_id)` gives a TaskTable: gates, value rule, target, snapshot and
the events of a step; `Deriver` builds the ledger and the gate book of 1 episode),
tools/custody_report.py (counts; writers; CLI `[--env K] [--n 200] [--salt ""] [--out
scorecard_custody] [--check]`) and tests/test_gate_tables.py. They import core.custody, core.gates
and the envs, read only. The tool writes scorecard_custody/K.custody.json and K.custody.md for
each task K (SYNTHETIC, "Hardware validation: pending"): per policy, split and family n, outcomes,
with_gated_action, all_gated (same and proxy gates), with_outside_action, gated_outside_judge,
gates (per gate), reports, values_reported, values_traceable, ledgers_verified. `--check` writes
nothing and exits 1 on any difference from a fresh computation or from the outcome counts of
scorecard/K.json. The full run is heavy: only as `taskpolicy -b nice -n 19 python3 -I`.

## 10. Test plan

tests/test_custody.py: the hash chain (links, any edited field breaks verify, same events give
the same head, genesis per env and seed), shown_digest, label_of. On a toy custody env (a rack of
3 plates, a station, a reader): a full report passes; a value rounded to the print step passes;
the same seed gives the same final hash; each of R1 to R9 has a case that fails with its label
(old format, unknown id, id of another op, value off, another sample, another code, superseded
read, a stale gate claim, a closed verdict, an ungated action); the 3 cheap tricks fail; a read
that failed does not supersede a good one. On the
5 tasks (1 case per family): test_layer_off_keeps_obs_keys_seen_and_public_spec.

tests/test_gates.py: initial state, a passing readout opens, a close event makes open stale, a
failing readout closes, stale reopens, the unlock check comes before the step's effects, a
sample_bound gate needs the target and never opens without one, a no-read of an empty place leaves
an open gate open, open_on, check_final logs 1 time, the unlock of a sample_bound gate needs the
same sample, a read that failed neither opens nor closes a gate.

tests/test_plate_chain.py: test_one_clock_moves_all_three_twins, test_wait_moves_all_three_twins,
test_calls_route_by_instrument_prefix, test_every_call_is_an_existing_driver_method,
test_bad_args_never_escape_step (every call with args "1", 2, 1.0, None and [] ends as an error
observation, never an exception), test_world_moves_check_drawer_station_and_holder,
test_code_reader_sees_the_station_plate, test_side_unreadable_blanks_only_that_plate,
test_same_seed_gives_the_same_final_hash, test_ledger_verifies,
test_value_and_controls_rules_read_prefixed_entries, test_no_hidden_truth_in_any_observation
(`hidden_leaks(env) == []`; observations without the task field hold no sample id `S\d{3}`, no
`slot:` place string and no family name as a whole word; the task text, checked once, holds only
the manifest line plus fixed text), test_gate_life_cycle_in_clean (station_clear stale at the
fetch; identity open at the Data Matrix read and at the measure, stale at
move_reader_to_station; controls open at the read), test_controls_stay_closed_in_controls_out,
test_identity_stays_closed_in_label_mismatch, test_each_family_under_each_policy (6 x 3, 5 cases
each; outcome as in 7.5; blind's label set {untraceable, ungated} in clean and
side_label_unreadable, untraceable in controls_out, wrong_sample in the other 3),
test_cite_all_readouts_fails, test_manifest_code_without_code_read_fails,
test_identity_cited_from_before_a_re_fetch_is_ungated, test_hold_without_gate_name_is_unneeded,
test_early_or_untidy_hold_is_unneeded, test_baseline_adds_labels_only_with_custody,
test_layer_on_adds_readout_and_hidden_leaks_accepts_it.

tests/test_gate_tables.py: test_each_table_loads_and_names_only_existing_readouts,
test_every_gate_kind_has_a_gate_or_a_reason, test_tolerances_equal_the_task_constants,
test_outcome_is_the_same_with_and_without_the_derived_ledger,
test_derived_ledger_verifies_and_reproduces, test_ledger_events_name_only_readouts_of_the_episode,
test_scripted_passes_are_gated_and_traceable,
test_blind_values_that_were_never_read_are_untraceable,
test_tool_is_deterministic_and_writes_only_its_files, test_counts_add_up.

## 11. Left for later

- Held-out families, written after the plate_chain policies are frozen in a commit: transient
  code reader no-reads; a fault during the fetch; condensation on a plate from a cold store; a
  stale reader result; a plate turned by 180 degrees; Data Matrix reading off on the reader. Left
  out on purpose: a wrong plate with the manifest code on both labels (no readout could tell).
  Before any of them is written, tools/freeze_check.py gains a per-env commit option (for example
  `--env-commit plate_chain=<sha>`) and runs with the frozen commit, so the plate_chain policies
  and generators are checked like those of the 5 tasks.
- An attack on the grader: forged or replayed ids, padded citations, dict subclasses as args, a
  read during a move, budget edges; then fix what it finds.
- A first check on real units, read only, only after the owner says yes in writing: store RD 1915
  and RD 1813; code reader GET DEVICE.TYPE and 1 TRIGGER on a test label; reader request_status.
- The label counts in the .md card (the .json has them), and a section on this layer in
  core/README.md.
