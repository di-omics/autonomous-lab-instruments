"""Compare redacted run metadata with independent inventory. No payload or instrument I/O."""

import csv
from datetime import date
import io
import re
from xml.etree import ElementTree as ET

from core import ProtocolError
from ._identifiers import identified
from .device_metadata import Route


ECHO = {"beckman-coulter-life-sciences-echo-" + n: "Echo " + n for n in ("550", "555", "655")}
QS7 = "thermo-fisher-scientific-applied-biosystems-quantstudio-7-pro"
QS = {
    "thermo-fisher-scientific-quantstudio-6-flex": "QuantStudio(TM) 6 Flex System",
    "thermo-fisher-scientific-applied-biosystems-quantstudio-12k-flex": "QuantStudio12KFlex",
    QS7: "QuantStudio™ 7 Pro System",
}
ILLUMINA = {
    "illumina-miseq-i100": "MiSeq i100",
    "illumina-nextseq-2000": "NextSeq 2000",
    "illumina-novaseq-6000": "NovaSeq 6000",
    "illumina-novaseq-x-plus": "NovaSeq X Plus",
}
MODELS = {**ECHO, **QS, **ILLUMINA}
_ALLOTROPY = ("https://github.com/Benchling-Open-Source/allotropy/blob/"
              "c33d5d0fb92c5198e80baa14877bb47245a7b679/src/allotropy/parsers/")
_INTEROP = ("https://github.com/Illumina/interop/blob/015a85ec100c7a770ed0e27ce7fadc6230a38208/"
            "src/interop/model/run/info.cpp#L72-L80")


def _confirm(key, confirmed, model, labels):
    if (type(key) is not str or key not in labels or type(confirmed) is not str or confirmed != key
            or type(model) is not str or model != labels[key]):
        raise ValueError("confirm the exact model and export profile")


def _token(value):
    return (type(value) is str and identified(value) and value.casefold() not in
            {"unspecified", "not applicable", "missing", "serial", "anonymous"}
            and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_. -]*", value) and value.strip("0.- _"))


def _serial(value):
    if not _token(value) or len(value) < 3 or not any(c.isdigit() for c in value):
        raise ValueError("independent unit label required")


def _text(raw):
    if type(raw) is not bytes or not 0 < len(raw) <= 4096:
        raise ProtocolError("expected a short metadata projection")
    try:
        text = raw.decode("utf-8").replace("\r\n", "\n")
    except UnicodeDecodeError:
        raise ProtocolError("invalid header encoding") from None
    if not all(c == "\n" or c == "™" or (" " <= c <= "~") for c in text):
        raise ProtocolError("unexpected characters in header")
    return text.removesuffix("\n")


def _check(rows, expected):
    if (len(rows) != len(expected) or any(len(row) != 2 for row in rows)
            or dict(rows) != expected):
        raise ProtocolError("missing, unexpected, duplicated or mismatched metadata")


def read_echo(payload, *, hall_id, host_confirmed_hall_id, expected_model, expected_serial,
              expected_run_id, expected_software, expected_application):
    _confirm(hall_id, host_confirmed_hall_id, expected_model, ECHO)
    _serial(expected_serial)
    if not _token(expected_run_id) or not all(
            type(s) is str and re.fullmatch(r"[0-9]{1,5}(?:\.[0-9]{1,5}){1,4}", s)
            for s in (expected_software, expected_application)):
        raise ValueError("confirm the independent run and two version records")
    # Only an exact metadata projection, without sections or data rows.
    try:
        rows = list(csv.reader(io.StringIO(_text(payload)), strict=True))
    except csv.Error:
        raise ProtocolError("invalid metadata CSV") from None
    _check(rows, {"Run ID": expected_run_id, "Application Version": expected_application,
                  "Instrument Model": expected_model, "Instrument Serial Number": expected_serial,
                  "Instrument Software Version": expected_software})
    return dict(hall_id=hall_id, hardware_verified=False, identity_source="host_and_export",
                format="Echo metadata CSV", model_match=True, serial_match=True,
                run_id_match=True, versions_match=True)


