"""Exact hall identities, reference-plate read modes and independently identified control routes."""

AG = "https://www.agilent.com/cs/library/"
SPECS = AG + "specifications/public/"
GEN5 = (
    "https://automation.help.agilent.com/AutomationSolutionsKB14/BioTek%20devices/DDList_vw14.1.html",
    "Agilent lists this exact reader for its BioTek Gen5 device driver in VWorks 14.1 or later.",
)
TECAN = "https://www.tecan.com/hubfs/HubDB/Te-DocDB/pdf/BR_QCTools_IQOQ_395415_V4-0.pdf#page=3"
BMG = "https://www.bmglabtech.com/en/absorbance-microplate-reader/"
BMG_CONTROL = (
    "https://www.bmglabtech.com/en/workflow-automation/",
    "BMG documents programmatic control through its reader software; confirm the locally installed interface.",
)
BYONOYAUTO = "https://byonoy.com/products/absorbance-96-automate-microplate-reader"
MD = "https://www.moleculardevices.com/sites/default/files/en/assets/"
MD_PLATE = MD + "data-sheets/br/spectratest-validation-packages.pdf#page=3"
SOFTMAX = (
    "https://github.com/GormleyLab/Spectramax/blob/7940d4064663d576cbe8b1200e529f3acc1ef924/spectramax_API.md?plain=1#L4280",
    "SoftMax Pro Automation API SetReader lists this reader; reader operation depends on the installed software.",
)
THERMO = "https://www.thermofisher.com/TFS-Assets/BID/brochures/guide-microplate-readers.pdf#page=2"


def _group(maker, prefix, entries):
    out = []
    for suffix, model, source, route in entries:
        control_url, scope = route or ("", "Exact-model external control was not independently verified in this panel.")
        key = prefix + suffix
        out.append({
            "id": key, "hall_id": key, "manufacturer": maker, "model": model,
            "family": "plate_absorbance_qc", "operation": "Qualify one matched 96-well synthetic absorbance reference export.",
            "source_url": source, "api_status": "documented" if route else "unverified",
            "api_url": control_url, "api_scope": scope,
            **({"api_kind": "instrument_control"} if route else {}),
        })
    return out


PROFILES = _group("Agilent BioTek", "agilent-", [
    ("biotek-cytation-1-cell-imaging-multi-mode-reader", "Cytation 1 Cell Imaging Multi-Mode Reader", AG + "Support/Documents/Sales/biotek-ds-cytation1-cell-imaging-multimode-reader-5994-2794EN.pdf", GEN5),
    ("cytation-5", "Cytation 5", AG + "Support/Documents/Sales/Agilent_BioTek_Cytation_5_brochure-final.pdf", GEN5),
    ("biotek-cytation-7", "Cytation 7", SPECS + "Cytation-7-technical-details-5994-3579EN-agilent.pdf", GEN5),
    ("cytation-c10", "Cytation C10", SPECS + "Cytation-C10-technical-details-5994-3589EN-agilent.pdf", None),
    ("synergy-h1", "Synergy H1", SPECS + "Synergy-H1-technical-details-5994-3583EN-agilent.pdf", GEN5),
    ("synergy-ht", "Synergy HT", AG + "applications/peptide-and-amino-acid-quantification-5994-2667EN-agilent.pdf#page=8",
     ("https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/agilent/biotek/synergy_ht.py", "PyLabRobot publishes a Synergy HT reader implementation.")),
    ("biotek-synergy-htx", "Synergy HTX", SPECS + "Synergy-HTX-technical-details-5994-5369EN-agilent.pdf", None),
    ("biotek-synergy-neo2", "Synergy Neo2", SPECS + "Synergy-Neo2-technical-details-5994-3578EN-agilent.pdf", GEN5),
    ("biotek-synergy-lx", "Synergy LX", SPECS + "Synergy-LX-technical-details-5994-5370EN-agilent.pdf", None),
    ("biotek-epoch", "Epoch", AG + "Support/Documents/Sales/biotek-product-catalog.pdf#page=46",
     ("https://github.com/gabo-ing/epoch-biotek-open/blob/50ef1be38192fb2bde52dd604f39c7bc69613c9e/epoch_open/reader.py#L152", "Open implementation of the Epoch serial reader.")),
    ("biotek-epoch-2", "Epoch 2", SPECS + "Epoch-2-technical-details-5994-5374EN-agilent.pdf", GEN5),
    ("powerwave-x", "PowerWave X", "https://manualzilla.com/doc/5798805/powerwavex-operator-s-manual---bio-tek", None),
])

