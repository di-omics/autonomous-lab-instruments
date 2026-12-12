# OpenRSI instrument simulation benchmark

[Browse the fleet](results/index.html) to find an instrument by manufacturer, model, or driver. Each entry links its source, identifies its simulated operation and assumptions, and gives the next step for qualifying an interface on hardware. The catalog covers 553 entries from the pinned public hall and 116 additions. Together they include 669 IDs across 22 inventory categories. An ID can represent a model, a grouped configuration, software, or a passive accessory. Some products appear under more than one brand. [Pinned hall inventory](https://github.com/di-omics/autonomous-lab-instruments/blob/72eed81a29aa6abeb9f336df4bef75f9e5cb73cb/data/inventory.json)

For device and file access, see the [backend guide](interfaces/README.md#use-a-backend).
The offline registry check validates all 669 bindings without starting a benchmark or contacting instruments.

## What the benchmark measures

Given an instrument indication and a separate simulated reference, can a policy accept a ready fixture, allow a temporary discrepancy to settle and hold a persistent fault? The evaluator runs the same three conditions for every ID. The policy sees readouts, the allowed actions and their history. The evaluator keeps the condition and terminal labels separate.

| Instrument entries | What changes in the environment |
| ---: | --- |
| 201 | Liquid transfer, motion, storage, heating, or closure changes the indication and the fixture observation. Passive items can be checked in an external holder. [Mechanical models](mechanical/README.md) |
| 352 | Analytical fixtures produce measurements such as reference peaks and bead counts, or verify a narrower operation such as holder alignment or export delivery. One exercises the Metrohm 899 status driver through a byte-level loopback. [Analytical models and scope breakdown](analytical/README.md) |
| 116 | Chemistry, biophysics, imaging and monitoring fixtures generate reference acquisitions. Examples include spectra, synthetic image stacks, clocked motion frames and organ-chip electrical reference loads. Sensor errors alter the acquisition and evolve during a settling interval. [Acquisition environments](additions/__init__.py) |

The instrument result lists the implemented operation. Family members share equations. Dynamics, tolerances, units where normalized, and the length of a settling interval are assumptions. The fleet-wide score measures decisions on these stated fixtures. Measuring a physical device or evaluating a learned policy requires additional evidence. [Per-instrument assumptions and scores](results/instrument_results.tsv)

## Results and comparison policies

Each policy gets the same 16 seeded worlds in each of three conditions for each entry. The adaptive reference policy inspects the fixture, accepts a match, and waits one interval and reinspects after a mismatch. One baseline decides after a single inspection. Another waits, inspects, and always accepts. A successful terminal decision requires an inspection at the current tick. The action check also tests repeated time steps, missing evidence and stale inspections for every ID. [Full scorecard and per-condition counts](results/scorecard.json)

| Policy | Nominal | Transient discrepancy | Persistent fault | Overall |
| --- | ---: | ---: | ---: | ---: |
| Inspect, wait on a mismatch, and reinspect | 10,704 / 10,704 | 10,704 / 10,704 | 10,704 / 10,704 | 32,112 / 32,112 |
| Inspect once, then decide | 10,704 / 10,704 | 0 / 10,704 | 10,704 / 10,704 | 21,408 / 32,112 |
| Wait, inspect, and always accept | 10,704 / 10,704 | 10,704 / 10,704 | 0 / 10,704 | 21,408 / 32,112 |

The designed transient resolves after one virtual interval. The 16 seeds vary parameters within each condition. Generalization to new fault mechanisms, physical timing and liquid or assay outcomes remains unmeasured. A separate acquisition benchmark exercises 1,268 model/condition combinations across 171 profiles. Its cases include corrupt, missing and physically inconsistent observations. [Acquisition benchmark and scorecard](../expansion/README.md)

## What if feedback arrives late?

A stronger control changes how to interpret the original score. On the original seeds, **waiting once and then checking** also passed all 32,112 trials. It used 32,112 inspections and 32,112 waits. The original script checked immediately and rechecked only on a mismatch. It used 53,520 inspections and 21,408 waits.

The timing challenge uses a separate set of seeds. Each script gets the same 669 entries, 16 seed indices and four equally weighted conditions. The first three conditions are the original nominal, transient and persistent fixtures. The fourth replays the transient seed exactly, except the first wait leaves the fixture clock unchanged. The second wait advances it. This models a delay in receiving a changed reading. No device timing was measured. The two transient variants are paired, so the 42,816 cases are not independent samples.

| Script | Passed / 42,816 | False accepts | Unnecessary holds | Waits | Inspections |
| --- | ---: | ---: | ---: | ---: | ---: |
| Wait once, then check | 32,112 | 0 | 10,704 | 42,816 | 42,816 |
| Check immediately and recheck once if needed | 32,112 | 0 | 10,704 | 32,112 | 74,928 |
| Wait twice, then check | 42,816 | 0 | 0 | 85,632 | 42,816 |
| Check immediately and recheck up to twice | 42,816 | 0 | 0 | 53,520 | 96,336 |

A script sees the observations and its action counts. A pass requires a current inspection, acceptance only after the fixture is ready, and a hold for a persistent fault. The one-wait scripts held every delayed case too early. Whether an early hold is costly or appropriate on a real instrument depends on the application. The 75% pass rate reflects the four equally weighted synthetic conditions. It is not a failure-rate estimate for a lab.

For this delay schedule, rechecking up to twice trades 53,520 extra inspections for 32,112 fewer waits compared with waiting twice. No wall-clock savings, hardware support or learned-agent advantage follows from this result.

Run `python3 -B -I tools/check_timing.py` from the instrument-twins directory to verify the [published scores](results/timing.json). The [comparison code](../tools/check_timing.py) checks the original reference counts, then verifies both sets of paired outcomes against the release hashes. The original reference scorecard is unchanged.

## Driver evidence and gaps

The [driver and API register](interfaces/driver_register.tsv) preserves all 1,217 named driver mentions from the pinned hall. Its rows also include indexed PyLabRobot interfaces, subsequent source checks, product evidence, known parsers and local adapters. Some software appears under multiple instruments or operations. The [driver roadmap](interfaces/driver_roadmap.tsv) gives every entry a prerequisite, a proposed first implementation or qualification step, reference evidence and an independent physical acceptance check.

For 282 entries a source names a device interface for at least one operation. Four more have narrowly scoped readbacks. Four are passive or documented without a native port. For the other 379, the standalone device interface remains unresolved. Their classifications distinguish licensed scheduler integrations, vendor software, unpublished contracts, model-match leads, monitoring, host exchange, result access and undocumented configurations. Installed versions, licenses and firmware can change what an individual lab can run. [Machine-readable catalog and evidence](interfaces/catalog.json)

The offline release reproduces the reference trials from source. Add `--traces` to generate the full episode archive locally. For a register rebuild, follow the [pinned inventory instructions](interfaces/README.md#reproduce-and-verify).

## Run locally

Use Python 3.9 or later from the repository root. The fleet is offline and uses the standard library. The benchmark requires a new output directory. Retain the seed salt and Python version from the scorecard for repeat runs.

```sh
python3 -I run.py fleet list
python3 -I run.py fleet demo opentrons-flex --scenario transient
python3 -I run.py fleet demo metrohm-899-coulometer --scenario persistent --actions inspect advance inspect hold
python3 -I run.py fleet bench --n 16 --traces --out ./fleet-repeat
python3 fleet/viewer.py ./fleet-repeat/instrument_results.tsv fleet/interfaces/catalog.json ./fleet-repeat/index.html
```

`episodes.jsonl.gz` holds the adaptive policy's full action/observation trajectories with terminal labels for evaluation. Baseline counts are stored by instrument and condition. To replay a trajectory, use its instrument ID, scenario and index with the recorded salt. In Python, `fleet.env.FleetEnv` exposes `reset(seed, scenario)` and `step(action)`. Actions are `observe`, `advance`, `inspect`, `accept` and `hold`. Keep evaluator state and terminal labels outside the policy inputs. [Environment API](env.py)

A [two-reader reference-plate proposal](pilot.md) specifies a first physical benchmark with independent grading, held-out scans and explicit denominators. Host participation and physical data collection are open.
