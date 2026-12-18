# SiLA 2 connector identity

[Code](../drivers/readbacks/sila_service.py) · [Tests](../tests/test_sila_service.py) · [Service metadata contract](https://sila2.gitlab.io/sila_python/content/api/client/silaservice_client.html)

A host can compare a preselected service with an independent record of its
UUID, server type, server software version and exact set of advertised features.
Each check reads four standard SiLAService properties and rechecks the UUID
at the end. No command, subscription, server discovery or connection setup
is included. The service can also represent a simulator.

| Hall entry | Conditional binding |
| --- | --- |
| Agilent Microplate Labeler | [V-Code](https://sila-standard.com/sila_device/v-code-labeler/) only, with the [listed SiLA 2 connector](https://sila-standard.com/sila_version/sila-2-1-1/). No reliance on the separate ActiveX last-error value. |
| SBS 300 R Robotic | [UniteLabs Hettich connector](https://unitelabs.io/hub/hettich-sbs-300/) for the Generation 2 C-control family, including the refrigerated 300 R. |
| Cytomat 2 C_50 | [UniteLabs Cytomat 2 connector](https://unitelabs.io/hub/thermo-cytomat-2/). Family listing only. The host must verify the C_50 variant on the installation independently. |
| MPS-Z Automated | [Kuhner brochure, pp. 3 and 7](https://kuhner.com/wAssets/docs/download/Maschinendokumentation/KHA_Broschuere_MPS-Z-Automated.pdf#page=7). The host must confirm one exclusive child with the MPS-Z Automated order label 109682. |

The Kuhner entry accepts only an installation with a dedicated SiLA 2
service for that one child. The brochure documents the interface and the
child role. It does not document any deployed service UUID, routing or
vendor feature identifiers. Supply the independently verified order label
as text in `exclusive_child_order`. A parent alone, a multi-child service, an
unknown mapping or the separate MPS-ZC model does not qualify. No raw
TCP connection or control function is used.

The host supplies an already initialized [SiLA Python 0.14.0](https://pypi.org/project/sila2/0.14.0/)
client on a trusted, exclusive connection with a finite response limit and
no retries. The installed mapping must be confirmed independently. The
comparison requires an exact type, version and complete feature list,
including at least one non-core feature. Reordering is harmless. Missing,
new, duplicated or renamed features are rejected. Each of the five unary
metadata calls has a one-second deadline. The host also bounds the whole
operation and retires any uncertain connection. No service addresses,
feature names or UUIDs are returned.

Software version refers to the connector. No instrument firmware, module,
cooling, positioning, readiness or physical operation is verified. A stable
service ID cannot prove that the unit behind it stayed connected or even
exists. Simulated profiles use invented IDs and features. No supported
versions or feature names are inferred for a vendor installation.

Run `python3 -B -m unittest tests.test_sila_service -v`. With the optional
pinned package, the last check additionally exercises real generated
getters and protobuf conversion through a fake channel without sockets.
