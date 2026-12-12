# Third-party material

## PyLabRobot (MIT licence)

Project: PyLabRobot, https://github.com/PyLabRobot/pylabrobot
Pinned commit `757081535b9897dc0de94cd946c90e6ee9ab6d18`.
The default offline checks use the Python standard library. Optional checks in
`tools/check_readback_sdk.py` and `tools/check_sdk_fixtures.py` import an existing clean
checkout at this revision. They inspect signatures or use mock transports.

Files in this repository derived from it:

| file | derived from |
|---|---|
| records/clariostar_endpoint_600.json | the 96 values of VERIFICATION_GROUND_TRUTH in pylabrobot/bmg_labtech/clariostar/driver/features/absorbance_tests.py (line 212), and the temperature field of VERIFICATION_DATA_REPLY (line 176) |
| records/clariostar_spectrum_600.json | the 600 nm values of key "expected" in pylabrobot/bmg_labtech/clariostar/driver/features/test_data/absorbance_spectrum_verification.json.gz |
| evidence/bmg_clariostar.json | recorded frames (hex) and asserted values from pylabrobot/bmg_labtech/clariostar/driver/master_tests.py, features/drawer_tests.py and features/absorbance_tests.py, and 1 status frame (key status_drawer_out_plate_on_holder) of features/test_data/session_replies.json.gz |
| params/bmg_clariostar.json | timing and range facts named in its "url" fields |
| drivers/bmg_clariostar.py, twins/bmg_clariostar.py | call names, argument names and argument limits of the open driver (facts; the code here is written anew) |

The original licence at the pinned revision follows.

```
MIT License

Copyright (c) 2018 dgretton

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Other public pages read for facts

- A facility page for a CLARIOstar Plus (absorbance precision figures), cited in
  params/bmg_clariostar.json under read_precision_published. Facts only; no text copied.
