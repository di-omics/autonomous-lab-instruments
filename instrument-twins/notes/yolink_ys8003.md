# YoLink YS8003-UC ambient readback

Hall ID: `yolink-ys8003-uc`

The backend reads temperature, relative humidity, and the original report time
from the paired YS8003-UC's documented cloud route. It checks the returned device
ID, online state, numeric values, and report age. The readout uses degrees Celsius
and percent relative humidity, consistent with Home Assistant's YoLink
implementation. The cloud reports its most recent
sensor sample. The battery-powered sensor normally refreshes at least hourly.
[YoSmart method](https://doc.yosmart.com/docs/yolinkapi/THSensor/) ·
[Open API V2](https://doc.yosmart.com/docs/protocol/openAPIV2/) ·
[Exact-model manual](https://www.yosmart.com/help/docs/products/YS8003-UC/YS8003-UC_instruction.pdf#page=5) ·
[Home Assistant unit declarations](https://github.com/home-assistant/core/blob/dev/homeassistant/components/yolink/sensor.py#L212-L242)

```sh
python3 -I -B run.py test test_yolink_ys8003
python3 -I -B run.py demo yolink_ys8003 --family nominal
python3 -I -B run.py demo yolink_ys8003 --family stale
python3 -I -B run.py baseline --env yolink_ys8003 --n 32
```

The scripted reference accepted 32 nominal reports and correctly held in 256
fault cases. The synthetic fixtures check expected holds for stale,
future-dated, missing, invalid, mismatched or offline reports. The HTTP
transport was exercised with mocked replies. Cloud operation and the exact
physical device remain unverified.

For a host check, confirm the exact model, firmware, hub and device ID, and use
operator-supplied credentials kept outside run records. Agree on the maximum
report age and have the host record a time-matched display and calibrated
temperature/humidity reference. A display match supports the readback. Compare
with the calibrated reference for sensor accuracy. Record report time, reference
time, units, firmware and any refusal or stale value.
