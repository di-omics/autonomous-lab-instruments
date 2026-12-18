# What happens when a version changes?

[Replay code](../tools/firmware_replay.py) · [Tests](../tests/test_firmware_replay.py) · [PTC Tempo identity contract](tempo_identity.md)

This is a simulated example for one read-only adapter. It automatically selects a previously reviewed compatibility profile after repeating its checks. It uses no AI model, downloads no code and changes no instrument or installed driver.

    cd instrument-twins
    python3 -B -I tools/firmware_replay.py
    python3 -B -I run.py test test_firmware_replay

The mock host identifies a PTC Tempo 384 and independently confirms its unit. The adapter reads the reported device version and Automation API version separately. The version pairs and allowed transition below are **fictional test cases**. They do not describe a Bio-Rad release schedule or certify compatibility.

| What the simulator receives | What happens |
| --- | --- |
| Device 1.2.0, API 1.0.0 | Establish the pinned starting profile. |
| Device 1.2.1, API 1.0.0 | Check the approved transition and change the simulated profile. |
| Device 1.2.2, same API | Hold even when the identity checks pass. No reviewed transition. |
| Device 1.2.1, API 1.1.0 | Hold because the API changed independently. |
| Return to 1.2.0 | Hold because the reverse transition needs its own review. |
| Device 1.2.1 on a different unit | Reject before selecting any profile. |
| Confirmed unit, device 1.2.1, API 1.0.0 | Recheck the last accepted pair and clear the simulated identity hold. |

For each readable pair, the policy tests a matching reply, wrong unit, wrong model, missing device version, missing API and timeout. Each case uses a new mock. A test deliberately makes the parser accept the wrong unit. The resulting failure prevents even the listed update. No rejected observation changes the prior pin.

## Before using a new version in the lab

Record the unit, model variant, firmware or device version, controller API, SDK revision, driver commit and scope of the proposed change. Keep versions with different capabilities separate. A cached setup value alone cannot detect an update. If the interface does not expose a fresh version, use independent host evidence or leave the version unknown.

Keep an unseen combination on hold. Preserve the prior software profile and original evidence. Reproduce the discrepancy with anonymized synthetic fixtures, test the proposed adapter revision against both old and new replies, and [compare with an independent observation](compare_readbacks.md) on an approved matching unit. Verify each claimed capability separately. An identity match cannot qualify other functions. Firmware installation and physical acceptance remain outside this simulator.
