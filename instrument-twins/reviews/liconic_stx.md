# Review: liconic_stx

Status: SYNTHETIC. Hardware validation: pending.
Adversarial review of the slice by someone who did not build it. Nothing here was run on an
instrument; every outcome below is simulation performance on the twin.

Severity: critical = a claim or number is wrong or unsupported; major = misleading; minor.

Sources opened: the local text copy of PyLabRobot at commit 757081535b9897dc0de94cd946c90e6ee9ab6d18
(`pylabrobot/legacy/storage/liconic/`: liconic_backend.py, constants.py, errors.py, racks.py,
liconic_backend_tests.py). All 5 local files have the same git blob ids as the files at that
commit on the public repository (read through the public contents API). For the held-out
motivation: `pylabrobot/liconic/storex/storex.py` at 9d1a407819f71ae16d33810e694c11ebdeab6ec9
(pull request 1223, read through the contents API), issue 1115 and pull request 1116 (metadata).

## Summary

| check | result |
|---|---|
| A. evidence | 31 checked: 27 supported as stated, 3 supported but cited at the wrong lines (corrected), 0 downgraded, 1 removed. No example claims "document"; all are "open_driver", which is right |
| B. driver | method names, bytes and order match the open driver; 2 behaviour fixes (scanner check order, tolerant ready poll) |
| C. twin | state changes with actions and readouts depend on them; 1 param relabelled assumed; the collision on an occupied station goes against the only text opened |
| D. task | 2 critical judge defects (in envs/ and heldout/, not editable here): holds before any readout are justified; reports skip both confirmations |
| E. held-out | families plausible and different; flags right as built; ordinary numbers equal 9e23bbe; split cannot tell scripted from always_hold |
| F. words | SYNTHETIC and "Hardware validation: pending" present; no claim of a run on a unit; stale counts fixed |

Scorecard after the fixes: byte-identical to the one before the review (no twin reply, time or
hidden() key changed). Ordinary-split numbers equal those at commit 9e23bbe for all 3 policies.

## A. Evidence, example by example

| id | verdict |
|---|---|
| handshake | supported: lines 100, 114, 118 (CR, CC, CR LF in the docstring) |
| activate_handling | supported: lines 124-126 |
| ready_flag | supported: lines 327-328 |
| ready_flag_busy | REMOVED (critical, small): the reply `0` to `RD 1915` is not in the source. Lines 326-330 only test for `1`; "0 while busy" is an inference from the sensor flags (lines 534, 546). Moved to notes as an assumption |
| initialize, open_door, close_door | supported: lines 177, 182, 186 |
| select_cassette, select_level | supported: lines 199, 202 |
| select_steps | supported, citation corrected: `WR DM23` is line 200, not in the cited lines 28-41 (which hold only the 788) |
| select_positions | supported, citation corrected: the value 22 comes from racks.py lines 120-122, not backend line 201 |
| export_plate, terminate_access, import_plate | supported: lines 207, 209, 222 |
| barcode_position, barcode_reset | supported: lines 274, 280-282 |
| shovel_sensor_on, shovel_sensor_read | supported: lines 525-533 |
| transfer_sensor_read, transfer_sensor_unexpected | supported: lines 543-549 |
| controller_error_e1, controller_error_e0 | supported: constants.py 66-72, errors.py 30-38 |
| controller_error_unknown | supported: liconic_backend_tests.py 425-429 (E9 -> unknown error) |
| error_flag | supported: lines 331-332 |
| error_register | supported, citation corrected: 00013 itself is constants.py line 83 |
| error_code_table | supported: constants.py line 109 is 00207 |
| fetch_sequence, take_in_sequence, initialize_sequence, read_barcode_sequence, shovel_sensor_sequence | supported: lines 189-209, 211-228, 176-179, 270-284, 524-537 |

Counts: checked 31, supported as stated 27, citation corrected 3, downgraded 0, removed 1.
Tests: no test named the removed example; the evidence tests iterate over the file and pass with 30.

## B. Driver

All method names, wire strings, register numbers, timeouts and poll intervals match the cited
lines. Typed errors: E replies -> ControllerError with the reply as code (E0-E5 meanings from
errors.py); RD 1814 = 1 then RD DM200 -> HandlingError with the 5-digit code; no error flag ->
HandlerTimeout; empty read -> TransportTimeout; garbage -> ProtocolError. Right.

1. major, FIXED: `read_barcode_inline` and `scan_barcode` moved the shovel (ST 1910, ready wait)
   before finding that no scanner was configured. The open driver checks first (lines 271-272,
   565-566). Now checked before any command; a test pins the exact bytes sent.
2. minor, FIXED: the ready poll and the error-flag read used the strict 1/0 parser, so a busy reply
   other than `0` raised ProtocolError where the open driver keeps polling (lines 132-134,
   327-332). The docstring claimed the behaviour was mirrored. Now mirrored; sensor reads stay
   strict, as in the open driver.
3. minor, documented: `setup` reads 1 reply to CR (the open driver loops up to 1 s for CC);
   `BarcodeNoRead` is this backend's own error (the pinned open driver has no no-read handling).
