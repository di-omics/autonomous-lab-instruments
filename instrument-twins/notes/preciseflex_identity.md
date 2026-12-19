# PreciseFlex TCP Command Server version

This [readback](../drivers/readbacks/preciseflex_identity.py) reports the version of the TCP Command Server (TCS) application. The server reply contains no robot serial, model or firmware identifier. The host supplies all physical identity evidence. A server version cannot establish the identity, configuration or readiness of the robot or its accessories.

| Hall ID | Required host model | Source for the TCS route |
| --- | --- | --- |
| `brooks-automation-preciseflex-100` | PreciseFlex 100 | [Brooks 100 manual, p. 19](https://web.archive.org/web/20240406064227/https://www.brooks.com/getmedia/f57867c8-e0c3-44da-b097-189a7b76fccd/PreciseFlex_100.pdf#page=19) |
| `brooks-automation-preciseflex-3400` | PreciseFlex 3400 | [PyLabRobot 3400 class](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/legacy/arms/precise_flex/pf_3400.py#L4-L8) and [inherited TCS version request](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/legacy/arms/precise_flex/precise_flex_backend.py#L870-L876) |
| `brooks-automation-preciseflex-400` | PreciseFlex 400 | [PyLabRobot 400 driver](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/brooks/precise_flex/driver/master.py#L1019-L1051) |
| `brooks-automation-preciseflex-dd-pfdd` | PreciseFlex DD6 | [Brooks DD6 appendix, p. 61](https://manuals.brooks.com/getmedia/90ef6903-ad41-4d41-9c60-28b7fd4f67c9/PreciseFlex_DD_ServiceManual.pdf#page=61) |
| `brooks-automation-preciseflex-dd4` | PreciseFlex DD4 | [Brooks DD4 appendix, p. 63](https://manuals.brooks.com/getmedia/90ef6903-ad41-4d41-9c60-28b7fd4f67c9/PreciseFlex_DD_ServiceManual.pdf#page=63) |

For the broad DD family entry the adapter accepts DD6 only, keeping it separate from the DD4 entry. A generic DD label, a standalone rail, shared connections, serial mode and Telnet mode are outside this scope. Host confirmation of a compatible TCS installation is necessary for each model. The sources establish a route, with exact unit compatibility still unverified.

## Contract

Supply exclusive, synchronized asyncio streams already connected by the host to a selected, idle normal-mode TCS endpoint. Check the endpoint against an independent unit inventory first. The host must ensure no unread replies or concurrent traffic. The adapter cannot detect a stale but valid version reply. Each session allows one attempt, with a default three-second timeout. The host remains responsible for the connection after an error.

```python
from drivers.readbacks.preciseflex_identity import Session, read_version

session = Session(reader, writer, model=confirmed_model, unit_id=selected_endpoint_unit,
                  idle=host_confirmed_idle, normal_tcp=host_confirmed_normal_tcp)
receipt = await read_version(session, hall_id=selected_id,
                             host_confirmed_hall_id=operator_id,
                             expected_unit_id=inventory_unit)
```

The adapter sends only the fixed version query. It creates no connections and makes no setup, state, motion or position requests. It requires normal-mode success status, a recognized TCS 3.0D4 or 3.0D5 build and a complete CRLF-terminated response. Optional modules must have recognized names and valid dated version strings. Other builds or module formats need separate review. The receipt omits the host unit ID and plug-in list.

The [vendor version handler](https://github.com/precise-automation/Tcp_Command_Server-TCS/blob/7b06fb263b70cea567ae24890706b6e255560412/Tcp_cmd_server_pa/Cmd.gpl#L297-L314) defines normal-mode and Telnet replies. The [transport source](https://github.com/precise-automation/Tcp_Command_Server-TCS/blob/7b06fb263b70cea567ae24890706b6e255560412/Tcp_cmd_server_pa/Main.gpl#L185-L225) and [line terminator](https://github.com/precise-automation/Tcp_Command_Server-TCS/blob/7b06fb263b70cea567ae24890706b6e255560412/Tcp_cmd_server_pa/Main.gpl#L38-L40) define request and reply framing. The [server build](https://github.com/precise-automation/Tcp_Command_Server-TCS/blob/7b06fb263b70cea567ae24890706b6e255560412/Tcp_cmd_server_pa/Globals.gpl#L19-L20), [TCP prefix](https://github.com/precise-automation/Tcp_Command_Server-TCS/blob/7b06fb263b70cea567ae24890706b6e255560412/Tcp_cmd_server_pa/Globals.gpl#L122-L128), [PARobot plug-in](https://github.com/precise-automation/Tcp_Command_Server-TCS/blob/7b06fb263b70cea567ae24890706b6e255560412/Tcp_cmd_server_pa/PARobot.gpl#L15-L17) and [pinned PyLabRobot example](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/brooks/precise_flex/tests/wire_tests.py#L35-L40) supply the accepted response patterns.

## Offline checks

Run `python3 -B -m unittest -v tests.test_preciseflex_identity`. In-memory streams simulate both builds for every ID, plus wrong host bindings, error replies, malformed frames, timeouts and closed sessions. The checks use no physical devices.
