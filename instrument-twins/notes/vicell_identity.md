# Vi-CELL BLU identifier

The [Beckman Coulter integration guide, rev. A, page 8](https://media.beckman.com/-/media/cell-sorters-counters-and-analyzers/media/vi-cell-blu-automation-integration-guide-rev-a.pdf?country=KR&hash=FFD1FC9B0FC01875A0D5AC4C78929FAD84763F73&la=ko#page=8)
lists a string named `ViCellIdentifier`. Page 17 describes an offline software option.
A matching identifier may come from a software instance or a cache. It does not
establish a serial number, a fresh reading, or instrument readiness.

The adapter accepts one preselected `asyncua` node on an existing approved session.
The host supplies the node address, browse name namespace and an independently
recorded identifier for that installation. There is no default namespace or
assumption about how the vendor numbers nodes. Unsupported address forms or
identifiers fail closed. The host is responsible for server and session trust.

The only call is [Node.read_attributes](https://github.com/FreeOpcUa/opcua-asyncio/blob/7717f5d97e9f70f3022bbab8c87691e3dab843b0/asyncua/common/node.py#L383-L396).
It requests NodeId, BrowseName, DataType and Value together. All four must have
good status and the expected scalar types. The result must still belong to the
approved active session. An error or timeout yields no match. There is no browse,
connection setup, subscription, method call or write. Returned evidence omits
the supplied address and identifier.

## Offline checks

Run `python -B -m unittest tests.test_vicell_identity` from `instrument-twins`.
The optional codec test uses [asyncua 2.2.0](https://pypi.org/project/asyncua/2.2.0/)
with in-memory responses through its actual node, attribute and binary types.
The tested wheel SHA-256 is
`6389d9cbf7408ff578e2deaa6e935a257a028377402d9f93e3598ac4fb7a4c5b`.
No real instrument, host mapping or vendor software was tested.
