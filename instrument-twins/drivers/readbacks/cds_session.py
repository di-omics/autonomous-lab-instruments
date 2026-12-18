"""Compare one installed chromatography system's state or one SDK instrument directory binding.

No client creation, authentication, hardware access, method changes or queue control.
"""

import re
from urllib.parse import urlsplit

from core import ProtocolError, TransportTimeout
from ._identifiers import identified
from .device_metadata import Route

_OPEN = "Agilent.OpenLAB.Acquisition.AutomationInstrument"
_CORE = "Agilent.OpenLAB.Acquisition.AutomationCore"
_CHROM = "Thermo.Chromeleon.Sdk"
_IFACE = _CHROM + ".Interfaces.Instruments."
_TOKEN = {_OPEN: "968ccb09b2a5fe74", _CORE: "968ccb09b2a5fe74", _CHROM: "f1413f165c7768f2"}
_OPEN_REF = ("https://www.agilent.com/en/support/software-informatics/openlab-software-suite/"
             "chromatography-data-systems/faq-what-instruments-are-supported-in-openlab-cds")
_CHROM_REF = "https://docs.thermofisher.com/api/khub/documents/Lpjc_5yTmnYwBJNyZGTffg/content#page="
OPENLAB = {
    "agilent-1260-infinity-ii-preparative-lc-msd-system": "1260 Infinity II Preparative LC/MSD",
    "agilent-infinitylab-lc-msd-iq": "InfinityLab LC/MSD iQ",
    "agilent-infinitylab-lc-purification-system": "InfinityLab LC Purification, 1260 Infinity II configuration",
    "agilent-8890-gc-with-5977c-msd": "8890 with 5977C",
    "metrohm-930-compact-ic-flex": "930 Compact IC Flex with Metrohm support layer",
    "perkinelmer-clarus-690-gc": "Clarus 690",
}
CHROMELEON = {
    "thermo-fisher-scientific-dionex-inuvion-ic-system": ("Dionex Inuvion", 7),
    "thermo-fisher-scientific-trace-1610": ("TRACE 1610", 21),
}


def _confirm(key, confirmed, exclusive, version, allowed):
    if (type(key) is not str or key not in allowed or type(confirmed) is not str or confirmed != key
            or exclusive is not True or type(version) is not str
            or not re.fullmatch(r"[1-9][0-9]{0,4}(?:\.(?:0|[1-9][0-9]{0,4})){3}", version)
            or any(int(n) > 65535 for n in version.split("."))):
        raise ValueError("confirm the exact system, dedicated session and installed SDK assembly version")


def _type_matches(cls, name, assembly, version):
    try:
        identity = cls.Assembly.GetName()
        token = identity.GetPublicKeyToken()
        return (cls.FullName == name and identity.Name == assembly
                and identity.Version.ToString() == version
                and len(token) == 8 and bytes(token).hex() == _TOKEN[assembly])
    except Exception:
        return False


def _controller(controller, version):
    try:
        return _type_matches(controller.GetType(), _OPEN + ".InstrumentController", _OPEN, version)
    except Exception:
        return False


def _state_name(value):
    return (type(value) is str and identified(value)
            and re.fullmatch("[A-Za-z][A-Za-z0-9_]{0,63}", value) is not None)


