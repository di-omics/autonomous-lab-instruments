"""Check a redacted JSON projection. No file access, device access or data interpretation."""

import json
import re
from uuid import UUID

from core import ProtocolError
from .archive_identity import _serial
from .device_metadata import Route
from .tempo_identity import _invalid, _unique

T200 = "cytiva-biacore-t200"
SIGHT = "revvity-ensight"
VISION = "revvity-envision-2105"
LUX = "thermo-fisher-scientific-varioskan-lux"
XENIUM = "10x-genomics-xenium-analyzer"
MODELS = {T200: "Biacore T200", SIGHT: "EnSight", VISION: "EnVision 2105",
          LUX: "Varioskan LUX", XENIUM: "Xenium Analyzer"}
_ASM = ("https://github.com/Benchling-Open-Source/allotropy/blob/"
        "c33d5d0fb92c5198e80baa14877bb47245a7b679/src/allotropy/parsers/")
_META = {
    T200: ("BiacoreT200", "cytiva_biacore_t200_control", "cytiva_biacore_t200_control", "0.1.143",
           {"2.0.1": "Biacore T200 Control Software"}),
    SIGHT: ("EnSight", "revvity_kaleido", "revvity_kaleido", "0.1.143",
            dict.fromkeys(("2.0.3058.126", "3.0.3067.117", "3.5.3082.227"), "Kaleido")),
    LUX: ("Varioskan LUX", "thermo_skanit", "thermo_fisher_scientific_skanit", "0.1.143",
          {"7.0.0.50": "SkanIt Software 7.0 RE for Microplate Readers RE",
           "7.0.2.5": "SkanIt Software 7.0.2 RE for Microplate Readers RE"}),
    VISION: ("EnVision", "perkin_elmer_envision", "perkinelmer_envision", "0.1.152",
             dict.fromkeys(("1.14.3049.1642", "1.14.3049.1193", "1.13.3009.1409"), "EnVision Workstation")),
}
_XOA = ("https://www.10xgenomics.com/support/software/xenium-onboard-analysis/1.9/"
        "analysis/outputs/xoa-output-understanding-outputs")


def _require(hall_id, confirmed, model, allowed):
    if (type(hall_id) is not str or hall_id not in allowed or type(confirmed) is not str
            or confirmed != hall_id or type(model) is not str or model != MODELS[hall_id]):
        raise ValueError("confirm the instrument and expected archive profile")


def _compare(payload, expected):
    if type(payload) is not bytes or not 0 < len(payload) <= 4096:
        raise ProtocolError("need one bounded metadata projection")
    try:
        doc = json.loads(payload.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_invalid)
    except (ValueError, RecursionError):
        raise ProtocolError("malformed or ambiguous metadata") from None
    if doc != expected:
        raise ProtocolError("missing, unexpected or mismatched metadata")


def read_asm(payload, *, hall_id, host_confirmed_hall_id, expected_model, expected_unit, expected_software):
    """Compare device and data system fields from a single Allotrope Simple Model document."""
    _require(hall_id, host_confirmed_hall_id, expected_model, _META)
    _serial(expected_unit)
    exported, _, converter, revision, versions = _META[hall_id]
    if type(expected_software) is not str or expected_software not in versions:
        raise ValueError("unreviewed archive software version")
    header = ("binding affinity analyzer" if hall_id == T200 else "plate reader") + " aggregate document"
    unit_field = "device identifier" if hall_id == T200 else "equipment serial number"
    expected = {header: {
        "device system document": {"model number": exported, unit_field: expected_unit},
        "data system document": {"software name": versions[expected_software],
                                 "software version": expected_software,
                                 "ASM converter name": "allotropy_" + converter,
                                 "ASM converter version": revision},
    }}
    _compare(payload, expected)
    return dict(hall_id=hall_id, identity_source="host_and_asm", unit_reference_match=True,
                software_reference_match=True, exact_variant_in_file=hall_id != VISION,
                hardware_verified=False, freshness_verified=False)


def _uuid(value):
    if type(value) is not str or not re.fullmatch(r"[0-9a-f-]{36}", value):
        return False
    try:
        uid = UUID(value)
    except ValueError:
        return False
    return uid.int not in (0, 2**128 - 1) and str(uid) == value


def read_xenium(payload, *, hall_id, host_confirmed_hall_id, expected_model, expected_serial,
                expected_instrument_version, expected_analysis_version, experiment_uuid, analysis_uuid,
                calibration_uuid):
    """Compare the selected manifest keys only. Archive versions cannot update a controller pin."""
    _require(hall_id, host_confirmed_hall_id, expected_model, (XENIUM,))
    _serial(expected_serial)
    ids = (experiment_uuid, analysis_uuid, calibration_uuid)
    if (not all(map(_uuid, ids)) or len(set(ids)) != 3 or not all(
            type(v) is str and re.fullmatch(r"[0-9]{1,6}(?:\.[0-9]{1,6}){1,4}", v) and v.strip("0.")
            for v in (expected_instrument_version, expected_analysis_version))):
        raise ValueError("confirm distinct UUIDs and both version strings")
    _compare(payload, dict(instrument_sn=expected_serial, instrument_sw_version=expected_instrument_version,
                           analysis_sw_version=expected_analysis_version, experiment_uuid=experiment_uuid,
                           analysis_uuid=analysis_uuid, calibration_uuid=calibration_uuid))
    return dict(hall_id=hall_id, identity_source="host_and_manifest", serial_match=True,
                version_pair_match=True, archive_ids_match=True, hardware_verified=False, freshness_verified=False)


ROUTES = {
    key: Route("export_identity", read_asm,
               "Archived ASM unit and software metadata only. " +
               ("The EnVision family label cannot establish 2105. Require a separate serial-to-model record."
                if key == VISION else "Match the model, unit and converter profile."),
               _ASM + group + "/" + ("kaleido" if key == SIGHT else group) + "_structure.py",
               "Compare a redacted export with the inventory and independently recorded conversion history.")
    for key, (_, group, _, _, _) in _META.items()
}
ROUTES[XENIUM] = Route("export_identity", read_xenium,
                       "Xenium Analyzer manifest metadata only. Check the two version fields and three UUIDs.",
                       _XOA, "Match the archive to the instrument inventory and independent analysis and calibration IDs.")
