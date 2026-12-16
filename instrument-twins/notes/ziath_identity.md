# Ziath connected scanner type

The [readback](../drivers/readbacks/ziath_identity.py) checks whether an existing DataPaq 3.18 server lists exactly one scanner type matching the host's inventory. The server supplies a type token. The host independently identifies the physical unit, model and variant. The receipt contains no serial number, and the query provides no evidence of barcode performance or hardware validation.

| Hall ID | Required host model | DataPaq token |
| --- | --- | --- |
| `ziath-datapaq-cube` | DataPaq Cube v1 | `CUBE` |
| `ziath-datapaq-cube` | DataPaq Cube v2 | `CUBE_V2` |
| `ziath-datapaq-express-dp5-express` | DataPaq Express | `CAMERA` |
| `ziath-datapaq-mirage-dp5-mirage` | DataPaq Mirage | `MIRAGE` |

The [Ziath DataPaq Remote Control User Manual v3.18, pp. 21 to 22](https://ziath.com/images/pdf/Ziath_DataPaq_Remote_Control_User_Manual_v3.18_Rev1.pdf#page=21) defines the query, type mapping, pipe delimiters, empty list and error 33. The catalog's [pinned PyLabRobot implementation](https://github.com/PyLabRobot/pylabrobot/blob/e56afb861afd88729874ac8e70492083e8224555/pylabrobot/ziath/datapaq.py#L333-L340) corroborates these tokens. The readback uses the vendor protocol directly and has no dependency on that pull request.

A generic Cube label does not establish its generation. For Express, the host must exclude Express 2 before use. The hall's DP5 aliases alone cannot establish support for the DataPaq protocol on a particular installation.

## Contract

Supply host-owned asyncio streams on one idle, exclusive, synchronized TCP session with no pending replies. Confirm the endpoint against an independent inventory and ensure that only one scanner is attached. A stale but correctly formed response or a swap between scanners of the same type cannot be detected by this protocol.

```python
from drivers.readbacks.ziath_identity import Session, read_identity

session = Session(reader, writer, model=confirmed_variant, unit_id=endpoint_unit,
                  idle=host_confirmed_idle, datapaq_version=confirmed_software_version)
receipt = await read_identity(session, hall_id=selected_id,
                              host_confirmed_hall_id=operator_id,
                              expected_unit_id=inventory_unit)
```

The session sends only `GET_CONNECTED_SCANNERS` with CRLF and requires a single matching pipe-delimited token followed by a separate `OK` line, both CRLF-terminated. Missing scanners, multiple entries, mixed types, errors and malformed replies fail closed. A session allows one attempt with a three-second default timeout. The host owns stream cleanup and must discard the connection after failure because an incomplete exchange can leave unread bytes. The adapter opens no connections, requests no scans and changes no settings.

## Offline verification

Run `python3 -B -m unittest -v tests.test_ziath_identity`. In-memory streams exercise all four variants across three hall entries, wrong units and sibling models, missing and duplicate scanners, protocol errors, malformed replies, closed connections and timeouts. These tests use no scanner or external server.
