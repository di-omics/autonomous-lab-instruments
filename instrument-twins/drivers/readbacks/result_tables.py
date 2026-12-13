"""Read values from results that bench instruments have already exported. No device access.

Column names follow example exports in the MIT-licensed allotropy parsers. Each reader
also checks arithmetic that the export itself implies, such as live plus dead cells.
"""

import csv
from datetime import datetime
import hashlib
import io
import math
import re
from typing import Callable, NamedTuple
import xml.etree.ElementTree as ET

from core import ProtocolError
from ._identifiers import identified


LIMIT = 8 * 1024 * 1024
_US = ("%m/%d/%Y %I:%M:%S %p", "%d/%m/%Y %I:%M:%S %p")


class Result(NamedTuple):
    values: list
    unit: str
    times: list = []          # (text, formats) pairs in the instrument's local clock
    instrument: str = None    # identity printed in the export, if it has one


class Layout(NamedTuple):
    name: str
    parse: Callable
    timed: bool
    identified: bool


def _number(text, *, optional=False):
    text = text.strip().replace("\u00a0", "").replace(" ", "")
    if re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", text):
        value = float(text)
        if math.isfinite(value):
            return value
    if optional and (text[:1] in ("<", ">") or not re.search("[0-9]", text)):
        return None
    raise ProtocolError("expected a number in the export")


def _fields(pairs, needed):
    found = {}
    for key, value in pairs:
        if key in needed:
            if key in found:
                raise ProtocolError("repeated field in the export")
            found[key] = value
    if len(found) != len(needed):
        raise ProtocolError("missing field in the export")
    return found


def _close(a, b, relative, absolute=0.0):
    return abs(a - b) <= absolute + relative * max(abs(a), abs(b))


def _agree(ok, what):
    if not ok:
        raise ProtocolError("inconsistent export: " + what)


def _only(values, what):
    if len(set(values)) != 1:
        raise ProtocolError("expected a single " + what)
    return values[0]


def _rows(text, header, *, delimiter=","):
    rows = [r for r in csv.reader(io.StringIO(text), delimiter=delimiter, strict=True) if any(c.strip() for c in r)]
    if len(rows) < 2 or [c.strip() for c in rows[0][:len(header)]] != list(header):
        raise ProtocolError("unexpected export columns")
    if any(len(r) != len(rows[0]) for r in rows):
        raise ProtocolError("incomplete export record")
    return [c.strip() for c in rows[0]], rows[1:]


# Nanograms per microliter in one printed unit.
_PER_UL = {"pg/\u00b5L": 1e-3, "ng/mL": 1e-3, "ng/\u00b5L": 1.0, "\u00b5g/mL": 1.0, "mg/mL": 1e3}


def _qubit(text):
    _, rows = _rows(text, ("Run ID", "Assay Name", "Test Name", "Test Date", "Qubit\u00ae tube conc.", "Units",
                           "Original sample conc.", "Units", "Sample Volume (\u00b5L)", "Dilution Factor"))
    values = []
    for row in rows:
        tube, stock, dilution = (_number(row[i], optional=True) for i in (4, 6, 9))
        if row[5] not in _PER_UL or row[7] not in _PER_UL:
            raise ProtocolError("unsupported concentration unit")
        if None not in (tube, stock, dilution):
            _agree(_close(tube * _PER_UL[row[5]] * dilution, stock * _PER_UL[row[7]], 0.02), "tube and stock concentrations")
        values.append(stock)
    return Result(values, _only([r[7] for r in rows], "concentration unit"), [(r[3], _US) for r in rows])


def _nanodrop(text):
    header, rows = _rows(text, ("Date", "Sample Name", "Nucleic Acid(ng/uL)", "A260/A280", "A260/A230", "A260", "A280",
                                "Nucleic Acid Factor"))
    values = []
    for row in rows:
        concentration, a260, factor = _number(row[2]), _number(row[5], optional=True), _number(row[7], optional=True)
        if None not in (a260, factor):
            _agree(_close(a260 * factor, concentration, 0.01, 0.05), "absorbance and concentration")
        values.append(concentration)
    return Result(values, "ng/uL", [(r[0], _US) for r in rows])


