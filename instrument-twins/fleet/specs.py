"""Optional, metadata-only link to the committed Claude synthetic specs.

Call spec_index(interface_catalog()) to verify the index, files and identities.
For a later single-spec check, use the returned check_command in a separate
clean instrument-twins checkout at the returned revision. The command runs
that spec's synthetic episodes. This module never executes them or imports
code from that checkout.
"""

import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile


SPEC_COMMIT = "8093dd4ad9c66aff5af2dd1062ff9d7b68872e30"
ROOT = Path(__file__).resolve().parents[1]


class SpecUnavailable(RuntimeError):
    """The local Git object store lacks the optional spec snapshot."""


def _files(revision):
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("use a full lowercase commit SHA for the synthetic spec snapshot")
    if not (ROOT / ".git").exists():
        raise SpecUnavailable("the optional spec index requires an instrument-twins Git checkout")
    try:
        result = subprocess.run(
            ["git", "--no-replace-objects", "archive", "--format=tar", revision, "specs/"],
            cwd=ROOT, env=dict(os.environ, GIT_NO_LAZY_FETCH="1"),
            capture_output=True, check=True,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        raise SpecUnavailable(f"cannot read specs/ at {revision} from local Git") from exc
    with tarfile.open(fileobj=io.BytesIO(result.stdout), mode="r:") as archive:
        return {
            member.name: archive.extractfile(member).read()
            for member in archive
            if member.isfile() and re.fullmatch(r"specs/[^/]+\.json", member.name)
        }


def manufacturer_key(name):
    """Reconcile only the two known display-name variants in the ledger."""
    value = name.casefold()
    return {"agilent (biotek)": "agilent biotek",
            "proteinsimple (bio-techne)": "bio-techne (proteinsimple)"}.get(value, value)


def spec_index(catalog, revision=SPEC_COMMIT):
    """Match synthetic command names to the current catalog by exact hall ID."""
    files = _files(revision)
    if "specs/INDEX.json" not in files:
        raise ValueError("missing specs/INDEX.json")
    index = json.loads(files.pop("specs/INDEX.json"))["specs"]
    result = {}
    for row in index:
        key = row["hall_id"]
        path = f"specs/{key}.json"
        if key in result or key not in catalog or path not in files:
            raise ValueError(f"duplicate, unknown or missing spec: {key}")
        raw = files.pop(path)
        spec = json.loads(raw)
        entry = catalog[key]
        if (spec["hall_id"] != key or entry["id"] != key
                or spec["model"] != row["model"] or spec["model"] != entry["model"]
                or spec["manufacturer"] != row["manufacturer"]
                or manufacturer_key(spec["manufacturer"]) != manufacturer_key(entry["manufacturer"])):
            raise ValueError(f"spec identity mismatch: {key}")
        if spec["schema"] != "spec-twin/1" or spec["evidence"] != "spec_read":
            raise ValueError(f"unsupported synthetic spec: {key}")
        commands = spec["commands"]
        if (not isinstance(commands, dict) or not commands or len(commands) != row["commands"]
                or row["api"] != spec["api"]["name"] or row["api_kind"] != spec["api"]["kind"]):
            raise ValueError(f"spec API or command count mismatch: {key}")
        result[key] = {
            "revision": revision, "path": path, "sha256": hashlib.sha256(raw).hexdigest(),
            "api": row["api"], "commands": sorted(commands), "evidence": "synthetic_spec",
            "check_command": f"python3 -B -I tools/spec_check.py {path}",
        }
    if files:
        raise ValueError(f"unindexed spec files: {sorted(files)}")
    return result
