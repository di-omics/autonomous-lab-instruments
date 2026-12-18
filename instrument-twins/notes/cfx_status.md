# CFX Maestro status

One operator-mapped CFX Opus 384 or CFX384 Touch per exclusive session.
This conditional reader checks a software report. A model name cannot be inferred
from 384 geometry, a serial number or the software revision. A successful check
does not imply readiness or authorize work.

## Evidence

* [Bio-Rad's CFX Maestro software guide](https://www.bio-rad.com/sites/default/files/webroot/web/pdf/lsr/literature/10000126764.pdf#page=27) names both systems.
* [The API guide, pages 27 through 34](https://www.bio-rad.com/sites/default/files/2021-12/10000132623.pdf#page=29) describes the registered service, the parameterless status query, service errors, returned blocks and component versions.
* The [example schema projection](https://github.com/covmatic/PCR_station/blob/41b435d9c1ec728fab6443045fd5cb347dd498c5/PCR_API_code/Source/Example_Client/CfxComSchema.cs#L22-L61)
  provides the QueryBlocks spelling and the XML namespace. The [client API](https://github.com/covmatic/PCR_station/blob/41b435d9c1ec728fab6443045fd5cb347dd498c5/PCR_API_code/Source/Example_Client/CFXManagerClient.cs#L94-L110)
  exposes a local connection-state check and a string request method. The
  reader uses a fixed request with a restricted registration token. It never
  accepts caller-supplied XML or creates a client.

## Required host evidence

The host must independently confirm the installed .NET build and schema,
exclusive use of the registered client, trusted endpoint, bounded transport
timeouts, model, base and block labels, and software and firmware versions.
The client uses process-wide state. Do not share it with another consumer.
Type and name checks alone do not authenticate a client. The software can
report an old state. The API has no fresh per-query nonce in this profile.

The accepted subset requires one non-dual real-time block, a 16 by 24 geometry,
matching repeated base serial, distinct block serial, a false vendor simulator
flag and four exact component revisions in PXA270, FX2, HC12, LID order.
Missing components, an extra component, a second system, server or block errors,
unknown status, disconnect or a changed revision all invalidate the report.
The vendor flag is a field in the response. It never grants hardware credit.
An installed build with a different schema or missing legacy fields remains
unsupported until independently checked. No firmware change, registration,
reconnection, hardware command or retry is performed.

The offline tests use invented strings, including the reported simulator flag.
No vendor DLL, Windows installation or physical instrument was tested.
