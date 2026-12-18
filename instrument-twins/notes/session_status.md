# Readbacks on existing PyLabRobot sessions

[Adapter](../drivers/readbacks/session_status.py) · [Synthetic checks](../tests/test_session_status.py) · [SDK replay](../tools/check_session_twins.py)

These eleven checks read one field or a related pair of fields. The caller must confirm the exact installed model, options, SDK revision and connection. A family class alone cannot identify a unit. None of these functions establishes a connection, initializes equipment or verifies safe operation.

| Hall ID and pinned source | SDK read | Scope |
| --- | --- | --- |
| [hamilton-co-re-dual-chamber-wash-station-star](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/legacy/liquid_handling/backends/hamilton/STAR_backend.py#L5065-L5085) | `request_machine_configuration` | STAR controller configuration flag for station 1. The host identifies the accessory and slot. The flag cannot distinguish chamber variants or establish physical presence. |
| [hamilton-microlab-ngs-star](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/legacy/liquid_handling/backends/hamilton/STAR_backend.py#L4611) | `request_instrument_initialization_status` | Host-confirmed NGS STAR. Report only a positive SDK initialization flag. No identity match. |
| [hamilton-microlab-vantage-1-3](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/legacy/liquid_handling/backends/hamilton/vantage_backend.py#L1513) | `arm_request_instrument_initialization_status` | Vantage 1.3 arm initialization flag. A negative flag is inconclusive. |
| [hamilton-microlab-vantage-2-0](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/legacy/liquid_handling/backends/hamilton/vantage_backend.py#L1513-L1526) | `arm_request_instrument_initialization_status` | Conditional arm flag only. Host must separately confirm query support. |
| [hamilton-microlab-nimbus](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/legacy/liquid_handling/backends/hamilton/nimbus_backend.py#L1190) | `is_door_locked` | NIMBUS with a door lock. SDK flag only, never a safety clearance. |
| [hamilton-hamilton-heater-cooler-hhc](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/legacy/liquid_handling/backends/hamilton/STAR_backend.py#L14120) | `get_temperature_at_hhc` | STAR-connected HHC. Host confirms TCC address. Read two reported sensor values. |
| [hamilton-hamilton-heater-shaker](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/legacy/heating_shaking/hamilton_backend.py#L209) | `get_current_temperature` | HHS middle sensor only. Host confirms the shaker index. |
| [tecan-freedom-evo](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/legacy/liquid_handling/backends/tecan/EVO_backend.py#L970) | `report_number_tips` | Freedom EVO with LiHa. Compare reported count to independently confirmed configuration. |
| [cole-parmer-hg-600-geno-grinder-2010](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/cole_parmer/genogrinder.py#L230) | `request_status` | HG-600 Geno/Grinder 2010. Recognized literal status replies only. |
| [thermo-fisher-scientific-kingfisher-presto](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/thermo_fisher/kingfisher/presto/presto.py#L138) | `get_status` | KingFisher Presto status. Require matching connection serial. No fault acknowledgement. |
| [thermo-fisher-scientific-heraeus-cytomat-legacy-unit](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/legacy/storage/cytomat/heraeus_cytomat_backend.py#L184) | `read_plate_detection_xfer` | Legacy Heraeus Cytomat. Only positive detection is conclusive. Cannot verify absence. |

## Interpretation

The Vantage 2.0 binding only inspects the shared arm flag through an existing
session. It requires independent confirmation that the installed version supports
that read. The [2.0 m deck proposal](https://github.com/PyLabRobot/pylabrobot/pull/1478)
describes controller traces. The pinned [deck implementation](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/resources/hamilton/vantage_decks.py)
does not support that geometry. This readback uses no deck and establishes neither
deck compatibility nor physical readiness.

The two STAR routes use the same class. For an NGS STAR, only a positive initialization flag qualifies. The pinned serial parser can truncate an identifier, so this route makes no serial claim. An HHC query checks the module type before the temperature request. The binding supports only host-confirmed TCC 1 or 2. The HHS requires an independent shaker index. These temperatures are controller reports with no accuracy claim.

The legacy STAR, Vantage and Heraeus APIs can map an unexpected response to a negative flag. Those negative results are inconclusive. A NIMBUS SDK flag is recorded as returned and cannot authorize motion. Both the Presto model and its cached serial must still match after the read. A Presto fault remains a fault even when its status is read successfully. The Presto SDK updates internal state when it reads a non-idle reply. The LiHa must belong to the operator's selected EVO backend. Only exact Geno/Grinder state strings qualify.

## Reproduction

Run `python3 -B -m unittest tests.test_session_status tests.test_device_bindings` from the instrument-twins directory. For the optional SDK comparison, run `python3 -B -I tools/check_session_twins.py /path/to/pylabrobot` with the clean pinned source and its dependencies. That comparison feeds synthetic replies into actual SDK methods, bypassing hardware discovery and session creation. The [48 recorded cases](../fleet/results/session-replay.json) include a valid response, a rejected response, a timeout and a new valid response on each of these eleven profiles plus the [separate SimpliAmp block check](simpliamp_metadata.md). The SimpliAmp SDK turns a read timeout into an empty reply, recorded as a rejection. They test the SDK boundary only. They do not verify wire framing, a physical state transition or a full digital twin. No calibration, device success or hardware score follows from them.
