# SiLA 1 identity comparison

[Reader](../drivers/readbacks/sila_identity.py) · [Tests](../tests/test_sila_identity.py)

This is an identity check on a previously selected service with a specific
ASMX projection. It cannot tell whether the service represents a simulator,
a cached record or an attached unit.

| Catalog entry | Evidence and limits |
| --- | --- |
| Analytik Jena CyBio FeliX | The [SiLA driver listing](https://sila-standard.com/sila_device/cybio-felix/) names 1.2 and 1.3. Only these two interface versions are eligible. |
| Promega GloMax Discover | [Driver listing](https://sila-standard.com/sila_device/glomax-discover/) and [SiLA 1 index](https://sila-standard.com/sila_version/sila-1-1-0/page/3/). Require the installed contract and the exact reported model. |
| Hamilton CAP | Only a [MICROLAB STAR HEPA Filter Hood](https://sila-standard.com/sila_device/hepa-filter-hood/) with a dedicated matching service listed under [SiLA 1](https://sila-standard.com/sila_version/sila-1-1-0/page/3/). No inference from a parent STAR, standalone fan or other hood. |

The reference [identification method](https://github.com/SiLAOSS/Demo/blob/29fa793c560eeeccdf1e8c111f0055abc3a25356/SiLADemoProvider/SiLADemoProvider/SiLAWebService.asmx.cs#L96-L115),
[description](https://github.com/SiLAOSS/Demo/blob/29fa793c560eeeccdf1e8c111f0055abc3a25356/SiLADemoProvider/SiLADemoProvider/Common/SiLA_DeviceIdentification.cs),
[response](https://github.com/SiLAOSS/Demo/blob/29fa793c560eeeccdf1e8c111f0055abc3a25356/SiLADemoProvider/SiLADemoProvider/Common/SiLAReturnValue.cs)
and [success code](https://github.com/SiLAOSS/Demo/blob/29fa793c560eeeccdf1e8c111f0055abc3a25356/SiLADemoProvider/SiLADemoProvider/Common/Enums.cs#L189-L200)
come from a demonstration provider. These sources establish a possible software
contract. They do not establish the WSDL, names, class IDs, serial format,
firmware or behavior of these installations. The model spellings are conservative
local comparisons. A different spelling, XML representation or driver must be
reviewed separately.

The caller supplies a trusted [Zeep service proxy](https://docs.python-zeep.org/en/master/client.html#the-serviceproxy-object)
for a reviewed local WSDL and a pre-existing, exclusive session. The host controls
the response size, total deadline, fresh request ID and existing reservation.
The adapter checks the HTTPS endpoint, strict parser, operation name and SOAP
action. It makes one identification request. It never loads a WSDL, discovers
devices, changes reservations or retries. Treat the response as confidential.
The report omits the address, lock, serial and server message.

Only a single device class is supported. Return code 1, both device classes,
manufacturer, model, serial, firmware and interface and class revisions must
agree with independent records. A revision change requires a fresh comparison.

The optional test uses Zeep 4.3.1 with a minimal invented in-memory WSDL and
intercepted transport. Its class number and revision strings are arbitrary.
No vendor WSDL or physical instrument was used.
