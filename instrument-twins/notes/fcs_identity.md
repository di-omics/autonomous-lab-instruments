# Cytometer export identity

`drivers.readbacks.fcs_identity.read_identity` checks existing FCS 3.1 metadata for the 19 cytometer models listed in `MODELS`. Each ID and exact model label comes from [the local Hall catalog](../fleet/interfaces/catalog.json), filtered by `reference_family=cytometry`. Samplers and loaders are excluded.

**What this establishes**

This is a conditional metadata check. The 19 labels are eligible for matching. No claim is made that a specific unit exports FCS 3.1 or supplies the required fields. All device control and hardware validation statuses stay unchanged.

**Inputs**

Supply only the fixed 58-byte HEADER and the exact primary TEXT bytes as separate byte strings. The fixed HEADER alone contains offsets, not instrument identity. No DATA, ANALYSIS, supplemental TEXT, event records, instrument connections or full files are needed. Use redacted, approved metadata and a trusted host log independent of the export.

```python
from drivers.readbacks.fcs_identity import read_identity

record = read_identity(
    header, primary_text, hall_id="beckman-coulter-cytoflex-lx",
    expected_serial=host_serial, expected_local_start=host_local_datetime,
)
```

The model and serial match exactly. The start must match the host's local instrument clock, expressed as a naive datetime with second or centisecond precision. FCS 3.1 supplies no UTC offset in these fields. Hold if time is ambiguous, the host record is unavailable or the model differs, even by a vendor-specific alias. The returned digest covers the two supplied metadata blocks only. Neither the serial nor other free text is returned.

**Limits**

The supported subset requires primary TEXT before other segments, at most 1 MiB of TEXT, one data set, no supplemental TEXT and no duplicate keywords. Missing, unsupported or inconsistent metadata raises `ProtocolError`. Invalid caller expectations raise `ValueError`. This reader checks identity declarations only. File integrity, provenance, physical operation, and the content and quality of measurements remain unverified. The host should compare an approved archived export with its instrument label and local log before marking any model compatible.

**References and tests**

The [ISAC standards page](https://isac-net.org/data-standards/) and [FCS 3.1 specification](https://flowcytometry.gwu.edu/sites/g/files/zaskib311/files/2021-11/Data%20File%20Standard%20for%20Flow%20Cytometry%281%29.pdf) describe the HEADER offsets (pp. 6 to 7), primary TEXT and delimiter escaping (pp. 8 to 9), and the optional `$BTIM`, `$CYT`, `$CYTSN` and `$DATE` fields (pp. 13 to 15). This check requires all four. Run `python3 -B -m unittest tests.test_fcs_identity` for offline synthetic metadata checks, including the exact catalog mapping. No physical exports have been examined.
