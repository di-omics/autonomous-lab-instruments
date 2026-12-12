"""Check a cytometer identity in existing FCS 3.1 metadata, never event records."""

import hashlib
import re
from datetime import datetime

from ._identifiers import identified
from core import ProtocolError


MODELS = {
    "agilent-novocyte-advanteon": "NovoCyte Advanteon",
    "agilent-novocyte-opteon": "NovoCyte Opteon",
    "agilent-novocyte-penteon": "NovoCyte Penteon",
    "agilent-novocyte-quanteon": "NovoCyte Quanteon",
    "bd-biosciences-facsaria-fusion": "FACSAria Fusion",
    "bd-biosciences-facscanto-ii": "FACSCanto II",
    "bd-biosciences-facscelesta": "FACSCelesta",
    "bd-biosciences-facslyric": "FACSLyric",
    "bd-biosciences-facsmelody": "FACSMelody",
    "bd-biosciences-facsymphony-a1": "FACSymphony A1",
    "beckman-coulter-cytoflex-lx": "CytoFLEX LX",
    "beckman-coulter-cytoflex-s": "CytoFLEX S",
    "bio-rad-ze5-cell-analyzer": "ZE5 Cell Analyzer",
    "cytek-biosciences-aurora": "Aurora",
    "luminex-flexmap-3d": "FLEXMAP 3D",
    "sartorius-ique-3": "iQue 3",
    "sartorius-ique-5": "iQue 5",
    "sartorius-ique-screener-plus": "iQue Screener PLUS",
    "thermo-fisher-scientific-attune-nxt-flow-cytometer": "Attune NxT Flow Cytometer",
}
_MONTHS = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()


def _tokens(text):
    # A doubled delimiter inside a field represents a literal delimiter.
    delim = text[0]
    pos = 1
    while pos < len(text):
        start = pos
        parts = []
        while True:
            end = text.find(delim, start)
            if end <= start and not (end == start and parts):
                raise ProtocolError("empty or unterminated FCS field")
            parts.append(text[start:end])
            pos = end + 1
            if not text.startswith(delim, pos):
                break
            start = pos + 1
        yield delim.join(parts)


def _fields(header, text):
    if (not isinstance(header, bytes) or len(header) != 58 or header[:10] != b"FCS3.1    "
            or not isinstance(text, bytes) or not 1 <= len(text) <= 1024 * 1024):
        raise ProtocolError("supply just the fixed FCS 3.1 HEADER and bounded primary TEXT")
    offsets = [header[i:i+8] for i in range(10, 58, 8)]
    if offsets[-2:] == [b" " * 8] * 2:
        offsets[-2:] = [b"       0"] * 2
    if not all(re.fullmatch(rb" *[0-9]+", s) for s in offsets):
        raise ProtocolError("invalid FCS header offset")
    start, end, data, data_end, analysis, analysis_end = map(int, offsets)
    if (start < 58 or end - start + 1 != len(text) or not 1 <= text[0] <= 126
            or any((a, b) != (0, 0) and not end < a <= b
                   for a, b in ((data, data_end), (analysis, analysis_end)))):
        raise ProtocolError("invalid primary TEXT bounds, segment ordering or delimiter")
    try:
        tokens = _tokens(text.decode("utf-8"))
        fields = {}
        for name in tokens:
            value = next(tokens, None)
            if (value is None or not re.fullmatch(r"[ -~]+", name) or name != name.strip()
                    or name.upper() in fields):
                raise ProtocolError("invalid, duplicate or unpaired FCS keyword")
            fields[name.upper()] = value
    except UnicodeDecodeError as exc:
        raise ProtocolError("invalid UTF-8 in FCS TEXT") from exc
    if any(not re.fullmatch("0+", fields.get(key, ""))
           for key in ("$BEGINSTEXT", "$ENDSTEXT", "$NEXTDATA")):
        raise ProtocolError("require a single data set without supplemental TEXT")
    return fields


def read_identity(header, primary_text, *, hall_id, expected_serial, expected_local_start):
    """Match exported identity and local clock time against an independent record.

    expected_local_start is a naive datetime. FCS 3.1 DATE/BTIM give no UTC offset.
    Return no serial or free-text fields. No DATA or ANALYSIS bytes are accepted.
    """
    if not isinstance(hall_id, str) or hall_id not in MODELS:
        raise ValueError("unsupported cytometer")
    if not identified(expected_serial) or " " in expected_serial:
        raise ValueError("require an independent cytometer serial")
    if not isinstance(expected_local_start, datetime) or expected_local_start.tzinfo is not None:
        raise ValueError("supply the local instrument clock time as a naive datetime")

    fields = _fields(header, primary_text)
    if fields.get("$CYT") != MODELS[hall_id] or fields.get("$CYTSN") != expected_serial:
        raise ProtocolError("FCS model or unit serial missing or mismatched")
    local = expected_local_start
    date = f"{local.day:02d}-{_MONTHS[local.month-1]}-{local.year:04d}"
    time = f"{local.hour:02d}:{local.minute:02d}:{local.second:02d}"
    candidates = {time} if not local.microsecond else set()
    if local.microsecond % 10000 == 0:
        candidates.add(f"{time}.{local.microsecond // 10000:02d}")
    if fields.get("$DATE") != date or fields.get("$BTIM") not in candidates:
        raise ProtocolError("FCS local start missing, invalid or mismatched")
    return {"hall_id": hall_id, "started_local": local.isoformat(),
            "metadata_sha256": hashlib.sha256(header + primary_text).hexdigest()}