def compare_openlab(controller, *, hall_id, host_confirmed_hall_id, exclusive_mapping,
                    assembly_version, expected_state):
    """Use one state information task. No connection setup, automatic retry or recovery."""
    _confirm(hall_id, host_confirmed_hall_id, exclusive_mapping, assembly_version, OPENLAB)
    if not _state_name(expected_state) or not _controller(controller, assembly_version):
        raise ValueError("confirm OpenLab InstrumentController and the separate expected display state")
    try:
        task = controller.GetInstrumentStateInfoAsync()
        done = task.Wait(1500)
        if done is False:
            raise TimeoutError
        if done is not True or task.IsCanceled is not False or task.IsFaulted is not False:
            raise ValueError
        state = task.Result.InstrumentState
        t = state.GetType()
        if (t.IsEnum is not True or not any(_type_matches(t, a + ".InstrumentState", a, assembly_version)
                                           for a in (_OPEN, _CORE))):
            raise ValueError
        text = state.ToString()
        if not _state_name(text) or text != expected_state or not _controller(controller, assembly_version):
            raise ValueError
    except (TimeoutError, TransportTimeout):
        raise TransportTimeout("OpenLab state timeout, retire the session") from None
    except Exception:
        raise ProtocolError("OpenLab state, SDK or session mismatch") from None
    return dict(hall_id=hall_id, hardware_verified=False, identity_source="host",
                sdk_version=assembly_version, state_match=True)


def _implements(obj, name, version):
    try:
        token = _IFACE + name
        return _type_matches(obj.GetType().GetInterface(token), token, _CHROM, version)
    except Exception:
        return False


def _uri_text(value):
    if (type(value) is not str or not value.isascii() or not value.isprintable()
            or not 1 <= len(value) <= 512 or any(c in value for c in " ?#@\\")
            or re.search(r"%(?![a-fA-F0-9]{2})|%(?:00|0d|0a|2e|2f|5c)", value, re.I)):
        return False
    try:
        parsed = urlsplit(value)
        return (bool(parsed.scheme) and parsed.scheme not in ("file", "data", "javascript")
                and bool(parsed.hostname) and "%" not in parsed.netloc
                and parsed.port != 0 and len(parsed.path) > 1
                and not {".", ".."}.intersection(parsed.path.split("/")))
    except ValueError:
        return False


def _uri_matches(uri, expected):
    try:
        return (uri.GetType().FullName == "System.Uri" and uri.IsAbsoluteUri is True
                and uri.IsFile is False and uri.UserInfo == "" and uri.Query == "" and uri.Fragment == ""
                and uri.AbsoluteUri == expected and uri.OriginalString == expected)
    except Exception:
        return False


def compare_directory(access, *, hall_id, host_confirmed_hall_id, exclusive_mapping, assembly_version,
                      instrument_uri, expected_uri):
    """Compare a preselected System.Uri against a second record and one SDK directory lookup."""
    _confirm(hall_id, host_confirmed_hall_id, exclusive_mapping, assembly_version, CHROMELEON)
    if (not _uri_text(expected_uri) or not _uri_matches(instrument_uri, expected_uri)
            or not _implements(access, "IInstrumentAccess", assembly_version)):
        raise ValueError("require a matching selected instrument URI and installed Chromeleon SDK")
    try:
        pair = access.TryFindInstrument(instrument_uri)
        if (type(pair) is not tuple or len(pair) != 2 or pair[0] is not True
                or not _implements(pair[1], "IInstrument", assembly_version)
                or not _uri_matches(pair[1].ApplicationUri, expected_uri)
                or not _uri_matches(instrument_uri, expected_uri)
                or not _implements(access, "IInstrumentAccess", assembly_version)):
            raise ValueError
    except (TimeoutError, TransportTimeout):
        raise TransportTimeout("Chromeleon directory lookup timed out") from None
    except Exception:
        raise ProtocolError("Chromeleon directory or SDK mismatch") from None
    return dict(hall_id=hall_id, hardware_verified=False, identity_source="host",
                sdk_version=assembly_version, directory_match=True)


ROUTES = {
    key: Route("sdk_readback", compare_openlab,
               f"{label}. OpenLab system state comparison only. No independent module status.",
               _OPEN_REF, "Check installed OpenLab support, assembly, exclusive controller and independent status.")
    for key, label in OPENLAB.items()
}
ROUTES.update({
    key: Route("sdk_readback", compare_directory,
               f"{label}. Chromeleon SDK directory lookup only. No instrument status or identity query.",
               _CHROM_REF + str(page), "Verify installed driver, SDK types, instrument URI and separate unit label.")
    for key, (label, page) in CHROMELEON.items()
})