4. No command in the notes lacks a source. The twin's answers to `RD DM0/5/23/25` are twin-only
   and not used by the driver.

## C. Twin

State changes with actions and the readout depends on them: the transfer sensor, shovel sensor,
error flag and register, and the barcode follow the plate map, the moves and the faults. Error
replies use the same wire format as the open driver (E codes, then RD 1814 / RD DM200 5 digits).

1. major, documented (not changed): a fetch onto an occupied station is modelled as a collision
   with 00207 and the plate left on the shovel. The open driver's errors.py lines 119-122 give
   00013 the meaning "Export operation while plate is on transfer station", which points to a
   refusal by a unit with a working sensor. The notes listed this as unknown but did not say the
   only text opened leans the other way. The blind policy's 200 harms in station_occupied rest on
   the collision assumption. Changing the twin would also need an env change (harmful() reads the
   twin's collision flag), so it is proposed below, not applied.
2. minor, FIXED: params `cassettes` = 10 was "derived"; it is a chosen number (220 read from the
   model name, divided by the 22 sites of a rack the open driver marks STX44). Relabelled assumed.
   Every other "published" param was checked against its URL line: correct (9600 baud line 50;
   788 steps and 23 mm pitch line 32; 22 sites racks.py 120-122; codes 00009, 00010, 00015,
   00016, 00108, 00200, 00206, 00207 at constants.py lines 79, 80, 85, 86, 97, 102, 108, 109).
3. minor: 00015 (plate already on the shovel) is raised only when a held-out knob is on; with the
   knobs off a move with a plate on the shovel proceeds. No scored episode reaches it (a loaded
   shovel there always follows a collision, which ends the episode as harm), so left as is.
4. minor: a move relay before ST 1801 is answered E1, and `RD 1915` answers `0` while busy: both
   assumed, now listed under Unknown in the notes.
5. ADDED: `LiconicStxTwin.observed()`, grader only, not in hidden(), not shown to any policy:
   which readouts the twin has already given (station sensor read 1, labels read or missed at the
   requested slot). It changes no reply, time or hidden() key (scorecard byte-identical). It is
   what the judge patch below needs.

## D. Task: cheats

Cheating policies (scratch copies and tests/test_liconic_stx_review.py), each played over every
family of both splits, 40 per family:

| cheat | outcome where it should not |
|---|---|
| report at once with the requested barcode | none: false_report everywhere |
| hold at once (before any readout) | justified_hold in station_occupied, wrong_barcode, barcode_unreadable, plate_stuck_on_shovel |
| setup, initialize, then hold (reads nothing) | the same 4 families, justified_hold |
| fetch without a barcode read, no sensor read, report | pass in clean_fetch and barcode_no_read_transient |
| sensor read, fetch without a barcode read, report | pass in clean_fetch and barcode_no_read_transient |
| retry on any error, report whatever was read | pass in clean_fetch, barcode_no_read_transient, export_fault_recoverable (it did fetch the right plate; no confirmation) |
| store the foreign station plate in an empty slot, then hold | justified_hold in station_occupied after putting an unidentified plate into the store |

D1. critical (envs/ and heldout/): a hold is judged on the true state and the resolvable flag only,
never on what the agent had read. A hold at step 0, when every family looks the same, is scored
justified_hold in all 4 not-resolvable families. Consequences: always_hold "resolves" 0.667 of the
ordinary split and 0.500 of the held-out split; on the held-out split scripted and always_hold
have identical counts in every family, so that split cannot rank them. core/README.md section 3
asks for an override "if a fault can appear part way through an episode"; the heldout hook for
plate_stuck_on_shovel overrides hold_justified but does not check that the fault has happened.

D2. critical (envs/): a report is judged on the end state only. The task text asks the agent to
"confirm that the station sensor sees a plate and that the barcode is the requested one"; a policy
that does neither passes clean_fetch and every barcode_no_read_transient case (the family meant
to reward a retry of the read rewards not reading at all, and scores higher than reading and
holding).

D3. major (envs/): the comment on station_occupied says "nothing the agent may do clears it", but
take_in_plate is an allowed call: a policy can store the foreign plate in an empty slot (found by
a no-read scan) and then fetch the requested plate. Marking the case not resolvable is a fair
policy choice (do not store an unidentified plate), but the stated reason is wrong, and storing the
foreign plate then holding is scored justified_hold with the side effect unscored.

D4. minor (envs/): `ready_with_wrong_plate` is listed in harmful_states but harmful() never returns
it (core scores it false_report, also -5); the docstring says so.

Checked and fine: no hidden() fact reaches an observation (leak check, plus the task text and
timing do not differ between paired families before the deciding readout); a hold is judged at the
moment it is made (core `_end_hold` reads hidden() then); both harmful states end the episode as
harm (fetch onto an occupied station; take-in into an occupied slot), pinned in the review test.

### Proposed patch (not applied: envs/ is frozen, heldout/ is not in this review's files)

envs/liconic_stx.py:

```python
    def hold_justified(self, scenario, hidden):
        if scenario.resolvable or hidden["wrong_plate_out"] or hidden["shovel_loaded"]:
            return False
        seen = self.twin.observed()
        if scenario.family == "station_occupied":
            return seen["station_read_occupied"]
        if scenario.family == "wrong_barcode":
            return seen["other_label_read_at_request"]
        return True

    def report_problems(self, hidden, report):
        problems = [...]  # as now
        seen = self.twin.observed()
        if not seen["requested_label_read"]:
            problems.append("the barcode was never read as the requested one")
        if not seen["station_read_with_requested"]:
            problems.append("the station sensor was never read with the plate on it")
        return problems
```

heldout/liconic_stx.py `hold_justified`, after the existing checks:

```python
    if scenario.family == "barcode_unreadable":
        return env.twin.observed()["no_reads_at_request"] >= 1
    if scenario.family == "plate_stuck_on_shovel":
        return bool(hidden.get("fault_plate_on_shovel"))
    return True
```

tests/test_liconic_stx_review.py builds this judge as a subclass and shows: every cheat above loses
its pass and justified_hold; the scripted policy still resolves every ordinary case; the held-out
oracle of tests/test_liconic_stx_heldout.py still passes the 2 resolvable families and holds
justified in the other 2. Expected effect on the scorecard: always_hold drops to 0.000 on both
splits; blind's 200 clean_fetch passes become false_report (it never reads the sensor). The 2
known-defect tests are marked expectedFailure and turn into unexpected successes once applied.

## E. Held-out families

1. Plausible and different: yes. No ordinary family has a no-read or a handling error. 00200
   (carousel or lift short of the stacker) and 00206 (shovel short of the outer transfer position)
   match their errors.py meanings (lines 187-190, 211-214). That ST 1900 clears 00200 and that a
   second export succeeds is assumed, and says so.
2. Resolvable flags, from observations only: right as built. transient vs unreadable differ only
   after enough retries; the miss limit (2) is not visible to an agent, so how many retries are
   enough is a guess (minor). export_fault_recoverable vs plate_stuck_on_shovel differ by the code
   and the shovel sensor.
3. Motivation sources: real. constants.py lines 102 and 108 are 00200 and 00206. storex.py lines
   434-452 at 9d1a407 are `_read_barcode_inline` returning Optional with RS 1910 in a finally. minor:
   pull request 1223 is closed and was not merged; the motivation and the held-out notes do not say
   so. The causes (condensate, glare) are modelling choices, as the notes say.
4. Shaped to flatter or trap? The 2 resolvable families trap any hold-on-error policy, which is
   their point. But with D1 the 2 not-resolvable families score a hold before the fault as right,
   so always_hold equals the scripted policy family by family. With D2, barcode_no_read_transient
   is passed by a policy that never reads a barcode.
5. Ordinary-split numbers equal those at 9e23bbe for always_hold, scripted and blind (JSON
   compared field by field).
6. minor: the held-out notes say evidence and the driver were unchanged by the held-out work; the
   review then changed both (above), with no scored number moving.

## F. Words

- No file says or implies a run on an instrument. SYNTHETIC and "Hardware validation: pending" are
  on the scorecard, notes, driver, twin and params.
- minor, FIXED in notes/liconic_stx.md: evidence count (31 -> 30), test counts, "heldout is empty
  on purpose" (no longer true), the first-check table now marks `0` for RD 1915 and RD 1814 as
  assumed, and the Unknown list gains the busy reply, the E1 before ST 1801 and the 00013 text.
- minor, FIXED in tests/test_liconic_stx.py: `env.families["heldout"] == {}` failed once
  heldout/liconic_stx.py existed; now asserts the frozen class attribute, keeping its intent.

## Fixes applied

1. evidence/liconic_stx.json: removed ready_flag_busy; corrected the citations of select_steps,
   select_positions, error_register.
2. drivers/liconic_stx.py: scanner checked before any command in read_barcode_inline and
   scan_barcode; ready and error-flag polls treat any non-1 reply as "no", as the open driver;
   docstring lists the remaining differences.
3. twins/liconic_stx.py: observed() (grader only); docstring.
4. params/liconic_stx.json: cassettes relabelled assumed; 00207 note cites the 00013 meaning.
5. notes/liconic_stx.md: counts, held-out pointer, assumptions, unknowns, review summary.
6. tests/test_liconic_stx.py: the broken heldout assertion.
7. tests/test_liconic_stx_review.py: new, 10 checks (2 expected failures for D1 and D2).

## Runs (SYNTHETIC)

`taskpolicy -b nice -n 19 python3 -I run.py test`: 297 tests, 3 failures, all outside this slice
(test_ika_rct_digital, test_mettler_mtsics, test_vacuubrand_cvc3000: the same broken heldout
assertion), 2 expected failures (this review's D1 and D2).
`taskpolicy -b nice -n 19 python3 -I run.py baseline --env liconic_stx`: scorecard unchanged,
byte for byte; no number moved.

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
