# Agilent G5584A Labware MiniHub

Hall id: agilent-labware-minihub

This slice reads the current carousel angle through the documented
GetCurrentPosition method. The local bridge contract is a pair of the vendor
status code and the position out parameter. The adapter accepts a successful
finite angle from 0 to 360 degrees, and distinguishes device errors from missing
or malformed readings. [Agilent ActiveX methods](https://automation.help.agilent.com/AutomationSolutionsKB14/Labware%20MiniHub%20User%20Guide/ActiveX.09.4.html)

Run the offline cases from the `instrument-twins` folder.

```sh
python3 -I run.py test test_agilent_minihub
python3 -I run.py demo agilent_minihub --family nominal
python3 -I run.py demo agilent_minihub --family timeout
```

The twin returns synthetic readings and errors. The task verifies a report
against the successful read and the hidden position. It also scores a hold
after a failed read.

The hardware link needs a lab-owned, initialized Windows ActiveX control.
Confirm the installed control and type library, map its out parameter and
completion event to the bridge, and define a deadline for a fresh read.
On a unit already positioned by its operator, compare the bridge reading
with the operator's independent reference for that position. Check units,
time association and the tolerance before scoring. Windows binding and
hardware validation are pending.
[ActiveX integration overview](https://automation.help.agilent.com/AutomationSolutionsKB14/Labware%20MiniHub%20User%20Guide/ActiveX.09.2.html)
