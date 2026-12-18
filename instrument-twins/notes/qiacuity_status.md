# QIAcuity Suite heartbeat

[QIAGEN Software Suite API 3.2.0.0, section 12.12, pages 47 and 48](https://www.qiagen.com/gf/resources/download.aspx?id=776ccf69-bf90-44c8-9c95-c7d60d06f3a1&lang=en#page=47)
documents a read-only registry listing. The example uses the type P4. Only this
variant is covered. The operator must independently confirm the Suite version,
installation, identifier, registered name and type. These inputs are not learned
from a reply. An existing authenticated HTTPS session must be exclusively
approved for the registry. Confirm transport support with the host.

There is one GET and no follow-up calls. The registry can return other instruments
and drawer information. The reader ignores drawer contents, checks unique IDs
and returns only the selected registration's reported online flag. Missing or
ambiguous identity and non-boolean reports fail closed. An explicit false is a
valid offline observation. The flag reflects a heartbeat seen by the Suite,
which does not verify the hardware, the age of this particular response or
readiness for work.

Select the metadata reader with `registry.readback("qiagen-qiacuity")`. For an
existing host CSV, explicitly select `registry.export("qiagen-qiacuity")` or
the original [result table reader](result_tables.md). There is no automatic
fallback from a failed request to an export. Only the primary route is counted.

The tests use invented records and an optional HTTPX MockTransport. They do
not authenticate to the Suite or establish support for an installed unit.
