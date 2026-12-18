# Test a driver session offline

[Eight recorded traces](../fleet/results/readback_lab.json) · [Python simulator](../tools/readback_lab.py) · [Recovery tests](../tests/test_readback_lab.py) · [First comparison](compare_readbacks.md)

From the repository root, open the driver directory with a local server. Select **Replay a driver check**, expand an instrument and use **Next** to inspect its ten recorded events. Each reply came from the registered Python adapter on a simulated host. The browser only displays that recording.

    python3 -B -m http.server 8000 --bind 127.0.0.1

[Open the local replays](http://127.0.0.1:8000/drivers/?scope=sessions#directory)

Run a different sequence in Python from the repository root. No credentials, network, SDK installation, samples or connected equipment are required.

    cd instrument-twins
    python3 -B -I tools/readback_lab.py
    python3 -B -I tools/readback_lab.py --id tecan-infinite-m1000-pro --events read busy conflict read rebind read
    python3 -B -I tools/readback_lab.py --id agilent-multiflo-fx --events unavailable read rebind read
    python3 -B -I run.py test test_readback_lab

A good Tecan reply can change from standby to busy. An unrecognized status invalidates the session. The next read stays blocked with zero calls, even when the simulated answer would have looked normal. Only an explicit simulated host rebind permits a new query. The session guard is an example policy in the simulator. The raw adapters do not manage host recovery.

| Registered check | Good case | Injected conflict |
| --- | --- | --- |
| [Bravo Agile](session_identity.md) | Fresh master firmware matches | Different version |
| [MultiFlo and MultiFlo FX](session_identity.md) | Unit serial matches | Different unit on the right model |
| [CERTUS FLEX](session_identity.md) | Fresh serial matches cache and label | Cache and label agree, new reply differs |
| [Multidrop Combi](session_identity.md) | Cached identity matches | Cached serial belongs to another unit |
| [Infinite M1000 Pro](reader_session.md) | Recognized status | Unknown status |
| [PowerWave X](reader_session.md) | Base configuration matches | Select variant |
| [PTC Tempo 384](tempo_identity.md) | Model and serial match | Correct model, wrong serial |

Each default trace also loses access to the reply. Seven simulate a timeout. Multidrop Combi simulates unavailable cached data. Calls count invocations at the adapter boundary, including local cache access. An SDK can make multiple transport attempts. Simulated rebinds perform no actual reconnection.

These ten events per entry reuse the fleet fixtures and add stateful checks. They do not add to the adapter totals. Class-level [bench worlds](../bench_worlds/README.md) exercise separate behavior. Neither check measures real transport timing, liquid handling accuracy or reliability.

## Version changes

[Replay a firmware and API change](firmware_replay.md) on a simulated PTC Tempo 384. Only a previously reviewed transition can update the selected profile automatically.

## When independent evidence becomes available

1. Confirm the exact model, unit, SDK revision, configuration and observation window. Use independent evidence for facts supplied by the host.
2. Choose one supported field and [pin the prediction and plans](compare_readbacks.md) before the observation. Store the pin separately. Keep the original records private.
3. Record disagreements and inconclusive attempts as well as matches. Check timing and variant differences first. A matching serial establishes very little about other functions.
4. Reproduce each discrepancy with an anonymized synthetic fixture. Add a failing case, change the adapter or twin, replay the previous cases, then check against a fresh observation.

Only regenerate the default traces after reviewing a deliberate change with
<code>python3 -B -I tools/readback_lab.py --write</code> from the instrument-twins directory.
