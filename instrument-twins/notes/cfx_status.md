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

## Paired S1000 profile

Maestro lists the [conventional S1000](https://www.bio-rad.com/sites/default/files/webroot/web/pdf/lsr/literature/10000126764.pdf#page=27).
The [Security Edition guide](https://www.bio-rad.com/webroot/web/pdf/lsr/literature/10000068704.pdf#page=15)
describes a C1000 Touch connection. The [S1000 manual](https://www.bio-rad.com/webroot/web/pdf/lsr/literature/10010306.pdf#page=11)
includes a 384 module, and the [API overview](https://www.bio-rad.com/sites/default/files/2021-12/10000132623.pdf#page=8)
describes status for connected systems.

This separate conditional profile accepts exactly two registered blocks, a
non-real-time S1000 with a host-approved 384 module and a C1000 Touch companion
with a real-time 384 module. Supply the companion base, block and four firmware
fields as a separate tuple. Both require their own matching identities and
firmware. The reader matches the S1000 by its base and block, never by list order.
An extra block, a missing companion or an inconsistent second record fails
the comparison. A normal single-system read still rejects every multi-block reply.

The XML with two devices is an invented test fixture. Confirm that the installed
service actually exposes this structure, serial fields and connectivity before
using this profile. The report does not prove the physical topology. No support
is inferred for a bare S1000 or the older C1000.
