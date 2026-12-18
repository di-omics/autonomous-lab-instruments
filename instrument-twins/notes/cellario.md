# Cellario scheduler reports

A scheduler can report which asset it has mapped and which driver version it
sees. This check compares those reports with independent host records. It does
not identify a physical instrument, measure firmware or establish readiness.
It adds no device-facing entries to the primary count.

[Mappings by Hall ID](../fleet/interfaces/cellario.tsv) · [Offline checks](../fleet/results/scheduler_checks.tsv) · [Reader](../drivers/readbacks/cellario.py)

## What is mapped

The [HighRes list dated March 2, 2026](https://www.highres.com/hubfs/hr-driver-list-03.02.2026.pdf)
supplies driver names and variant leads. The selected 105 entries share 73 driver names.
Each row links to a page through the offline results. Use only a listed variant
verified against the installation. A product family or similar model name cannot
establish a match. The 6500+ entry is limited to the Echo MS configuration. The
EL405 and ELx405 are distinct. An Octet RH96 listing says nothing about an RH16.

The [published 4.5 schema](https://github.com/sciencepolice/cellario-scheduler-docs/blob/4012a919da6467773b97ba08b68ea9dac0dbaa1c/docs/assets/api/CellarioScheduler-4.5-API.json)
defines GetSystemResource, GetResource and GetDriver. The public
[resource](https://github.com/sciencepolice/cellario-scheduler-docs/blob/4012a919da6467773b97ba08b68ea9dac0dbaa1c/docs/api/api/examples/resource-examples.md#L105-L120)
and [driver](https://github.com/sciencepolice/cellario-scheduler-docs/blob/4012a919da6467773b97ba08b68ea9dac0dbaa1c/docs/api/api/examples/driver-examples.md#L93-L114)
examples illustrate these fields. The schema allows missing information, including
a null asset ID. This narrower reader rejects it. Neither the matrix nor the API
schema establishes an installed driver, contractual access or compatibility.

## Evidence boundary

The host supplies an existing, exclusive read-only HTTPS metadata session,
independent model confirmation and immutable expectations for the system,
resource, asset, type, driver name, assembly and driver version. It must verify
that the driver label corresponds to the listing and the configured instance
before use. The client must have bounded timeouts, certificate verification,
no retry hooks and no response logging. A host-redacted view must omit
connection parameters or return an empty list. The reader rejects nonempty
parameters. It does not sign in, enumerate devices or access an instrument.

The reader compares the active resource and configuration, obtains the
driver report, then checks the same configuration and active resource again.
It checks enabled, simulation and error flags and the reported state. The five
GETs are separate observations, not an atomic snapshot. A cached or replayed
report or a change that reverses between reads can escape detection. No
resource name, user, asset ID or connection information is returned.
A matching report, even one labeled Ready, never authorizes an action.

## Reproduce offline

Run from `instrument-twins` with Python 3.9 or newer.

```sh
python3 -B -I tools/check_scheduler.py
python3 -B -I tools/check_scheduler.py --id agilent-el405
python3 -B -m unittest tests.test_cellario
```

All replies are invented. Each entry gets two matches against separate
version references, eight expected holds and a timeout. Every fault stops
at the first inconsistent reply. The software never retries, changes a driver,
installs firmware or learns a new version from the server. A separate optional
test exercises HTTPX with MockTransport and makes no network requests.
