# BMG Remote Control comparisons

[Adapter](../drivers/readbacks/bmg_remote.py) · [Synthetic tests](../tests/test_bmg_remote.py)

Three catalog entries share a conditional software check. It compares
the ActiveX component version and a reported status against separate host
records. It cannot identify the installed reader, detect a misconfigured
server behind a correct label, confirm readiness or measure physical performance.

| Host-confirmed model | Evidence for considering the interface |
| --- | --- |
| FLUOstar Omega | [Thermo's integration reference](https://apps.thermofisher.com/apps/lahr/LA_Online_Help_Resource/en-us/Content/Topics/Drivers/Readers/DRVR%20PHERAstar%20and%20STAR%20series.htm) includes the Omega family and distinguishes the control application from the reader. |
| PHERAstar FSX | The same reference lists PHERAstar and links the FSX guide. |
| NEPHELOstar Plus | [BMG's product description](https://www.bmglabtech.com/en/nephelostar-plus/) and [family automation overview](https://www.bmglabtech.com/en/workflow-automation/) describe ActiveX support. No NEPHELOstar-specific return shape has been verified. |

The [generated BMG Remote Control interface](https://github.com/sciencecorp/galago-tools/blob/86e5d725dd7e55f4b52ec3466822d07dc10cecd9/tools/clariostar/CLARIOstar.py#L23-L81)
gives a particular library ID, dispatch ID, class ID and two getter shapes.
The [version example](https://github.com/SCOPE-Moderna/biomedical-robot-orchestrator/blob/41e152ce27b8330d8cad2612c38510b843e9b530/test_scripts/fluostar_comm.py#L16-L28)
and [status example](https://github.com/sciencecorp/galago-tools/blob/86e5d725dd7e55f4b52ec3466822d07dc10cecd9/tools/clariostar/driver.py#L198-L207)
document parts of that common interface. Neither establishes compatibility
with a specific installation. The separate [Nano adapter](bmg_status.md)
keeps its original, narrower contract.

The host must verify the installed library and getter signatures against
the matching vendor manual, confirm the model and record its actual
control assignment on a dedicated, preselected COM session. No default
control names are inferred. The host supplies independent comparison values,
prevents concurrent changes, runs on the correct COM thread and imposes
a native timeout. The generated pywin32 wrapper must match the published
1.0 type library. This number is separate from the Remote Control software
version and the instrument firmware.

Only a dotted software version and an exact matching `Ready` or `Busy`
status are accepted after outer ASCII whitespace is removed. These are
conservative local rules. An unsupported version, changed dispatch binding
or absent response stops the check. No reconnection, retries or change
to the instrument occurs. No installed ActiveX library or model was tested.