PROFILES += _group("Tecan", "tecan-", [
    ("infinite-200-pro", "Infinite 200 PRO", TECAN, None),
    ("infinite-f200-pro", "Infinite F200 PRO",
     "https://www.tecan.com/hubfs/Knowledgebase/Manuals/Infinite%20200%20PRO/30125943_IFU_Infinite200-PRO_V1_5_English.pdf#page=109",
     ("https://github.com/kaisei0316/tecan-infinite-connector/blob/30ab72f27503a47809c2f1e8c38f0131d54c7d8c/README.md", "SiLA 2 connector tested with F200 PRO drawer and fluorescence. Its author reports the experimental absorbance read failed on the tested configuration.")),
    ("infinite-m1000-pro", "Infinite M1000 Pro", TECAN, None),
    ("spark-20m", "Spark 20M", TECAN, None),
])

PROFILES += _group("BMG LABTECH", "bmg-labtech-", [
    ("clariostar", "CLARIOstar", "https://www.bmglabtech.com/en/evaluation-plate/", None),
    ("clariostar-plus", "CLARIOstar Plus", BMG, BMG_CONTROL),
    ("vantastar", "VANTAstar", BMG, BMG_CONTROL),
    ("pherastar-fsx", "PHERAstar FSX", BMG, BMG_CONTROL),
    ("fluostar-omega", "FLUOstar Omega", BMG, BMG_CONTROL),
    ("spectrostar-nano", "SPECTROstar Nano", BMG, BMG_CONTROL),
])

PROFILES += _group("Molecular Devices", "molecular-devices-", [
    ("spectramax-plus-384", "SpectraMax Plus 384", MD_PLATE, SOFTMAX),
    ("spectramax-m5e", "SpectraMax M5e", MD_PLATE, SOFTMAX),
    ("spectramax-i3x", "SpectraMax i3x", MD_PLATE, SOFTMAX),
    ("spectramax-id3", "SpectraMax iD3", MD_PLATE, None),
    ("spectramax-abs-plus", "SpectraMax ABS Plus", MD_PLATE, None),
    ("flexstation-3", "FlexStation 3", MD_PLATE, SOFTMAX),
    ("filtermax-f5", "FilterMax F5", MD + "user-guide/br/filtermax-user-guide-5016208e.pdf#page=41", SOFTMAX),
    ("spectramax-paradigm", "SpectraMax Paradigm", MD + "data-sheets/br/absorbance-spectramax-detection-cartridges.pdf#page=2", SOFTMAX),
])

PROFILES += _group("Byonoy", "byonoy-", [
    ("absorbance-96", "Absorbance 96", "https://byonoy.com/products/absorbance-96-microplate-reader",
     ("https://github.com/byonoy-dne/abs96serial/blob/52524a52bcf64679b15f14f7bf8f8394acc2e1cd/Readme.md", "Byonoy serial communication protocol for the Absorbance 96.")),
    ("absorbance-96-automate", "Absorbance 96 Automate", BYONOYAUTO,
     (BYONOYAUTO, "Manufacturer offers a hardware SDK and Python wrapper for the Automate.")),
])

PROFILES += _group("Thermo Fisher Scientific", "thermo-fisher-scientific-", [
    ("varioskan-alf", "Varioskan ALF", THERMO, None), ("varioskan-lux", "Varioskan LUX", THERMO, None),
])
PROFILES += _group("Revvity", "revvity-", [
    ("envision-2105", "EnVision 2105", "https://www.revvity.com/product/envision-xcite-plate-reader-2105-0020", None),
    ("envision-nexus", "EnVision Nexus", "https://resources.revvity.com/pdfs/tch-mmd-envision-nexus-filter-list.pdf#page=3", None),
    ("ensight", "EnSight", "https://biotechnologia.pl/uploads/biotechnologia/product/characteristic/689396/EnSight_SPC.pdf#page=3", None),
])
