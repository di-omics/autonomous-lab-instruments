# RD235 side-reader mirror

[Passive adapter](../drivers/readbacks/rd235_monitor.py) · [Cases](../tests/test_rd235_monitor.py) · [Upstream serial interface](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/micronic/code_reader/driver.py#L119-L186) · [Upstream fixture](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/micronic/code_reader/micronic_tests.py#L224-L265)

The host must confirm the exact reader, a single independent diagnostic window and
two separate receive-only mirrors of one side-reader connection. The adapter only
observes. It does not open, flush or transmit on either line or access a scanner,
camera or rack image.

The supported subset matches the upstream example with exactly ten ASCII digits
and a carriage return. Use an independently assigned, single-use synthetic test
label. No substring extraction, conversion to integers or fallback to image data.
Mismatched, truncated and ambiguous frames fail. The label stays out of receipts.

A match identifies the observed label only. It cannot prove unit identity, read
quality, presence, custody or physical placement. The host still has to establish
the pairing of the two streams. These tests use in-memory channels only.
