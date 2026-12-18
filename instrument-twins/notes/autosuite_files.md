# AutoSuite Manager capture comparison

[Code](../drivers/readbacks/autosuite_files.py) · [Synthetic file pairs](../tests/test_autosuite_files.py)

The [chemspyd 1.0.0 release](https://pypi.org/project/chemspyd/1.0.0/)
describes a Manager-mediated file interface. The source in
`chemspyd/executor.py` identifies the response and status files and compares
the first response field to the string `1`. The status comment describes
a terminal `end`. The actual CSV helper returns all fields. Only the
single-line, literal comma subset with an explicit status terminator is
supported here. Zero is accepted as the alternate marker only for a
host-confirmed binary profile. These are conditional assumptions.

A host must independently identify the instrument, confirm the software
profile, preserve an immutable pair from the same capture and provide
independent SHA-256 pins for both files. The pins cover the exact bytes,
including the line terminators. Recomputing the pins from an untrusted
pair at verification time defeats the test. Two different captures with
identical contents cannot be distinguished by hashes.

The FORMAX, FLEX iSynth and SWING entries share this reader only where
the host has separately established that mapping. The files alone do
not identify the model, controller, unit, capture time or run. No live
support is inferred from software availability. The reader has no access
to a command directory or a device. The result conveys file agreement,
never readiness, and cannot release the device-session hold.
