# Octet RH16 and RH96 version check

The [Sartorius Octet BLI Discovery User Guide 13, appendix A, document 3011602 A](https://apps.thermofisher.com/apps/lahr/LA_Online_Help_Resource/en-us/Content/Resources/Third-Party/Readers/SD%20Octet%20Dis.pdf#page=559)
covers the RH16 and RH96. The response and platform field are described on printed
pages 548, 549 and [557](https://apps.thermofisher.com/apps/lahr/LA_Online_Help_Resource/en-us/Content/Resources/Third-Party/Readers/SD%20Octet%20Dis.pdf#page=567).
The reference is hosted in Thermo Fisher's integration documentation. PDF SHA-256
`95bd9d7870ca2b680463e80e95b56501a9632310220999629fbe9392905d15a7`.

The only request is the parameterless application version query. The operator
must supply an existing unused, exclusive TCP stream to a known Discovery
installation and confirm the exact instrument, peer, platform token, software
version and interface version independently. Only the three-field response
shape and API versions 1.0 and 1.1 are enabled. The two-field analysis software
reply is deliberately unsupported. A token can be a platform alias. No model
name or serial number is inferred from it.

There is no discovery, reconnection, authentication, retry or control action.
The host must authenticate the endpoint, isolate the stream, enforce a total
I/O deadline and close it after the single comparison, including on failure.
A per-call socket timeout cannot interrupt a blocked OS call at the aggregate
deadline. An expired reply never matches. The response has no unique request
identifier. Buffered or replayed bytes cannot by themselves prove freshness.

Tests use fabricated tokens, versions and in-memory fragments. The adapter
rejects changes to the application, platform or API. The [FRD file comparison](octet_export.md)
remains available through `registry.export(id)` as a separate explicit choice.
No vendor application, device, real response or firmware installation was tested.
