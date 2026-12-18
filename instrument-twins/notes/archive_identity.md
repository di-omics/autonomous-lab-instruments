# Archived instrument identifiers

[Readers](../drivers/readbacks/archive_identity.py) · [Synthetic examples](../tests/test_archive_identity.py)

Each reader accepts a small, redacted metadata projection and requires a
separate reference for every compared value. They do not open files, contact
equipment or read measurement records. Supply projections only when the
source has one unambiguous header or run. Preserve original spelling, case,
punctuation and leading zeros. A projection missing a field cannot pass.
The projection process itself is outside these checks. In particular a user
can copy, change or omit metadata, and these comparisons cannot authenticate
a source. Results omit the identifiers. No file clears a device hold.

## Echo

The [Allotropy Echo parser](https://github.com/Benchling-Open-Source/allotropy/blob/c33d5d0fb92c5198e80baa14877bb47245a7b679/src/allotropy/parsers/beckman_echo_cherry_pick/beckman_echo_cherry_pick_structure.py#L23-L38)
and [header and footer reader](https://github.com/Benchling-Open-Source/allotropy/blob/c33d5d0fb92c5198e80baa14877bb47245a7b679/src/allotropy/parsers/beckman_echo_cherry_pick/beckman_echo_cherry_pick_reader.py)
identify the two-column CSV metadata. Retain Run ID, Application Version,
Instrument Model, Instrument Serial Number and Instrument Software Version.
Application and instrument software versions are distinct exact strings.

The public example names an Echo 525. The 550, 555 and 655 comparisons are
conditional on a host-confirmed export of this shape and an exact model
label. No compatibility or specific installed version is inferred. A 525
label fails all three. No support is inferred for a T or other variant.

## QuantStudio

The [text parser](https://github.com/Benchling-Open-Source/allotropy/blob/c33d5d0fb92c5198e80baa14877bb47245a7b679/src/allotropy/parsers/appbio_quantstudio/appbio_quantstudio_structure.py#L96-L105)
defines the header fields. Only the asterisk-prefixed Instrument Type,
Instrument Serial Number and Experiment Barcode entries are needed. The
[12K Flex guide](https://documents.thermofisher.com/TFS-Assets/LSG/manuals/4470689_QS12K_Flex_Maint_Admin_UG.pdf#page=224)
gives the compact type spelling. The
[6 Flex example](https://github.com/Benchling-Open-Source/allotropy/blob/c33d5d0fb92c5198e80baa14877bb47245a7b679/tests/parsers/appbio_quantstudio/testdata/appbio_quantstudio_example02.txt#L30)
uses a different label. This profile requires all three fields even if
the original application allows blank fields.

For 7 Pro the [Design and Analysis header](https://github.com/Benchling-Open-Source/allotropy/blob/c33d5d0fb92c5198e80baa14877bb47245a7b679/src/allotropy/parsers/appbio_quantstudio_designandanalysis/structure/generic/structure.py#L137-L145)
uses a separate projection, one UTF-8 `key=value` row for each of Instrument
Type, Instrument Serial Number and Barcode. The 7 Pro model is identified
by its own literal label. No conversion of a 7 Flex label or raw spreadsheet
is supported.

## Illumina

The [InterOp writer](https://github.com/Illumina/interop/blob/015a85ec100c7a770ed0e27ce7fadc6230a38208/src/interop/model/run/info.cpp#L72-L80)
defines the RunInfo identifiers. The supported XML projection has one
versioned RunInfo element with one Run containing Id and Number attributes
and only the Instrument, Date and Flowcell children. Retain the date as
six or eight digits. The six-digit calendar check assumes years 2000–2099.
Dates, numbers and schema versions remain strings during comparison. This
is a metadata projection, not a full RunInfo parser.

Only the instrument name is available from this field. The host must
supply the unit-to-model mapping and verify the exact file edition.
MiSeq i100, NextSeq 2000, NovaSeq 6000 and NovaSeq X Plus share the
comparison. The XML alone cannot distinguish the platforms. No biological
content, instrument performance or physical compatibility is evaluated.
