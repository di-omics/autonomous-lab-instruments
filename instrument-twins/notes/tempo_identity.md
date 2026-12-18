# Bio-Rad PTC Tempo 384 identity

[Adapter](../drivers/readbacks/tempo_identity.py) · [Synthetic checks](../tests/test_tempo_identity.py)

The Hall entry `bio-rad-ptc-tempo` covers a family. This check accepts only the `PTCTempo384` variant in Bio-Rad's [identity example](https://github.com/bio-rad-lsg-open-source/PTC_Tempo_Client/blob/e85c52b4d157a577e03bc69072066c8362a0d3ee/README.md#L221-L241).
The [default client action](https://github.com/bio-rad-lsg-open-source/PTC_Tempo_Client/blob/e85c52b4d157a577e03bc69072066c8362a0d3ee/include/Router.hpp#L310-L315) issues [GET /tempo](https://github.com/bio-rad-lsg-open-source/PTC_Tempo_Client/blob/e85c52b4d157a577e03bc69072066c8362a0d3ee/include/TempoClient.hpp#L65-L74).

The host supplies an authorized, certificate-verified HTTPS client at the confirmed unit's root, with redirects and automatic retries disabled. The adapter requests the identity once with a five-second timeout and requires HTTP 200 plus at most 64 KiB of UTF-8 JSON. Host confirmation must independently bind the Hall ID, variant and label serial. The instrument nickname cannot establish identity.

The adapter compares `device.type`, `device.model` and `device.serialNumber`. It returns a serial match flag and both version strings, omitting the serial and all free text. Bio-Rad's [client version check](https://github.com/bio-rad-lsg-open-source/PTC_Tempo_Client/blob/e85c52b4d157a577e03bc69072066c8362a0d3ee/include/TempoClient.hpp#L167-L195) reads `device.details.automationAPI`. This adapter conservatively accepts API 1.x.y, three numeric components in `device.ver` with the optional trailing space seen in the example, and 3 to 64 ASCII alphanumeric serial characters. These are local acceptance rules pending comparison with real units.

All tests use simulated replies. A match provides no evidence of readiness, performance or hardware validation.
