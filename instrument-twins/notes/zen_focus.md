# Lattice Lightsheet 7 focus readback

The [ZEISS repository](https://github.com/zeiss-microscopy/OAD)
lists [scripts for Lattice Light Sheet 7](https://github.com/zeiss-microscopy/OAD/blob/425157f60a68ef756a44fd950e3bfb16811309ab/Scripts/Hardware_and_Acquisition/README.md#lattice-light-sheet-7-scripts).
Its [version 2.6.3 example](https://github.com/zeiss-microscopy/OAD/blob/425157f60a68ef756a44fd950e3bfb16811309ab/Scripts/Hardware_and_Acquisition/lls7/LLS7_VolumeStacking_v2.6.3.py#L373)
reads the current focus coordinate from the ZEN device tree. Only that property is read here.
No macro is run. There are no motion, acquisition or application startup calls.

The host confirms the exact model, existing exclusive ZEN session, bounded timeout and
an independently noted reference in the same units, numeric type and precision.
This requires a host bridge exposing the documented property as a native numeric scalar.
A rounded display value or changed coordinate can fail the comparison. Values are
neither converted nor included in the receipt. The same software might supply both
values. Agreement cannot prove physical position, focus quality or fresh telemetry.

This profile does not cover the distinct Lightsheet 7. Both entries retain their
separate [offline image readers](image_metadata.md) via `registry.export(id)`.
The tests use a simulated property tree without ZEN or a microscope.
