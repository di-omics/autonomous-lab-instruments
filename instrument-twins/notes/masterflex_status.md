# Masterflex L/S 07551-20

The [adapter](../drivers/readbacks/masterflex_status.py) receives one addressed
report from a passive copy of an existing serial stream. It never opens a port,
sends a request, acknowledges a message, resets a latch or controls the drive.
The host must confirm the model and satellite address independently. A mirror
is a separate receive-only feed, never the controller's own port.

The [drive manual, Figure 3-20](https://digitalassets.avantorsciences.com/adaptivemedia/rendition?clid=SAPDAM&id=96f77d95c596c834cd13089152d5000fd537c71c&prid=original&vid=a3b7e383adbe817de98c9fd76fd7213d1c0e88f8#page=47)
describes the five fields. Pages 45 and 51 describe addressing and framing.
Page 48 explains why a report may repeat until acknowledged. Even on a clean
line the observed flags may be latched. They cannot prove fresh motion, liquid
delivery, readiness or safe operation. An addressed fault remains a fault.

The [model listing](https://gosci.imweb.me/LSDrives) distinguishes the
computer-compatible 07551-20 from standard digital models. The shared manual
does not establish a serial connection on the 07522-20.

[Offline checks](../tests/test_masterflex_status.py) use a synthetic byte
stream. Confirm field layout, address and time alignment against an authorized
controller capture before drawing conclusions about an installed unit.