def _qiacuity(text):
    first, _, rest = text.partition("\n")
    if not first.startswith("sep=,"):
        raise ProtocolError("missing separator line")
    header, rows = _rows(rest, ("", "Sample/NTC/Control"))
    matches = [i for i, name in enumerate(header) if re.fullmatch(r"Conc(?:entration|\.) [\[(]copies/(?:[u\u00b5\u03bc]|\ufffd.?)L[\])]", name)]
    names = ("Partitions (valid)", "Partitions (positive)", "Partitions (negative)")
    if len(matches) != 1 or any(header.count(name) != 1 for name in names):
        raise ProtocolError("unexpected partition columns")
    columns = [header.index(name) for name in names]
    values = []
    for row in rows:
        valid, positive, negative = (_number(row[i]) for i in columns)
        _agree(valid == positive + negative and valid > 0, "partition counts")
        if not re.fullmatch(r"[A-H][0-9]{1,2}", row[0]):
            raise ProtocolError("invalid well address")
        values.append(_number(row[matches[0]], optional=True))
    return Result(values, "copies/uL")


def _absolute_q(text):
    _, rows = _rows(text, ("Run", "Date", "Instrument", "Plate", "Group", "Name", "Well", "Total", "Dye", "Target",
                           "Conc. cp/uL", "SD", "CV%", "95%CI", "Positives"))
    wells = [r for r in rows if r[6] != "Average"]
    if not wells:
        raise ProtocolError("no wells in the export")
    for row in wells:
        _agree(0 <= _number(row[14]) <= _number(row[7]), "positive microchambers")
    return Result([_number(r[10]) for r in wells], "copies/uL", [(r[1], ("%m/%d/%Y", "%d/%m/%Y")) for r in wells],
                  _only([r[2] for r in wells], "instrument"))


def _workbench(text):
    _, _, rest = text.partition("\n")
    header, rows = _rows(rest, ("Sample", "Assay", "Well", "Spot"))
    if header.count("Signal") != 1 or any(not re.fullmatch(r"[A-P][0-9]{2}", r[2]) for r in rows):
        raise ProtocolError("unexpected plate columns")
    return Result([_number(r[header.index("Signal")]) for r in rows], "ECL counts")


def _methodical(text):
    if len(re.findall(r"(?m)^=+Data=+$", text)) != 1:
        raise ProtocolError("expected exactly one plate per file")
    head, body = re.split(r"\n=+Data=+\n", text, maxsplit=1)
    fields = _fields(((k.strip(), v.strip()) for k, _, v in (line.partition(":") for line in head.split("\n"))),
                     ("Read Time", "Serial #", "Wells Per Row", "Wells Per Col", "Spots Per Well"))
    if fields["Spots Per Well"] != "1":
        raise ProtocolError("only single-spot plates are supported")
    across, down = int(_number(fields["Wells Per Row"])), int(_number(fields["Wells Per Col"]))
    if (across, down) not in ((12, 8), (24, 16)):
        raise ProtocolError("unexpected plate size")
    lines = [[c.strip() for c in line.split("\t") if c.strip()] for line in body.split("\n") if line.strip()]
    if not lines or lines[0] != [str(i + 1) for i in range(across)]:
        raise ProtocolError("unexpected plate columns")
    values = []
    for index, cells in enumerate(lines[1:down + 1]):
        if len(cells) != across + 1 or cells[0] != "ABCDEFGHIJKLMNOP"[index]:
            raise ProtocolError("incomplete plate row")
        values.extend(_number(c) for c in cells[1:])
    if len(values) != across * down or len(lines) == down + 1 and not body.endswith("\n"):
        raise ProtocolError("incomplete plate")
    clock = re.sub(r"\s+", " ", fields["Read Time"]).rpartition(" ")[0]
    return Result(values, "ECL counts", [(clock, ("%m/%d/%Y %H:%M:%S", "%d/%m/%Y %H:%M:%S"))], fields["Serial #"])


def _intelliflex(text):
    header, rows = _rows(text, ("INSTRUMENT TYPE", "SERIAL NUMBER", "SOFTWARE VERSION", "PLATE NAME", "PLATE START",
                                "WELL LOCATION", "SAMPLE ID"))
    medians = [i for i, name in enumerate(header) if re.fullmatch(r"\S+: RP1 MEDIAN", name)]
    if not medians or any(r[0] != "INTELLIFLEX" for r in rows):
        raise ProtocolError("unexpected instrument type or bead columns")
    return Result([_number(r[i], optional=True) for r in rows for i in medians], "median fluorescence",
                  [(r[4], ("%m/%d/%Y %H:%M", "%d/%m/%Y %H:%M")) for r in rows], _only([r[1] for r in rows], "serial"))


