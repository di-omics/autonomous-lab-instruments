"""Offline identity check for the default instrument in an mzML 1.1 header.

No file paths or device handles. See notes/spectrum_metadata.md for the profile.
"""

import re
from datetime import datetime, timezone
from xml.parsers import expat

from ._identifiers import identified
from core import ProtocolError

# HUPO-PSI MS CV 4.2.23. Exact instrument terms only. The Hall's 6500 ID
# drops the plus sign, but the actual catalog model is the 6500+.
MODELS = {
    "agilent-6470b-triple-quadrupole-lc-ms": ("MS:1000936", "6470B Triple Quadrupole LC/MS"),
    "agilent-6495c-triple-quadrupole-lc-ms": ("MS:1000937", "6495C Triple Quadrupole LC/MS"),
    "agilent-6546-lc-q-tof": ("MS:1003536", "6546 Q-TOF LC/MS"),
    "bruker-rapiflex-maldi-pharmapulse": ("MS:1003474", "rapifleX MALDI PharmaPulse"),
    "bruker-timstof-pro-2": ("MS:1003230", "timsTOF Pro 2"),
    "sciex-triple-quad-6500": ("MS:1002595", "Triple Quad 6500+"),
    "sciex-triple-quad-7500": ("MS:1003144", "Triple Quad 7500"),
    "sciex-zenotof-7600": ("MS:1003293", "ZenoTOF 7600"),
    "shimadzu-lcms-2050": ("MS:1003563", "LCMS-2050"),
    "waters-acquity-qda-mass-detector": ("MS:1003505", "ACQUITY QDa"),
    "waters-xevo-tq-xs": ("MS:1002730", "Xevo TQ-XS"),
}
MAX_HEADER_BYTES = 2 * 1024 * 1024
_NS = "http://psi.hupo.org/ms/mzml|"
_CONFIG = ("mzML", "instrumentConfigurationList", "instrumentConfiguration")
_GROUP = ("mzML", "referenceableParamGroupList", "referenceableParamGroup")
_SERIAL = "MS:1000529"


class _RunFound(Exception):
    """Stop the XML reader at the opening run tag, before acquisition data."""


def _reject_doctype(*args):
    raise ProtocolError("DTD declarations are unsupported")


def _metadata(prefix):
    configs, groups, stack = {}, {}, []
    indexed = False
    saw_root = False
    ms_declarations = 0

    def start(qname, attrs):
        nonlocal indexed, saw_root, ms_declarations
        if len(stack) >= 32 or not qname.startswith(_NS):
            raise ProtocolError("unsupported mzML header structure")
        name = qname[len(_NS):]
        if not stack and name == "indexedmzML":
            indexed = True
        stack.append((name, attrs.get("id")))
        path = tuple(tag for tag, _ in stack[int(indexed):])
        if not path:
            return
        if len(path) == 1:
            if saw_root or name != "mzML" or not re.fullmatch(r"1\.1\.\d+", attrs.get("version", "")):
                raise ProtocolError("expected a single mzML 1.1 document")
            saw_root = True
        if path == ("mzML", "cvList", "cv") and attrs.get("id") == "MS":
            ms_declarations += 1
        if path in (_CONFIG, _GROUP):
            target = configs if path == _CONFIG else groups
            key = attrs.get("id", "")
            if not key.strip() or key in configs or key in groups:
                raise ProtocolError("missing or repeated parameter group or configuration ID")
            target[key] = []
        if path[:-1] in (_CONFIG, _GROUP) and name in ("cvParam", "referenceableParamGroupRef"):
            target = configs if path[:-1] == _CONFIG else groups
            target[stack[-2][1]].append((name, attrs))
        if path == ("mzML", "run"):
            if ms_declarations != 1:
                raise ProtocolError("missing or ambiguous MS vocabulary declaration")
            raise _RunFound(attrs)

    parser = expat.ParserCreate(namespace_separator="|")
    parser.StartDoctypeDeclHandler = _reject_doctype
    parser.StartElementHandler = start
    parser.EndElementHandler = lambda _: stack.pop()
    try:
        parser.Parse(prefix, True)
    except _RunFound as found:
        run = found.args[0]
    except (expat.ExpatError, LookupError, ValueError) as exc:
        raise ProtocolError("unreadable mzML header") from exc
    else:
        raise ProtocolError("no complete run start in mzML header")

    default = run.get("defaultInstrumentConfigurationRef")
    if default not in configs:
        raise ProtocolError("default instrument configuration unavailable")
    params = {}
    def add_param(kind, entry):
        acc = entry.get("accession")
        if kind != "cvParam" or entry.get("cvRef") != "MS" or not acc or acc in params:
            raise ProtocolError("ambiguous or unsupported instrument metadata")
        params[acc] = (entry.get("name"), entry.get("value", ""))

    for kind, entry in configs[default]:
        if kind == "referenceableParamGroupRef":
            group = groups.get(entry.get("ref"))
            if not group:
                raise ProtocolError("unresolved instrument parameter group")
            for item in group:
                add_param(*item)
        else:
            add_param(kind, entry)
    return run, params


def read_identity(prefix, *, hall_id, expected_serial, expected_run, earliest, latest):
    """Check a bounded header prefix against separate unit, run and time expectations.

    earliest and latest are offset-aware datetimes. The result omits the serial,
    run identifier and all free text. Success authenticates neither file nor unit.
    """
    if not isinstance(prefix, bytes) or not 0 < len(prefix) <= MAX_HEADER_BYTES:
        raise ProtocolError("supply a nonempty mzML header prefix of at most 2 MiB")
    if not isinstance(hall_id, str) or hall_id not in MODELS:
        raise ProtocolError("unsupported Hall model")
    for value in (expected_serial, expected_run):
        if not identified(value):
            raise ProtocolError("supply unit serial and run ID independently")
    for limit in (earliest, latest):
        if not isinstance(limit, datetime) or limit.utcoffset() is None:
            raise ProtocolError("time bounds require explicit UTC offsets")
    if latest < earliest:
        raise ProtocolError("reversed time bounds")
    run, params = _metadata(prefix)
    if run.get("id") != expected_run:
        raise ProtocolError("run ID mismatch")
    acc, model = MODELS[hall_id]
    if params.get(acc) != (model, "") or set(params) - {acc, _SERIAL, "MS:1000032"}:
        raise ProtocolError("unrecognized or conflicting instrument model")
    if params.get(_SERIAL) != ("instrument serial number", expected_serial):
        raise ProtocolError("instrument serial missing or mismatched")
    stamp = run.get("startTimeStamp", "")
    if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-](?:0\d|1[0-3]):[0-5]\d|[+-]14:00)", stamp):
        raise ProtocolError("expected a timestamp with an explicit UTC offset")
    try:
        started = datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(timezone.utc)
    except (ValueError, OverflowError) as exc:
        raise ProtocolError("invalid run timestamp") from exc
    if not earliest <= started <= latest:
        raise ProtocolError("run outside the expected time window")
    return {"hall_id": hall_id, "model_accession": acc, "started_utc": started.isoformat(),
            "scope": "mzml_default_instrument_header"}
