# Octet FRD provenance checks

[Reader](../drivers/readbacks/octet_export.py) · [Offline checks](../tests/test_octet_export.py)

This conditional file reader compares three fields in an existing XML export with an independent host record. The instrument type, serial and run UUID must all match exactly. The receipt omits those strings and all descriptive or measurement data. It includes the file's RTD version and the matching catalog ID. It always reports unverified hardware.

## Evidence and limits

[Sartorius lists](https://shop.sartorius.com/us/p/octet-research-suite-software-version-14/50-0400) the R2, R4, R8, R8e, RH16 and RH96 for the suite that includes BLI Discovery. Its [software guide, p. 27](https://www.sartorius.com/download/1663434/manual-quickstartguide-octet-bli-software-wiq6007-e250101-pd-1--data.pdf#page=27) shows FRD files on the R8. The [release notes, p. 7](https://www.sartorius.com/download/1219948/what-versions-of-the-octet-software-are-available-technical-note-en-sartorius-pdf-76611--data.pdf#page=7) describe FRD and multi-model support. [Harvard CMI](https://cmi.hms.harvard.edu/data-management) lists FRD for its R8e and RED384/RH16 installations. The N1 stays outside this profile.

[OpenReadout documents](https://openreadout.github.io/openreadout/formats/sartorius-octet.html) the FRD identity fields under ExperimentResults/ExperimentInfo. One [public example](https://github.com/osvalB/pykingenie/blob/3a48b165/test_files/230309_001.frd) was inspected in memory. Its SHA-256 was `373b9e0e93067c6fb5d17eaaddc511dd5e702e8eddf2e9b9a8ce244250c5170a`. The parser located the four expected fields in this RTD 2.0 document. Its older OctetRED384 label failed the R8 model check even with the file's matching serial and run UUID. No public example is bundled.

These six bindings share a **conditional file format**. Positive fixtures use synthetic literal catalog names. No native type token or compatible FRD writer version for any of these six models was established from a sample. The host must confirm the actual type token independently. The only eligible spellings are the exact catalog name or its compact form, selected by the host. A token for another family, a missing serial, or a legacy alias leaves the record unverified. A metadata match cannot establish freshness, run completion, physical access or measurement quality.

The reader accepts one UTF-8 XML document up to 4 MiB, depth 32 and 50,000 elements, with one ExperimentInfo and unique direct scalar identity fields. It rejects DTDs, namespace declarations, embedded comments, processing instructions, duplicate fields and unsupported layouts. No measurement values are extracted or interpreted.

Run `python3 -B -I run.py test test_octet_export` from `instrument-twins` for synthetic checks only.
