# Two serial diagnostics

Use only a host-confirmed, exclusive and synchronized diagnostic session with no active
control or watchdog lease. A status request can extend some control timeouts. The host
must enforce idle time, verify the unit and check settings before creating a session.
The reader never opens or configures a port. It attempts one query and retires the
session on any exchange. A clean input buffer cannot prove freshness by itself.

## Heidolph Hei-VAP Ultimate Control

The [2024 manual, pp. 108 and 114](https://heidolph-instruments.net/documents/operation%20manuals/rotary%20evaporator/Operation-Manual-Rotary%20Evaporator-Hei-VAP-Expert-Ultimate-Control.pdf#page=113)
and [2025 manual, p. 117](https://heidolph.com/Documents/Operation%20manuals/rotary%20evaporator/Operation-Manual-Rotary%20Evaporator-Hei-VAP-Expert-Ultimate-Control.pdf#page=117)
show different capitalization in the IDENT response. Pin 86-3 for the former or
86-4 for the latter only after checking the installed panel. These are documentation
editions, not a mapping from a firmware version to a syntax. No automatic fallback.
Compare the exact variant token, microcontroller serial, software and hardware
revisions to an independent host record. The controller serial may differ from the
asset label. The fixture values are illustrative and the result omits serials.
The remote interface must already be available on the correct port. This code never
changes modes or enables control.

## Sigma 4-5KRL

[Spincontrol 2.8 in the operating manual, pp. 83, 86 and 103](https://www.pragolab.cz/documents/BA_4-5KRL_IVD_0703302_2017-11_1-9_en.pdf#page=86)
documents the decimal status, prompt and an example of the line terminator.
Accept a single digit from 0 through 3, CRLF and the complete default SIGMA prompt.
Reject echoes and named prompts. Check the host model separately. The meaning of
individual codes depends on the lid and hatch variant. Report the token, including
the fault token 3, without inferring readiness or granting permission to operate.

All fixtures use simulated ports. No hardware has been tested.