def read_quantstudio(payload, *, hall_id, host_confirmed_hall_id, expected_model,
                     expected_serial, expected_barcode):
    _confirm(hall_id, host_confirmed_hall_id, expected_model, QS)
    _serial(expected_serial)
    if not _token(expected_barcode):
        raise ValueError("confirm an independent barcode")
    if hall_id == QS7:
        # A projection of the three named Design and Analysis header cells.
        rows = [line.split("=", 1) for line in _text(payload).split("\n")]
        barcode_field = "Barcode"
    else:
        lines = _text(payload).split("\n")
        if not all(line.startswith("* ") for line in lines):
            raise ProtocolError("wrong header profile")
        rows = [line[2:].split(" = ", 1) for line in lines]
        barcode_field = "Experiment Barcode"
    _check(rows, {"Instrument Type": expected_model, "Instrument Serial Number": expected_serial,
                  barcode_field: expected_barcode})
    return dict(hall_id=hall_id, hardware_verified=False, identity_source="host_and_export",
                format="QuantStudio metadata", model_match=True, serial_match=True, barcode_match=True)


def read_runinfo(payload, *, hall_id, host_confirmed_hall_id, expected_model, expected_instrument,
                 expected_run_id, expected_number, expected_flowcell, expected_date, schema_version):
    _confirm(hall_id, host_confirmed_hall_id, expected_model, ILLUMINA)
    if (not all(_token(v) for v in (expected_instrument, expected_run_id, expected_flowcell))
            or type(expected_date) is not str or not re.fullmatch(r"[0-9]{6}|[0-9]{8}", expected_date)
            or type(expected_number) is not str or not re.fullmatch(r"[0-9]{1,10}", expected_number)
            or int(expected_number) == 0 or type(schema_version) is not str
            or not re.fullmatch(r"[1-9][0-9]?", schema_version)):
        raise ValueError("confirm the instrument, run, flowcell, record date and schema")
    stamp = "20" + expected_date if len(expected_date) == 6 else expected_date
    date(int(stamp[:4]), int(stamp[4:6]), int(stamp[6:]))
    text = _text(payload)
    if any(s in text for s in ("<!", "<?", "&", ":", "xmlns")) or not text.isascii():
        raise ProtocolError("only plain RunInfo metadata is supported")
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        raise ProtocolError("invalid RunInfo metadata XML") from None
    if (root.tag != "RunInfo" or root.attrib != {"Version": schema_version} or len(root) != 1
            or root[0].tag != "Run" or root[0].attrib != {"Id": expected_run_id, "Number": expected_number}
            or any((n.text or "").strip() for n in (root, root[0]))
            or any((n.tail or "").strip() for n in root.iter())
            or any(n.attrib or len(n) for n in root[0])):
        raise ProtocolError("wrong or ambiguous RunInfo envelope")
    _check([(n.tag, n.text) for n in root[0]], {"Instrument": expected_instrument,
                                               "Flowcell": expected_flowcell, "Date": expected_date})
    return dict(hall_id=hall_id, hardware_verified=False, identity_source="host_and_instrument_name",
                format="RunInfo metadata XML", instrument_name_match=True, run_id_match=True,
                flowcell_match=True, schema_match=True)


def _source(key):
    if key == QS7:
        return _ALLOTROPY + "appbio_quantstudio_designandanalysis/structure/generic/structure.py#L137-L145"
    if key.endswith("-12k-flex"):
        return "https://documents.thermofisher.com/TFS-Assets/LSG/manuals/4470689_QS12K_Flex_Maint_Admin_UG.pdf#page=224"
    return _ALLOTROPY + "appbio_quantstudio/appbio_quantstudio_structure.py#L96-L105"


ROUTES = {
    **{key: Route("export_identity", read_echo,
                  f"{model} conditional metadata only. Host confirms serial, run, application and instrument software.",
                  _ALLOTROPY + "beckman_echo_cherry_pick/beckman_echo_cherry_pick_structure.py#L23-L38",
                  "Verify a redacted same-model export and the installed application. The example family differs.")
       for key, model in ECHO.items()},
    **{key: Route("export_identity", read_quantstudio,
                  f"{model} metadata only. Host confirms serial and barcode. No live status or result validation.",
                  _source(key), "Verify the exact text or header projection against an independent instrument record.")
       for key, model in QS.items()},
    **{key: Route("export_identity", read_runinfo,
                  f"RunInfo metadata projection. Host confirms {model}. The file gives an instrument name, "
                  "not a verified model or hardware serial.",
                  _INTEROP, "Confirm the software and RunInfo edition, unit mapping and independent run record.")
       for key, model in ILLUMINA.items()},
}
