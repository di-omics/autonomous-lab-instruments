# HiG4 connector status

[Readback](../drivers/readbacks/hig_link.py) · [Tests](../tests/test_hig_link.py) · [UniteLabs connector reference](https://docs.unitelabs.io/devices/bionex-hig-centrifuge/)

The only SDK call is `get_is_connected()` on a host-provided device controller. True and false are meaningful responses. This check does not identify the model, establish readiness, open a connection, change a setting or request motion. The connector family covers more than one model, so the host must confirm the installed HiG4 separately. The simulated tests check both states, a wrong model, invalid replies and a timeout. Hardware validation is pending.
