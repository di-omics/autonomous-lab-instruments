# Momentum inventory comparison

[100 mappings](../fleet/interfaces/momentum.tsv) · [Synthetic results](../fleet/results/momentum_checks.tsv) · [Reader](../drivers/readbacks/momentum.py)

A scheduler may show a known name for the wrong unit, report a simulated
device in an otherwise online system, or retain an old firmware label.
This check compares two inventory snapshots with a separate host record.
It never contacts the instrument or treats an idle report as permission to proceed.

## Evidence

The [Momentum device guide](https://apps.thermofisher.com/apps/lahr/LA_Online_Help_Resource/en-us/Content/Topics/Drivers/%28General%29/DRVR%20about.htm)
provides 70 topics for these 100 possible mappings. Each row links directly
to its topic. A title can cover several models. The model and version tables
inside the topic determine the scope. For example, the Octet guide names
RH96 and the Echo guide lists 520, 550, 555, 650 and 655. This mapping excludes
RH16 and Echo 525. No guide establishes a working installation.

The public [MomentumPyClient GET definitions](https://github.com/novonordisk-research/MomentumPyClient/blob/e304e930bd5f7c4a73933266f3d0eb0debd3468c/src/MomentumPyClient/ws.py#L254-L273)
and the [7.3.0 example](https://github.com/novonordisk-research/MomentumPyClient/blob/e304e930bd5f7c4a73933266f3d0eb0debd3468c/examples/testing.ipynb)
show the shape of the service and its inventory fields. The example itself
shows simulation and missing metadata. It cannot establish support for this
stricter comparison on a real installation. An empty or unavailable serial,
model, software or firmware value leaves the comparison unresolved.

## Scope

Select the registry's scheduler path with `platform="momentum"`.
There is no fallback between this path, Cellario, device readbacks or file readers.
Use only an existing, access-controlled, read-only HTTPS metadata client, with
host filtering down to one resource. A full inventory is rejected. The host must
supply independent pins for model, serial, resource UUID, name, type, firmware,
software, service version, Hall ID and client base URL. A guide title is not a
substitute for the installed type. No sign-in, discovery, setup or write is included.

The check brackets two device directory reads with system state and version
checks. It supports the documented 7.3.0 shape and one narrow idle state.
The six GETs are separate observations. A cached report, a brief change
between reads or an incorrect source manifest can defeat this comparison.
Success reports only agreement with the scheduler. Each source remains
responsible for its own version, and a software report cannot clear a device hold.
The host must disable retries, response logging and client hooks that could
change a request or expose a response. The reader emits no private IDs or
firmware values.

## Offline replay

From `instrument-twins` with Python 3.9 or newer:

```sh
python3 -B -I tools/check_scheduler.py --platform momentum
python3 -B -I tools/check_scheduler.py --platform momentum --id covaris-le220-plus
python3 -B -m unittest tests.test_momentum tests.test_cellario
```

Each entry has 16 fictional cases. The original profile and an independently
pinned revision match. Thirteen cases hold, including rollback, a swapped
unit, a duplicate row, an unavailable serial, local and global simulation
flags, and a version change during a read. One case times out.
The fixture never installs firmware or issues a command to an instrument.
