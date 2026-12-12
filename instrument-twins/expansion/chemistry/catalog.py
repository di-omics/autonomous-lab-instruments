"""Exact models and primary-source interface evidence for analytical fixtures."""

import re


OCEAN = (
    "https://www.oceanoptics.com/wp-content/uploads/2024/10/"
    "HighSpeedAveragingMode_SNR-Tech-Note-rev2.2_March2023.pdf#page=16"
)
PALM = "https://dev.palmsens.com/wpf/latest/installation.html"
TA_THERMAL = "https://www.tainstruments.com/products/thermal-analysis/"
TA_RHEOLOGY = "https://www.tainstruments.com/products/rheology/"
TRIOS = "https://www.tainstruments.com/trios-software/"
WATERS = (
    "https://help.waters.com/content/dam/waters/en/support/releasenotes/"
    "2025/715009098/715009098v01.pdf#page=9"
)

OPERATIONS = {
    "optical_spectrum": "Check position and signal strength of a synthetic reference line",
    "potentiostat": "Check a single synthetic resistive dummy-load response",
    "dsc": "Check the position and area of a reference heat-flow transition",
    "tga": "Check a reference mass-loss step and its midpoint",
    "rheometer": "Check viscosity consistency against a synthetic Newtonian reference",
    "lc_chromatogram": "Check two peaks and the valley in a synthetic LC reference trace",
}


def profiles(manufacturer, models, family, source, api_url="", api_scope="", **extra):
    rows = []
    for model in models:
        slug = re.sub(r"[^a-z0-9]+", "-", f"{manufacturer} {model}".lower()).strip("-")
        rows.append({
            "id": slug, "manufacturer": manufacturer, "model": model,
            "family": family, "operation": OPERATIONS[family], "source_url": source,
            "api_status": "documented" if api_url else "unverified",
            "api_url": api_url, "api_scope": api_scope, **extra,
        })
    return rows


PROFILES = profiles(
    "Ocean Optics", ["HR2", "HR4", "HR6", "SR4", "SR6", "ST"], "optical_spectrum",
    OCEAN, OCEAN, "OceanDirect 1.30+ spectral acquisition; high speed averaging on FPGA 1.3.0+.",
)
PROFILES += profiles(
    "PalmSens", ["Nexus", "PalmSens4", "MultiPalmSens4", "EmStat4S", "EmStat4X", "EmStat4R",
                 "MultiEmStat4", "Sensit BT", "PalmSens3"],
    "potentiostat", PALM, PALM,
    "Vendor .NET device-control SDK. Match the listed model, required firmware and Windows driver.",
)

# Current REST support is specified by family; retain this as a lead, below
# the exact-model API evidence threshold used for this catalog.
for technique, models, source in (
    ("dsc", ["Discovery DSC 25", "Discovery DSC 250", "Discovery DSC 2500"], TA_THERMAL),
    ("tga", ["Discovery TGA 55", "Discovery TGA 550", "Discovery TGA 5500"], TA_THERMAL),
    ("rheometer", ["Discovery HR 10", "Discovery HR 20", "Discovery HR 30"], TA_RHEOLOGY),
):
    PROFILES += profiles(
        "TA Instruments", models, technique, source,
        api_scope="TRIOS advertises REST access for the Discovery family. Exact-model REST compatibility needs confirmation.",
        family_api_url=TRIOS,
    )

PROFILES += profiles(
    "Waters", ["Alliance iS HPLC System", "Alliance iS Bio HPLC System", "ACQUITY Premier System",
               "Arc Premier System", "ACQUITY Arc System", "Arc HPLC System", "ACQUITY Arc Bio System",
               "ACQUITY UPLC System"],
    "lc_chromatogram", WATERS,
    api_scope="Vendor CDS acquisition driver documented. External caller API unverified.",
    vendor_driver_url=WATERS,
    vendor_driver_scope="DP 2024 R1 analytical system support, including acquisition control under compatible CDS.",
)

UNVERIFIED_INTERFACE = "Exact-model programmable interface requires verification."
PROFILES += profiles(
    "SCIEX", ["ExionLC AD", "ExionLC AC", "ExionLC 100"], "lc_chromatogram",
    "https://sciex.com/content/dam/SCIEX/pdf/customer-docs/user-guide/exionlc-software-user-guide.pdf#page=4",
    api_scope=UNVERIFIED_INTERFACE,
)
PROFILES += profiles(
    "Shimadzu", ["LC-2070", "LC-2070C", "LC-2070C 3D"], "lc_chromatogram",
    "https://www.shimadzu.com/an/products/liquid-chromatography/hplcuhplc/i-series/spec.html",
    api_scope=UNVERIFIED_INTERFACE,
)
PROFILES += profiles(
    "Anton Paar", ["MCR 303", "MCR 503", "MCR 503 Power"], "rheometer",
    "https://www.anton-paar.com/us-en/products/details/modular-compact-rheometer/",
    api_scope=UNVERIFIED_INTERFACE,
)
PROFILES += profiles(
    "Ocean Optics", ["SR2"], "optical_spectrum", OCEAN, OCEAN,
    "OceanDirect 1.30+ spectral acquisition; high speed averaging on FPGA 1.3.0+.",
)

EXISTING_HALL = {
    "ocean-optics-sr2", "sciex-exionlc-ad", "shimadzu-lc-2070c", "anton-paar-mcr-503",
}
for profile in PROFILES:
    if profile["api_status"] == "documented":
        profile["api_kind"] = "instrument_control"
    if profile["family"] == "optical_spectrum":
        profile["local_adapter"] = "expansion.chemistry.oceandirect.read_pixel_spectrum"
        profile["local_adapter_scope"] = "One serial-checked SDK spectrum read. Tested with a fake opened device."
    if profile["id"] in EXISTING_HALL:
        profile["hall_id"] = profile["id"]
