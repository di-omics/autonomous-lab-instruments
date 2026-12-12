# ZEISS Lightsheet 7 and Lattice Lightsheet 7 metadata

`drivers.readbacks.image_metadata.read_ome_metadata` reads one image's declared stack dimensions, dimension order and acquisition time from an existing OME 2016-06 XML export. It checks the specific microscope that the selected image references. The two catalog identities are [zeiss-lightsheet-7](https://www.zeiss.com/microscopy/us/products/light-microscopes/light-sheet-microscopes/lightsheet-7.html) and [zeiss-lattice-lightsheet-7](https://www.zeiss.com/microscopy/us/products/light-microscopes/light-sheet-microscopes/lattice-lightsheet-7.html).

**Scope**

This is a conditional metadata parser. Both external instrument APIs remain unverified. It never opens CZI or TIFF containers, reads pixels or contacts hardware. A successful parse shows what the metadata declares. It cannot prove physical identity, a complete acquisition, optical performance or authenticity.

**Use**

Pass existing UTF-8 XML bytes, up to 2 MiB. Supply the expected serial and acquisition window from an independent host record and select a local OME image ID. The bounds are inclusive and timezone-aware.

```python
from drivers.readbacks.image_metadata import read_ome_metadata

record = read_ome_metadata(
    metadata_bytes, hall_id="zeiss-lightsheet-7", expected_serial=host_serial,
    image_id="Image:0", acquired_from=start, acquired_through=end,
)
```

The parser uses exact case-insensitive model names, optionally prefixed by ZEISS. It requires an exact serial, an explicit timestamp offset and a single unambiguous image-to-instrument link. Missing fields, other models or unsupported variants yield a hold via `ProtocolError`. The returned digest covers only the supplied XML bytes. No serial, free text, file path or image data is returned. The parser checks the fields it consumes, rather than validating the full schema.

**Evidence**

The [OME schema](https://www.openmicroscopy.org/Schemas/OME/2016-06/ome.xsd) defines the reference, microscope fields and dimensions. The [OME-TIFF specification](https://docs.openmicroscopy.org/ome-model/6.2.2/ome-tiff/specification.html) identifies where exported XML may be embedded. The [Bio-Formats 8.3.0 CZI reader](https://github.com/ome/bioformats/blob/v8.3.0/components/formats-gpl/src/loci/formats/in/ZeissCZIReader.java#L2515-L2537) maps available microscope fields into OME metadata. Its [hardware settings path](https://github.com/ome/bioformats/blob/v8.3.0/components/formats-gpl/src/loci/formats/in/ZeissCZIReader.java#L3206-L3219) may supply a different model string. These fields are optional in the source. No specific unit's export has been confirmed to carry them. A missing serial or timezone stays unresolved.

**Checks and remaining evidence**

Run `python3 -B -m unittest tests.test_image_metadata`. The synthetic positive fixture passed an independent `xmllint` schema check against the OME XSD with SHA-256 `64b439ff488c87d81ca112b73b7123596952ff8a8543e3b02d94ea8db5ed51ee`. No physical files were tested. For each variant, compare a host-approved, previously recorded inert reference export with the native acquisition log and instrument label. Keep identity, timing and dimension mismatches as failures and withhold model-specific qualification until the export path is confirmed.
