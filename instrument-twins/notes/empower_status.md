# Empower acquisition status

Fifteen systems share one conditional comparison. The host must independently
bind a catalog model and physical installation to the correct Empower node and
system. Confirm installed driver pack, access, API version, status field name
and expected text at the host. These are inputs, never learned from the reply.

The adapter uses a caller-owned synchronous HTTPX client with a pinned HTTPS
base URL ending in a slash, certificate checks, an existing session in its
headers and a fixed `api-version`. Use a direct client without custom request
hooks, caches, retries or credential refresh. It sends one status GET. There
is no discovery, login, acquisition, firmware update or automatic retry.
It requires a single uncompressed JSON response up to 64 KiB. A new API version
or an unexpected name, value, duplicate or identity conflict stops comparison.

The status endpoint does not guarantee an echoed system identity or a fresh
sensor observation. Any supplied node, system and version echoes must agree.
A match means the server reported the expected field for the requested system.
It cannot certify hardware readiness, physical configuration or firmware.
The tests use fictional field names and values. No vendor response was captured.

[Waters Driver Pack 2024 R1, supported systems](https://help.waters.com/content/dam/waters/en/support/releasenotes/2025/715009098/715009098v01.pdf#page=9)
covers ACQUITY Arc, Arc Bio, Premier and UPLC, Alliance iS HPLC and iS Bio HPLC,
Arc HPLC and Arc Premier. This is a system-level route. Standalone detectors and
other configurations do not inherit it.

The seven other mappings require the relevant third-party integration and a
status field actually exposed by the host. Listed software compatibility alone
does not establish an available field or an installed license.

| System | Required integration evidence |
| --- | --- |
| Agilent 1260 Infinity II LC | [ICF with Empower 3](https://www.agilent.com/cs/library/brochures/br-instrument-control-framework-icf-5994-4042EN-agilent.pdf#page=3) |
| Agilent 7100 CE | [G7100A only, with a supported ICF version](https://support.waters.com/KB_Inf/Other/WKB50533_Is_Agilent_CE_supported_in_Empower_3) |
| Shimadzu LC-2070, LC-2070C, LC-2070C 3D | [i-Series LC driver for Empower](https://www.shimadzu.com/an/products/liquid-chromatography/hplc-software/shimadzu-lc-driver-for-waters-empower/spec.html) |
| Shimadzu Nexis GC-2030 | [GC driver for Empower](https://www.shimadzu.com/an/products/gas-chromatography/gc-software/shimadzu-gc-driver-ver-3-for-waters-empower/spec.html) |
| Thermo Vanquish Horizon UHPLC | [SII driver for Empower](https://assets.thermofisher.com/TFS-Assets/CMD/Reference-Materials/wp-72749-lc-vanquish-ultimate-empower-cds-control-wp72749-en.pdf#page=2) |

[Status contract](https://github.com/novonordisk-research/OptiHPLCHandler/blob/8fe201fba2e71dea42d42ea88089bc8f95e5505b/src/OptiHPLCHandler/empower_handler.py#L533-L539)
and [versioned response field](https://github.com/novonordisk-research/OptiHPLCHandler/blob/8fe201fba2e71dea42d42ea88089bc8f95e5505b/src/OptiHPLCHandler/empower_api_core.py#L141-L147)
define the request and version-specific list. The binding examines rows before
dictionary conversion to preserve duplicate evidence.
