# SimpliAmp block reference

[Reader](../drivers/readbacks/simpliamp_metadata.py) · [Synthetic checks](../tests/test_simpliamp_metadata.py) · [SDK replay](../tools/check_session_twins.py)

The author of [PyLabRobot change 367](https://github.com/PyLabRobot/pylabrobot/pull/367) names both ProFlex and SimpliAmp. The current [shared controller code](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/legacy/thermocycling/thermo_fisher/thermo_fisher_thermocycler.py#L441-L455) recognizes multiple block codes. Neither reference says that a particular code uniquely identifies SimpliAmp. No default block mapping is assumed.

A host must have previously identified the SimpliAmp and recorded its block code, authorized a compatible existing session and verified the reply syntax. Only the two single-block shapes recognized by that SDK are eligible. The comparison retains the full response to the [metadata read](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/legacy/thermocycling/thermo_fisher/thermo_fisher_thermocycler.py#L649-L653) to detect a wrong verb, surplus fields, a partial line or a second reply. An unexpected peer, a different connection or a different code invalidates the observation. A match establishes agreement with the host record only.

The adapter has no setup, login, state-changing commands, device discovery or retry. Do not use SDK setup as a probe. The session must already exist. Host confirmation and an empty buffer cannot prove freshness. No claim is made for a specific installation or firmware.

Run `python3 -B -m unittest tests.test_simpliamp_metadata` from the instrument-twins directory. The [pinned replay](../fleet/results/session-replay.json) runs the shared SDK encoder and response handler with in-memory I/O, including an unexpected reply, a timeout and a fresh valid reply. The SDK represents the read timeout as an empty string. The comparison records a rejection because that string cannot distinguish a timeout from other failures.
