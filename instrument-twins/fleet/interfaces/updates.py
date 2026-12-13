"""Exact-model evidence and leads checked after the original hall review.

Model names, vendor driver names, supported software versions and licensing are
summarized from the associated source. Only the named configurations inherit
a route. Generic and renamed product families stay explicit leads.
"""

from urllib.parse import quote

MOMENTUM = "https://apps.thermofisher.com/apps/lahr/LA_Online_Help_Resource/en-us/Content/Topics/Drivers/"


def momentum(path, name, scope, models, *, role="scheduler_driver"):
    url = MOMENTUM + quote(path, safe="/") + ".htm"
    return [(model, {"name": name, "role": role, "url": url, "scope": scope,
                     "access": "Public integration guide; licensed vendor runtime",
                     "license": "Commercial integration; see installed products' terms"})
            for model in models.split()]


CHECKED = []
CHECKED += momentum("Readers/DRVR VarioSkan LUX (SkanIt 6)", "Momentum SkanIt 6 driver",
                    "Session scheduling for Varioskan LUX with SkanIt 6.0.3 and matching firmware. "
                    "This driver excludes the Drug Discovery Edition.",
                    "thermo-fisher-scientific-varioskan-lux")
CHECKED += momentum("Readers/DRVR VarioSkan, MultiSkan (SkanIt 7)", "Momentum SkanIt 7 driver",
                    "Session scheduling through the SkanIt 7.0.0 automation server. "
                    "The source also identifies the Varioskan LUX software simulator.",
                    "thermo-fisher-scientific-varioskan-lux")
CHECKED += momentum("Readers/DRVR Opera, Phenix, Operetta", "Momentum Opera reader driver",
                    "Operetta CLS using the Harmony software and licensed RCI integration.",
                    "revvity-operetta-cls")
CHECKED += momentum("Readers/DRVR Opera, Phenix, Operetta", "Momentum Opera reader driver compatibility lead",
                    "EnVision Nexus appears in the device table, but the documented installation covers Opera and "
                    "Operetta variants. Obtain a Nexus-specific software and RCI compatibility statement.",
                    "revvity-envision-nexus", role="family_lead")
CHECKED += momentum("Readers/DRVR Gen5", "Momentum BioTek Gen5 reader driver",
                    "Exact model listed for the licensed Gen5 reader integration. Check the local Gen5 version.",
                    "agilent-biotek-cytation-1-cell-imaging-multi-mode-reader agilent-cytation-5 "
                    "agilent-biotek-cytation-7 agilent-cytation-c10 agilent-biotek-epoch agilent-biotek-epoch-2 "
                    "agilent-synergy-h1 agilent-biotek-synergy-htx agilent-biotek-synergy-neo2")
CHECKED += momentum("Imagers/DRVR Vi-CELL BLU", "Momentum Vi-CELL BLU driver",
                    "Instrument software and firmware 1.4.3, with JSON output.",
                    "beckman-coulter-vi-cell-blu")
CHECKED += momentum("Imagers/DRVR IN Cell 2000, 2500, 6500", "Momentum IN Cell Analyzer driver",
                    "The 6500HS is explicitly listed with IN Cell Analyzer 6500 version 7.4.",
                    "cytiva-in-cell-analyzer-6500hs")
CHECKED += momentum("Mass Spectrometer/DRVR rapifleX", "Momentum rapifleX driver",
                    "Uses the MPP2 COM interface supplied with MALDI PharmaPulse 2.0 through 2.2. "
                    "The guide limits its scope to that software's remote operations.",
                    "bruker-rapiflex-maldi-pharmapulse")
CHECKED += momentum("Cappers/DRVR LabElite DeCapper", "Momentum LabElite DeCapper driver",
                    "Lists barcode readout on firmware 1.0.10 with LabElite software.",
                    "hamilton-storage-labelite-decapper")
CHECKED += momentum("Dispensers/DRVR Echo", "Momentum Labcyte Echo driver",
                    "Exact model in the integration table with Echo Liquid Handler Software 2.4.5. "
                    "Verify the installed controller and software against the vendor compatibility list.",
                    "beckman-coulter-life-sciences-echo-550 beckman-coulter-life-sciences-echo-555 "
                    "beckman-coulter-life-sciences-echo-650 beckman-coulter-life-sciences-echo-655")
CHECKED += momentum("Readers/DRVR LabChip GX Touch", "Momentum LabChip GX Touch driver",
                    "Lists GX II Touch as compatible, with LabChip software 1.6+ and the automation dongle. "
                    "Request confirmation of certification for the installed unit.",
                    "revvity-labchip-gxii-touch")
