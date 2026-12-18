# BioStack 4 conditional status

The [reader](../drivers/readbacks/biostack_status.py) asks an already configured
BTIAutoStacker COM object for the [system status code](https://github.com/AD-SDL/biostack_module/blob/637a6456b8ad2add97616f3d244c2d29d9daa0a1/biostack_module/BioStackDriver.cs#L41-L46)
once. Only integer 1 is recognized. It never instantiates the server, changes
the port, initializes, homes, resets or moves anything. The host must bound
the native call and own the session exclusively.

The caller must independently match the installed BioStack 4 to the selected
port and confirm the installed dispatch interface. The
[type library](https://github.com/AD-SDL/biostack_module/blob/637a6456b8ad2add97616f3d244c2d29d9daa0a1/biostack_module/biostack_module.csproj#L11-L19)
has a different GUID from that interface. The adapter checks both the
[generated pywin32 module name](https://github.com/mhammond/pywin32/blob/d105c24e9be463c5f92fad74385714c4f3472f55/com/win32com/client/gencache.py#L155-L159)
for library 1.0 and the dispatch GUID before and after the read.

The reference client is for the BioStack family. It cannot prove that any
particular BioStack 4 installation uses that library. Treat an unknown
interface as unsupported. This status has no serial number, firmware,
position, occupancy or safety guarantee. [Tests](../tests/test_biostack_status.py)
use an invented interface ID and a synthetic proxy. No vendor server or
hardware was tested.
