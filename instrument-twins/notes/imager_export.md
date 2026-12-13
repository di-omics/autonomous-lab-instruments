# Saved TIFF identity checks

[Reader](../drivers/readbacks/imager_export.py) | [Synthetic tests](../tests/test_imager_export.py) | [OpenReadout TIFF format evidence](https://openreadout.github.io/openreadout/formats/tiff.html)

Two file-only routes inspect existing single-page classic TIFF directories. No pixel values are decoded. The receipt omits all image contents, descriptive text, operator and unit identifiers. Both routes require independent host confirmation of the selected model. Hardware status always remains unverified.

- **Amersham Typhoon.** The reviewed GEL files carried the scanner name in Model, the corresponding scanner application in Software, and the Molecular Dynamics encoding tag. A generic GEL or TIFF extension is insufficient. Checks are based on the public [17516010](https://zenodo.org/records/17516010) and [15688057](https://zenodo.org/records/15688057) examples.
- **iBright FL1500.** [Thermo Fisher's FAQ](https://www.thermofisher.com/order/catalog/product/A44115/faqs) documents TIFF support. The [14251737 example](https://zenodo.org/records/14251737) names only the **iBright family** in Software. The reader requires the reviewed family label and no Model tag. It cannot distinguish FL1500 from a sibling on file evidence alone. Its receipt explicitly marks the host as the model source.

The three public files were identified by checksums in the [OpenReadout corpus manifest](https://github.com/openreadout/openreadout/blob/main/corpus/manifest.toml) and examined in memory. No example files are included here. The scope is limited to reviewed directory layouts with one grayscale channel, 8 or 16 bits per pixel, up to 256 directory entries, 4096 strips and 64 MiB. The reader checks metadata and storage extents only. A matching tag does not authenticate an image or validate any measurement.

When present, PhotometricInterpretation must be grayscale (0 or 1). The directory, out-of-line tag values and strips must occupy disjoint byte ranges. This narrow rule may reject other TIFF writers that share storage between tags.

Run `python3 -B -I run.py test test_imager_export` from `instrument-twins` for the offline synthetic controls.
