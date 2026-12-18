# Cytomat 24 CXXX diagnostic mirror

[Thermo Scientific, 50081046D, pages 52 and 53](https://apps.thermofisher.com/apps/lahr/LA_Online_Help_Resource/en-us/Content/Resources/Third-Party/Storage/UG%20Cytomat24C.pdf#page=52)
describes a controller diagnostic response with a length nibble, five
two-byte words and a check byte. This reader compares those words exactly
and in order. It never requests a report, changes a setting or sends an
acknowledgement. The plate shuttle is a different interface.

Use only a host-provided copy of an incoming diagnostic reply on a separate,
isolated, receive-only feed. The controller session must retain its own bytes.
The host identifies the exact profile, confirms the observation window and
provides an independent five-word reference. The synthetic frames interpret
STX and ETX as binary delimiters and preserve the reported bit patterns
without interpreting signedness, display symbols or fault meanings.
Verify that interpretation with an approved host recording.

A match can include actual fault indications. It makes no assertion of
readiness, no-fault status, message freshness or physical performance.
The software tests use a restricted in-memory object with no write method.
