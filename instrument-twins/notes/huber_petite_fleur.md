# Huber Petite Fleur with Pilot ONE

The driver reads the internal heat-transfer fluid temperature in °C using standard
PB variable `vTI`. The model manual lists the Pilot ONE TCP endpoint and interface
settings. The PB manual specifies the query, signed encoding for this model's
temperature range, and the missing-reading values. The adapter uses a dedicated
connection and requires a fresh connection after a timeout or malformed response,
so a late reply cannot be reused as evidence for a subsequent query.
[Model manual](https://www.huber-online.com/fileadmin/user_upload/huber-online.com/download_center/Betriebsanleitungen/BAL_Petite_Fleur_EN.pdf#page=67) ·
[PB manual example](https://www.huber-online.com/fileadmin/user_upload/huber-online.com/download_center/Betriebsanleitungen/Handbuch_Datenkommunikation_PB_en.pdf#page=34)

Run the synthetic checks from the `instrument-twins` folder.

```sh
python3 -I run.py test test_huber_petite_fleur
python3 -I run.py demo huber_petite_fleur --family subzero
python3 -I run.py demo huber_petite_fleur --family late
python3 -I run.py baseline --env huber_petite_fleur --n 32
```

The twin returns deterministic fixture values. The task grades the reported
temperature against the observed read and fixture, and requires a recorded failed
read before it accepts a hold. The seven ordinary fixtures cover ambient and
subzero readings, missing and unsupported readings, a malformed reply, silence,
and a late reply. The tests also exercise the manufacturer's example independently
of the twin.

For a physical check, identify the exact controller and firmware first. Use a bench
unit with standard PB communication enabled by its operator and record an internal
temperature readback next to the corresponding front-panel display. To measure
sensor accuracy, add an independent calibrated probe and record its location,
uncertainty and time relative to the display and device readings. Agree the
acceptance tolerance before comparison. Both physical checks are pending.
