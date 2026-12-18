# Driver and arm checks in the same simulation

[Offline check](../tools/check_robotics_overlap.py) · [Pinned robotics source](https://github.com/di-omics/autonomous-lab-instruments/tree/e0ffdaab6eaaaf6617398fae6ca041cb53cfda75/robotics)

The two worktrees stay separate. From `instrument-twins`, run this with a trusted,
clean local copy of robotics commit `e0ffdaab6eaaaf6617398fae6ca041cb53cfda75`.
Pass the repository root containing the `robotics` directory. No new dependencies,
network connections, credentials or physical sessions are needed.

```sh
python3 -B -I tools/check_robotics_overlap.py /path/to/robotics-checkout
```

The check pins the eight imported Python sources. It uses the existing inventory
readers and exercises the corresponding arm status readers on synthetic SDK objects.
It never requests motion. The two branches still have separate test suites.

| Models | What should agree | Counterexample |
| --- | --- | --- |
| xArm 5, 6, 7, Lite6 and UFACTORY 850 | Arm type and axis count on the same simulated API | A matching serial can belong to a busy arm. A different six-axis model must fail both checks. |
| PreciseFlex 400 standard and extended | Both can report the same TCS server version | Swapping link lengths fails the arm check. A server revision alone cannot identify the arm. |
| Franka Research 3 | Time in a prior pylibfranka record and an example franky-control observation | Simulated controller errors still prevent acceptance. Two matching timestamps alone cannot bind two SDK sessions. |
| UR5e | Dashboard model and serial plus a separately simulated RTDE observation | Two different RTDE timestamps invalidate the joint record even when the dashboard identity matches. |

The nine profiles above correspond to eight distinct arm entries. The two rails and
Robotiq Hand-E are three separate accessory examples. A prior xArm track status
cannot clear a new rail fault. A detached PreciseFlex rail configuration fails the
controller check. A connected Hand-E with a fault cannot supply a healthy reading.

For all 20 arm profiles, including the YAM family, the separate drift check changes
the firmware, SDK and calibration labels one at a time. All 60 changes must stop
the simulated session. Restoring the original label requires two fresh observations.
These are host-supplied labels. This check cannot discover versions, install firmware,
commission a controller or prove independent hardware identity. The eleven profiles
outside the paired comparison do not acquire instrument inventory readers here.
No trials from the motion viewer or the separate transfer study enter this count.
