# ImageXpress plate description checks

[Reader](../drivers/readbacks/imagexpress_export.py) · [Synthetic checks](../tests/test_imagexpress_export.py) · [Vendor export guide, p. 130](https://www.moleculardevices.com/sites/default/files/en/assets/user-guide/dd/img/metaxpress-high-content-image-acquisition-and-analysis-software.pdf#page=130)

This file reader checks a saved MetaXpress HTD plate description against a separately recorded plate UUID, capacity and complete selection of well IDs. It rejects a matching count at the wrong positions. Only aggregate counts and match flags are returned alongside the host-supplied catalog identity and file format.

The [Molecular Devices compatibility guide, p. 3](https://www.moleculardevices.com/sites/default/files/en/assets/user-guide/dd/img/imagexpress-taskbar-installation-guide-v6-7.pdf#page=3) lists the Micro Confocal, Micro 4, Nano with MetaXpress and Confocal HT.ai with MetaXpress 6.6 or later. These are four conditional bindings to one metadata format. The host must confirm the exact model and compatible export. The [HCS.ai guide, p. 22](https://www.moleculardevices.com/sites/default/files/en/assets/user-guide/dd/img/imagexpress-hcs-ai-system-user-guide-5315208e.pdf#page=22) describes MetaXpress Acquire. Its compatibility with this HTD layout remains open.

The [HTD format notes](https://openreadout.github.io/openreadout/formats/imagexpress.html) describe the selection rows and plate identifier. The reader accepts one ASCII HTSInfoFile 1.0 header up to 64 KiB with a unique plate UUID, 96 or 384 positions, and one complete boolean row per physical row. Well labels use uppercase letters and a two-digit column. Headers without a UUID and unrecognized layouts are unsupported.

Two public [OME sample headers](https://downloads.openmicroscopy.org/images/MetaXpress/) were checked in memory. They are excluded from the repository and the synthetic totals. Expectations came from inspection of the files, so this only tests format compatibility.

| Header | Positions declared | SHA-256 of header |
| --- | ---: | --- |
| [idr0081](https://downloads.openmicroscopy.org/images/MetaXpress/idr0081/BSF018292-1A/BSF018292-1A.HTD) | 384 of 384 | `94d2cf4abeaf467ddc3911ff4907bc3c8bee0111dc1faf5975a464edcfb35c57` |
| [idr0006](https://downloads.openmicroscopy.org/images/MetaXpress/idr0006/plate%2011001_Plate_136/plate%2011001.HTD) | 94 of 96 | `4d59bc651a59da84d205ab6db9e565318ea20da9c0210c4857268becebabd72f` |

The second file failed against an expectation of all 96 positions, as intended. An HTD describes a selection. It cannot establish model, serial, freshness, acquisition completion, image presence or measurement quality. The check reads no pixels, contacts no hardware and sends no commands.

Run `python3 -B -I run.py test test_imagexpress_export` in `instrument-twins` to replay the synthetic checks offline.
