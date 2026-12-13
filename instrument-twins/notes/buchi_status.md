# BUCHI Rotavapor R-300 identity

[Readback](../drivers/readbacks/buchi_status.py) | [Offline tests](../tests/test_buchi_status.py)

One read compares an independently supplied serial with the attached rotary unit.
The controller may have its own serial. A matching controller alone never passes.
The result contains only the catalog ID, the check name, its outcome and the
hardware verification flag. No lab name, unit serial or controller details are returned.

## Scope and evidence

- The [manufacturer's hardware requirements](https://github.com/buchi-labortechnik-ag/openinterface_rotavapor/blob/2e9a37096ac1f314abf5991bba2be51c043ad1be/README.md#hardware-support) specify an I-300 Pro with VacuBox. The host must confirm this combination, the R-300 installation, and a read-only session.
- The [R-300 OpenInterface 1.0.0 contract](https://github.com/buchi-labortechnik-ag/openinterface_rotavapor/blob/2e9a37096ac1f314abf5991bba2be51c043ad1be/R300_openinterface.yaml#L16-L52) defines the info resource. Its [identity fields](https://github.com/buchi-labortechnik-ag/openinterface_rotavapor/blob/2e9a37096ac1f314abf5991bba2be51c043ad1be/R300_openinterface.yaml#L340-L402) and [optional rotary unit](https://github.com/buchi-labortechnik-ag/openinterface_rotavapor/blob/2e9a37096ac1f314abf5991bba2be51c043ad1be/R300_openinterface.yaml#L505-L521) distinguish the system and its subcomponents. The adapter requires the exact class and line spellings shown in the spec, Rotavapor and R-300. The spec gives examples rather than an exhaustive list of variants. Unrecognized spellings fail closed.
- The injected client follows the [synchronous HTTPX interface](https://www.python-httpx.org/api/#client). Its host owns TLS verification, authentication, origin selection, transport limits and disabling retries. The adapter makes one GET to the fixed info path with redirects off. It has no credentials, connection setup, discovery or write path.
- Synthetic tests cover serial substitution, absent modules, incomplete identities, wrong families, malformed and ambiguous replies, bad status codes, timeouts and host selection. The JSON size limit applies to parsing after the client receives the body. Only identity fields are inspected. This read does not verify response freshness, readiness, control or physical performance.

Hardware validation is pending. A host should verify a fresh, redacted response against the attached rotary unit's label before relying on the comparison. Other BUCHI families are outside this check.

Run from the instrument-twins directory with `python3 -B -m unittest tests.test_buchi_status`.