def _vi_cell(text):
    if not re.match(r"Vi-CELL XR [0-9.]+\s", text):
        raise ProtocolError("unexpected Vi-CELL report")
    numeric = ("Total cells", "Viable cells", "Nonviable cells", "Viability (%)", "Total cells / ml (x 10^6)",
               "Total viable cells / ml (x 10^6)")
    fields = _fields(((k.strip(), v.strip()) for k, _, v in (line.partition(":") for line in text.split("\n"))),
                     (*numeric, "RunDate", "Unit S/N"))
    total, live, dead, viability, density, live_density = (_number(fields[k]) for k in numeric)
    clock, serial = " ".join(fields["RunDate"].split()), fields["Unit S/N"]
    _agree(total == live + dead and total > 0, "cell counts")
    _agree(abs(viability - 100 * live / total) <= 0.2, "viability")
    _agree(_close(density * viability / 100, live_density, 0.02, 0.02), "cell densities")
    return Result([density], "1e6 cells/mL", [(clock, ("%d %b %Y %I:%M:%S %p",))], serial)


def _nucleoview(text):
    numeric = ("Live (cells/ml)", "Dead (cells/ml)", "Total (cells/ml)", "Viability (%)")
    named = ("Instrument type", "Instrument s/n", "Date time")
    fields = _fields(((k.strip(), v.strip()) for k, _, v in
                      (line.rstrip(";, ").partition(";") for line in text.split("\n"))), numeric + named)
    live, dead, total, viability = (_number(fields[k]) for k in numeric)
    kind, serial, clock = (fields[k] for k in named)
    if "NC-200" not in kind:
        raise ProtocolError("export names another NucleoCounter")
    _agree(total > 0 and _close(live + dead, total, 0.02), "cell concentrations")
    _agree(abs(viability - 100 * live / total) <= 1.0, "viability")
    return Result([total], "cells/mL", [(clock, ("%Y%m%d %H%M%S",))], re.sub(r"^s/n\s*", "", serial))


def _nc_view(text):
    header, rows = _rows(text, ("NAME", "SAMPLE ID", "TAGS", "PROTOCOL"))
    names = ("INSTRUMENT", "STATUS", "TOTAL (cells/ml)", "LIVE (cells/ml)", "DEAD (cells/ml)")
    if any(header.count(name) != 1 for name in names):
        raise ProtocolError("unexpected NC-View columns")
    unit, status, total, live, dead = (header.index(name) for name in names)
    values = []
    for row in rows:
        if row[status] != "OK":
            values.append(None)
            continue
        if any(re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{3})+", row[i].strip()) for i in (total, live, dead)):
            raise ProtocolError("ambiguous thousands separator")
        a, b, c = (_number(row[i]) for i in (total, live, dead))
        _agree(_close(b + c, a, 0.02), "cell concentrations")
        values.append(a)
    return Result(values, "cells/mL", [], re.sub(r"^S/N:\s*", "", _only([r[unit] for r in rows], "instrument")))


def _matrix(text):
    _, rows = _rows(text, ("Well Name", "Live Count", "Live Cells/mL", "Live Mean Size", "Viability", "Dead Count",
                           "Dead Cells/mL", "Dead Mean Size", "Total Count", "Total Cells/mL"))
    values = []
    for row in rows:
        live, dead, total = (_number(row[i]) for i in (1, 5, 8))
        _agree(total == live + dead, "cell counts")
        if total:
            _agree(abs(_number(row[4].rstrip("% ")) - 100 * live / total) <= 1.0, "viability")
        values.append(_number(row[9]))
    return Result(values, "cells/mL")


def _tapestation(text):
    if "<!DOCTYPE" in text or "<!ENTITY" in text:
        raise ProtocolError("document type declarations are not accepted")
    try:
        root = ET.fromstring(text.encode("utf-8"))
    except ET.ParseError as exc:
        raise ProtocolError("invalid TapeStation XML") from exc
    serials = [e.text or "" for e in root.iter("InstrumentSerialNumber")]
    samples = list(root.iter("Sample"))
    ended = root.findtext("FileInformation/RunEndDate") or ""
    if root.tag != "File" or not serials or not samples:
        raise ProtocolError("unexpected TapeStation report")
    values = [_number(s.findtext("Concentration") or "", optional=True) for s in samples]
    clock = re.sub(r"(?:Z|[+-][0-9]{2}:[0-9]{2})$", "", ended)
    return Result(values, root.findtext("Assay/Units/ConcentrationUnit") or "unit not stated",
                  [(clock, ("%Y-%m-%dT%H:%M:%S",))], _only(serials, "instrument serial"))


