"""Manufacturer references and the single synthetic QC operation mapped to each model."""

BRUKER = "https://www.bruker.com/en/products-and-solutions/fluorescence-microscopy/light-sheet-microscopes/"
ZEISS = "https://www.zeiss.com/microscopy/us/products/light-microscopes/light-sheet-microscopes/"
LUXENDO_API = "https://github.com/Luxendo/luxendo-api/blob/2e9a03cf9b2052c0ed510aaadcd1178a60b8e613/README.md"
IVIS = "https://www.revvity.com/product/ivis-spectrumct-2-imaging-system-cls158737"
OMNI = "https://www.axionbiosystems.com/sites/default/files/resources/Axion%20Bio%20-%20Brochure%20-%20Omni.pdf#page=6"
LUX3 = "https://www.axionbiosystems.com/products/imaging/lux"
VEVO = "https://www.visualsonics.com/sites/default/files/53188-04%20Vevo%20F2%20User%20Manual%201.0.pdf#page=16"

OPERATIONS = {
    "light_sheet_stack": "Check plane order, grid contrast and lateral shadowing on a synthetic stack.",
    "planar_optical_image": "Check the background-corrected contrast, clipping and location of an optical reference spot.",
    "ultrasound_cine": "Check echo coverage and interframe displacement in a synthetic B-mode cine.",
    "brightfield_time_lapse": "Check timestamps, edge contrast and centering in a transmitted-light time series.",
}


def _profile(manufacturer, model, family, source, api=False, existing=False):
    prefix = manufacturer.lower().replace(" ", "-")
    ident = model.lower().replace(" ", "-").replace(".", "-")
    return {
        "id": f"{prefix}-{ident}",
        "manufacturer": manufacturer,
        "model": model,
        "family": family,
        "operation": OPERATIONS[family],
        "source_url": source,
        **({"hall_id": f"{prefix}-{ident}"} if existing else {}),
        **({"local_adapter": "expansion.imaging.luxendo.decode_capabilities"} if model == "MuVi SPIM" else {}),
        **({"api_kind": "instrument_control"} if api else {}),
        "api_status": "documented" if api else "unverified",
        "api_url": LUXENDO_API if api else "",
        "api_scope": (
            "Luxendo JSON-over-MQTT interface for microscope state and control. "
            "Commands vary by installed configuration."
            if api else "Exact-model programmatic control is unverified."
        ),
    }


PROFILES = [
    _profile("Bruker", name, "light_sheet_stack", BRUKER + page + ".html", api=True)
    for name, page in [
        ("MuVi SPIM", "muvi-spim-family"),
        ("Papilio5D", "papilio5d"),
        ("TruLive3D Imager", "trulive3d-imager"),
        ("InVi SPIM Lattice Pro", "invi-spim-lattice-pro"),
        ("LCS SPIM", "lcs-spim"),
    ]
] + [
    _profile("ZEISS", "Lightsheet 7", "light_sheet_stack", ZEISS + "lightsheet-7.html"),
    _profile("ZEISS", "Lattice Lightsheet 7", "light_sheet_stack", ZEISS + "lattice-lightsheet-7.html"),
]

# The product comparison at this URL identifies each of these marketed systems
# and explicitly identifies planar fluorescence as a supported mode for each.
PROFILES += [
    _profile("Revvity", "IVIS " + model, "planar_optical_image", IVIS)
    for model in ("Lumina III", "Lumina LT", "Lumina XRMS", "Lumina S5", "Lumina X5", "SpectrumCT 2")
]
PROFILES += [
    _profile("Revvity", "IVIS Spectrum", "planar_optical_image",
             "https://resources.revvity.com/pdfs/prd-advanced-pre-clinical-optical-imaging-ivis-spectrum.pdf", existing=True),
    _profile("FUJIFILM VisualSonics", "Vevo 3100", "ultrasound_cine",
             "https://www.visualsonics.com/sites/default/files/51125-10%20Vevo%20LAB%20User%20Manual%201.1.pdf#page=181", existing=True),
    _profile("MediLumine", "PRISM BIO-BOX", "planar_optical_image", "https://medilumine.com/product/prism-bio-box"),
    _profile("MediLumine", "PRISM SWIR", "planar_optical_image", "https://medilumine.com/product/prism-in-vivo-swir-imaging-system"),
    _profile("Revvity", "Vega", "ultrasound_cine", "https://www.revvity.com/product/vega-preclinical-ultrasound-imaging-d5240000"),
    _profile("FUJIFILM VisualSonics", "Vevo F2 LT", "ultrasound_cine", VEVO),
    _profile("Curiosis", "Celloger Pro", "brightfield_time_lapse", "https://curiosis.com/sub/products/view.asp?p_idx=10"),
    _profile("Curiosis", "Celloger Mini Plus", "brightfield_time_lapse", "https://www.curiosis.com/sub/products/view.asp?p_idx=3"),
]
PROFILES += [
    _profile("Axion BioSystems", name, "brightfield_time_lapse", source)
    for name, source in [
        ("Omni BR", OMNI), ("Omni FL", OMNI), ("Omni Pro 12", OMNI),
        ("Lux3 BR", LUX3), ("Lux3 FL", LUX3),
    ]
]

# Two detection views are explicitly available on these configurations.
# Other profiles exercise one detection view even when optional modes exist.
MULTI_VIEW = {"bruker-muvi-spim", "bruker-papilio5d"}

PROFILES += [
    _profile("Molecular Devices", "CellXpress.ai", "brightfield_time_lapse",
             "https://www.moleculardevices.com/en/assets/app-note/dd/3d-biology/cellxpress-ai-for-patient-derived-crc-organoid-expansion-monitoring"),
    _profile("Molecular Devices", "ImageXpress Confocal HT.ai", "brightfield_time_lapse",
             "https://www.moleculardevices.com/sites/default/files/en/assets/user-guide/dd/img/imagexpress-confocal-ht-ai-user-guide-5084773d.pdf#page=173", existing=True),
]
