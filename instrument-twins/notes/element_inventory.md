# Element inventory records

[Driver](../drivers/readbacks/element_inventory.py) · [Tests](../tests/test_element_inventory.py) · [InstrumentService API](https://docs.elembio.io/developers/api/#tag/instrumentservice/GET/v1/instruments/%7Bserial_number%7D) · [Inventory identifiers](https://docs.elembio.io/developers/core-concepts/)

This conditional reader verifies the model and serial in a single ElemBio Cloud GetInstrument response. The registry accepts saved JSON. The separate `from_inventory` adapter accepts a host-supplied read-only transport which returns successful response bytes. The caller manages its permissions, HTTP status, size limit and timeouts. This package contains no login or account handling.

The API defines `instrument.model` and `instrument.serialNumber` as strings. Literal `AVITI` and `AVITI24` are conservative local match rules based on catalog names. Exact returned spelling and service availability for a given installation need verification. Unknown labels and sibling models fail closed. Only the matching catalog ID and model, match result and evidence type are retained.

This is a data reader. A saved record may be stale. It provides no evidence of device state, readiness or connectivity. All checks used synthetic records and mock transports.
