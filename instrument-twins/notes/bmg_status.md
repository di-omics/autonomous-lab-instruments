# SPECTROstar Nano ActiveX status

The [status adapter](../drivers/readbacks/bmg_status.py) reads a single string from a host-owned, already connected `BMG_ActiveX.BMGRemoteControl` client. It performs no setup, connection changes, retries or assay actions.

The PRDMonash implementation names the [reader and pywin32 interface](https://github.com/PRDMonash/OT-2-Protocols-UV-Data-Analysis/blob/a096980fe76cdf0d8f14a2f6586037b06f8c7da1/Python%20Hardware%20Integrations/SSnano%20Control.py#L17-L38), the [exact status query](https://github.com/PRDMonash/OT-2-Protocols-UV-Data-Analysis/blob/a096980fe76cdf0d8f14a2f6586037b06f8c7da1/Python%20Hardware%20Integrations/SSnano%20Control.py#L78-L87) and the [control name](https://github.com/PRDMonash/OT-2-Protocols-UV-Data-Analysis/blob/a096980fe76cdf0d8f14a2f6586037b06f8c7da1/Python%20Hardware%20Integrations/SSnano%20Control.py#L184-L187). Its two example statuses are the entire local allowlist. Treat other strings as unreviewed. A reported `Ready` is a host software observation. It cannot independently confirm the reader's identity or performance.

## Contract

Call `read_status(handle, hall_id=selected_id, host_confirmed_hall_id=operator_id, control_name=selected_control, expected_interface_id=verified_dispatch_guid)` on the host's COM thread. The Hall ID must be `bmg-labtech-spectrostar-nano` and the host must independently confirm the selected `SPECTROstar Nano`. Only a generated [pywin32 dispatch interface](https://github.com/mhammond/pywin32/blob/d105c24e9be463c5f92fad74385714c4f3472f55/com/win32com/client/gencache.py#L642-L664) is supported. Compare its class-level `CLSID` with an independently recorded interface GUID from the installed type library. This GUID identifies the dispatch interface and cannot select or authenticate an individual reader. The host must apply its own native-call deadline.

Run `python3 -B -m unittest tests.test_bmg_status -v` for synthetic success, wrong-model, misbound handle, malformed reply and transport controls. The test GUID is fictitious. No physical unit, licensed COM server or instrument trace has been verified.

## Remaining gaps

[BMG's automation overview](https://www.bmglabtech.com/en/workflow-automation/) confirms family support. The [generic AD-SDL client](https://github.com/AD-SDL/bmg_module/blob/22d55c6036e91f0af8d0c398727aef226208896d/sidecar/bmg_interface.py#L48-L52) and [FLUOstar example](https://github.com/SCOPE-Moderna/biomedical-robot-orchestrator/blob/41e152ce27b8330d8cad2612c38510b843e9b530/test_scripts/fluostar_comm.py#L25-L49) show a different status method. Neither establishes the exact control names and status contract for FLUOstar Omega, NEPHELOstar Plus or PHERAstar FSX. A [separate pinned Remote Control check](bmg_remote.md) requires the host to establish those details independently.
