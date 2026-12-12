"""Inspect named PyLabRobot objects in the reviewed checkout without invoking any of them."""
from collections import Counter
import importlib
import inspect
from pathlib import Path

from tools.check_readback_sdk import check


def _lookup(name):
    if not (name.startswith("pylabrobot.") and all(x.isidentifier() and not x.startswith("_")
                                                  for x in name.split("."))):
        raise ValueError("unexpected SDK reference")
    parts = name.split(".")
    while len(parts) > 1:
        path = ".".join(parts[:-1])
        try:
            obj = importlib.import_module(path)
        except ModuleNotFoundError as exc:
            if exc.name != path and not path.startswith(exc.name + "."):
                raise
            parts.pop()
            continue
        for attr in name.split(".")[len(parts)-1:]:
            obj = getattr(obj, attr)
        return obj
    raise ImportError("no matching public SDK module")


# Each replacement names a concrete definition in a path already cited by
# that Hall row. A replacement is a separate import lead, never model approval.
CORRECTIONS = {
    ("brooks-automation-preciseflex-3400", "pylabrobot.brooks.precise_flex.PreciseFlex"):
        "pylabrobot.legacy.arms.precise_flex.pf_3400.PreciseFlex3400Backend",
    ("formulatrix-lc3-chip-carousel", "pylabrobot.formulatrix.Mantis"):
        "pylabrobot.formulatrix.mantis.driver.features.carousel.MantisCarousel",
    ("tecan-spark-20m", "pylabrobot.legacy.plate_reading.tecan.spark20m.ExperimentalSparkBackend"):
        "pylabrobot.legacy.plate_reading.tecan.spark20m.spark_backend.ExperimentalSparkBackend",
}


def _inspect(key, ref, root):
    name = CORRECTIONS.get((key, ref["name"]), ref["name"])
    try:
        obj = _lookup(name)
        if inspect.isabstract(obj):
            return "abstract", name
        if not (inspect.isclass(obj) or inspect.isfunction(obj)):
            return "unsupported symbol", name
        file = Path(inspect.getfile(inspect.unwrap(obj))).resolve().relative_to(root)
        if not any(Path(src) == file or Path(src) in file.parents for src in ref["code_paths"]):
            return "definition outside cited paths", name
        return ("class" if inspect.isclass(obj) else "function"), name
    except (ImportError, AttributeError, TypeError, ValueError) as err:
        return type(err).__name__, name


def index(entries, root):
    check(root)  # also verifies the revision, exact import paths and source cleanliness
    evidence = {}
    for key, e in entries.items():
        refs = [r for r in e["routes"] if r["role"] == "plr_api"]
        if not refs:
            continue
        results = [_inspect(key, r, root) for r in refs]
        matched = {name for kind, name in results if kind in ("class", "function")}
        reason = ""
        if e["interface_status"] != "device_route_listed":
            reason = "A device interface has not been established."
        elif not matched:
            reason = "No confirmed import. " + ", ".join(sorted(set(x for x, _ in results)))
            if key == "chemspeed-technologies-crystal-powderdose":
                reason = ("The PyLabRobot class is abstract. Its setup and stop methods are stubs. "
                          "Ask the host about the ARKSUITE integration.")
        elif any((key, r["name"]) in CORRECTIONS for r in refs):
            reason = "Corrected import at the pinned source. Recheck model and version before use."
        elif e["dossier_model_match"] != "yes":
            reason = "Exact model match requires additional review."
        elif not any(kind in ("class", "function") and ref["row_audit"] in ("confirmed", "corrected")
                     for ref, (kind, name) in zip(refs, results)):
            reason = "Awaiting source review."
        status = ("reviewed" if not reason else "hold") if matched else "unresolved"
        evidence[key] = dict(status=status, names=sorted(matched), reason=reason)
    print("PyLabRobot reference identities", Counter(v["status"] for v in evidence.values()))
    return evidence