_TAPE = Layout("TapeStation Analysis XML report", _tapestation, True, True)
_DROP = Layout("NanoDrop One nucleic acid CSV", _nanodrop, True, False)
_CELL = Layout("Matrix cell count CSV", _matrix, False, False)
MODELS = {
    "agilent-4150-tapestation": _TAPE,
    "agilent-4200-tapestation": _TAPE,
    "beckman-coulter-vi-cell-xr": Layout("Vi-CELL XR text report", _vi_cell, True, True),
    "chemometec-nucleocounter-nc-200": Layout("NucleoView CSV", _nucleoview, True, True),
    "chemometec-nucleocounter-nc-202": Layout("NC-View CSV", _nc_view, False, True),
    "luminex-xmap-intelliflex": Layout("INTELLIFLEX CSV", _intelliflex, True, True),
    "meso-scale-diagnostics-meso-quickplex-sq-120": Layout("MSD Workbench CSV", _workbench, False, False),
    "meso-scale-diagnostics-meso-quickplex-sq-120mm": Layout("Methodical Mind text report", _methodical, True, True),
    "qiagen-qiacuity": Layout("QIAcuity Software Suite CSV", _qiacuity, False, False),
    "revvity-cellaca-mx": _CELL,
    "revvity-cellometer-k2": _CELL,
    "thermo-fisher-scientific-nanodrop-one": _DROP,
    "thermo-fisher-scientific-nanodrop-onec": _DROP,
    "thermo-fisher-scientific-quantstudio-absolute-q": Layout("Absolute Q CSV", _absolute_q, True, True),
    "thermo-fisher-scientific-qubit-4-fluorometer": Layout("Qubit 4 CSV", _qubit, True, False),
}


def _local(text, formats, earliest, latest):
    """Resolve day-month order with the host's independent run window."""
    found = set()
    for pattern in formats:
        try:
            found.add(datetime.strptime(text.strip(), pattern))
        except ValueError:
            continue
    # Compare at the resolution the export prints.
    low = earliest.replace(microsecond=0)
    if all("%S" not in f for f in formats):
        low = low.replace(second=0)
    if all("%H" not in f and "%I" not in f for f in formats):
        low = low.replace(hour=0, minute=0)
    inside = [t for t in found if low <= t <= latest]
    if len(inside) != 1:
        raise ProtocolError("result time is missing, ambiguous or outside the run window")
    return inside[0]


def read_result(data, *, hall_id, host_confirmed_hall_id, expected_instrument=None, earliest=None, latest=None):
    """Return values and checks from one export. Sample names and users are never returned.

    earliest and latest are naive local datetimes from an independent run record. Pass
    them only for a layout that prints times. expected_instrument is the serial or label
    that the export should carry, for a layout that prints one.
    """
    if type(hall_id) is not str or hall_id not in MODELS or host_confirmed_hall_id != hall_id:
        raise ValueError("require a supported model confirmed by the host")
    layout = MODELS[hall_id]
    if layout.identified and not identified(expected_instrument):
        raise ValueError("supply the instrument identity this export prints")
    if not layout.identified and expected_instrument is not None:
        raise ValueError("this export carries no instrument identity")
    window = (earliest, latest)
    if layout.timed:
        if any(type(t) is not datetime or t.tzinfo is not None for t in window) or earliest > latest:
            raise ValueError("supply the local run window as two naive datetimes")
    elif window != (None, None):
        raise ValueError("this export carries no run time")
    if type(data) is not bytes or not 0 < len(data) <= LIMIT:
        raise ProtocolError("supply one bounded export as bytes")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1252", errors="replace")
    try:
        result = layout.parse(text.replace("\r\n", "\n").replace("\r", "\n"))
    except (csv.Error, LookupError, ValueError) as exc:
        raise ProtocolError("unreadable export") from exc
    if layout.identified and result.instrument != expected_instrument:
        raise ProtocolError("export names a different instrument")
    clocks = [_local(text, formats, earliest, latest) for text, formats in result.times]
    if not result.values or layout.timed and not clocks:
        raise ProtocolError("no results in the export")
    report = {"hall_id": hall_id, "format": layout.name, "values": result.values, "unit": result.unit,
              "missing_values": sum(v is None for v in result.values),
              "identity_source": "export" if layout.identified else "host", "hardware_verified": False,
              "file_sha256": hashlib.sha256(data).hexdigest()}
    if clocks:
        report.update(first_local=min(clocks).isoformat(), last_local=max(clocks).isoformat())
    return report
