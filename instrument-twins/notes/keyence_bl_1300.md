# KEYENCE BL-1300 reading history

The adapter reads four history counters with the vendor's `NUM` command. It uses a dedicated, already configured RS-232C command connection to one verified BL-1300. Confirm the exact unit and disable concurrent scan traffic for the test. The synthetic wire twin supplies fixed counters, a late reply, a missing reply and invalid frames. One malformed or timed-out exchange makes that backend instance unusable until the link has been resynchronized and a new backend opened.

```sh
python3 -B -I run.py test test_keyence_bl_1300
python3 -B -I run.py demo keyence_bl_1300 --family reading_history
python3 -B -I run.py demo keyence_bl_1300 --family late_reply
python3 -B -I run.py baseline --env keyence_bl_1300 --n 16
```

The scripted control reported valid counts in 32 episodes and held on 64 invalid or absent replies. The [synthetic scorecard](../scorecard/keyence_bl_1300.md) includes the blind and always-hold controls.

Bench acceptance requires raw request and reply frames, the exact unit and firmware, and a comparison with the counters observed by a host in an independent terminal session under unchanged conditions. The modeled scope is a history readback. Barcode acquisition and physical validation remain separate tasks.

[KEYENCE BL-1300 exact-model specifications](https://www.keyence.com/products/barcode/barcode-readers/bl-1300/models/bl-1300/) · [KEYENCE user's manual mirror, §7-3](https://www.scribd.com/document/348424730/BL-1300-UM-374GB-GB-WW-1123-1)