CHECKED += momentum("Readers/DRVR FlexMAP3D", "Momentum FLEXMAP 3D driver",
                    "xPONENT 4.2.132 is listed for this automation integration.",
                    "luminex-flexmap-3d")
CHECKED += momentum("Readers/DRVR FLIPR Penta", "Momentum FLIPR Penta driver",
                    "The integration uses ScreenWorks and Remote Interface 1.3.",
                    "molecular-devices-flipr-penta")
CHECKED += momentum("Dispensers/DRVR Dragonfly Discovery", "Momentum Dragonfly Discovery driver",
                    "Lists Dragonfly Discovery software 2.5 for the named device.",
                    "spt-labtech-dragonfly-discovery")
CHECKED += momentum("Pipettors/DRVR Tempest", "Momentum Tempest driver",
                    "The documented integration uses Tempest Control Software 3.8.2.48.",
                    "formulatrix-tempest")
CHECKED += momentum("Readers/DRVR Octet", "Momentum Sartorius Octet driver",
                    "RH96 is identified with Octet BLI Discovery version 13.",
                    "sartorius-octet-rh96")
CHECKED += momentum("Imagers/DRVR ImageXpress", "Momentum ImageXpress family driver",
                    "Generic ImageXpress integration with specific older MetaXpress releases. "
                    "Confirm the imaging head and software before attributing this driver to this model.",
                    "molecular-devices-imagexpress-micro-4 molecular-devices-imagexpress-confocal-ht-ai "
                    "molecular-devices-imagexpress-micro-confocal", role="family_lead")
CHECKED += [
    ("keyence-bl-1300", dict(name="KEYENCE BL-1300 serial reading history", role="device_api",
      url="https://www.scribd.com/document/348424730/BL-1300-UM-374GB-GB-WW-1123-1",
      scope="Section 7-3 documents the NUM query and four returned reading-history counters.",
      transport="serial", access="Vendor manual mirror. Use a dedicated RS-232C connection on the installed unit.",
      license="Vendor command specification")),
    ("binder-kbf-240", dict(name="BINDER APT-COM 4 controller configuration", role="vendor_software",
      url="https://www.binder-world.com/uk-en/?cHash=1db883f50dddd2db15598d9ecae6653d&download_asset=29616&skip_asset_track=1#page=52",
      scope="The configuration guide identifies the KBF 240 E6. Obtain the installed controller revision, optional interface and its register manual.",
      access="Public vendor manual", license="Vendor software")),
    ("mimetas-organoteer", dict(name="OrganoTEER saved-data workflow", role="manual_export",
      url="https://www.rsc.org/suppdata/d0/lc/d0lc00770f/d0lc00770f1.pdf#page=2",
      scope="The published software images show save location and export. Obtain a native resistance export and a field dictionary.",
      access="Public supporting information", license="Vendor software")),
]

ALLOTROPY = "https://github.com/Benchling-Open-Source/allotropy/tree/99469e2fd092934173e1937026dbf921c985e6c9/src/allotropy/parsers/"
for _parser, _models in {
        "agilent_tapestation_analysis": "agilent-4150-tapestation agilent-4200-tapestation",
        "appbio_absolute_q": "thermo-fisher-scientific-quantstudio-absolute-q",
        "beckman_vi_cell_xr": "beckman-coulter-vi-cell-xr",
        "chemometec_nc_view": "chemometec-nucleocounter-nc-202",
        "chemometec_nucleoview": "chemometec-nucleocounter-nc-200",
        "luminex_intelliflex": "luminex-xmap-intelliflex",
        "methodical_mind": "meso-scale-diagnostics-meso-quickplex-sq-120mm",
        "msd_workbench": "meso-scale-diagnostics-meso-quickplex-sq-120",
        "qiacuity_dpcr": "qiagen-qiacuity",
        "revvity_matrix": "revvity-cellaca-mx revvity-cellometer-k2",
        "thermo_fisher_nanodrop_one": "thermo-fisher-scientific-nanodrop-one thermo-fisher-scientific-nanodrop-onec",
        "thermo_fisher_qubit4": "thermo-fisher-scientific-qubit-4-fluorometer"}.items():
    CHECKED += [(_model, {"name": "allotropy " + _parser, "role": "file_parser", "url": ALLOTROPY + _parser,
                          "scope": "Open parser for a result export from this instrument's software. No device control.",
                          "access": "Public source. The owner exports the result file.", "license": "MIT"})
                for _model in _models.split()]
