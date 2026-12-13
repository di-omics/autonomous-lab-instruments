"""Match a saved MetaXpress HTD plate description to an independent record."""

import csv
import re
from uuid import UUID

from core import ProtocolError


MODELS = {
    "molecular-devices-imagexpress-confocal-ht-ai": "ImageXpress Confocal HT.ai",
    "molecular-devices-imagexpress-micro-4": "ImageXpress Micro 4",
    "molecular-devices-imagexpress-micro-confocal": "ImageXpress Micro Confocal",
    "molecular-devices-imagexpress-nano": "ImageXpress Nano",
}
LIMIT = 65536
_LAYOUTS = {96: (12, 8), 384: (24, 16)}
_MISC = {"Description", "PlateType", "TimePoints", "Sites", "XSites", "YSites",
         "Waves", "NWavelengths", "ZSeries", "ZSteps", "ZProjection"}


def _uuid(value):
    return (type(value) is str and
            re.fullmatch(r"[A-Fa-f0-9]{8}(?:-[A-Fa-f0-9]{4}){3}-[A-Fa-f0-9]{12}", value)
            and 0 < UUID(value).int < (1 << 128) - 1)


def _header(data):
    if type(data) is not bytes or not 1 <= len(data) <= LIMIT or not data.isascii():
        raise ProtocolError("expected a bounded ASCII HTD header")
    lines = data.decode("ascii").replace("\r\n", "\n").removesuffix("\n").split("\n")
    if (len(lines) > 256 or lines[0] != '"HTSInfoFile", Version 1.0'
            or lines[-1] != '"EndFile"'):
        raise ProtocolError("expected one complete HTSInfoFile 1.0")
    fields = {}
    for line in lines[1:-1]:
        if not line.isprintable() or len(line) > 4096 or not re.match(r'^"[A-Za-z0-9]+",', line):
            raise ProtocolError("invalid HTD row")
        try:
            key, *values = next(csv.reader([line], skipinitialspace=True, strict=True))
        except csv.Error:
            raise ProtocolError("invalid HTD quoting") from None
        if key in fields or not (key in _MISC or key in {"XWells", "YWells", "UniquePlateIdentifier"}
                                 or re.fullmatch(r"(WellsSelection|SiteSelection|WaveName|WaveCollect)[1-9][0-9]?", key)):
            raise ProtocolError("duplicate or unsupported HTD field")
        fields[key] = values
    return fields


def read_identity(data: bytes, *, hall_id, host_confirmed_hall_id, expected_plate_id,
                  expected_capacity, expected_wells):
    """Check the declared well map only. The model comes exclusively from the host."""
    if (type(hall_id) is not str or hall_id not in MODELS or type(host_confirmed_hall_id) is not str
            or host_confirmed_hall_id != hall_id):
        raise ValueError("confirm the exact ImageXpress model on the host")
    if not _uuid(expected_plate_id) or type(expected_capacity) is not int or expected_capacity not in _LAYOUTS:
        raise ValueError("supply the independent plate UUID and capacity")
    width, height = _LAYOUTS[expected_capacity]
    if (type(expected_wells) not in (tuple, list, set, frozenset) or not 1 <= len(expected_wells) <= expected_capacity
            or any(type(w) is not str or not re.fullmatch("[A-P][0-9]{2}", w)
                   or ord(w[0]) - 65 >= height or not 1 <= int(w[1:]) <= width for w in expected_wells)
            or len(set(expected_wells)) != len(expected_wells)):
        raise ValueError("supply independent, distinct well IDs in the selected plate layout")

    fields = _header(data)
    plate = fields.get("UniquePlateIdentifier", [])
    if len(plate) != 1 or not _uuid(plate[0]) or UUID(plate[0]) != UUID(expected_plate_id):
        raise ProtocolError("missing or unexpected HTD plate UUID")
    if fields.get("XWells") != [str(width)] or fields.get("YWells") != [str(height)]:
        raise ProtocolError("HTD geometry does not match the reference")
    rows = [f"WellsSelection{i+1}" for i in range(height)]
    if {k for k in fields if k.startswith("WellsSelection")} != set(rows):
        raise ProtocolError("inconsistent HTD row coverage")
    declared = set()
    for i, name in enumerate(rows):
        flags = fields[name]
        if len(flags) != width or any(value not in ("TRUE", "FALSE") for value in flags):
            raise ProtocolError("invalid HTD selection row")
        declared.update(f"{chr(65+i)}{j+1:02}" for j, flag in enumerate(flags) if flag == "TRUE")
    if declared != set(expected_wells):
        raise ProtocolError("HTD selection does not match the independent reference")
    return {"hall_id": hall_id, "identity_source": "host", "hardware_verified": False,
            "model_in_export": False, "format": "MetaXpress HTD 1.0", "plate_id_match": True,
            "capacity": expected_capacity, "selected_wells": len(declared), "selection_match": True}
