# Biotage Selekt activity monitor

[Reader](../drivers/readbacks/selekt_monitor.py) · [In-memory tests](../tests/test_selekt_monitor.py)

The [vendor network note, page 2](https://www.biotage.com/hubfs/bynder/Document/PPS710.V.2-network-features-biotage-selekt-product-note.pdf#page=2)
describes the protected monitoring service. The [product page](https://www.biotage.com/products/remote-access-technologies-software)
lists the separate Monitor API license. Message fields follow *Biotage Selekt
Monitor API User Manual*, 418955 (2023), pp. 1–2, instrument activity.
The archived edition was readable in the search index. Its original download
address returned 404 during review. Check the local edition and firmware before
relying on these field names. This profile covers Selekt only.

The host supplies an exclusive, newly established monitor connection, confirms
the exact unit and software independently, verifies TLS and the endpoint, and
pins the connection UUID and opening time from the same monotonic clock.
The UUID identifies the connection, not the device. Require a bounded
incoming message size at the host. The reader expects the
[websockets 15.0.1 synchronous client](https://websockets.readthedocs.io/en/15.0.1/reference/sync/client.html).
The host owns its lifecycle. Nothing in the reader connects, sends application
messages, requests results, initiates work or manages firmware.

Only the first text message is examined. The manual describes an activity
message on connection. Delivery order relative to other notifications has
not been established. A different first message, duplicate fields, unexpected
type or value, a session change or an elapsed five-second local window
ends the check. No scan ahead and no automatic retry. An idle message is
not evidence of readiness. There is no unit identifier, version or
instrument timestamp in this message. A timely arrival does not prove
freshness at the source.

The offline tests include a fragmented message through the optional
`websockets==15.0.1` frame assembler and synchronous receive method. No
connection or instrument is needed. No physical comparison has been made.
