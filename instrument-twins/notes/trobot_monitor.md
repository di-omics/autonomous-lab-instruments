# TRobot, receive-only metadata

This is the original Biometra TRobot. The TRobot II uses a
[separate SDK check](biometra_identity.md).

The [October 2009 manual](https://www.labrepco.com/wp-content/uploads/2018/09/User_Manaul_for_TRobot_Thermal_Cycler_1342472994.pdf#page=51)
lists five identifying replies in section 6.9.6. Sections 6.2.3 and 6.10
give framing and short formats. Short codes depend on the current menu.
Some status requests can clear flags and the manual describes long commands
as unimplemented. The monitor has no write path and performs no menu selection,
status request, acknowledgement, configuration, polling or retry.

## Narrow profile

An operator must independently establish a fresh INFO window and an electrically
isolated, receive-only mirror of the selected unit's reply line. Both the identity
of that source and its current menu are prerequisites. No port is opened here.
The observer consumes a single bounded window. It accepts the company, exact
legacy model, software version, software serial and protocol revision in order.
The accepted subset uses separate short replies, ASCII quotes and CR terminators,
without checksum, echo or unrelated traffic. Model text is the literal manual
value or its space-padded ten-character form. A complete group is not guaranteed
to occur on any installation. Neither form has been verified on a physical unit.

An incomplete, reordered, repeated, noisy or mismatched response invalidates
the group. A timeout also consumes the observer. The supplied feed has no
freshness challenge, so a matching replay cannot be excluded by parsing alone.
The software serial does not establish chassis identity. The readback does
not measure any physical property or infer readiness. All tests use invented
replies and an in-memory tap with no transmit function.
