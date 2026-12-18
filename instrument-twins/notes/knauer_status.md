# KNAUER AZURA AS 6.1L status comparison

This [adapter](../drivers/readbacks/knauer_status.py) checks one
[Flowchem component](https://github.com/automatedchemistry/flowchem/blob/17f2bdea0b5e09456ceb006c3551dac5c3956c1e/src/flowchem/devices/knauer/knauer_autosampler.py#L645-L652)
through its [status route](https://github.com/automatedchemistry/flowchem/blob/17f2bdea0b5e09456ceb006c3551dac5c3956c1e/src/flowchem/devices/knauer/knauer_autosampler_component.py#L44-L49).
The host must pin the model, dedicated alias and HTTPS gateway independently.
The service must already expose this route. The controller layer depends on
separate vendor software. The adapter makes one bounded, read-only HTTP request
without redirects. The host service may internally retry its own query.

The [status method](https://github.com/automatedchemistry/flowchem/blob/17f2bdea0b5e09456ceb006c3551dac5c3956c1e/src/flowchem/devices/knauer/knauer_autosampler_component.py#L197-L204)
can return an error *string* even with HTTP 200. Only a JSON string equal to
the host's independent comparison value is recognized. The public code names
`NEEDLE_RUNNING` and the [in-memory simulator](https://github.com/automatedchemistry/flowchem/blob/17f2bdea0b5e09456ceb006c3551dac5c3956c1e/src/flowchem/sim/devices/knauer/autosampler_sim.py#L60)
uses `IDLE`. Other strings and raw numeric codes are refused. Both words
must be checked on the installed version before use.

The [tests](../tests/test_knauer_status.py) use a synthetic endpoint and
optional HTTPX MockTransport. This cannot identify a physical unit, distinguish
a simulated service from a real one or authorize any action.
